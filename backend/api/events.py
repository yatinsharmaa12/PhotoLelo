import secrets
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter

from ..schemas import Access, Settings
from ..security import check, password, require
from ..services import faces
from ..sessions import Session

router = APIRouter(prefix="/api", tags=["events"])


@router.post("/events")
def create(body: Settings, s=Session):
    return settings("", body, s)


@router.post("/events/{code}/settings")
def settings(code: str, body: Settings, s=Session):
    require(s.uid)
    old = s.event(code, True) if code else None
    expiry = body.day + timedelta(days=body.retention)
    require(
        expiry > date.today() and body.name.strip(),
        "Enter a name and choose a retention period ending after today.",
        400,
    )
    key = old["pass"] if old else None
    if body.passcode:
        require(len(body.passcode) >= 4, "Use at least 4 passcode characters.", 400)
        key = password(body.passcode)
    values = (
        body.name.strip(),
        body.description,
        body.location,
        body.day.isoformat(),
        expiry.isoformat(),
        body.state,
        key,
        body.uploads,
        body.shared,
        body.review,
    )
    if old:
        s.sql(
            "update events set name=?,description=?,location=?,day=?,expires=?,state=?,pass=?,uploads=?,shared=?,review=? where code=?",
            *values,
            code,
        )
        if key != old["pass"]:
            s.sql("delete from tickets where code=?", code)
    else:
        code = secrets.token_hex(4).upper()
        s.sql(
            "insert into events values(?,?,?,?,?,?,?,?,?,?,?,?)",
            code,
            s.uid,
            *values,
        )
        s.sql("insert into members(code,uid) values(?,?)", code, s.uid)
        faces.create(code)
    return {"code": code}


@router.post("/events/{code}/access")
def access(code: str, body: Access, s=Session):
    e = s.event(code, unlocked=False)
    if (
        not s.member
        and e["pass"]
        and not s.one("select 1 from tickets where code=? and sid=?", code, s.sid)
    ):
        require(check(body.passcode, e["pass"]), "A valid passcode is required.")
    if body.join:
        require(s.uid, "Sign in to join.")
        s.sql(
            "insert into members(code,uid) values(?,?) on conflict do nothing",
            code,
            s.uid,
        )
    s.sql("insert into tickets values(?,?) on conflict do nothing", code, s.sid)


@router.get("/events/{code}")
def album(code: str, s=Session):
    e = s.event(code)
    for key in ("uploads", "shared", "review"):
        e[key] = bool(e[key])
    e["private"] = bool(e.pop("pass"))
    e.pop("owner")
    e.update(
        admin=s.owner,
        member=bool(s.member),
        cloud=True,
        canUpload=bool(s.member and e["uploads"] and e["state"] != "Archived"),
        photos=list(s.visible(e)),
    )
    if s.owner:
        e["members"] = s.sql(
            "select uid,name,blocked from members join users on uid=id where code=? and uid!=?",
            code,
            s.uid,
        ).fetchall()
    return e


@router.post("/events/{code}/membership")
def membership(
    code: str, action: Literal["leave", "remove", "restore"], uid: int = 0, s=Session
):
    s.event(code, action != "leave")
    target = s.uid if action == "leave" else uid
    require(target and (target != s.uid or not s.owner))
    if action == "leave":
        s.sql("delete from members where code=? and uid=?", code, target)
    else:
        s.sql(
            "update members set blocked=? where code=? and uid=?",
            action == "remove",
            code,
            target,
        )
    s.sql(
        "delete from tickets where code=? and sid in (select id from sessions where uid=?)",
        code,
        target,
    )
    s.sql(
        "delete from hits where pid in (select id from photos where code=?) and sid in (select id from sessions where uid=?)",
        code,
        target,
    )
