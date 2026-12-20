import re
import secrets
import sqlite3
import time

from fastapi import APIRouter, HTTPException

from ..database import db
from ..schemas import Credentials
from ..security import check, digest, password, require
from ..sessions import Session

router = APIRouter(prefix="/api", tags=["auth"])


@router.post("/auth")
def auth(body: Credentials):
    email = body.email.lower().strip()
    uid = None
    with db() as c:
        if body.mode != "guest":
            require(
                re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
                and len(email) <= 254
                and len(body.password) >= 8,
                "Use a valid email and at least 8 password characters.",
                400,
            )
            if body.mode == "signup":
                require(0 < len(body.name.strip()) <= 60, "Enter your name.", 400)
                try:
                    uid = c.execute(
                        "insert into users(email,name,password) values(?,?,?) returning id",
                        (email, body.name.strip(), password(body.password)),
                    ).fetchone()["id"]
                except sqlite3.IntegrityError:
                    raise HTTPException(
                        409, "Email already registered. Sign in instead."
                    )
            else:
                user = c.execute(
                    "select * from users where email=?", (email,)
                ).fetchone()
                require(
                    user and check(body.password, user["password"]),
                    "Incorrect email or password.",
                )
                uid = user["id"]
        token = secrets.token_urlsafe(32)
        c.execute(
            "insert into sessions values(?,?,?)",
            (digest(token), uid, time.time() + (2592000 if uid else 3600)),
        )
        return {"token": token}


@router.get("/me")
def me(s=Session):
    if not s.uid:
        return {}
    user = s.one("select name,email from users where id=?", s.uid)
    user["events"] = s.sql(
        """select code,name,day,state,location,owner=uid as admin from events join members using(code)
          where uid=? and not blocked and expires>current_date order by day desc""",
        s.uid,
    ).fetchall()
    for event in user["events"]:
        event["admin"] = bool(event["admin"])
    return user


@router.post("/logout")
def logout(s=Session):
    s.sql("delete from sessions where id=?", s.sid)
