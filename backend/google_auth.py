"""Optional Google/Supabase-to-local-session bridge; disabled unless configured.

Only the server's verified get_user result establishes identity. No token is
decoded locally, persisted, logged, or used to choose a local role/user ID.
"""
import hashlib
import json
import os
import re
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from supabase import ClientOptions, create_client
from supabase_auth.errors import AuthApiError


@dataclass(frozen=True, repr=False)
class GoogleSettings:
    url: str
    publishable_key: str


@dataclass(frozen=True, repr=False)
class VerifiedGoogleIdentity:
    issuer: str
    subject: str
    google_subject: str
    email: str
    full_name: str
    signed_in_at: datetime | None = None


def safe_configuration():
    if os.getenv("FULL_AUTH_GOOGLE_ENABLED") != "true" or os.getenv("APP_ENV") != "development":
        return None
    url=os.getenv("SUPABASE_TEST_URL","")
    key=os.getenv("SUPABASE_TEST_PUBLISHABLE_KEY","")
    try: parsed=urlsplit(url);port=parsed.port
    except ValueError: return None
    if (parsed.scheme!="https" or parsed.username or parsed.password or parsed.query or parsed.fragment
            or re.search(r"[\s\x00-\x1f\x7f]",url)
            or parsed.path not in ("","/") or port not in (None,443)
            or not re.fullmatch(r"[a-z0-9-]{5,80}\.supabase\.co",parsed.hostname or "")
            or not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]{16,512}",key)):
        return None
    return GoogleSettings(url.rstrip("/"),key)


def require_configuration():
    settings=safe_configuration()
    if settings is None: raise HTTPException(503,"Google sign-in is unavailable")
    return settings


def initialize_google(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS external_identities(
      id INTEGER PRIMARY KEY,provider TEXT NOT NULL CHECK(provider='google'),
      issuer TEXT NOT NULL,subject TEXT NOT NULL,google_subject TEXT NOT NULL,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      created_at TEXT NOT NULL,
      UNIQUE(provider,issuer,subject),UNIQUE(provider,issuer,google_subject))""")
    conn.execute("CREATE INDEX IF NOT EXISTS identities_user ON external_identities(user_id)")


def _verified_identity(user, settings):
    try:
        subject=str(UUID(str(user.id)))
        email=str(user.email).strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email) or len(email)>254:
            raise ValueError()
        if not user.email_confirmed_at or getattr(user,"deleted_at",None): raise ValueError()
        banned=getattr(user,"banned_until",None)
        if banned:
            until=datetime.fromisoformat(str(banned).replace("Z","+00:00"))
            if until.tzinfo is None or until>datetime.now(timezone.utc): raise ValueError()
        if not isinstance(user.app_metadata,dict) or user.app_metadata.get("provider")!="google": raise ValueError()
        matching=[]
        for identity in user.identities or []:
            data=identity.identity_data
            if identity.provider!="google" or not isinstance(data,dict): continue
            if data.get("email_verified") is not True or str(data.get("email","")).strip().lower()!=email: continue
            google_subject=data.get("sub")
            if not isinstance(google_subject,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,200}",google_subject): continue
            name=data.get("full_name") or data.get("name") or ""
            matching.append((google_subject," ".join(str(name).split())[:120]))
        if len(matching)!=1: raise ValueError()
        signed_in_at=getattr(user,"last_sign_in_at",None)
        if signed_in_at:
            signed_in_at=datetime.fromisoformat(str(signed_in_at).replace("Z","+00:00"))
            if signed_in_at.tzinfo is None: raise ValueError()
        return VerifiedGoogleIdentity(settings.url,subject,matching[0][0],email,matching[0][1],signed_in_at)
    except (AttributeError,TypeError,ValueError):
        raise HTTPException(401,"A verified Google identity is required") from None


def verify_google_token(access_token):
    settings=require_configuration()
    try:
        # Per-call client: no shared auth session/token state between users.
        with httpx.Client(timeout=10,follow_redirects=False,trust_env=False) as http:
            options=ClientOptions(auto_refresh_token=False,persist_session=False,httpx_client=http)
            client=create_client(settings.url,settings.publishable_key,options=options)
            result=client.auth.get_user(access_token)
            user=result.user
    except AuthApiError as exc:
        if exc.status in (400,401,403): raise HTTPException(401,"Invalid Google session") from None
        raise HTTPException(503,"Google authentication is temporarily unavailable") from None
    except Exception:
        # Do not expose provider exceptions, URLs with credentials, or token data.
        raise HTTPException(503,"Google authentication is temporarily unavailable") from None
    if user is None: raise HTTPException(401,"Invalid Google session")
    return _verified_identity(user,settings)


class Model(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)


class GoogleProfile(Model):
    role: Literal["guest","host"]
    full_name: str = Field(min_length=1,max_length=120)
    phone: str = Field(min_length=7,max_length=30,pattern=r"^\+?[0-9 ()-]+$")
    institution_id: int | None = Field(default=None,ge=1)
    city: str = Field(default="",max_length=100)
    privacy_consent: Literal[True]
    invitation_token: str | None = Field(default=None,min_length=32,max_length=100)


class GoogleExchange(Model):
    access_token: str = Field(min_length=20,max_length=8192)
    profile: GoogleProfile | None = None


class GoogleLink(Model):
    access_token: str = Field(min_length=20,max_length=8192)
    password: str = Field(min_length=1,max_length=128)


class GoogleDelete(Model):
    access_token: str = Field(min_length=20,max_length=8192)
    confirmed: Literal[True]


def _api():
    import full_main
    return full_main


def _current(request: Request):
    return _api().current(request)


def _mapping(conn,identity):
    return conn.execute("SELECT e.*,u.disabled,u.role FROM external_identities e JOIN users u ON u.id=e.user_id WHERE e.provider='google' AND e.issuer=? AND e.subject=?",(identity.issuer,identity.subject)).fetchone()


def _store_identity(conn,user_id,identity):
    api=_api()
    conn.execute("INSERT INTO external_identities(provider,issuer,subject,google_subject,user_id,created_at) VALUES('google',?,?,?,?,?)",(identity.issuer,identity.subject,identity.google_subject,user_id,api.now()))


def _email_evidence(conn,user,identity):
    extra=json.loads(user["profile"])
    if user["email"].lower()==identity.email:
        extra.update(email_verified=True,email_verified_address=identity.email,email_verified_via="google")
    elif extra.get("email_verified_via")=="google":
        extra.pop("email_verified",None);extra.pop("email_verified_address",None)
    conn.execute("UPDATE users SET profile=? WHERE id=?",(json.dumps(extra),user["id"]))


def create_google_router():
    router=APIRouter(prefix="/api/auth/google",tags=["optional Google authentication"])

    @router.get("/config")
    def config():
        settings=safe_configuration()
        return {"enabled":False} if settings is None else {"enabled":True,"supabase_url":settings.url,"supabase_anon_key":settings.publishable_key}

    @router.post("/exchange")
    def exchange(body: GoogleExchange,response: Response,request: Request):
        require_configuration()
        identity=verify_google_token(body.access_token)
        api=_api()
        try:
            with api.database(True) as conn:
                mapping=_mapping(conn,identity)
                if mapping:
                    if mapping["disabled"] or mapping["role"]=="admin" or mapping["google_subject"]!=identity.google_subject:
                        raise HTTPException(403,"This identity cannot sign in")
                    row=conn.execute("SELECT * FROM users WHERE id=?",(mapping["user_id"],)).fetchone()
                    _email_evidence(conn,row,identity)
                    api.session(conn,response,row["id"])
                    request.state.user_id=row["id"]
                    api.audit(conn,{"id":row["id"]},"auth.google.signed_in",row["id"])
                    return {"user":api.user_json(conn.execute("SELECT * FROM users WHERE id=?",(row["id"],)).fetchone())}
                # A matching email is not proof of local-account ownership.
                if conn.execute("SELECT id FROM users WHERE email=?",(identity.email,)).fetchone():
                    raise HTTPException(409,"Sign in to the existing local account and explicitly link Google")
                if conn.execute("SELECT id FROM external_identities WHERE provider='google' AND issuer=? AND google_subject=?",(identity.issuer,identity.google_subject)).fetchone():
                    raise HTTPException(409,"This Google identity is already linked")
                if body.profile is None:
                    return {"needs_profile":True,"full_name":identity.full_name,"email":identity.email}
                profile=body.profile
                if profile.role=="guest" and profile.institution_id is None:
                    raise HTTPException(422,"Choose an active institution")
                if profile.institution_id is not None and not conn.execute("SELECT id FROM institutions WHERE id=? AND active=1",(profile.institution_id,)).fetchone():
                    raise HTTPException(422,"Choose an active institution")
                if profile.role=="host" and profile.city not in api.CITIES:
                    raise HTTPException(422,"Choose a supported city")
                invitation=None
                if profile.invitation_token:
                    invitation=conn.execute("SELECT id FROM invitations WHERE token=? AND used_by IS NULL",(hashlib.sha256(profile.invitation_token.encode()).hexdigest(),)).fetchone()
                    if profile.role!="host" or invitation is None: raise HTTPException(409,"Invitation is invalid or already used")
                extra={"privacy_consent_at":api.now(),"privacy_policy_version":"development-2026-12","email_verified":True,"email_verified_address":identity.email,"email_verified_via":"google","google_only":True,"auth_provider":"google"}
                uid=conn.execute("INSERT INTO users(email,password,role,full_name,phone,city,institution_id,status,profile) VALUES(?,?,?,?,?,?,?,?,?)",(identity.email,api.PH.hash(secrets.token_urlsafe(48)),profile.role,profile.full_name,profile.phone,profile.city,profile.institution_id,"pending" if profile.role=="host" else "approved",json.dumps(extra))).lastrowid
                _store_identity(conn,uid,identity)
                if invitation: conn.execute("UPDATE invitations SET used_by=?,used_at=? WHERE id=?",(uid,api.now(),invitation["id"]))
                api.session(conn,response,uid)
                request.state.user_id=uid
                api.audit(conn,{"id":uid},"account.google.created",uid)
                if profile.role=="host":
                    for admin in conn.execute("SELECT id FROM users WHERE role='admin' AND disabled=0"):
                        api.notify(conn,admin[0],"בקשת מארח חדשה","בקשת הצטרפות ממתינה לבדיקה")
                return {"user":api.user_json(conn.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone())}
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Account or identity already exists") from None

    @router.post("/link")
    def link(body: GoogleLink,user=Depends(_current)):
        require_configuration()
        if user["role"]=="admin": raise HTTPException(403,"Administrator accounts cannot be linked here")
        identity=verify_google_token(body.access_token)
        api=_api()
        from argon2.exceptions import VerificationError
        try:
            with api.database(True) as conn:
                row=conn.execute("SELECT * FROM users WHERE id=? AND disabled=0",(user["id"],)).fetchone()
                if row is None: raise HTTPException(401,"Sign in required")
                try: api.PH.verify(row["password"],body.password)
                except VerificationError: raise HTTPException(401,"Password is incorrect") from None
                if identity.email!=row["email"].lower(): raise HTTPException(409,"Verified Google email must match this account")
                mapping=_mapping(conn,identity)
                if mapping and (mapping["user_id"]!=user["id"] or mapping["google_subject"]!=identity.google_subject): raise HTTPException(409,"This identity is already linked")
                if mapping is None: _store_identity(conn,user["id"],identity)
                _email_evidence(conn,row,identity)
                api.audit(conn,user,"auth.google.linked",user["id"])
                return {"linked":True}
        except sqlite3.IntegrityError:
            raise HTTPException(409,"This identity is already linked") from None

    @router.post("/delete")
    def delete_google_account(body: GoogleDelete,response: Response,user=Depends(_current)):
        require_configuration()
        if user["role"]=="admin": raise HTTPException(403,"Administrator accounts cannot self-delete")
        identity=verify_google_token(body.access_token)
        api=_api()
        with api.database(True) as conn:
            age=(datetime.now(timezone.utc)-identity.signed_in_at).total_seconds() if identity.signed_in_at else None
            if age is None or age< -60 or age>300:
                raise HTTPException(401,"Sign in with Google again before deleting your account")
            mapping=_mapping(conn,identity)
            if mapping is None or mapping["user_id"]!=user["id"] or mapping["google_subject"]!=identity.google_subject or mapping["disabled"]:
                raise HTTPException(403,"Google reauthentication must match this account")
            api.delete_account_data(conn,user)
        api.delete_account_files(user)
        response.delete_cookie(api.COOKIE)
        return {"ok":True}

    return router
