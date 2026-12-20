import io
import json
import zipfile
from typing import Literal

from fastapi import APIRouter, Response

from ..security import require
from ..services import media, storage
from ..sessions import Session

router = APIRouter(prefix="/api", tags=["photos"])


@router.post("/events/{code}/photo/{pid}")
def moderate(
    code: str,
    pid: str,
    action: Literal["approve", "remove", "report", "star", "unstar"],
    s=Session,
):
    e = s.event(code)
    p = next(s.visible(e, pid), None)
    require(p)
    if action == "remove":
        require(s.owner or p["mine"])
        row = s.one("delete from photos where id=? returning faces", pid)
        if row:
            media.remove(code, pid, json.loads(row["faces"] or "[]"))
    elif action in ("star", "unstar"):
        require(s.member)
        s.sql(
            "insert into stars values(?,?) on conflict do nothing"
            if action == "star"
            else "delete from stars where pid=? and uid=?",
            pid,
            s.uid,
        )
    else:
        require(
            (action == "report" or s.owner)
            and p["status"] not in ("processing", "failed")
        )
        s.sql(
            "update photos set status=? where id=?",
            "reported" if action == "report" else "approved",
            pid,
        )
        if action == "report":
            s.sql("delete from hits where pid=? and sid=?", pid, s.sid)


@router.get("/events/{code}/photo/{pid}")
def photo(code: str, pid: str, original: bool = False, s=Session):
    e = s.event(code)
    p = next(s.visible(e, pid), None)
    require(p and p["status"] not in ("processing", "failed"))
    if original:
        require(e["state"] != "Upcoming")
        data = storage.read(code, pid)
        s.sql("update photos set downloads=downloads+1 where id=?", pid)
        return Response(
            data,
            media_type="image/png" if data.startswith(b"\x89PNG") else "image/jpeg",
        )
    return {"url": storage.url(code, pid)}


@router.post("/events/{code}/zip")
def archive(code: str, ids: list[str], s=Session):
    e = s.event(code)
    allowed = {
        p["id"]: p["bytes"]
        for p in s.visible(e)
        if p["status"] not in ("processing", "failed")
    }
    require(e["state"] != "Upcoming" and ids and set(ids) <= allowed.keys())
    require(
        sum(allowed[i] for i in set(ids)) <= 100 * 1024**2,
        "Download fewer photos (100 MB per ZIP).",
        400,
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for pid in set(ids):
            data = storage.read(code, pid)
            z.writestr(
                f"{code}-{pid}." + ("png" if data.startswith(b"\x89") else "jpg"), data
            )
            s.sql("update photos set downloads=downloads+1 where id=?", pid)
    return Response(buf.getvalue(), media_type="application/zip")
