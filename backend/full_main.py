"""Complete, persistent, isolated development application. Never loads .env."""
import csv
import hashlib
import io
import json
import logging
import os
import secrets
import sqlite3
import time
import threading
from contextlib import contextmanager, asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
import anyio.to_thread

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, Depends, HTTPException, Request, Response, UploadFile, File
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from PIL import Image, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 16_000_000

PH = PasswordHasher()
DUMMY_PASSWORD_HASH = PH.hash(secrets.token_urlsafe(32))
LOG = logging.getLogger("anywhereil.development")
LOG.setLevel(logging.INFO)
if not LOG.handlers:
    LOG.addHandler(logging.StreamHandler())
LOG.propagate = False
COOKIE = "anywhereil_dev_session"
_db_pools = {}
_db_pools_lock = threading.Lock()
CITIES = {"ירושלים": (31.7683, 35.2137), "תל אביב": (32.0853,34.7818), "חיפה":(32.794,34.9896), "באר שבע":(31.252,34.7915), "רעננה":(32.1848,34.8713), "פתח תקווה":(32.084,34.8878)}


def now():
    return datetime.now(timezone.utc).isoformat()


def db_path():
    return Path(os.getenv("APP_DB_PATH", "/data/anywhereil.sqlite3"))


@contextmanager
def database(write=False):
    with _db_pools_lock:
        entry = _db_pools.get(db_path().resolve())
        pool = entry[0] if entry is not None else None
    conn = pool.acquire() if pool is not None else sqlite3.connect(str(db_path()), timeout=20, isolation_level=None)
    if pool is None:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        if write:
            conn.commit()
    except BaseException:
        if write:
            conn.rollback()
        raise
    finally:
        if pool is None: conn.close()
        else: pool.release(conn)


def initialize():
    if os.getenv("APP_ENV") != "development":
        raise RuntimeError("The local application requires APP_ENV=development")
    db_path().parent.mkdir(parents=True, exist_ok=True)
    with database() as conn:
        conn.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS institutions(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('guest','host','admin')), full_name TEXT NOT NULL, phone TEXT NOT NULL, city TEXT NOT NULL DEFAULT '', institution_id INTEGER REFERENCES institutions(id), status TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0, capacity INTEGER NOT NULL DEFAULT 6, profile TEXT NOT NULL DEFAULT '{}', preferences TEXT NOT NULL DEFAULT '{"email":true,"whatsapp":false}');
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS login_attempts(key TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS login_attempts_key ON login_attempts(key,created_at);
        CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, guest_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, host_id INTEGER REFERENCES users(id) ON DELETE SET NULL, date TEXT NOT NULL, cities TEXT NOT NULL, guests_count INTEGER NOT NULL CHECK(guests_count>0), meals TEXT NOT NULL, sleeping INTEGER NOT NULL, notes TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','accepted','cancelled')), created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS hidden(host_id INTEGER REFERENCES users(id) ON DELETE CASCADE,request_id INTEGER REFERENCES requests(id) ON DELETE CASCADE,PRIMARY KEY(host_id,request_id));
        CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,title TEXT NOT NULL,body TEXT NOT NULL,read INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY,user_id INTEGER,channel TEXT NOT NULL,notification_id INTEGER,delivery TEXT NOT NULL DEFAULT 'not_sent_development');
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,subject TEXT NOT NULL,message TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',reply TEXT NOT NULL DEFAULT '',created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY,request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE CASCADE,author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),comment TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(request_id,author_id));
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,actor_id INTEGER,action TEXT NOT NULL,entity_id INTEGER,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS invitations(id INTEGER PRIMARY KEY,token TEXT NOT NULL UNIQUE,created_by INTEGER NOT NULL,used_by INTEGER,created_at TEXT NOT NULL,used_at TEXT);
        CREATE TABLE IF NOT EXISTS public_tickets(id INTEGER PRIMARY KEY,email TEXT NOT NULL,subject TEXT NOT NULL,message TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS requests_guest_date ON requests(guest_id,date);
        CREATE INDEX IF NOT EXISTS requests_host_status_date ON requests(host_id,status,date);
        CREATE INDEX IF NOT EXISTS requests_status_date ON requests(status,date);
        CREATE INDEX IF NOT EXISTS notifications_owner ON notifications(user_id,id);
        CREATE INDEX IF NOT EXISTS feedback_author ON feedback(author_id,id);
        CREATE INDEX IF NOT EXISTS tickets_owner ON tickets(user_id,id);
        CREATE INDEX IF NOT EXISTS requests_guest_date ON requests(guest_id,date,status);
        CREATE INDEX IF NOT EXISTS requests_host_date ON requests(host_id,date,status);
        CREATE INDEX IF NOT EXISTS requests_status_date ON requests(status,date);
        CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id,id);
        CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires);
        """)
        if "kashrut_level" not in {row[1] for row in conn.execute("PRAGMA table_info(requests)")}:
            conn.execute("ALTER TABLE requests ADD COLUMN kashrut_level TEXT NOT NULL DEFAULT 'any'")
        for column,definition in (("status","TEXT NOT NULL DEFAULT 'open'"),("reply","TEXT NOT NULL DEFAULT ''")):
            if column not in {row[1] for row in conn.execute("PRAGMA table_info(public_tickets)")}:
                conn.execute(f"ALTER TABLE public_tickets ADD COLUMN {column} {definition}")
        from delivery_service import initialize_delivery
        initialize_delivery(conn)
        from google_auth import initialize_google
        initialize_google(conn)
    if os.getenv("DEMO_MODE", "false").lower() == "true":
        with database(True) as conn:
            conn.execute("INSERT OR IGNORE INTO institutions(id,name) VALUES(1,'מוסד הדגמה — נתונים סינתטיים')")
            for role, name in (("guest","אורח הדגמה"),("host","משפחת הדגמה"),("admin","מנהל הדגמה")):
                if not conn.execute("SELECT id FROM users WHERE email=?",(role+"@example.test",)).fetchone():
                    conn.execute("INSERT INTO users(email,password,role,full_name,phone,city,institution_id,status) VALUES(?,?,?,?,?,?,?,?)",(role+"@example.test",PH.hash("DemoOnly-2026!"),role,name,"0500000000","ירושלים",1 if role=="guest" else None,"approved"))


@asynccontextmanager
async def lifespan(app):
    # Bounded synchronous DB concurrency prevents SQLite connection/open churn
    # under burst traffic and bounds concurrent password-hashing memory use.
    anyio.to_thread.current_default_thread_limiter().total_tokens=max(2,min(64,int(os.getenv("APP_DB_THREADS","16"))))
    initialize()
    from sqlite_pool import SQLitePool
    path = db_path().resolve()
    with _db_pools_lock:
        if path not in _db_pools:
            _db_pools[path] = [SQLitePool(path,size=anyio.to_thread.current_default_thread_limiter().total_tokens),0]
        pool_entry = _db_pools[path]
        pool_entry[1] += 1
    try:
        yield
    finally:
        with _db_pools_lock:
            pool_entry[1] -= 1
            if pool_entry[1] == 0:
                del _db_pools[path]
                pool_entry[0].close()


app = FastAPI(title="Anywhere in Israel — isolated development", lifespan=lifespan)


@app.middleware("http")
async def origin_and_headers(request, call_next):
    started=time.perf_counter()
    request.state.request_id=secrets.token_hex(12)
    blocked=False
    if request.method not in ("GET","HEAD","OPTIONS"):
        allowed = set(os.getenv("APP_ALLOWED_ORIGINS", "http://localhost:3001,http://127.0.0.1:3001").split(","))
        origin = request.headers.get("origin")
        if (origin and origin not in allowed) or (not origin and request.headers.get("x-requested-with") != "AnywhereIL"):
            blocked=True
    response = JSONResponse({"detail":"Untrusted request origin"},status_code=403) if blocked else await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["Server-Timing"] = "app;dur="+str(round((time.perf_counter()-started)*1000,2))
    route=getattr(request.scope.get("route"),"path","/unmatched")
    LOG.info("%s request=%s user=%s method=%s route=%s status=%s",now(),request.state.request_id,getattr(request.state,"user_id",None),request.method,route,response.status_code)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse({"detail":"Invalid input fields","fields":[str(e["loc"][-1]) for e in exc.errors()]},status_code=422)


@app.exception_handler(Exception)
async def safe_failure(request, exc):
    LOG.error("%s request=%s user=%s method=%s route=%s status=503",now(),getattr(request.state,"request_id",None),getattr(request.state,"user_id",None),request.method,getattr(request.scope.get("route"),"path","/unmatched"))
    return JSONResponse({"detail":"Service temporarily unavailable"},status_code=503)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def user_json(row):
    value = dict(row)
    value.pop("password",None)
    value.pop("preferences",None)
    value.update(json.loads(value.pop("profile", "{}")))
    value["disabled"] = bool(value["disabled"])
    return value


def current(request: Request):
    token = request.cookies.get(COOKIE,"")
    if not token:
        raise HTTPException(401,"Sign in required")
    with database() as conn:
        row = conn.execute("SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=? AND s.expires>? AND u.disabled=0",(hashlib.sha256(token.encode()).hexdigest(),now())).fetchone()
    if row is None:
        raise HTTPException(401,"Session expired")
    request.state.user_id=row["id"]
    return user_json(row)


def require(user, *roles):
    if user["role"] not in roles:
        raise HTTPException(403,"This action is not permitted")
    if user["role"] == "host" and user["status"] != "approved":
        raise HTTPException(403,"Host approval is required")


def audit(conn,user,action,entity=None):
    conn.execute("INSERT INTO audit(actor_id,action,entity_id,created_at) VALUES(?,?,?,?)",(user["id"],action,entity,now()))


def notify(conn,user_id,title,body,critical=False,request_id=None,event="update"):
    body += "\n"+os.getenv("APP_PUBLIC_URL","http://localhost:3001")+"/#requests"
    from delivery_service import issue_unsubscribe_token
    body += "\nניהול דיוור לא חיוני: "+os.getenv("APP_PUBLIC_URL","http://localhost:3001")+"/?unsubscribe="+issue_unsubscribe_token(conn,user_id)+"#unsubscribe"
    notification = conn.execute("INSERT INTO notifications(user_id,title,body,created_at) VALUES(?,?,?,?)",(user_id,title,body,now())).lastrowid
    conn.execute("UPDATE notifications SET request_id=?,event=?,critical=? WHERE id=?",(request_id,event,critical,notification))
    row = conn.execute("SELECT preferences FROM users WHERE id=?",(user_id,)).fetchone()
    if row:
        preferences=json.loads(row[0])
        for channel in ("email","whatsapp"):
            if preferences.get(channel,channel=="email") or (critical and channel=="email"):
                conn.execute("INSERT INTO outbox(user_id,channel,notification_id) VALUES(?,?,?)",(user_id,channel,notification))
    return notification


def session(conn, response,user_id):
    token=secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires<=?",(now(),))
    conn.execute("INSERT INTO sessions VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),user_id,(datetime.now(timezone.utc)+timedelta(hours=12)).isoformat()))
    response.set_cookie(COOKIE,token,httponly=True,samesite="lax",max_age=43200,secure=os.getenv("COOKIE_SECURE")=="true")


class Register(Model):
    email: str = Field(min_length=5,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=10,max_length=128)
    role: Literal["guest","host"]
    full_name: str = Field(min_length=1,max_length=120)
    phone: str = Field(min_length=7,max_length=30,pattern=r"^\+?[0-9 ()-]+$")
    institution_id: int | None = None
    city: str = Field(default="",max_length=100)
    privacy_consent: Literal[True]
    invitation_token: str | None = Field(default=None,min_length=32,max_length=100)


class Login(Model):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status":"ok","mode":"development"}


@app.get("/api/config")
def config():
    return {"development":True,"demo":os.getenv("DEMO_MODE","").lower()=="true","ai_provider":os.getenv("AI_PROVIDER","local_rules")}


@app.post("/api/auth/register",status_code=201)
def register(body: Register,response: Response):
    with database(True) as conn:
        if body.role=="guest" and not conn.execute("SELECT id FROM institutions WHERE id=? AND active=1",(body.institution_id,)).fetchone():
            raise HTTPException(422,"Choose an active institution")
        if body.institution_id is not None and not conn.execute("SELECT id FROM institutions WHERE id=? AND active=1",(body.institution_id,)).fetchone():
            raise HTTPException(422,"Choose an active institution")
        if body.role=="host" and body.city not in CITIES:
            raise HTTPException(422,"Choose a supported city")
        if conn.execute("SELECT id FROM users WHERE email=?",(body.email.lower(),)).fetchone():
            raise HTTPException(409,"Account already exists")
        invite=None
        if body.invitation_token:
            invite=conn.execute("SELECT * FROM invitations WHERE token=? AND used_by IS NULL",(hashlib.sha256(body.invitation_token.encode()).hexdigest(),)).fetchone()
            if body.role!="host" or invite is None: raise HTTPException(409,"Invitation is invalid or already used")
        uid=conn.execute("INSERT INTO users(email,password,role,full_name,phone,city,institution_id,status) VALUES(?,?,?,?,?,?,?,?)",(body.email.lower(),PH.hash(body.password),body.role,body.full_name,body.phone,body.city,body.institution_id,"pending" if body.role=="host" else "approved")).lastrowid
        conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps({"privacy_consent_at":now(),"privacy_policy_version":"development-2026-12"}),uid))
        if invite:
            conn.execute("UPDATE invitations SET used_by=?,used_at=? WHERE id=?",(uid,now(),invite["id"]))
        session(conn,response,uid)
        user=user_json(conn.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone())
        audit(conn,user,"account.created",uid)
        if body.role=="host":
            for admin in conn.execute("SELECT id FROM users WHERE role='admin' AND disabled=0"):
                notify(conn,admin[0],"בקשת מארח חדשה","בקשת הצטרפות ממתינה לבדיקה")
        return {"user":user}


@app.post("/api/auth/login")
def login(body: Login,response: Response,request: Request):
    failed=False
    key=hashlib.sha256(((request.client.host if request.client else "unknown")+"|"+body.email.lower()).encode()).hexdigest()
    with database(True) as conn:
        cutoff=(datetime.now(timezone.utc)-timedelta(minutes=15)).isoformat()
        conn.execute("DELETE FROM login_attempts WHERE created_at<?",(cutoff,))
        if conn.execute("SELECT count(*) FROM login_attempts WHERE key=?",(key,)).fetchone()[0]>=10:
            raise HTTPException(429,"Too many sign-in attempts; try again later")
        row=conn.execute("SELECT * FROM users WHERE email=? AND disabled=0",(body.email.lower(),)).fetchone()
        # Run Argon2 even for unknown accounts to avoid a cheap timing distinction.
        candidate=row["password"] if row else DUMMY_PASSWORD_HASH
        try:
            PH.verify(candidate,body.password)
        except VerificationError:
            failed=True
        if row is None: failed=True
        if failed:
            conn.execute("INSERT INTO login_attempts VALUES(?,?)",(key,now()))
        else:
            conn.execute("DELETE FROM login_attempts WHERE key=?",(key,))
            session(conn,response,row["id"])
            request.state.user_id=row["id"]
            result={"user":user_json(row)}
    if failed: raise HTTPException(401,"Email or password is incorrect")
    return result


@app.get("/api/auth/me")
def me(user=Depends(current)):
    return {"user":user}


@app.post("/api/auth/logout")
def logout(request: Request,response: Response):
    with database(True) as conn:
        conn.execute("DELETE FROM sessions WHERE token=?",(hashlib.sha256(request.cookies.get(COOKIE,"").encode()).hexdigest(),))
    response.delete_cookie(COOKIE)
    return {"ok":True}


@app.get("/api/institutions")
def institutions():
    with database() as conn:
        return {"items":[dict(r) for r in conn.execute("SELECT * FROM institutions WHERE active=1 ORDER BY name")]}


@app.get("/api/cities")
def cities():
    return {"items":list(CITIES)}


@app.get("/api/calendar")
def calendar_dates():
    from calendar_service import upcoming_dates
    return {"items":upcoming_dates()}


@app.get("/api/profile")
def profile(user=Depends(current)):
    return {"profile":user}


class Profile(Model):
    full_name: str | None = Field(default=None,min_length=1,max_length=120)
    phone: str | None = Field(default=None,min_length=7,max_length=30,pattern=r"^\+?[0-9 ()-]+$")
    city: str | None = None
    institution_id: int | None = None
    about_me: str | None = Field(default=None,max_length=2000)
    religious_observance: str | None = Field(default=None,max_length=200)
    allergies: str | None = Field(default=None,max_length=1000)
    gender: str | None = Field(default=None,max_length=80)
    capacity: int | None = Field(default=None,ge=1,le=30)
    address: str | None = Field(default=None,max_length=300)
    kashrut_level: Literal["any","kosher","mehadrin"] | None = None
    sleeping_available: bool | None = None
    allowed_meals: list[Literal["friday_dinner","saturday_lunch","seuda_shlishit"]] | None = Field(default=None,min_length=1,max_length=3)


@app.patch("/api/profile")
def update_profile(body: Profile,user=Depends(current)):
    data=body.model_dump(exclude_unset=True)
    if any(value is None for value in data.values()):
        raise HTTPException(422,"Use an empty string for an optional field")
    if "capacity" in data and user["role"]!="host":
        raise HTTPException(403,"Only hosts may set capacity")
    if "city" in data and data["city"] not in CITIES:
        raise HTTPException(422,"Choose a supported city")
    with database(True) as conn:
        if "institution_id" in data and not conn.execute("SELECT id FROM institutions WHERE id=? AND active=1",(data["institution_id"],)).fetchone():
            raise HTTPException(422,"Choose an active institution")
        row=conn.execute("SELECT * FROM users WHERE id=?",(user["id"],)).fetchone()
        extra=json.loads(row["profile"])
        for field,value in data.items():
            if field in ("full_name","phone","city","institution_id","capacity"):
                if field=="capacity":
                    used=conn.execute("SELECT coalesce(max(total),0) FROM (SELECT sum(guests_count) total FROM requests WHERE host_id=? AND status='accepted' AND date>=? GROUP BY date)",(user["id"],date.today().isoformat())).fetchone()[0]
                    if value<used: raise HTTPException(409,"Capacity is already reserved")
                conn.execute(f"UPDATE users SET {field}=? WHERE id=?",(value,user["id"]))
            else:
                extra[field]=value
        conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps(extra),user["id"]))
        audit(conn,user,"profile.updated",user["id"])
        return {"profile":user_json(conn.execute("SELECT * FROM users WHERE id=?",(user["id"],)).fetchone())}


class DeleteAccount(Model):
    password: str = Field(max_length=128)


def delete_account_data(conn,user):
    if user["role"]=="admin": raise HTTPException(403,"Administrator accounts cannot self-delete")
    for req in conn.execute("SELECT id,guest_id FROM requests WHERE host_id=? AND status='accepted' AND date>=?",(user["id"],date.today().isoformat())):
        notify(conn,req["guest_id"],"עדכון בקשת אירוח","האירוח בוטל; הבקשה פתוחה להתאמה מחדש",critical=True,request_id=req["id"],event="cancelled")
    conn.execute("UPDATE requests SET status='open',host_id=NULL WHERE host_id=? AND status='accepted' AND date>=?",(user["id"],date.today().isoformat()))
    for req in conn.execute("SELECT id,host_id FROM requests WHERE guest_id=? AND status='accepted' AND host_id IS NOT NULL AND date>=?",(user["id"],date.today().isoformat())):
        notify(conn,req["host_id"],"עדכון אירוח","האירוח בוטל בעקבות מחיקת חשבון האורח",critical=True,request_id=req["id"],event="cancelled")
    conn.execute("DELETE FROM delivery_attempts WHERE outbox_id IN (SELECT id FROM outbox WHERE user_id=?)",(user["id"],))
    conn.execute("DELETE FROM reminder_runs WHERE user_id=? OR request_id IN (SELECT id FROM requests WHERE guest_id=?)",(user["id"],user["id"]))
    conn.execute("DELETE FROM outbox WHERE user_id=?",(user["id"],))
    conn.execute("DELETE FROM users WHERE id=?",(user["id"],))
    audit(conn,user,"account.deleted",user["id"])


def delete_account_files(user):
    folder=Path(os.getenv("APP_UPLOAD_DIR",str(db_path().parent/"uploads")))
    for path in folder.glob(str(user["id"])+"-*"):
        if path.is_file(): path.unlink(missing_ok=True)


@app.delete("/api/profile")
def delete_account(body: DeleteAccount,response: Response,user=Depends(current)):
    if user["role"]=="admin": raise HTTPException(403,"Administrator accounts cannot self-delete")
    with database(True) as conn:
        row=conn.execute("SELECT password FROM users WHERE id=?",(user["id"],)).fetchone()
        try: PH.verify(row["password"],body.password)
        except VerificationError: raise HTTPException(401,"Password is incorrect") from None
        delete_account_data(conn,user)
    delete_account_files(user)
    response.delete_cookie(COOKIE)
    return {"ok":True}


@app.post("/api/profile/photo")
async def upload_photo(file: UploadFile=File(...),user=Depends(current)):
    data=await file.read(2*1024*1024+1)
    kind="png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "jpg" if data.startswith(b"\xff\xd8\xff") else None
    if not kind or len(data)>2*1024*1024: raise HTTPException(422,"Use a PNG or JPEG image up to 2 MB")
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("PNG","JPEG"): raise ValueError()
            if image.width*image.height>20_000_000: raise ValueError()
            image.load()
            image.thumbnail((1024,1024))
            clean=io.BytesIO()
            image.convert("RGB").save(clean,format="JPEG",quality=88)
            data=clean.getvalue();kind="jpg"
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,"Invalid or oversized image") from None
    folder=Path(os.getenv("APP_UPLOAD_DIR",str(db_path().parent/"uploads")))
    folder.mkdir(parents=True,exist_ok=True)
    filename=f"{user['id']}-{secrets.token_hex(16)}.{kind}"
    (folder/filename).write_bytes(data)
    with database(True) as conn:
        extra=json.loads(conn.execute("SELECT profile FROM users WHERE id=?",(user["id"],)).fetchone()[0])
        old=extra.get("photo_url","").rsplit("/",1)[-1]
        extra["photo_url"]="/api/profile/photo/"+filename
        conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps(extra),user["id"]))
    if old.startswith(str(user["id"])+"-") and Path(old).name==old: (folder/old).unlink(missing_ok=True)
    return {"photo_url":extra["photo_url"]}


@app.delete("/api/profile/photo")
def remove_photo(user=Depends(current)):
    with database(True) as conn:
        extra=json.loads(conn.execute("SELECT profile FROM users WHERE id=?",(user["id"],)).fetchone()[0])
        old=extra.pop("photo_url","").rsplit("/",1)[-1]
        conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps(extra),user["id"]))
    if old.startswith(str(user["id"])+"-") and Path(old).name==old:
        (Path(os.getenv("APP_UPLOAD_DIR",str(db_path().parent/"uploads")))/old).unlink(missing_ok=True)
    return {"ok":True}


@app.get("/api/profile/export")
def export_personal_data(user=Depends(current)):
    with database() as conn:
        value={"profile":user,"requests":[request_json(r) for r in conn.execute(REQUEST_SQL+" WHERE r.guest_id=? OR r.host_id=?",(user["id"],user["id"]))],"feedback":[dict(r) for r in conn.execute("SELECT * FROM feedback WHERE author_id=?",(user["id"],))],"support":[dict(r) for r in conn.execute("SELECT * FROM tickets WHERE user_id=?",(user["id"],))],"notifications":[dict(r) for r in conn.execute("SELECT * FROM notifications WHERE user_id=?",(user["id"],))]}
        return JSONResponse(value,headers={"Content-Disposition":"attachment; filename=personal-data.json"})


@app.get("/api/profile/photo/{filename}")
def photo(filename: str,user=Depends(current)):
    if Path(filename).name!=filename or not filename.startswith(str(user["id"])+"-"):
        raise HTTPException(404,"Image unavailable")
    path=Path(os.getenv("APP_UPLOAD_DIR",str(db_path().parent/"uploads")))/filename
    if not path.is_file(): raise HTTPException(404,"Image unavailable")
    return FileResponse(path,media_type="image/png" if filename.endswith(".png") else "image/jpeg")


class HostingRequest(Model):
    date: date
    cities: list[str] = Field(min_length=1,max_length=6)
    guests_count: int = Field(ge=1,le=30)
    meals: list[Literal["friday_dinner","saturday_lunch","seuda_shlishit"]] = Field(min_length=1,max_length=3)
    sleeping: bool
    notes: str = Field(default="",max_length=1000)
    kashrut_level: Literal["any","kosher","mehadrin"] = "any"

    @field_validator("date")
    @classmethod
    def shabbat(cls,value):
        from calendar_service import is_hosting_date
        if value<date.today() or not is_hosting_date(value): raise ValueError("Choose a current or future Shabbat or holiday")
        if value.weekday()==4: value+=timedelta(days=1)
        return value

    @field_validator("cities")
    @classmethod
    def valid_cities(cls,value):
        if any(city not in CITIES for city in value): raise ValueError("Unsupported city")
        return list(dict.fromkeys(value))


REQUEST_SQL="SELECT r.*,g.full_name guest_name,h.full_name host_name FROM requests r JOIN users g ON g.id=r.guest_id LEFT JOIN users h ON h.id=r.host_id"


def request_json(row):
    result=dict(row)
    for field in ("cities","meals"): result[field]=json.loads(result[field])
    result["sleeping"]=bool(result["sleeping"])
    return result


def request_contact(conn,req,user):
    if req["status"]=="accepted" and req["host_id"] and req["guest_id"]==user["id"]:
        host=conn.execute("SELECT full_name,phone,email,profile FROM users WHERE id=?",(req["host_id"],)).fetchone()
        if host: req["host_contact"]={"full_name":host["full_name"],"phone":host["phone"],"email":host["email"],"address":json.loads(host["profile"]).get("address","")}
    if req["status"]=="accepted" and req["host_id"]==user["id"]:
        guest=conn.execute("SELECT full_name,phone,email FROM users WHERE id=?",(req["guest_id"],)).fetchone()
        if guest: req["guest_contact"]=dict(guest)
    return req


def fetch_request(conn,rid):
    row=conn.execute(REQUEST_SQL+" WHERE r.id=?",(rid,)).fetchone()
    if not row: raise HTTPException(404,"Request not found")
    return request_json(row)


@app.post("/api/requests",status_code=201)
def create_request(body: HostingRequest,user=Depends(current)):
    require(user,"guest")
    with database(True) as conn:
        if conn.execute("SELECT id FROM requests WHERE guest_id=? AND date=? AND status!='cancelled'",(user["id"],body.date.isoformat())).fetchone():
            raise HTTPException(409,"An active request already exists for this date")
        rid=conn.execute("INSERT INTO requests(guest_id,date,cities,guests_count,meals,sleeping,notes,created_at,kashrut_level) VALUES(?,?,?,?,?,?,?,?,?)",(user["id"],body.date.isoformat(),json.dumps(body.cities),body.guests_count,json.dumps(body.meals),body.sleeping,body.notes,now(),body.kashrut_level)).lastrowid
        notify(conn,user["id"],"הבקשה נשמרה","בקשת האירוח זמינה כעת להתאמה",request_id=rid,event="submitted")
        for host in conn.execute("SELECT * FROM users WHERE role='host' AND status='approved' AND disabled=0"):
            if rid in {r["id"] for r in matches(conn,user_json(host))}:
                notify(conn,host["id"],"בקשת אירוח חדשה","פורסמה בקשת אירוח שעשויה להתאים למשפחה שלכם",request_id=rid,event="matching")
        audit(conn,user,"request.created",rid)
        return {"request":fetch_request(conn,rid)}


@app.get("/api/requests")
def own_requests(user=Depends(current)):
    with database() as conn:
        return {"items":[request_contact(conn,request_json(r),user) for r in conn.execute(REQUEST_SQL+" WHERE r.guest_id=? OR r.host_id=? ORDER BY r.date DESC,r.id DESC",(user["id"],user["id"]))]}


@app.get("/api/requests/{rid}")
def request_detail(rid: int,user=Depends(current)):
    with database() as conn:
        req=fetch_request(conn,rid)
        if user["role"]!="admin" and user["id"] not in (req["guest_id"],req["host_id"]): raise HTTPException(404,"Request not found")
        if user["role"]=="admin": audit(conn,user,"personal_data.request_viewed",rid)
        return {"request":request_contact(conn,req,user)}


@app.post("/api/requests/{rid}/cancel")
def cancel_request(rid: int,user=Depends(current)):
    with database(True) as conn:
        req=fetch_request(conn,rid)
        if req["guest_id"]!=user["id"]: raise HTTPException(404,"Request not found")
        if req["status"]=="cancelled": return {"request":req}
        conn.execute("UPDATE requests SET status='cancelled' WHERE id=?",(rid,))
        if req["host_id"]: notify(conn,req["host_id"],"בקשת אירוח בוטלה","לוח האירוח עודכן",critical=True,request_id=rid,event="cancelled")
        notify(conn,user["id"],"בקשת אירוח בוטלה","בקשת האירוח בוטלה בהצלחה",critical=True,request_id=rid,event="cancelled")
        audit(conn,user,"request.cancelled",rid)
        return {"request":fetch_request(conn,rid)}


def matches(conn,user):
    result=[]
    rows=conn.execute(REQUEST_SQL+" WHERE r.status='open' AND r.date>=? AND r.guest_id!=? AND NOT EXISTS(SELECT 1 FROM hidden WHERE host_id=? AND request_id=r.id) ORDER BY r.date,r.id",(date.today().isoformat(),user["id"],user["id"]))
    for row in rows:
        req=request_json(row)
        used=conn.execute("SELECT coalesce(sum(guests_count),0) FROM requests WHERE host_id=? AND date=? AND status='accepted'",(user["id"],req["date"])).fetchone()[0]
        levels={"any":0,"kosher":1,"mehadrin":2}
        can_sleep=not req["sleeping"] or user.get("sleeping_available",True)
        can_feed=set(req["meals"]).issubset(user.get("allowed_meals",["friday_dinner","saturday_lunch","seuda_shlishit"]))
        if can_sleep and can_feed and user["city"] in req["cities"] and used+req["guests_count"]<=user["capacity"] and levels.get(user.get("kashrut_level","any"),0)>=levels.get(req.get("kashrut_level","any"),0):
            req.update(score=100,reasons=["עיר מתאימה","קיבולת זמינה"],available_capacity=user["capacity"]-used)
            result.append(req)
    return result


@app.get("/api/matches")
def matching(user=Depends(current)):
    require(user,"host")
    with database() as conn: return {"items":matches(conn,user)}


@app.post("/api/matches/{rid}/hide")
def hide_match(rid: int,user=Depends(current)):
    require(user,"host")
    with database(True) as conn:
        if rid not in {r["id"] for r in matches(conn,user)}: raise HTTPException(404,"Match not found")
        conn.execute("INSERT OR IGNORE INTO hidden VALUES(?,?)",(user["id"],rid))
    return {"ok":True}


@app.post("/api/matches/{rid}/decline")
def decline_match(rid: int,user=Depends(current)):
    require(user,"host")
    with database(True) as conn:
        if rid not in {r["id"] for r in matches(conn,user)}: raise HTTPException(404,"Match not found")
        conn.execute("INSERT OR IGNORE INTO hidden VALUES(?,?)",(user["id"],rid))
        req=fetch_request(conn,rid)
        notify(conn,req["guest_id"],"עדכון התאמה","אחת המשפחות אינה זמינה; הבקשה נשארה פתוחה למשפחות אחרות",request_id=rid,event="declined")
        audit(conn,user,"match.declined",rid)
    return {"ok":True}


@app.post("/api/matches/{rid}/accept")
def accept_match(rid: int,user=Depends(current)):
    require(user,"host")
    with database(True) as conn:
        # Reload host after obtaining the write lock, so approval/capacity cannot race.
        fresh_row=conn.execute("SELECT * FROM users WHERE id=?",(user["id"],)).fetchone()
        if fresh_row is None: raise HTTPException(401,"Session expired")
        fresh=user_json(fresh_row)
        require(fresh,"host")
        if fresh["disabled"]: raise HTTPException(403,"Account disabled")
        if rid not in {r["id"] for r in matches(conn,fresh)}: raise HTTPException(409,"Request unavailable or capacity exhausted")
        conn.execute("UPDATE requests SET status='accepted',host_id=? WHERE id=? AND status='open'",(user["id"],rid))
        req=fetch_request(conn,rid)
        notify(conn,req["guest_id"],"נמצא אירוח","הבקשה התקבלה על ידי משפחה מארחת",critical=True,request_id=rid,event="accepted")
        notify(conn,user["id"],"האירוח אושר","הבקשה נוספה ללוח האירוח",critical=True,request_id=rid,event="accepted")
        audit(conn,user,"request.accepted",rid)
        return {"request":request_contact(conn,req,user)}


@app.get("/api/schedule")
def schedule(user=Depends(current)):
    require(user,"host")
    with database() as conn:
        return {"items":[request_contact(conn,request_json(r),user) for r in conn.execute(REQUEST_SQL+" WHERE r.host_id=? AND r.status='accepted' ORDER BY r.date",(user["id"],))]}


@app.get("/api/hosts/invitation")
def invitation(user=Depends(current)):
    require(user,"host")
    token=secrets.token_urlsafe(32)
    with database(True) as conn:
        conn.execute("INSERT INTO invitations(token,created_by,created_at) VALUES(?,?,?)",(hashlib.sha256(token.encode()).hexdigest(),user["id"],now()))
    return {"url":os.getenv("APP_PUBLIC_URL","http://localhost:3001")+"/?invite="+token}


@app.get("/api/hosts/map")
def host_map(user=Depends(current)):
    with database() as conn:
        items=[]
        for row in conn.execute("SELECT id,full_name,city,capacity FROM users WHERE role='host' AND status='approved' AND disabled=0"):
            item=dict(row);item["latitude"],item["longitude"]=CITIES.get(item["city"],(None,None));items.append(item)
        return {"items":items}


class Feedback(Model):
    request_id: int
    rating: int = Field(ge=1,le=5)
    comment: str = Field(default="",max_length=1000)


@app.post("/api/feedback",status_code=201)
def feedback(body: Feedback,user=Depends(current)):
    with database(True) as conn:
        req=fetch_request(conn,body.request_id)
        if user["id"] not in (req["guest_id"],req["host_id"]) or req["status"]!="accepted" or req["date"]>=date.today().isoformat():
            raise HTTPException(403,"Feedback is available to participants after hosting")
        if conn.execute("SELECT id FROM feedback WHERE request_id=? AND author_id=?",(body.request_id,user["id"])).fetchone(): raise HTTPException(409,"Feedback already submitted")
        fid=conn.execute("INSERT INTO feedback(request_id,author_id,rating,comment,created_at) VALUES(?,?,?,?,?)",(body.request_id,user["id"],body.rating,body.comment,now())).lastrowid
        return {"feedback":dict(conn.execute("SELECT * FROM feedback WHERE id=?",(fid,)).fetchone())}


@app.get("/api/feedback")
def own_feedback(user=Depends(current)):
    with database() as conn: return {"items":[dict(r) for r in conn.execute("SELECT * FROM feedback WHERE author_id=? ORDER BY id DESC",(user["id"],))]}


@app.get("/api/notifications")
def notifications(user=Depends(current)):
    with database() as conn: return {"items":[dict(r) for r in conn.execute("SELECT id,title,body,read,created_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 200",(user["id"],))]}


@app.post("/api/notifications/{nid}/read")
def read_notification(nid: int,user=Depends(current)):
    with database(True) as conn:
        if not conn.execute("UPDATE notifications SET read=1 WHERE id=? AND user_id=?",(nid,user["id"])).rowcount: raise HTTPException(404,"Notification not found")
    return {"ok":True}


class Preferences(Model):
    email: bool | None = None
    whatsapp: bool | None = None
    reminders: bool | None = None


@app.get("/api/preferences")
def preferences(user=Depends(current)):
    with database() as conn:
        value={"reminders":True,**json.loads(conn.execute("SELECT preferences FROM users WHERE id=?",(user["id"],)).fetchone()[0])}
        return {"preferences":value,"critical_updates":True}


@app.patch("/api/preferences")
def save_preferences(body: Preferences,user=Depends(current)):
    data=body.model_dump(exclude_unset=True)
    if any(v is None for v in data.values()): raise HTTPException(422,"Preference must be true or false")
    with database(True) as conn:
        pref=json.loads(conn.execute("SELECT preferences FROM users WHERE id=?",(user["id"],)).fetchone()[0]);pref.update(data)
        conn.execute("UPDATE users SET preferences=? WHERE id=?",(json.dumps(pref),user["id"]))
    return {"preferences":{"reminders":True,**pref},"critical_updates":True}


@app.get("/api/preferences/unsubscribe-link")
def unsubscribe_link(user=Depends(current)):
    from delivery_service import issue_unsubscribe_token
    with database(True) as conn:
        token=issue_unsubscribe_token(conn,user["id"])
    return {"url":os.getenv("APP_PUBLIC_URL","http://localhost:3001")+"/?unsubscribe="+token+"#unsubscribe"}


class Unsubscribe(Model):
    token: str = Field(min_length=32,max_length=100)


@app.post("/api/notifications/unsubscribe")
def unsubscribe_notifications(body: Unsubscribe):
    from delivery_service import unsubscribe
    with database(True) as conn:
        if not unsubscribe(conn,body.token): raise HTTPException(404,"Unsubscribe link unavailable")
    return {"ok":True,"critical_updates":True}


@app.get("/api/admin/delivery")
def delivery_status(user=Depends(current)):
    require(user,"admin")
    from delivery_service import delivery_report
    with database() as conn: return {"items":delivery_report(conn),"simulation":True}


@app.post("/api/admin/delivery/simulate")
def simulate_delivery(user=Depends(current)):
    require(user,"admin")
    from delivery_service import process_outbox,enqueue_thursday_reminders
    with database(True) as conn:
        reminders=enqueue_thursday_reminders(conn)
        results=process_outbox(conn)
        audit(conn,user,"delivery.simulated")
        return {"items":results,"reminders":reminders,"simulation":True}


class Ticket(Model):
    subject: str = Field(min_length=1,max_length=120)
    message: str = Field(min_length=1,max_length=3000)


class PublicTicket(Ticket):
    email: str = Field(min_length=5,max_length=254,pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@app.post("/api/support/public",status_code=201)
def public_ticket(body: PublicTicket):
    with database(True) as conn:
        cutoff=(datetime.now(timezone.utc)-timedelta(minutes=15)).isoformat()
        if conn.execute("SELECT count(*) FROM public_tickets WHERE email=? AND created_at>?",(body.email.lower(),cutoff)).fetchone()[0]>=5:
            raise HTTPException(429,"Too many support requests; try again later")
        tid=conn.execute("INSERT INTO public_tickets(email,subject,message,created_at) VALUES(?,?,?,?)",(body.email.lower(),body.subject,body.message,now())).lastrowid
    return {"ticket":{"id":tid,"status":"open"},"confirmation":"הפנייה התקבלה"}


@app.post("/api/support",status_code=201)
def create_ticket(body: Ticket,user=Depends(current)):
    with database(True) as conn:
        tid=conn.execute("INSERT INTO tickets(user_id,subject,message,created_at) VALUES(?,?,?,?)",(user["id"],body.subject,body.message,now())).lastrowid
        return {"ticket":dict(conn.execute("SELECT * FROM tickets WHERE id=?",(tid,)).fetchone())}


@app.get("/api/support")
def tickets(user=Depends(current)):
    with database() as conn:
        rows=conn.execute("SELECT * FROM tickets ORDER BY id DESC") if user["role"]=="admin" else conn.execute("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC",(user["id"],))
        items=[dict(r) for r in rows]
        if user["role"]=="admin":
            audit(conn,user,"personal_data.support_viewed")
            items += [{**dict(r),"id":-r["id"],"public":True,"user_id":None} for r in conn.execute("SELECT * FROM public_tickets ORDER BY id DESC")]
        return {"items":items}


class TicketReply(Model):
    status: Literal["open","resolved"]
    reply: str = Field(default="",max_length=3000)


@app.patch("/api/admin/support/{tid}")
def reply_ticket(tid: int,body: TicketReply,user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        if tid<0:
            if not conn.execute("UPDATE public_tickets SET status=?,reply=? WHERE id=?",(body.status,body.reply,-tid)).rowcount:
                raise HTTPException(404,"Ticket not found")
            audit(conn,user,"support.public_updated",-tid)
            return {"ticket":{**dict(conn.execute("SELECT * FROM public_tickets WHERE id=?",(-tid,)).fetchone()),"id":tid,"public":True}}
        ticket=conn.execute("SELECT * FROM tickets WHERE id=?",(tid,)).fetchone()
        if not ticket: raise HTTPException(404,"Ticket not found")
        conn.execute("UPDATE tickets SET status=?,reply=? WHERE id=?",(body.status,body.reply,tid))
        notify(conn,ticket["user_id"],"עדכון פניית תמיכה","התקבל עדכון בפנייה שלך")
        audit(conn,user,"support.updated",tid)
        return {"ticket":dict(conn.execute("SELECT * FROM tickets WHERE id=?",(tid,)).fetchone())}


@app.get("/api/admin/users")
def admin_users(role: str="",status: str="",search: str="",institution_id: int | None=None,user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        audit(conn,user,"personal_data.users_viewed")
        return {"items":[user_json(r) for r in conn.execute("SELECT * FROM users WHERE (?='' OR role=?) AND (?='' OR status=?) AND (?='' OR instr(lower(full_name),lower(?))>0 OR instr(lower(email),lower(?))>0) AND (? IS NULL OR institution_id=?) ORDER BY id",(role,role,status,status,search,search,search,institution_id,institution_id))]}


@app.get("/api/admin/invitations")
def invitation_report(user=Depends(current)):
    require(user,"admin")
    with database() as conn:
        return {"items":[dict(r) for r in conn.execute("SELECT id,created_by,used_by,created_at,used_at FROM invitations ORDER BY id DESC")]}


@app.post("/api/admin/hosts",status_code=201)
def admin_add_host(body: Register,user=Depends(current)):
    require(user,"admin")
    if body.role!="host": raise HTTPException(422,"This endpoint creates hosts only")
    result=register(body,Response())
    with database(True) as conn:
        # Administrator provisioning is recorded separately from self-registration consent.
        row=conn.execute("SELECT profile FROM users WHERE id=?",(result["user"]["id"],)).fetchone()
        extra=json.loads(row[0]);extra.pop("privacy_consent_at",None);extra["provisioned_by_admin"]=user["id"]
        conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps(extra),result["user"]["id"]))
        audit(conn,user,"host.provisioned",result["user"]["id"])
        return {"user":user_json(conn.execute("SELECT * FROM users WHERE id=?",(result["user"]["id"],)).fetchone())}


@app.patch("/api/admin/hosts/{uid}")
def admin_edit_host(uid: int,body: Profile,user=Depends(current)):
    require(user,"admin")
    with database() as conn:
        target=conn.execute("SELECT * FROM users WHERE id=? AND role='host'",(uid,)).fetchone()
        if target is None: raise HTTPException(404,"Host not found")
        target=user_json(target)
    result=update_profile(body,target)
    with database(True) as conn: audit(conn,user,"personal_data.host_edited",uid)
    return result


class UserReview(Model):
    status: Literal["approved","rejected"] | None = None
    disabled: bool | None = None


@app.patch("/api/admin/users/{uid}")
def review_user(uid: int,body: UserReview,user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        target=conn.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
        if not target: raise HTTPException(404,"User not found")
        if target["role"]=="admin": raise HTTPException(403,"Administrator access cannot be changed here")
        if body.status is not None:
            if target["role"]!="host": raise HTTPException(422,"Only host applications require approval")
            conn.execute("UPDATE users SET status=? WHERE id=?",(body.status,uid))
        if body.disabled is not None: conn.execute("UPDATE users SET disabled=? WHERE id=?",(body.disabled,uid))
        if body.disabled or body.status=="rejected": conn.execute("DELETE FROM sessions WHERE user_id=?",(uid,))
        if target["role"]=="host" and (body.disabled or body.status=="rejected"):
            for req in conn.execute("SELECT guest_id FROM requests WHERE host_id=? AND status='accepted' AND date>=?",(uid,date.today().isoformat())):
                notify(conn,req["guest_id"],"עדכון בקשת אירוח","המארח אינו זמין; הבקשה פתוחה להתאמה מחדש",critical=True)
            conn.execute("UPDATE requests SET status='open',host_id=NULL WHERE host_id=? AND status='accepted' AND date>=?",(uid,date.today().isoformat()))
        notify(conn,uid,"עדכון חשבון","מצב החשבון עודכן על ידי מנהל",critical=body.status=="rejected")
        audit(conn,user,"account.reviewed",uid)
        return {"user":user_json(conn.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone())}


def filtered_requests(conn,status="",city="",on_date=""):
    if on_date:
        try:
            value=date.fromisoformat(on_date)
            if value.weekday()==4: value+=timedelta(days=1)
            on_date=value.isoformat()
        except ValueError:
            raise HTTPException(422,"Invalid date filter") from None
    rows=conn.execute(REQUEST_SQL+" WHERE (?='' OR r.status=?) AND (?='' OR r.date=?) ORDER BY r.id DESC",(status,status,on_date,on_date))
    return [item for item in map(request_json,rows) if not city or city in item["cities"]]


@app.get("/api/admin/requests")
def admin_requests(status: str="",city: str="",date: str="",user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        audit(conn,user,"personal_data.requests_viewed")
        return {"items":filtered_requests(conn,status,city,date)}


@app.get("/api/admin/stats")
def stats(user=Depends(current)):
    require(user,"admin")
    with database() as conn:
        result={"users":conn.execute("SELECT count(*) FROM users").fetchone()[0],"tickets":conn.execute("SELECT count(*) FROM tickets WHERE status='open'").fetchone()[0]}
        for role in ("guest","host"): result[role+"s"]=conn.execute("SELECT count(*) FROM users WHERE role=?",(role,)).fetchone()[0]
        for status in ("open","accepted","cancelled"): result[status+"_requests"]=conn.execute("SELECT count(*) FROM requests WHERE status=?",(status,)).fetchone()[0]
        result["pending_hosts"]=conn.execute("SELECT count(*) FROM users WHERE role='host' AND status='pending'").fetchone()[0]
        result["by_city"]=[dict(r) for r in conn.execute("SELECT city,count(*) total FROM users WHERE city!='' GROUP BY city ORDER BY city")]
        result["by_institution"]=[dict(r) for r in conn.execute("SELECT i.id,i.name,count(u.id) total FROM institutions i LEFT JOIN users u ON u.institution_id=i.id GROUP BY i.id,i.name ORDER BY i.name")]
        return result


@app.get("/api/admin/export")
def export_csv(status: str="",city: str="",date: str="",user=Depends(current)):
    require(user,"admin")
    output=io.StringIO();writer=csv.writer(output);writer.writerow(["request_id","date","status","guests_count","cities"])
    with database() as conn:
        for row in filtered_requests(conn,status,city,date):
            values=[row["id"],row["date"],row["status"],row["guests_count"],"; ".join(row["cities"])]
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")) else v for v in values])
        audit(conn,user,"report.exported")
    return Response("\ufeff"+output.getvalue(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=hosting-report.csv"})


@app.get("/api/admin/feedback")
def admin_feedback(user=Depends(current)):
    require(user,"admin")
    with database() as conn:
        audit(conn,user,"personal_data.feedback_viewed")
        return {"items":[dict(r) for r in conn.execute("SELECT f.*,u.role author_role FROM feedback f JOIN users u ON u.id=f.author_id ORDER BY f.id DESC")]}


@app.get("/api/admin/audit")
def audit_log(user=Depends(current)):
    require(user,"admin")
    with database() as conn: return {"items":[dict(r) for r in conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 200")]}


class Institution(Model):
    name: str = Field(min_length=1,max_length=200)


class InstitutionUpdate(Model):
    name: str | None = Field(default=None,min_length=1,max_length=200)
    active: bool | None = None


@app.post("/api/admin/institutions",status_code=201)
def add_institution(body: Institution,user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        if conn.execute("SELECT id FROM institutions WHERE name=?",(body.name,)).fetchone(): raise HTTPException(409,"Institution already exists")
        iid=conn.execute("INSERT INTO institutions(name) VALUES(?)",(body.name,)).lastrowid;audit(conn,user,"institution.created",iid)
        return {"institution":dict(conn.execute("SELECT * FROM institutions WHERE id=?",(iid,)).fetchone())}


@app.get("/api/admin/institutions")
def all_institutions(user=Depends(current)):
    require(user,"admin")
    with database() as conn: return {"items":[dict(r) for r in conn.execute("SELECT * FROM institutions ORDER BY name")]}


@app.delete("/api/admin/institutions/{iid}")
def remove_institution(iid: int,user=Depends(current)):
    return edit_institution(iid,InstitutionUpdate(active=False),user)


@app.patch("/api/admin/institutions/{iid}")
def edit_institution(iid: int,body: InstitutionUpdate,user=Depends(current)):
    require(user,"admin")
    with database(True) as conn:
        if not conn.execute("SELECT id FROM institutions WHERE id=?",(iid,)).fetchone(): raise HTTPException(404,"Institution not found")
        if body.name is not None:
            if conn.execute("SELECT id FROM institutions WHERE name=? AND id!=?",(body.name,iid)).fetchone(): raise HTTPException(409,"Institution already exists")
            conn.execute("UPDATE institutions SET name=? WHERE id=?",(body.name,iid))
        if body.active is not None: conn.execute("UPDATE institutions SET active=? WHERE id=?",(body.active,iid))
        audit(conn,user,"institution.updated",iid)
        return {"institution":dict(conn.execute("SELECT * FROM institutions WHERE id=?",(iid,)).fetchone())}


class Assistance(Model):
    message: str = Field(min_length=1,max_length=1600)


@app.post("/api/ai/assist")
def ai_assist(body: Assistance,user=Depends(current)):
    from ai_service import assist
    try:
        return assist(body.message,{"role":user["role"]})
    except ValueError:
        raise HTTPException(422,"Message is invalid or too long") from None


from google_auth import create_google_router
app.include_router(create_google_router())
