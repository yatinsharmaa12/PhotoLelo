import json

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from ..security import require
from ..services import faces
from ..sessions import Session

router = APIRouter(prefix="/api", tags=["matching"])


@router.post("/events/{code}/match")
async def search(
    code: str, request: Request, split: int, consent: bool = False, s=Session
):
    require(consent and s.event(code)["state"] != "Upcoming")
    data = await request.body()
    require(0 < split < len(data) <= 5000000)
    ids = await run_in_threadpool(faces.search, code, data[:split], data[split:])
    s.sql(
        "delete from hits where sid=? and pid in (select id from photos where code=?)",
        s.sid,
        code,
    )
    s.sql(
        "insert into hits select id,? from photos where code=? and status='approved' and id in (select value from json_each(?)) on conflict do nothing",
        s.sid,
        code,
        json.dumps(ids),
    )
