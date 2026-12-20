"""Provider and worker tests: all SMTP/HTTPS calls mocked; sockets prohibited."""
import io
import json
import os
import smtplib
import sqlite3
import ssl
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import notification_providers as providers
import send_notifications as worker
from delivery_service import initialize_delivery


def configuration():
    return {"NOTIFICATION_SEND_MODE":"enabled","DEMO_MODE":"false",
            "APP_PUBLIC_URL":"https://hosting.operator-domain.org",
            "SMTP_HOST":"smtp.operator-domain.org","SMTP_USERNAME":"synthetic-username",
            "SMTP_PASSWORD":"synthetic-not-a-real-password","SMTP_FROM":"updates@operator-domain.org",
            "SMTP_SECURITY":"ssl","WHATSAPP_API_VERSION":"v27.0",
            "WHATSAPP_PHONE_NUMBER_ID":"123456789012345",
            "WHATSAPP_ACCESS_TOKEN":"synthetic-not-a-real-token",
            "WHATSAPP_TEMPLATE_NAME":"hosting_notification",
            "WHATSAPP_TEMPLATE_LANGUAGE":"he","WHATSAPP_TEMPLATE_APPROVED":"true"}


RECIPIENT={"email":"synthetic@operator-domain.org","email_verified":True,
           "phone":"+972500000000","phone_verified":True,"whatsapp_opt_in":True}
NOTICE={"event":"accepted","unsubscribe_token":"a"*43,
        "title":"PRIVATE TITLE","body":"PRIVATE STREET AND FULL ADDRESS"}


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.network=patch("socket.create_connection",side_effect=AssertionError("Network prohibited in tests"))
        self.network.start();self.addCleanup(self.network.stop)
        self.env=configuration();self.transport=providers.ConfiguredTransport(self.env)

    def smtp(self, factory):
        smtp=factory.return_value.__enter__.return_value
        smtp.send_message.return_value={}
        return smtp

    def response(self, opener):
        response=opener.return_value.open.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=json.dumps({"messages":[{"id":"wamid.SYNTHETIC_ID="}]}).encode()
        return response

    def test_default_and_demo_gates_block_before_network(self):
        with patch.object(providers.smtplib,"SMTP_SSL") as smtp, patch.object(providers,"build_opener") as opener:
            for env in ({}, {**self.env,"DEMO_MODE":"true"}, {**self.env,"DEMO_MODE":""}, {**self.env,"NOTIFICATION_SEND_MODE":"simulate"}):
                with self.assertRaises(providers.ProviderError) as caught:
                    providers.ConfiguredTransport(env).send("email",RECIPIENT,NOTICE)
                self.assertEqual(caught.exception.code,"sending_disabled")
            smtp.assert_not_called();opener.assert_not_called()

    def test_gate_is_rechecked_on_every_send(self):
        self.transport.check_configuration("email")
        self.env["NOTIFICATION_SEND_MODE"]="disabled"
        with self.assertRaises(providers.ProviderError): self.transport.send("email",RECIPIENT,NOTICE)

    def test_missing_settings_and_insecure_public_urls_fail_closed(self):
        for key,channel in (("SMTP_PASSWORD","email"),("WHATSAPP_ACCESS_TOKEN","whatsapp")):
            env={**self.env};env.pop(key)
            with self.assertRaises(providers.ProviderError): providers.ConfiguredTransport(env).check_configuration(channel)
        for url in ("http://hosting.operator-domain.org","https://user:password@operator-domain.org","https://operator-domain.org/?token=secret","https://operator-domain.org:8443"):
            with self.assertRaises(providers.ProviderError):
                providers.ConfiguredTransport({**self.env,"APP_PUBLIC_URL":url}).check_configuration("email")

    def test_smtp_ssl_verified_tls_and_private_body_not_forwarded(self):
        with patch.object(providers.smtplib,"SMTP_SSL") as factory:
            smtp=self.smtp(factory)
            outcome=self.transport.send("email",RECIPIENT,NOTICE)
            self.assertEqual(outcome["status"],"Sent");self.assertFalse(outcome["simulation"])
            self.assertTrue(outcome["provider_id"].startswith("<"))
            context=factory.call_args.kwargs["context"]
            self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED);self.assertTrue(context.check_hostname)
            self.assertEqual(factory.call_args.kwargs["timeout"],10)
            message=smtp.send_message.call_args.args[0]
            self.assertNotIn("PRIVATE",message.get_content())
            self.assertIn("unsubscribe="+"a"*43,message.get_content())
            self.assertIn("https://hosting.operator-domain.org/#requests",message.get_content())
            self.assertNotEqual(outcome["status"],"Delivered")

    def test_starttls_upgrade_happens_before_credentials(self):
        self.env["SMTP_SECURITY"]="starttls"
        with patch.object(providers.smtplib,"SMTP") as factory:
            smtp=self.smtp(factory)
            self.transport.send("email",RECIPIENT,NOTICE)
            methods=[call[0] for call in smtp.method_calls]
            self.assertEqual(methods[:4],["ehlo","starttls","ehlo","login"])
            self.assertEqual(factory.call_args.args[1],587)
            self.assertTrue(smtp.starttls.call_args.kwargs["context"].check_hostname)

    def test_no_cleartext_smtp_or_header_injection(self):
        for settings in ({"SMTP_SECURITY":"none"},{"SMTP_PORT":"25"},{"SMTP_HOST":"smtp.operator-domain.org\r\nPRIVATE"},{"SMTP_FROM":"safe@operator-domain.org\r\nBcc:other@operator-domain.org"}):
            with self.assertRaises(providers.ProviderError):
                providers.ConfiguredTransport({**self.env,**settings}).check_configuration("email")
        with self.assertRaises(providers.ProviderError):
            self.transport.send("email",{**RECIPIENT,"email":"safe@operator-domain.org\r\nBcc:private@operator-domain.org"},NOTICE)

    def test_unverified_email_never_connects(self):
        with patch.object(providers.smtplib,"SMTP_SSL") as factory:
            with self.assertRaises(providers.ProviderError) as caught:
                self.transport.send("email",{**RECIPIENT,"email_verified":False},NOTICE)
            self.assertEqual(caught.exception.code,"recipient_unverified");factory.assert_not_called()

    def test_smtp_auth_rejection_is_safe_and_not_retried(self):
        with patch.object(providers.smtplib,"SMTP_SSL") as factory:
            self.smtp(factory).login.side_effect=smtplib.SMTPAuthenticationError(535,b"PRIVATE CREDENTIALS")
            with self.assertRaises(providers.ProviderError) as caught: self.transport.send("email",RECIPIENT,NOTICE)
            self.assertEqual(str(caught.exception),"smtp_authentication_failed")
            self.assertFalse(caught.exception.retryable)

    def test_smtp_transient_rejection_can_retry_but_disconnect_is_uncertain(self):
        with patch.object(providers.smtplib,"SMTP_SSL") as factory:
            smtp=self.smtp(factory)
            smtp.send_message.side_effect=smtplib.SMTPDataError(451,b"PRIVATE PROVIDER MESSAGE")
            with self.assertRaises(providers.ProviderError) as caught: self.transport.send("email",RECIPIENT,NOTICE)
            self.assertTrue(caught.exception.retryable);self.assertNotIn("PRIVATE",str(caught.exception))
            smtp.send_message.side_effect=smtplib.SMTPServerDisconnected("PRIVATE MESSAGE")
            with self.assertRaises(providers.ProviderError) as caught: self.transport.send("email",RECIPIENT,NOTICE)
            self.assertTrue(caught.exception.uncertain);self.assertFalse(caught.exception.retryable)

    def test_whatsapp_fixed_https_endpoint_and_template_only(self):
        with patch.object(providers,"build_opener") as opener:
            self.response(opener)
            outcome=self.transport.send("whatsapp",RECIPIENT,NOTICE)
            self.assertEqual(outcome,{"status":"Sent","provider_id":"wamid.SYNTHETIC_ID=","simulation":False})
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url,"https://graph.facebook.com/v27.0/123456789012345/messages")
            self.assertEqual(opener.return_value.open.call_args.kwargs["timeout"],10)
            body=json.loads(request.data)
            self.assertEqual(body["type"],"template");self.assertEqual(body["to"],"972500000000")
            self.assertNotIn("components",body["template"])
            self.assertNotIn("PRIVATE",request.data.decode())
            self.assertTrue(any(isinstance(arg,providers.NoRedirect) for arg in opener.call_args.args))
            proxies=[arg.proxies for arg in opener.call_args.args if isinstance(arg,providers.ProxyHandler)]
            self.assertEqual(proxies,[{}])

    def test_whatsapp_requires_verified_e164_phone_and_optin(self):
        with patch.object(providers,"build_opener") as opener:
            for fields,code in (({"phone_verified":False},"recipient_unverified"),({"whatsapp_opt_in":False},"whatsapp_opt_in_required"),({"phone":"0500000000"},"recipient_invalid")):
                with self.assertRaises(providers.ProviderError) as caught:
                    self.transport.send("whatsapp",{**RECIPIENT,**fields},NOTICE)
                self.assertEqual(caught.exception.code,code)
            opener.assert_not_called()

    def test_template_and_endpoint_settings_are_strict(self):
        for values in ({"WHATSAPP_TEMPLATE_APPROVED":"false"},{"WHATSAPP_PHONE_NUMBER_ID":"../../private"},{"WHATSAPP_API_VERSION":"https://evil.example"},{"WHATSAPP_TEMPLATE_LANGUAGE":"he\r\nSECRET"}):
            with self.assertRaises(providers.ProviderError):
                providers.ConfiguredTransport({**self.env,**values}).check_configuration("whatsapp")

    def test_whatsapp_safe_http_error_classification(self):
        for code,retryable in ((400,False),(401,False),(403,False),(429,True),(503,True),(302,False)):
            with patch.object(providers,"build_opener") as opener:
                opener.return_value.open.side_effect=HTTPError("https://graph.facebook.com",code,"PRIVATE PROVIDER BODY",{},None)
                with self.assertRaises(providers.ProviderError) as caught: self.transport.send("whatsapp",RECIPIENT,NOTICE)
                self.assertEqual(caught.exception.retryable,retryable)
                self.assertNotIn("PRIVATE",str(caught.exception))

    def test_whatsapp_unknown_success_or_timeout_never_fabricates_delivered(self):
        with patch.object(providers,"build_opener") as opener:
            response=self.response(opener);response.read.return_value=b'{"messages":[]}'
            with self.assertRaises(providers.ProviderError) as caught: self.transport.send("whatsapp",RECIPIENT,NOTICE)
            self.assertTrue(caught.exception.uncertain)
            opener.return_value.open.side_effect=URLError("PRIVATE CONNECTION ERROR")
            with self.assertRaises(providers.ProviderError) as caught: self.transport.send("whatsapp",RECIPIENT,NOTICE)
            self.assertTrue(caught.exception.uncertain);self.assertFalse(caught.exception.retryable)


class StubTransport:
    simulation=False
    def __init__(self): self.calls=[];self.failure=None
    def check_configuration(self,channel): pass
    def send(self,channel,recipient,notification):
        self.calls.append((channel,recipient,notification))
        if self.failure: raise self.failure
        if not recipient.get("email_verified") and channel=="email": raise providers.ProviderError("recipient_unverified")
        if channel=="whatsapp" and not recipient.get("phone_verified"): raise providers.ProviderError("recipient_unverified")
        if channel=="whatsapp" and not recipient.get("whatsapp_opt_in"): raise providers.ProviderError("whatsapp_opt_in_required")
        return {"status":"Sent","provider_id":"synthetic-provider-id","simulation":False}


class RealWorkerTests(unittest.TestCase):
    def setUp(self):
        self.network=patch("socket.create_connection",side_effect=AssertionError("Network prohibited in tests"))
        self.network.start();self.addCleanup(self.network.stop)
        self.env=configuration();self.at=datetime(2026,12,20,12,tzinfo=timezone.utc)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"queue.db"
        self.conn=sqlite3.connect(self.path,isolation_level=None)
        self.conn.row_factory=sqlite3.Row;self.conn.execute("PRAGMA foreign_keys=ON")
        self.addCleanup(self.conn.close)
        self.conn.executescript("""CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT,phone TEXT,preferences TEXT,profile TEXT,disabled INTEGER);
          CREATE TABLE notifications(id INTEGER PRIMARY KEY,user_id INTEGER,title TEXT,body TEXT,created_at TEXT,event TEXT,critical INTEGER,request_id INTEGER);
          CREATE TABLE outbox(id INTEGER PRIMARY KEY,user_id INTEGER,channel TEXT,notification_id INTEGER,delivery TEXT);
        """)
        initialize_delivery(self.conn);worker.initialize_real_delivery(self.conn)
        profile={"email_verified":True,"email_verified_address":RECIPIENT["email"],"phone_verified":True,"phone_verified_number":RECIPIENT["phone"]}
        self.conn.execute("INSERT INTO users VALUES(1,?,?,?, ?,0)",(RECIPIENT["email"],RECIPIENT["phone"],json.dumps({"email":True,"whatsapp":True,"reminders":True}),json.dumps(profile)))
        self.conn.execute("INSERT INTO notifications VALUES(1,1,'PRIVATE TITLE','PRIVATE ADDRESS',?,'accepted',1,42)",(self.at.isoformat(),))
        self.conn.execute("INSERT INTO outbox VALUES(1,1,'email',1,'not_sent_development')")
        self.transport=StubTransport()

    def process(self,**values):
        return worker.process_real_outbox(self.conn,self.transport,environ=self.env,at=self.at,**values)

    def test_worker_requires_explicit_gates_and_preserves_simulation_history(self):
        with self.assertRaises(providers.ProviderError): worker.process_real_outbox(self.conn,self.transport,environ={})
        self.assertEqual(self.transport.calls,[])
        results=self.process()
        self.assertEqual(results[0]["state"],"sent")
        self.assertFalse(results[0]["simulation"])
        self.assertEqual(self.process(),[])
        self.assertEqual(self.conn.execute("SELECT count(*) FROM delivery_attempts").fetchone()[0],0)
        self.assertEqual(self.conn.execute("SELECT delivery FROM outbox").fetchone()[0],"not_sent_development")
        self.assertNotIn("PRIVATE",str(self.transport.calls))

    def test_worker_blocks_synthetic_demo_addresses(self):
        self.conn.execute("UPDATE users SET email='guest@example.test'")
        self.assertEqual(self.process()[0]["state"],"blocked")
        self.assertEqual(self.transport.calls,[])

    def test_stale_phone_or_email_verification_cannot_be_reused(self):
        self.conn.execute("UPDATE users SET phone='+972511111111'")
        self.conn.execute("UPDATE outbox SET channel='whatsapp'")
        self.assertEqual(self.process(channel="whatsapp")[0]["error_code"],"recipient_unverified")
        self.conn.execute("UPDATE users SET email='changed@operator-domain.org'")
        # The WhatsApp failure queued the email fallback, which must also verify
        # the new address rather than reuse the old email verification flag.
        self.assertEqual(self.process(channel="email")[0]["error_code"],"recipient_unverified")

    def test_critical_email_survives_optional_email_optout(self):
        self.conn.execute("UPDATE users SET preferences='{" + '"email":false,"whatsapp":false,"reminders":false' + "}'")
        self.assertEqual(self.process()[0]["state"],"sent")

    def test_optional_updates_respect_preferences_at_send_time(self):
        self.conn.execute("UPDATE users SET preferences='{\"email\":false}'")
        self.conn.execute("UPDATE notifications SET critical=0,event='matching'")
        self.assertEqual(self.process()[0]["state"],"blocked")
        self.assertEqual(self.transport.calls,[])

    def test_known_transient_error_retries_with_limit(self):
        self.transport.failure=providers.ProviderError("whatsapp_rate_limited",retryable=True)
        self.assertEqual(self.process()[0]["state"],"retry")
        self.assertEqual(self.process(),[])
        self.at+=timedelta(minutes=3)
        self.assertEqual(self.process()[0]["attempts"],2)
        self.at+=timedelta(minutes=5)
        self.assertEqual(self.process()[0]["state"],"failed")
        self.at+=timedelta(days=1)
        self.assertEqual(self.process(),[])

    def test_uncertain_provider_outcome_is_not_automatically_retried(self):
        self.transport.failure=providers.ProviderError("provider_result_uncertain",uncertain=True)
        self.assertEqual(self.process()[0]["state"],"uncertain")
        self.at+=timedelta(days=1)
        self.assertEqual(self.process(),[])

    def test_expired_send_claim_is_uncertain_and_not_replayed(self):
        self.assertIsNotNone(worker.claim_job(self.conn,self.at))
        self.at+=timedelta(minutes=3)
        self.assertEqual(self.process(),[])
        self.assertEqual(worker.real_delivery_report(self.conn)[0]["state"],"uncertain")
        self.assertEqual(self.transport.calls,[])

    def test_late_completion_cannot_overwrite_reconciled_claim_state(self):
        job=worker.claim_job(self.conn,self.at)
        self.conn.execute("UPDATE real_delivery_attempts SET state='uncertain'")
        state=worker.finish_job(self.conn,job,"sent",self.at,provider_id="late-provider-id")
        self.assertEqual(state,"uncertain")
        self.assertEqual(worker.real_delivery_report(self.conn)[0]["state"],"uncertain")

    def test_concurrent_claims_cannot_select_same_job(self):
        def claim(_):
            conn=sqlite3.connect(self.path,isolation_level=None,timeout=5);conn.row_factory=sqlite3.Row
            try: return worker.claim_job(conn,self.at)
            finally: conn.close()
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(claim,[1,2]))
        self.assertEqual(sum(result is not None for result in results),1)

    def test_deleted_outbox_cascades_provider_tracking_metadata(self):
        self.process()
        self.conn.execute("DELETE FROM outbox WHERE id=1")
        self.assertEqual(worker.real_delivery_report(self.conn),[])

    def test_default_command_only_checks_and_never_sends_or_opens_db(self):
        with patch.dict(os.environ,self.env,clear=True),patch("sys.stdout",new_callable=io.StringIO) as output,patch.object(worker,"process_real_outbox") as process:
            self.assertEqual(worker.main(["--channel","email"]),0)
            self.assertEqual(json.loads(output.getvalue())["sent"],0)
            process.assert_not_called()
        with patch.dict(os.environ,{},clear=True),patch("sys.stdout",new_callable=io.StringIO) as output:
            self.assertEqual(worker.main(["--send","--channel","email"]),2)
            self.assertNotIn("synthetic-not-a-real-password",output.getvalue())


if __name__=="__main__": unittest.main()
