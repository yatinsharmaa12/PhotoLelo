import time

from fastapi import Depends, Request

from .database import db
from .security import digest, require


class Context:
    def __init__(self, c, token):
        self.c = c
        self.sid = digest(token)
        session = self.one(
            "select uid from sessions where id=? and expires>?", self.sid, time.time()
        )
        require(session, "Session expired. Please sign in again.", 401)
        self.uid = session["uid"]

    def sql(self, query, *args):
        return self.c.execute(query, args)

    def one(self, *args):
        return self.sql(*args).fetchone()

    def event(self, code, admin=False, unlocked=True):
        e = self.one("select * from events where code=? and expires>current_date", code)
        require(e, f"Event not found or expired. Check the code: {code}.", 404)
        self.owner = self.uid is not None and e["owner"] == self.uid
        self.member = self.one(
            "select * from members where code=? and uid=?", code, self.uid
        )
        require(not self.member or not self.member["blocked"], "Membership removed.")
        require(not admin or self.owner)
        if unlocked:
            require(
                self.member
                or self.one(
                    "select 1 from tickets where code=? and sid=?", code, self.sid
                ),
                "Enter the event passcode again.",
            )
        return e

    def visible(self, e, pid=None):
        rows = self.sql(
            """select id,uid,status,downloads,bytes,
          exists(select 1 from hits where pid=photos.id and sid=?) as matched,
          exists(select 1 from stars where pid=photos.id and uid=?) as star
          from photos where code=? and id=coalesce(?,id) order by created desc""",
            self.sid,
            self.uid,
            e["code"],
            pid,
        )
        for p in rows:
            p["matched"], p["star"] = bool(p["matched"]), bool(p["star"])
            uploader = p.pop("uid")
            p["mine"] = self.uid is not None and uploader == self.uid
            if (
                self.owner
                or p["mine"]
                or (
                    e["state"] != "Upcoming"
                    and p["status"] == "approved"
                    and (p["matched"] or (self.member and e["shared"]))
                )
            ):
                yield p


def context(request: Request):
    with db() as c:
        yield Context(
            c, request.headers.get("authorization", "").removeprefix("Bearer ")
        )


Session = Depends(context)
