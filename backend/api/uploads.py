import hashlib
import secrets

from fastapi import APIRouter, Request

from ..schemas import Upload
from ..security import require
from ..sessions import Session

router = APIRouter(prefix="/api", tags=["uploads"])


@router.post("/events/{code}/prepare")
def prepare(code: str, body: Upload, s=Session):
    e = s.event(code)
    require(s.member and e["uploads"] and e["state"] != "Archived")
    pid = secrets.token_hex(16)
    row = s.one(
        """insert into photos(id,code,uid,digest,bytes,status) values(?,?,?,?,?,'processing')
        on conflict(code,digest) do update set created=CURRENT_TIMESTAMP,status='processing' where photos.uid=excluded.uid and photos.status in ('processing','failed') and not exists(select 1 from jobs where pid=photos.id) returning id""",
        pid,
        code,
        s.uid,
        body.checksum,
        body.size,
    )
    if not row:
        return {"duplicate": True}
    return {"upload": "events/" + code + "/upload/" + row["id"]}


@router.post("/events/{code}/upload/{pid}")
async def upload(code: str, pid: str, request: Request, s=Session):
    event = s.event(code)
    require(s.member and event["uploads"] and event["state"] != "Archived")
    row = s.one(
        "select bytes,digest from photos where id=? and code=? and uid=? and status='processing'",
        pid,
        code,
        s.uid,
    )
    require(row)
    require(
        int(request.headers.get("content-length", 0)) == row["bytes"],
        "Incorrect size.",
        400,
    )
    data = await request.body()
    require(
        hashlib.sha256(data).hexdigest() == row["digest"], "Checksum mismatch.", 400
    )
    s.sql(
        """insert or ignore into jobs(pid,data) select id,? from photos
             where id=? and status='processing'""",
        data,
        pid,
    )
    return {"status": "processing"}
