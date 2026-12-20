"""No-cloud integration/security tests against disposable SQLite databases."""
import io
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import full_main as api


class FullSystemTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"APP_ENV":"development","DEMO_MODE":"true","APP_DB_PATH":str(Path(self.tmp.name)/"app.db"),"APP_UPLOAD_DIR":str(Path(self.tmp.name)/"uploads"),"AI_PROVIDER":"local_rules"})
        self.env.start()
        self.main=TestClient(api.app,headers={"Origin":"http://localhost:3001"})
        self.main.__enter__()
        self.clients=[]
        self.serial=0
        self.day=(date.today()+timedelta(days=((5-date.today().weekday())%7)+7)).isoformat()

    def tearDown(self):
        for client in self.clients: client.close()
        self.main.__exit__(None,None,None)
        self.env.stop()
        self.tmp.cleanup()

    def login(self,role):
        client=TestClient(api.app,headers={"Origin":"http://localhost:3001"})
        self.clients.append(client)
        response=client.post("/api/auth/login",json={"email":role+"@example.test","password":"DemoOnly-2026!"})
        self.assertEqual(response.status_code,200,response.text)
        return client

    def register(self,role="guest",**fields):
        self.serial+=1
        client=TestClient(api.app,headers={"Origin":"http://localhost:3001"})
        self.clients.append(client)
        body={"email":f"person{self.serial}@example.test","password":"Synthetic-Password-2026!","role":role,"full_name":"Synthetic Person","phone":"0500000000","institution_id":1 if role=="guest" else None,"city":"ירושלים","privacy_consent":True}
        body.update(fields)
        response=client.post("/api/auth/register",json=body)
        self.assertEqual(response.status_code,201,response.text)
        return client,response.json()["user"]

    def request(self,client,**fields):
        body={"date":self.day,"cities":["ירושלים"],"guests_count":2,"meals":["friday_dinner"],"sleeping":True}
        body.update(fields)
        response=client.post("/api/requests",json=body)
        self.assertEqual(response.status_code,201,response.text)
        return response.json()["request"]

    def approve(self,user):
        response=self.login("admin").patch(f"/api/admin/users/{user['id']}",json={"status":"approved"})
        self.assertEqual(response.status_code,200,response.text)

    def test_startup_refuses_non_development_and_seed_requires_opt_in(self):
        with patch.dict(os.environ,{"APP_ENV":"production"}):
            with self.assertRaises(RuntimeError): api.initialize()
        with patch.dict(os.environ,{"DEMO_MODE":"false","APP_DB_PATH":str(Path(self.tmp.name)/"empty.db")}):
            api.initialize()
            with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM users").fetchone()[0],0)
        self.assertEqual(self.main.get("/api/health").json()["status"],"ok")

    def test_auth_sessions_hashes_logout_and_registration_role(self):
        guest=self.login("guest")
        token=guest.cookies.get(api.COOKIE)
        with api.database() as conn:
            row=conn.execute("SELECT password FROM users WHERE role='guest'").fetchone()
            self.assertTrue(row[0].startswith("$argon2"))
            self.assertNotEqual(conn.execute("SELECT token FROM sessions LIMIT 1").fetchone()[0],token)
        response=guest.post("/api/auth/login",json={"email":"guest@example.test","password":"DemoOnly-2026!"})
        self.assertIn("httponly",response.headers["set-cookie"].lower())
        self.assertIn("samesite=lax",response.headers["set-cookie"].lower())
        self.assertNotIn("password",response.json()["user"])
        guest.post("/api/auth/logout")
        self.assertEqual(guest.get("/api/auth/me").status_code,401)
        self.assertEqual(self.main.post("/api/auth/register",json={"role":"admin"}).status_code,422)

    def test_registration_requires_privacy_institution_and_host_city(self):
        client,user=self.register()
        self.assertIn("privacy_consent_at",user)
        body={"email":"bad@example.test","password":"Long-Password-2026!","role":"guest","full_name":"Test","phone":"0500000000","institution_id":1,"privacy_consent":False}
        self.assertEqual(self.main.post("/api/auth/register",json=body).status_code,422)
        body["privacy_consent"]=True;body["institution_id"]=999
        self.assertEqual(self.main.post("/api/auth/register",json=body).status_code,422)
        body["role"]="host";body["institution_id"]=None;body["city"]="unsupported"
        self.assertEqual(self.main.post("/api/auth/register",json=body).status_code,422)

    def test_origin_and_anonymous_protection(self):
        self.assertEqual(self.main.get("/api/profile").status_code,401)
        self.assertEqual(self.main.post("/api/auth/login",headers={"Origin":"https://evil.example"},json={"email":"guest@example.test","password":"DemoOnly-2026!"}).status_code,403)
        without=TestClient(api.app)
        self.assertEqual(without.post("/api/auth/logout").status_code,403)
        without.close()

    def test_owner_scoping_requests_support_and_notifications(self):
        guest=self.login("guest");other,_=self.register();host=self.login("host")
        request=self.request(guest)
        self.assertEqual(other.get(f"/api/requests/{request['id']}").status_code,404)
        self.assertEqual(other.post(f"/api/requests/{request['id']}/cancel").status_code,404)
        self.assertEqual(guest.get("/api/admin/users").status_code,403)
        ticket=guest.post("/api/support",json={"subject":"Help","message":"Synthetic issue"}).json()["ticket"]
        self.assertEqual(other.get("/api/support").json()["items"],[])
        nid=guest.get("/api/notifications").json()["items"][0]["id"]
        self.assertEqual(other.post(f"/api/notifications/{nid}/read").status_code,404)
        self.assertEqual(host.get(f"/api/requests/{request['id']}").status_code,404)
        self.assertEqual(self.login("admin").patch(f"/api/admin/support/{ticket['id']}",json={"status":"resolved","reply":"Fixed"}).status_code,200)

    def test_pending_host_approval_and_revocation_reopen_request(self):
        host,user=self.register("host")
        self.assertEqual(host.get("/api/matches").status_code,403)
        self.approve(user)
        request=self.request(self.login("guest"))
        self.assertEqual(host.post(f"/api/matches/{request['id']}/accept").status_code,200)
        admin=self.login("admin")
        self.assertEqual(admin.patch(f"/api/admin/users/{user['id']}",json={"disabled":True}).status_code,200)
        self.assertEqual(host.get("/api/schedule").status_code,401)
        self.assertEqual(self.login("guest").get("/api/requests").json()["items"][0]["status"],"open")

    def test_matching_filters_city_kashrut_capacity_and_hidden_scope(self):
        guest=self.login("guest");host=self.login("host")
        request=self.request(guest,kashrut_level="mehadrin")
        self.assertEqual(host.get("/api/matches").json()["items"],[])
        host.patch("/api/profile",json={"kashrut_level":"mehadrin"})
        self.assertEqual(len(host.get("/api/matches").json()["items"]),1)
        host2,user=self.register("host");self.approve(user)
        host2.patch("/api/profile",json={"kashrut_level":"mehadrin"})
        self.assertEqual(host.post(f"/api/matches/{request['id']}/hide").status_code,200)
        self.assertEqual(host.get("/api/matches").json()["items"],[])
        self.assertEqual(len(host2.get("/api/matches").json()["items"]),1)
        host2.patch("/api/profile",json={"capacity":1})
        self.assertEqual(host2.get("/api/matches").json()["items"],[])
        host2.patch("/api/profile",json={"capacity":6,"city":"חיפה"})
        self.assertEqual(host2.get("/api/matches").json()["items"],[])

    def test_capacity_is_atomic_under_concurrent_acceptance(self):
        host=self.login("host");guest=self.login("guest");other,_=self.register()
        first=self.request(guest,guests_count=4);second=self.request(other,guests_count=4)
        token=host.cookies.get(api.COOKIE)
        def accept(rid):
            with TestClient(api.app,headers={"Origin":"http://localhost:3001"}) as client:
                client.cookies.set(api.COOKIE,token)
                return client.post(f"/api/matches/{rid}/accept").status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes=list(pool.map(accept,[first["id"],second["id"]]))
        self.assertEqual(sorted(codes),[200,409])
        with api.database() as conn:
            self.assertEqual(conn.execute("SELECT sum(guests_count) FROM requests WHERE status='accepted'").fetchone()[0],4)
        self.assertEqual(host.patch("/api/profile",json={"capacity":3}).status_code,409)

    def test_request_cannot_be_taken_over_and_cancel_releases_capacity(self):
        host=self.login("host");other,user=self.register("host");self.approve(user)
        guest=self.login("guest");request=self.request(guest,guests_count=6)
        self.assertEqual(host.post(f"/api/matches/{request['id']}/accept").status_code,200)
        self.assertEqual(other.post(f"/api/matches/{request['id']}/accept").status_code,409)
        self.assertEqual(guest.post(f"/api/requests/{request['id']}/cancel").status_code,200)
        self.assertEqual(host.get("/api/schedule").json()["items"],[])
        self.assertEqual(host.get("/api/matches").json()["items"],[])

    def test_contact_is_private_until_acceptance(self):
        guest=self.login("guest");host=self.login("host")
        host.patch("/api/profile",json={"address":"Synthetic private address"})
        request=self.request(guest)
        self.assertNotIn("host_contact",guest.get("/api/requests").json()["items"][0])
        self.assertNotIn("phone",guest.get("/api/hosts/map").text)
        self.assertNotIn("address",guest.get("/api/hosts/map").text)
        self.assertNotIn("guest_contact",host.get("/api/matches").json()["items"][0])
        host.post(f"/api/matches/{request['id']}/accept")
        details=guest.get(f"/api/requests/{request['id']}").json()["request"]
        self.assertEqual(details["host_contact"]["address"],"Synthetic private address")
        self.assertIn("guest_contact",host.get("/api/schedule").json()["items"][0])

    def test_single_use_host_invitation_and_admin_usage_report(self):
        invitation=self.login("host").get("/api/hosts/invitation").json()["url"]
        token=invitation.split("invite=",1)[1]
        _,user=self.register("host",invitation_token=token)
        body={"email":"second@example.test","password":"Long-Password-2026!","role":"host","full_name":"Second","phone":"0500000000","city":"ירושלים","privacy_consent":True,"invitation_token":token}
        self.assertEqual(self.main.post("/api/auth/register",json=body).status_code,409)
        row=self.login("admin").get("/api/admin/invitations").json()["items"][0]
        self.assertEqual(row["used_by"],user["id"])
        self.assertNotIn("token",row)

    def test_photo_validation_resize_owner_access_remove(self):
        guest=self.login("guest");other,_=self.register()
        data=io.BytesIO();Image.new("RGB",(2000,1400),"white").save(data,"PNG")
        response=guest.post("/api/profile/photo",files={"file":("large.png",data.getvalue(),"image/png")})
        self.assertEqual(response.status_code,200,response.text)
        url=response.json()["photo_url"]
        response=guest.get(url)
        self.assertEqual(response.status_code,200)
        self.assertLessEqual(max(Image.open(io.BytesIO(response.content)).size),1024)
        self.assertEqual(other.get(url).status_code,404)
        self.assertEqual(guest.post("/api/profile/photo",files={"file":("bad.png",b"\x89PNG\r\n\x1a\ninvalid","image/png")}).status_code,422)
        self.assertEqual(guest.delete("/api/profile/photo").status_code,200)
        self.assertEqual(guest.get(url).status_code,404)

    def test_feedback_requires_past_accepted_participant_and_is_unique(self):
        guest=self.login("guest");host=self.login("host");request=self.request(guest)
        host.post(f"/api/matches/{request['id']}/accept")
        body={"request_id":request["id"],"rating":5,"comment":"Synthetic feedback"}
        self.assertEqual(guest.post("/api/feedback",json=body).status_code,403)
        with api.database(True) as conn: conn.execute("UPDATE requests SET date=? WHERE id=?",((date.today()-timedelta(days=1)).isoformat(),request["id"]))
        self.assertEqual(guest.post("/api/feedback",json=body).status_code,201)
        self.assertEqual(guest.post("/api/feedback",json=body).status_code,409)
        self.assertEqual(host.post("/api/feedback",json=body).status_code,201)
        other,_=self.register()
        self.assertEqual(other.post("/api/feedback",json=body).status_code,403)
        self.assertEqual(len(self.login("admin").get("/api/admin/feedback").json()["items"]),2)

    def test_admin_filters_export_totals_institutions_and_private_audit(self):
        guest=self.login("guest");request=self.request(guest)
        other,_=self.register();self.request(other,cities=["חיפה"])
        admin=self.login("admin")
        params={"city":"ירושלים","date":self.day,"status":"open"}
        rows=admin.get("/api/admin/requests",params=params).json()["items"]
        self.assertEqual([r["id"] for r in rows],[request["id"]])
        exported=admin.get("/api/admin/export",params=params)
        self.assertIn("ירושלים",exported.text);self.assertNotIn("חיפה",exported.text)
        self.assertNotIn("0500000000",exported.text)
        totals=admin.get("/api/admin/stats").json()
        self.assertTrue(totals["by_city"]);self.assertEqual(totals["by_institution"][0]["total"],2)
        admin.get("/api/admin/users",params={"role":"guest","institution_id":1,"search":"Synthetic"})
        self.assertIn("personal_data.users_viewed",[r["action"] for r in admin.get("/api/admin/audit").json()["items"]])
        self.assertEqual(admin.delete("/api/admin/institutions/1").status_code,200)
        self.assertEqual(self.main.get("/api/institutions").json()["items"],[])
        self.assertEqual(len(admin.get("/api/admin/institutions").json()["items"]),1)

    def test_public_support_and_critical_notifications_preferences(self):
        response=self.main.post("/api/support/public",json={"email":"public@example.test","subject":"Help","message":"Anonymous synthetic issue"})
        self.assertEqual(response.status_code,201)
        guest=self.login("guest");host=self.login("host")
        guest.patch("/api/preferences",json={"email":False,"whatsapp":False,"reminders":False})
        request=self.request(guest)
        host.post(f"/api/matches/{request['id']}/accept")
        uid=guest.get("/api/auth/me").json()["user"]["id"]
        with api.database() as conn:
            jobs=conn.execute("SELECT * FROM outbox WHERE user_id=?",(uid,)).fetchall()
            self.assertEqual(len(jobs),1)
            self.assertEqual(jobs[0]["channel"],"email")
        simulation=self.login("admin").post("/api/admin/delivery/simulate")
        self.assertEqual(simulation.status_code,200,simulation.text)
        self.assertTrue(simulation.json()["simulation"])

    def test_delete_account_exports_private_data_and_removes_sessions_and_files(self):
        guest,user=self.register()
        self.request(guest)
        self.assertEqual(guest.get("/api/profile/export").json()["profile"]["id"],user["id"])
        response=guest.request("DELETE","/api/profile",json={"password":"wrong"})
        self.assertEqual(response.status_code,401)
        response=guest.request("DELETE","/api/profile",json={"password":"Synthetic-Password-2026!"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(guest.get("/api/profile").status_code,401)
        with api.database() as conn:
            self.assertIsNone(conn.execute("SELECT id FROM users WHERE id=?",(user["id"],)).fetchone())
            self.assertEqual(conn.execute("SELECT count(*) FROM requests WHERE guest_id=?",(user["id"],)).fetchone()[0],0)

    def test_login_rate_limit_and_persistence_reinitialize(self):
        for _ in range(10):
            self.assertEqual(self.main.post("/api/auth/login",json={"email":"missing@example.test","password":"wrong"}).status_code,401)
        self.assertEqual(self.main.post("/api/auth/login",json={"email":"missing@example.test","password":"wrong"}).status_code,429)
        guest,user=self.register()
        self.request(guest)
        api.initialize()
        self.assertEqual(len(guest.get("/api/requests").json()["items"]),1)
        with api.database() as conn: self.assertEqual(conn.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0],1)

    def test_ai_is_authenticated_bounded_and_honestly_local(self):
        self.assertEqual(self.main.post("/api/ai/assist",json={"message":"שלום"}).status_code,401)
        guest=self.login("guest")
        response=guest.post("/api/ai/assist",json={"message":"איך מבקשים אירוח?"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["provider"],"local_rules")
        self.assertEqual(guest.post("/api/ai/assist",json={"message":"a"*1601}).status_code,422)

    def test_unsubscribe_is_explicit_scoped_and_preserves_critical_updates(self):
        guest=self.login("guest");other,user=self.register()
        link=guest.get("/api/preferences/unsubscribe-link").json()["url"]
        token=link.split("unsubscribe=",1)[1].split("#",1)[0]
        self.assertTrue(guest.get("/api/preferences").json()["preferences"]["email"])
        response=self.main.post("/api/notifications/unsubscribe",json={"token":token})
        self.assertEqual(response.status_code,200,response.text)
        prefs=guest.get("/api/preferences").json()
        self.assertFalse(prefs["preferences"]["email"]);self.assertFalse(prefs["preferences"]["reminders"])
        self.assertTrue(prefs["critical_updates"])
        self.assertTrue(other.get("/api/preferences").json()["preferences"]["email"])
        self.assertEqual(self.main.post("/api/notifications/unsubscribe",json={"token":"x"*43}).status_code,404)

    def test_safe_logs_never_include_credentials_or_private_input(self):
        with self.assertLogs(api.LOG,level="INFO") as captured:
            guest=self.login("guest")
            guest.post("/api/support",json={"subject":"SECRET-SUBJECT","message":"SECRET-PRIVATE-MESSAGE"})
            guest.get("/api/requests/9999",params={"token":"SECRET-QUERY"})
        logs="\n".join(captured.output)
        self.assertNotIn("DemoOnly-2026!",logs)
        self.assertNotIn("SECRET",logs)
        self.assertNotIn(guest.cookies.get(api.COOKIE),logs)
        self.assertIn("route=/api/requests/{rid}",logs)
        self.assertIn("status=404",logs)

    def test_friday_and_saturday_share_one_capacity_and_duplicate_key(self):
        guest=self.login("guest");other,_=self.register();host=self.login("host")
        friday=(date.fromisoformat(self.day)-timedelta(days=1)).isoformat()
        first=self.request(guest,date=friday,guests_count=4)
        self.assertEqual(first["date"],self.day)
        self.assertEqual(guest.post("/api/requests",json={"date":self.day,"cities":["ירושלים"],"guests_count":1,"meals":["friday_dinner"],"sleeping":False}).status_code,409)
        second=self.request(other,date=self.day,guests_count=4)
        self.assertEqual(host.post(f"/api/matches/{first['id']}/accept").status_code,200)
        self.assertEqual(host.post(f"/api/matches/{second['id']}/accept").status_code,409)

    def test_admin_can_provision_edit_hosts_and_handle_public_support(self):
        admin=self.login("admin")
        response=admin.post("/api/admin/hosts",json={"role":"host","email":"provisioned@example.test","password":"Synthetic-Password-2026!","full_name":"Provisioned host","phone":"0500000000","city":"ירושלים","privacy_consent":True})
        self.assertEqual(response.status_code,201,response.text)
        user=response.json()["user"]
        self.assertNotIn("privacy_consent_at",user)
        self.assertEqual(admin.get("/api/auth/me").json()["user"]["role"],"admin")
        self.assertEqual(admin.patch(f"/api/admin/hosts/{user['id']}",json={"capacity":12,"full_name":"Updated host"}).status_code,200)
        self.assertEqual(len(admin.get("/api/admin/users",params={"role":"host","search":"Updated"}).json()["items"]),1)
        self.main.post("/api/support/public",json={"email":"public@example.test","subject":"Help","message":"Issue"})
        tickets=admin.get("/api/support").json()["items"]
        self.assertTrue(tickets[0]["public"])
        self.assertEqual(admin.patch(f"/api/admin/support/{tickets[0]['id']}",json={"status":"resolved","reply":"Done"}).status_code,200)


if __name__=="__main__": unittest.main()
