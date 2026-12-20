"""Google bridge tests with synthetic identities and mocked Supabase only."""
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from supabase_auth.errors import AuthApiError

import full_main as api
import google_auth as google

TEST_URL="https://synthetic-test-project.supabase.co"
TEST_KEY="sb_publishable_synthetic_public_test_value_12345"
TOKEN="synthetic.not-a-real-access-token.value"
PROFILE={"role":"guest","full_name":"Synthetic Google Guest","phone":"0500000000","institution_id":1,"privacy_consent":True}


def settings():
    return {"APP_ENV":"development","FULL_AUTH_GOOGLE_ENABLED":"true","SUPABASE_TEST_URL":TEST_URL,"SUPABASE_TEST_PUBLISHABLE_KEY":TEST_KEY}


def provider_user(**values):
    data={"id":"00000000-0000-4000-8000-000000000001","email":"google-person@example.test",
          "email_confirmed_at":"2026-12-20T12:00:00Z","deleted_at":None,"banned_until":None,
          "last_sign_in_at":datetime.now(timezone.utc).isoformat(),"app_metadata":{"provider":"google"},
          "user_metadata":{"role":"admin","email_verified":True},
          "identities":[SimpleNamespace(provider="google",identity_data={"sub":"google-provider-subject-1","email":"google-person@example.test","email_verified":True,"name":"Synthetic Google Guest"})]}
    data.update(values);return SimpleNamespace(**data)


class GoogleVerificationTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,settings(),clear=True);self.env.start();self.addCleanup(self.env.stop)
        self.network=patch("socket.create_connection",side_effect=AssertionError("No cloud calls in tests"))
        self.network.start();self.addCleanup(self.network.stop)

    def verify(self,user=None,error=None):
        with patch.object(google,"create_client") as create,patch.object(google.httpx,"Client") as http:
            client=create.return_value
            client.auth.get_user.return_value=SimpleNamespace(user=user or provider_user())
            if error: client.auth.get_user.side_effect=error
            value=google.verify_google_token(TOKEN)
            client.auth.get_user.assert_called_once_with(TOKEN)
            options=create.call_args.kwargs["options"]
            self.assertFalse(options.persist_session);self.assertFalse(options.auto_refresh_token)
            self.assertFalse(http.call_args.kwargs["follow_redirects"]);self.assertFalse(http.call_args.kwargs["trust_env"])
            self.assertEqual(http.call_args.kwargs["timeout"],10)
            return value

    def test_only_server_get_user_result_establishes_identity(self):
        identity=self.verify()
        self.assertEqual(identity.subject,"00000000-0000-4000-8000-000000000001")
        self.assertEqual(identity.email,"google-person@example.test")
        self.assertEqual(identity.google_subject,"google-provider-subject-1")

    def test_disabled_missing_or_secret_configuration_never_exposed(self):
        for overrides in ({"FULL_AUTH_GOOGLE_ENABLED":"false"},{"SUPABASE_TEST_PUBLISHABLE_KEY":"sb_secret_private_not_a_real_secret"},{"SUPABASE_TEST_PUBLISHABLE_KEY":"eyJhbGciOiJub25lIn0.synthetic.signature"},{"SUPABASE_TEST_URL":"http://localhost:54321"},{"SUPABASE_TEST_URL":TEST_URL+"\n"},{"SUPABASE_TEST_URL":"https://user:password@synthetic.supabase.co"},{"SUPABASE_TEST_URL":"https://untrusted.example"}):
            with patch.dict(os.environ,overrides):
                self.assertIsNone(google.safe_configuration())
                with patch.object(google,"create_client") as create:
                    with self.assertRaises(HTTPException): google.verify_google_token(TOKEN)
                    create.assert_not_called()

    def test_no_fallback_to_shared_supabase_or_service_keys(self):
        with patch.dict(os.environ,{"SUPABASE_TEST_PUBLISHABLE_KEY":"","SUPABASE_URL":TEST_URL,"SUPABASE_PUBLISHABLE_KEY":TEST_KEY,"SUPABASE_KEY":"private-test-placeholder"}):
            self.assertIsNone(google.safe_configuration())

    def test_verified_google_identity_required_not_mutable_user_metadata(self):
        cases=[provider_user(app_metadata={"provider":"email"}),provider_user(email_confirmed_at=None),provider_user(deleted_at="2026-12-20"),provider_user(banned_until=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()),provider_user(id="client-selected-id"),provider_user(identities=[])]
        for data in ({"sub":"id","email":"google-person@example.test","email_verified":False},{"sub":"id","email":"different@example.test","email_verified":True},{"email":"google-person@example.test","email_verified":True}):
            cases.append(provider_user(identities=[SimpleNamespace(provider="google",identity_data=data)]))
        for user in cases:
            with self.assertRaises(HTTPException) as caught: self.verify(user)
            self.assertEqual(caught.exception.status_code,401)

    def test_provider_errors_are_safe_and_token_is_never_returned(self):
        for error,status in ((AuthApiError("PRIVATE TOKEN "+TOKEN,401,None),401),(AuthApiError("PRIVATE SERVICE DETAILS",503,None),503),(RuntimeError("PRIVATE DATABASE DETAILS"),503)):
            with self.assertRaises(HTTPException) as caught: self.verify(error=error)
            self.assertEqual(caught.exception.status_code,status)
            self.assertNotIn("PRIVATE",caught.exception.detail);self.assertNotIn(TOKEN,caught.exception.detail)


class GoogleBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        env={**settings(),"APP_DB_PATH":str(Path(self.tmp.name)/"test.db"),"APP_UPLOAD_DIR":str(Path(self.tmp.name)/"uploads"),"DEMO_MODE":"true"}
        self.env=patch.dict(os.environ,env);self.env.start();self.addCleanup(self.env.stop)
        self.network=patch("socket.create_connection",side_effect=AssertionError("No cloud calls in tests"))
        self.network.start();self.addCleanup(self.network.stop)
        api.initialize()
        with api.database() as conn: google.initialize_google(conn)
        self.app=FastAPI()
        self.app.middleware("http")(api.origin_and_headers)
        self.app.add_exception_handler(RequestValidationError,api.validation_error)
        self.app.include_router(google.create_google_router())
        self.app.add_api_route("/api/auth/login",api.login,methods=["POST"])
        self.app.add_api_route("/api/profile",api.profile,methods=["GET"])
        self.client=TestClient(self.app,headers={"Origin":"http://localhost:3001"});self.addCleanup(self.client.close)
        self.identity=google._verified_identity(provider_user(),google.GoogleSettings(TEST_URL,TEST_KEY))
        self.verifier=patch.object(google,"verify_google_token",return_value=self.identity)
        self.mock_verify=self.verifier.start();self.addCleanup(self.verifier.stop)

    def exchange(self,profile=None,client=None):
        body={"access_token":TOKEN}
        if profile is not None: body["profile"]=profile
        return (client or self.client).post("/api/auth/google/exchange",json=body)

    def login(self,role="guest"):
        response=self.client.post("/api/auth/login",json={"email":role+"@example.test","password":"DemoOnly-2026!"})
        self.assertEqual(response.status_code,200,response.text)

    def test_safe_public_config_and_disabled_exchange(self):
        response=self.client.get("/api/auth/google/config")
        self.assertEqual(response.json(),{"enabled":True,"supabase_url":TEST_URL,"supabase_anon_key":TEST_KEY})
        with patch.dict(os.environ,{"FULL_AUTH_GOOGLE_ENABLED":"false"}):
            self.assertEqual(self.client.get("/api/auth/google/config").json(),{"enabled":False})
            self.assertEqual(self.exchange().status_code,503)
        self.mock_verify.assert_not_called()

    def test_first_user_requires_profile_then_creates_cookie_and_local_identity(self):
        response=self.exchange()
        self.assertTrue(response.json()["needs_profile"])
        self.assertNotIn("set-cookie",response.headers)
        response=self.exchange(PROFILE)
        self.assertEqual(response.status_code,200,response.text)
        user=response.json()["user"]
        self.assertEqual(user["role"],"guest");self.assertEqual(user["auth_provider"],"google")
        self.assertTrue(user["email_verified"])
        self.assertEqual(user["email_verified_address"],self.identity.email)
        self.assertIn("httponly",response.headers["set-cookie"].lower())
        self.assertEqual(self.client.get("/api/profile").json()["profile"]["id"],user["id"])
        with api.database() as conn:
            mapping=conn.execute("SELECT * FROM external_identities").fetchone()
            self.assertEqual(mapping["user_id"],user["id"])
            self.assertNotIn(TOKEN,str(dict(mapping)))

    def test_first_profile_cannot_choose_email_user_id_or_admin_role(self):
        for fields in ({"role":"admin"},{"user_id":3},{"email":"admin@example.test"},{"privacy_consent":False}):
            response=self.exchange({**PROFILE,**fields})
            self.assertEqual(response.status_code,422,response.text)
            self.assertNotIn(TOKEN,response.text)
        self.assertEqual(self.exchange({**PROFILE,"institution_id":999}).status_code,422)

    def test_google_host_pending_and_invitation_is_single_use(self):
        with api.database(True) as conn:
            conn.execute("INSERT INTO invitations(token,created_by,created_at) VALUES(?,?,?)",(api.hashlib.sha256(("a"*43).encode()).hexdigest(),2,api.now()))
        response=self.exchange({**PROFILE,"role":"host","institution_id":None,"city":"ירושלים","invitation_token":"a"*43})
        self.assertEqual(response.status_code,200,response.text);self.assertEqual(response.json()["user"]["status"],"pending")
        with api.database() as conn:
            self.assertEqual(conn.execute("SELECT used_by FROM invitations").fetchone()[0],response.json()["user"]["id"])
            self.assertTrue(conn.execute("SELECT id FROM notifications WHERE user_id=3").fetchone())
        self.mock_verify.return_value=replace(self.identity,subject="00000000-0000-4000-8000-000000000002",google_subject="second-google",email="second-google@example.test")
        self.assertEqual(self.exchange({**PROFILE,"role":"host","institution_id":None,"city":"ירושלים","invitation_token":"a"*43}).status_code,409)

    def test_existing_identity_logs_in_and_ignores_submitted_role_changes(self):
        first=self.exchange(PROFILE).json()["user"]
        response=self.exchange({**PROFILE,"role":"host","city":"חיפה"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["user"]["id"],first["id"])
        self.assertEqual(response.json()["user"]["role"],"guest")
        with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM external_identities").fetchone()[0],1)

    def test_disabled_identity_cannot_sign_in(self):
        uid=self.exchange(PROFILE).json()["user"]["id"]
        with api.database(True) as conn: conn.execute("UPDATE users SET disabled=1 WHERE id=?",(uid,))
        self.assertEqual(self.exchange().status_code,403)

    def test_email_match_never_automatically_links_local_account(self):
        self.mock_verify.return_value=replace(self.identity,email="guest@example.test")
        self.assertEqual(self.exchange(PROFILE).status_code,409)
        with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM external_identities").fetchone()[0],0)

    def test_explicit_link_requires_local_password_and_verified_matching_identity(self):
        self.login()
        self.mock_verify.return_value=replace(self.identity,email="guest@example.test")
        self.assertEqual(self.client.post("/api/auth/google/link",json={"access_token":TOKEN,"password":"wrong"}).status_code,401)
        response=self.client.post("/api/auth/google/link",json={"access_token":TOKEN,"password":"DemoOnly-2026!"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()["linked"])
        self.assertEqual(self.exchange().json()["user"]["id"],1)
        self.login("admin")
        self.assertEqual(self.client.post("/api/auth/google/link",json={"access_token":TOKEN,"password":"DemoOnly-2026!"}).status_code,403)

    def test_same_google_subject_cannot_create_second_local_mapping(self):
        self.exchange(PROFILE)
        self.mock_verify.return_value=replace(self.identity,subject="00000000-0000-4000-8000-000000000002",email="changed@example.test")
        self.assertEqual(self.exchange(PROFILE).status_code,409)
        with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM users").fetchone()[0],4)

    def test_concurrent_first_exchange_creates_one_identity_and_account(self):
        def create(_):
            with TestClient(self.app,headers={"Origin":"http://localhost:3001"}) as client:
                response=self.exchange(PROFILE,client)
                return response.status_code,response.json()
        with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(create,[1,2]))
        self.assertEqual([status for status,_ in results],[200,200])
        self.assertEqual(results[0][1]["user"]["id"],results[1][1]["user"]["id"])
        with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM external_identities").fetchone()[0],1)

    def test_google_delete_requires_cookie_confirmation_matching_recent_identity(self):
        uid=self.exchange(PROFILE).json()["user"]["id"]
        self.assertEqual(self.client.post("/api/auth/google/delete",json={"access_token":TOKEN,"confirmed":False}).status_code,422)
        self.mock_verify.return_value=replace(self.identity,subject="00000000-0000-4000-8000-000000000002",google_subject="another-account")
        self.assertEqual(self.client.post("/api/auth/google/delete",json={"access_token":TOKEN,"confirmed":True}).status_code,403)
        self.mock_verify.return_value=replace(self.identity,signed_in_at=datetime.now(timezone.utc)-timedelta(minutes=6))
        self.assertEqual(self.client.post("/api/auth/google/delete",json={"access_token":TOKEN,"confirmed":True}).status_code,401)
        self.mock_verify.return_value=self.identity
        response=self.client.post("/api/auth/google/delete",json={"access_token":TOKEN,"confirmed":True})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get("/api/profile").status_code,401)
        with api.database() as conn:
            self.assertIsNone(conn.execute("SELECT id FROM users WHERE id=?",(uid,)).fetchone())
            self.assertEqual(conn.execute("SELECT count(*) FROM external_identities").fetchone()[0],0)

    def test_csrf_and_anonymous_link_delete_are_blocked(self):
        self.assertEqual(self.client.post("/api/auth/google/exchange",headers={"Origin":"https://untrusted.example"},json={"access_token":TOKEN}).status_code,403)
        self.assertEqual(self.client.post("/api/auth/google/link",json={"access_token":TOKEN,"password":"wrong"}).status_code,401)
        self.assertEqual(self.client.post("/api/auth/google/delete",json={"access_token":TOKEN,"confirmed":True}).status_code,401)


if __name__=="__main__": unittest.main()
