"""Persistent notification delivery simulator and retry/reminder workflow.

No external message is sent. Production transports must implement send() and
verify phone/template/consent before deployment. Provider status is NEVER
invented: local Sent/Delivered values always carry simulation=true.
"""
import json
import hashlib
import secrets
from datetime import date, datetime, timedelta, timezone


def initialize_delivery(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(notifications)")}
    for name, definition in (("request_id","INTEGER"),("event","TEXT NOT NULL DEFAULT 'update'"),("critical","INTEGER NOT NULL DEFAULT 0")):
        if name not in columns:
            conn.execute(f"ALTER TABLE notifications ADD COLUMN {name} {definition}")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS delivery_attempts(
      id INTEGER PRIMARY KEY, outbox_id INTEGER NOT NULL,
      status TEXT NOT NULL, simulation INTEGER NOT NULL DEFAULT 1,
      attempts INTEGER NOT NULL DEFAULT 0, next_attempt_at TEXT,
      error_code TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL,
      UNIQUE(outbox_id));
    CREATE TABLE IF NOT EXISTS reminder_runs(
      request_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
      hosting_date TEXT NOT NULL, PRIMARY KEY(request_id,user_id,hosting_date));
    CREATE TABLE IF NOT EXISTS unsubscribe_tokens(
      token TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
      FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
    """)


def issue_unsubscribe_token(conn, user_id):
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO unsubscribe_tokens(token,user_id) VALUES(?,?)",
                 (hashlib.sha256(token.encode()).hexdigest(),user_id))
    return token


def unsubscribe(conn, token):
    if not isinstance(token,str) or not 20<=len(token)<=100:
        return False
    row = conn.execute("SELECT user_id FROM unsubscribe_tokens WHERE token=?",
                       (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    if row is None:
        return False
    user = conn.execute("SELECT preferences FROM users WHERE id=?",(row[0],)).fetchone()
    if user is None:
        return False
    preferences = json.loads(user[0])
    preferences.update(email=False,reminders=False)
    conn.execute("UPDATE users SET preferences=? WHERE id=?",(json.dumps(preferences),row[0]))
    # Keep token idempotent. Critical acceptance/cancellation updates stay enabled.
    return True


class SimulatedTransport:
    simulation = True

    def send(self, channel, recipient, notification):
        # Deliberately no networking; browser admin screen labels the result.
        return {"status": "Sent", "simulation": True}


def process_outbox(conn, transport=None, at=None, limit=100):
    transport = transport or SimulatedTransport()
    # Real sending needs a separately reviewed worker/configuration; this entry
    # point remains safe even when accidentally called with an arbitrary object.
    if getattr(transport, "simulation", None) is not True:
        raise ValueError("This development worker only accepts simulation transports")
    at = at or datetime.now(timezone.utc)
    rows = conn.execute("""SELECT o.*,u.email,u.phone,u.preferences,u.profile,
      n.title,n.body FROM outbox o JOIN users u ON u.id=o.user_id
      JOIN notifications n ON n.id=o.notification_id
      LEFT JOIN delivery_attempts d ON d.outbox_id=o.id
      WHERE d.id IS NULL OR (d.status='Failed' AND d.attempts<3
        AND d.next_attempt_at<=?) ORDER BY o.id LIMIT ?""", (at.isoformat(),limit)).fetchall()
    results = []
    for raw in rows:
        row = dict(raw)
        old = conn.execute("SELECT attempts FROM delivery_attempts WHERE outbox_id=?", (row["id"],)).fetchone()
        attempts = (old[0] if old else 0) + 1
        preferences = json.loads(row["preferences"])
        profile = json.loads(row["profile"])
        status, error_code = "Failed", ""
        if row["channel"] == "whatsapp" and not (preferences.get("whatsapp") and profile.get("phone_verified") is True):
            status, error_code = "Blocked", "phone_confirmation_required"
        elif row["channel"] not in ("email", "whatsapp"):
            status, error_code = "Blocked", "unsupported_channel"
        else:
            try:
                body = row["body"]
                if row["channel"] == "email":
                    token = issue_unsubscribe_token(conn,row["user_id"])
                    body += "\nניהול התראות: /?unsubscribe="+token+"#unsubscribe"
                result = transport.send(row["channel"], {"email":row["email"],"phone":row["phone"]},
                                        {"title":row["title"],"body":body})
                if result.get("status") not in ("Sent","Delivered") or result.get("simulation") is not True:
                    raise ValueError("Invalid simulated delivery result")
                status = result["status"]
            except Exception:
                # Do not log provider exception/body/address/phone.
                error_code = "transport_failed"
        next_attempt = (at + timedelta(minutes=2**attempts)).isoformat() if status == "Failed" and attempts < 3 else None
        conn.execute("""INSERT INTO delivery_attempts(outbox_id,status,simulation,attempts,next_attempt_at,error_code,updated_at)
          VALUES(?,?,1,?,?,?,?) ON CONFLICT(outbox_id) DO UPDATE SET
          status=excluded.status,attempts=excluded.attempts,next_attempt_at=excluded.next_attempt_at,
          error_code=excluded.error_code,updated_at=excluded.updated_at""",
          (row["id"],status,attempts,next_attempt,error_code,at.isoformat()))
        conn.execute("UPDATE outbox SET delivery=? WHERE id=?", ("simulation_"+status.lower(),row["id"]))
        # An opt-in WhatsApp failure falls back to the existing email job or
        # creates one; still simulation, never an actual unsolicited message.
        if row["channel"] == "whatsapp" and status in ("Failed","Blocked"):
            if not conn.execute("SELECT id FROM outbox WHERE notification_id=? AND channel='email'",(row["notification_id"],)).fetchone():
                conn.execute("INSERT INTO outbox(user_id,channel,notification_id) VALUES(?,'email',?)",(row["user_id"],row["notification_id"]))
        results.append({"outbox_id":row["id"],"status":status,"simulation":True,"attempts":attempts,"error_code":error_code})
    return results


def delivery_report(conn):
    return [dict(r) for r in conn.execute("""SELECT o.id,o.channel,o.notification_id,n.request_id,n.event,
      coalesce(d.status,'NotSent') status,coalesce(d.simulation,1) simulation,
      coalesce(d.attempts,0) attempts,d.next_attempt_at,coalesce(d.error_code,'') error_code,
      d.updated_at FROM outbox o JOIN notifications n ON n.id=o.notification_id LEFT JOIN delivery_attempts d ON d.outbox_id=o.id ORDER BY o.id DESC LIMIT 500""")]


def enqueue_thursday_reminders(conn, today=None):
    today = today or date.today()
    if today.weekday() != 3:
        return 0
    count = 0
    friday, saturday = (today + timedelta(days=1)).isoformat(), (today + timedelta(days=2)).isoformat()
    rows = conn.execute("SELECT id,guest_id,host_id,date FROM requests WHERE status='accepted' AND date IN (?,?)",(friday,saturday)).fetchall()
    for row in rows:
        for uid in (row["guest_id"],row["host_id"]):
            user = conn.execute("SELECT preferences FROM users WHERE id=?",(uid,)).fetchone()
            if not user or not json.loads(user[0]).get("reminders",True):
                continue
            if conn.execute("SELECT 1 FROM reminder_runs WHERE request_id=? AND user_id=? AND hosting_date=?",(row["id"],uid,row["date"])).fetchone():
                continue
            notification = conn.execute("INSERT INTO notifications(user_id,title,body,created_at) VALUES(?,?,?,?)",
              (uid,"תזכורת לאירוח בשבת","פרטי האירוח מחכים במסך לוח האירוח או הבקשות: /#requests",datetime.now(timezone.utc).isoformat())).lastrowid
            conn.execute("UPDATE notifications SET request_id=?,event='reminder' WHERE id=?",(row["id"],notification))
            prefs = json.loads(user[0])
            for channel in ("email","whatsapp"):
                if prefs.get(channel,channel=="email"):
                    conn.execute("INSERT INTO outbox(user_id,channel,notification_id) VALUES(?,?,?)",(uid,channel,notification))
            conn.execute("INSERT INTO reminder_runs VALUES(?,?,?)",(row["id"],uid,row["date"]))
            count += 1
    return count
