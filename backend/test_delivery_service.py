import datetime
import json
import sqlite3
import unittest
from delivery_service import initialize_delivery, process_outbox, enqueue_thursday_reminders, issue_unsubscribe_token, unsubscribe


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript("""
          CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT,phone TEXT,preferences TEXT,profile TEXT);
          CREATE TABLE notifications(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,body TEXT,created_at TEXT);
          CREATE TABLE outbox(id INTEGER PRIMARY KEY,user_id INTEGER,channel TEXT,notification_id INTEGER,delivery TEXT);
          CREATE TABLE requests(id INTEGER PRIMARY KEY,guest_id INTEGER,host_id INTEGER,date TEXT,status TEXT);
        """)
        initialize_delivery(self.conn)
        for uid in (1,2):
            self.conn.execute("INSERT INTO users VALUES(?,?,?,'{\"email\":true,\"whatsapp\":true}','{}')",(uid,f"demo{uid}@example.test","0500000000"))
        self.conn.execute("INSERT INTO notifications(id,user_id,title,body,created_at) VALUES(1,1,'בדיקה','קישור /#requests','2026-12-20')")
        self.conn.execute("INSERT INTO outbox VALUES(1,1,'email',1,'not_sent_development')")

    def tearDown(self):
        self.conn.close()

    def test_simulation_is_labelled_and_processed_once(self):
        results = process_outbox(self.conn)
        self.assertEqual(results[0]["status"],"Sent")
        self.assertTrue(results[0]["simulation"])
        self.assertEqual(process_outbox(self.conn),[])

    def test_retry_backoff_and_attempt_limit(self):
        class Failure:
            simulation = True
            def send(self,*args):
                raise RuntimeError("private provider message")
        at = datetime.datetime(2026,12,20,tzinfo=datetime.timezone.utc)
        self.assertEqual(process_outbox(self.conn,Failure(),at)[0]["error_code"],"transport_failed")
        self.assertEqual(process_outbox(self.conn,Failure(),at),[])
        self.assertEqual(process_outbox(self.conn,Failure(),at+datetime.timedelta(minutes=3))[0]["attempts"],2)
        self.assertEqual(process_outbox(self.conn,Failure(),at+datetime.timedelta(minutes=8))[0]["attempts"],3)
        self.assertEqual(process_outbox(self.conn,Failure(),at+datetime.timedelta(days=1)),[])

    def test_unverified_whatsapp_blocked_email_fallback(self):
        self.conn.execute("UPDATE outbox SET channel='whatsapp' WHERE id=1")
        row = process_outbox(self.conn)[0]
        self.assertEqual(row["status"],"Blocked")
        self.assertEqual(self.conn.execute("SELECT count(*) FROM outbox WHERE channel='email'").fetchone()[0],1)

    def test_real_transport_is_rejected(self):
        with self.assertRaises(ValueError):
            process_outbox(self.conn,object())

    def test_unsubscribe_capability_changes_only_its_owner(self):
        token = issue_unsubscribe_token(self.conn,1)
        self.assertNotEqual(self.conn.execute("SELECT token FROM unsubscribe_tokens").fetchone()[0],token)
        self.assertFalse(unsubscribe(self.conn,"a"*32))
        self.assertTrue(unsubscribe(self.conn,token))
        preferences = json.loads(self.conn.execute("SELECT preferences FROM users WHERE id=1").fetchone()[0])
        self.assertFalse(preferences["email"])
        self.assertFalse(preferences["reminders"])
        self.assertTrue(json.loads(self.conn.execute("SELECT preferences FROM users WHERE id=2").fetchone()[0])["email"])

    def test_thursday_reminders_deduplicated_and_optout(self):
        self.conn.execute("INSERT INTO requests VALUES(1,1,2,'2026-12-25','accepted')")
        self.conn.execute("UPDATE users SET preferences=? WHERE id=2",(json.dumps({"email":True,"reminders":False}),))
        self.assertEqual(enqueue_thursday_reminders(self.conn,datetime.date(2026,12,23)),0)
        self.assertEqual(enqueue_thursday_reminders(self.conn,datetime.date(2026,12,24)),1)
        self.assertEqual(enqueue_thursday_reminders(self.conn,datetime.date(2026,12,24)),0)
