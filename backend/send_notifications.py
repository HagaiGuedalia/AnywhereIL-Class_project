"""Separate operator command for explicitly enabled provider delivery.

Not used by compose or the HTTP API. Default --check never opens the network.
Real sends require --send plus both environment gates. No dotenv is loaded.
"""
import argparse
import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from delivery_service import issue_unsubscribe_token
from notification_providers import ConfiguredTransport, ProviderError, require_enabled


def initialize_real_delivery(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS real_delivery_attempts(
      outbox_id INTEGER PRIMARY KEY REFERENCES outbox(id) ON DELETE CASCADE,
      state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
      claim_until TEXT, next_attempt_at TEXT, provider_id TEXT NOT NULL DEFAULT '',
      error_code TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS real_delivery_retry ON real_delivery_attempts(state,next_attempt_at);
    """)


def _fixture_address(email):
    domain = str(email).rsplit("@", 1)[-1].lower()
    return domain in ("example.com", "example.net", "example.org", "localhost") or domain.endswith((".test", ".example", ".invalid", ".localhost"))


def claim_job(conn, at, channel=None):
    """One short SQLite transaction claims a job before any provider operation."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        # A crash may have happened after a provider accepted the message. Never
        # auto-retry an expired send lease; an operator must reconcile it first.
        conn.execute("UPDATE real_delivery_attempts SET state='uncertain',error_code='provider_result_uncertain',claim_until=NULL,updated_at=? WHERE state='processing' AND claim_until<=?",(at.isoformat(),at.isoformat()))
        row=conn.execute("""SELECT o.id,o.user_id,o.channel,o.notification_id,
          u.email,u.phone,u.preferences,u.profile,u.disabled,
          n.event,n.critical,n.request_id,
          coalesce(d.attempts,0) attempts FROM outbox o
          JOIN users u ON u.id=o.user_id JOIN notifications n ON n.id=o.notification_id
          LEFT JOIN real_delivery_attempts d ON d.outbox_id=o.id
          WHERE (? IS NULL OR o.channel=?) AND
          (d.outbox_id IS NULL OR (d.state='retry' AND d.attempts<3 AND d.next_attempt_at<=?))
          ORDER BY o.id LIMIT 1""",(channel,channel,at.isoformat())).fetchone()
        if row is None:
            conn.commit();return None
        value=dict(row)
        attempts=value["attempts"]+1
        conn.execute("""INSERT INTO real_delivery_attempts(outbox_id,state,attempts,claim_until,updated_at)
          VALUES(?,'processing',?,?,?) ON CONFLICT(outbox_id) DO UPDATE SET
          state='processing',attempts=excluded.attempts,claim_until=excluded.claim_until,
          error_code='',next_attempt_at=NULL,updated_at=excluded.updated_at""",
          (value["id"],attempts,(at+timedelta(minutes=2)).isoformat(),at.isoformat()))
        conn.commit()
        value["attempts"]=attempts
        return value
    except BaseException:
        conn.rollback();raise


def finish_job(conn, job, state, at, *, code="", provider_id="", retryable=False):
    next_at=(at+timedelta(minutes=2**job["attempts"])).isoformat() if retryable and job["attempts"]<3 else None
    if state=="retry" and next_at is None: state="failed"
    conn.execute("BEGIN IMMEDIATE")
    try:
        updated=conn.execute("UPDATE real_delivery_attempts SET state=?,claim_until=NULL,next_attempt_at=?,provider_id=?,error_code=?,updated_at=? WHERE outbox_id=? AND state='processing' AND attempts=?",(state,next_at,provider_id,code,at.isoformat(),job["id"],job["attempts"]))
        if not updated.rowcount:
            row=conn.execute("SELECT state FROM real_delivery_attempts WHERE outbox_id=?",(job["id"],)).fetchone()
            state=row[0] if row else "uncertain"
        conn.commit()
    except BaseException:
        conn.rollback();raise
    return state


def real_delivery_report(conn):
    return [dict(row) for row in conn.execute("SELECT outbox_id,state,attempts,next_attempt_at,error_code,updated_at FROM real_delivery_attempts ORDER BY outbox_id DESC LIMIT 500")]


def process_real_outbox(conn, transport=None, *, environ=None, at=None, limit=25, channel=None):
    env=os.environ if environ is None else environ
    require_enabled(env)
    transport=transport or ConfiguredTransport(env)
    if getattr(transport,"simulation",None) is not False:
        raise ProviderError("configuration_invalid")
    if channel not in (None,"email","whatsapp") or not 1<=limit<=100:
        raise ProviderError("configuration_invalid")
    # Fail before claiming a job if any selected provider is incompletely set up.
    for selected in ((channel,) if channel else ("email","whatsapp")):
        transport.check_configuration(selected)
    fixed_at=at
    results=[]
    for _ in range(limit):
        at=fixed_at or datetime.now(timezone.utc)
        job=claim_job(conn,at,channel)
        if job is None: break
        state="blocked";code="";provider_id="";retryable=False;prefs={};preferences_valid=False
        try:
            prefs=json.loads(job["preferences"]);profile=json.loads(job["profile"])
            if not isinstance(prefs,dict) or not isinstance(profile,dict):
                raise ProviderError("configuration_invalid")
            preferences_valid=True
            if job["disabled"] or _fixture_address(job["email"]):
                raise ProviderError("recipient_invalid")
            if job["channel"]=="email" and not (prefs.get("email",True) or job["critical"]):
                raise ProviderError("sending_disabled")
            if job["event"]=="reminder" and not prefs.get("reminders",True):
                raise ProviderError("sending_disabled")
            recipient={"email":job["email"],"phone":job["phone"],
                       "email_verified":profile.get("email_verified") is True and profile.get("email_verified_address")==job["email"],
                       "phone_verified":profile.get("phone_verified") is True and profile.get("phone_verified_number")==job["phone"],
                       "whatsapp_opt_in":prefs.get("whatsapp") is True}
            notification={"event":job["event"]}
            if job["channel"]=="email":
                conn.execute("BEGIN IMMEDIATE")
                try:
                    notification["unsubscribe_token"]=issue_unsubscribe_token(conn,job["user_id"])
                    conn.commit()
                except BaseException:
                    conn.rollback();raise
            # Narrow the claim-to-send window: a preference/verification change
            # or account disable while the job was being prepared is respected.
            current=conn.execute("SELECT email,phone,preferences,profile,disabled FROM users WHERE id=?",(job["user_id"],)).fetchone()
            if current is None or current["disabled"] or any(current[field]!=job[field] for field in ("email","phone","preferences","profile")):
                raise ProviderError("sending_disabled")
            # No transaction/write lock is held across the external operation.
            outcome=transport.send(job["channel"],recipient,notification)
            if outcome.get("status")!="Sent" or outcome.get("simulation") is not False or not isinstance(outcome.get("provider_id"),str) or not outcome["provider_id"]:
                raise ProviderError("provider_result_uncertain",uncertain=True)
            provider_id=outcome["provider_id"];state="sent"
        except ProviderError as exc:
            code=exc.code;retryable=exc.retryable
            state="uncertain" if exc.uncertain else "retry" if exc.retryable else "blocked"
        except Exception:
            # Do not expose JSON/provider/SQL exceptions, message text or contacts.
            code="provider_result_uncertain";state="uncertain"
        state=finish_job(conn,job,state,fixed_at or datetime.now(timezone.utc),code=code,provider_id=provider_id,retryable=retryable)
        if job["channel"]=="whatsapp" and state in ("retry","blocked","uncertain"):
            # Only already enabled email, or a critical update, may fall back.
            conn.execute("BEGIN IMMEDIATE")
            try:
                if preferences_valid and not job["disabled"] and not _fixture_address(job["email"]) and (prefs.get("email",True) or job["critical"]) and not conn.execute("SELECT id FROM outbox WHERE notification_id=? AND channel='email'",(job["notification_id"],)).fetchone():
                    conn.execute("INSERT INTO outbox(user_id,channel,notification_id,delivery) VALUES(?,'email',?,'not_sent_operator')",(job["user_id"],job["notification_id"]))
                conn.commit()
            except BaseException:
                conn.rollback();raise
        results.append({"outbox_id":job["id"],"state":state,"error_code":code,"attempts":job["attempts"],"simulation":False})
    return results


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--send",action="store_true",help="Explicit operator permission to send the selected batch")
    parser.add_argument("--channel",choices=("email","whatsapp"),required=True)
    parser.add_argument("--limit",type=int,default=25)
    args=parser.parse_args(argv)
    transport=ConfiguredTransport()
    try:
        transport.check_configuration(args.channel)
        if not args.send:
            print(json.dumps({"configured":True,"channel":args.channel,"sent":0,"mode":"check"}));return 0
        # mode=rw refuses nonexistent databases; never create/seed an app DB.
        path=Path(os.environ.get("APP_DB_PATH","")).resolve()
        if not os.environ.get("APP_DB_PATH") or not path.is_file() or not 1<=args.limit<=100:
            raise ProviderError("configuration_invalid")
        conn=sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=20,isolation_level=None)
        conn.row_factory=sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            initialize_real_delivery(conn)
            results=process_real_outbox(conn,transport,limit=args.limit,channel=args.channel)
        finally: conn.close()
        counts={state:sum(row["state"]==state for row in results) for state in ("sent","blocked","retry","failed","uncertain")}
        print(json.dumps({"processed":len(results),"states":counts,"simulation":False}));return 0
    except ProviderError as exc:
        print(json.dumps({"error_code":exc.code,"sent":0}));return 2
    except Exception:
        print(json.dumps({"error_code":"configuration_invalid","sent":0}));return 2


if __name__=="__main__":
    raise SystemExit(main())
