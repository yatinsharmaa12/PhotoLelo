import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager

from botocore.exceptions import ClientError
from starlette.concurrency import run_in_threadpool

from .api.live import notify
from .database import db, setup
from .services import faces, media


def process():
    with db() as c:
        job = c.execute(
            """select j.*,p.code,p.uid,e.owner,e.review,e.uploads,e.state,m.blocked
          from jobs j join photos p on j.pid=p.id join events e on e.code=p.code
          left join members m on m.uid=p.uid and m.code=p.code
          where j.retry<=? order by j.rowid limit 1""",
            (time.time(),),
        ).fetchone()
    if not job:
        return
    code, pid = job["code"], job["pid"]
    face_ids = []
    try:
        if job["blocked"] != 0 or not job["uploads"] or job["state"] == "Archived":
            raise ValueError("Upload disabled")
        face_ids = media.index(code, pid, job["data"])
        state = (
            "pending" if job["review"] and job["uid"] != job["owner"] else "approved"
        )
    except Exception as err:
        reason = (
            err.response["Error"]["Code"]
            if isinstance(err, ClientError)
            else type(err).__name__
        )
        logging.error("Indexing %s failed: %s", pid, reason)
        if job["attempts"] < 2 and not isinstance(err, ValueError):
            with db() as c:
                c.execute(
                    "update jobs set attempts=attempts+1,retry=? where pid=?",
                    (time.time() + 3 ** (job["attempts"] + 1), pid),
                )
            return
        state = "failed"
    with db() as c:
        c.execute("begin immediate")
        current = c.execute(
            """select p.status,m.blocked,e.uploads,e.state
          from photos p join events e on e.code=p.code left join members m
          on m.code=p.code and m.uid=p.uid where p.id=?""",
            (pid,),
        ).fetchone()
        if (
            not current
            or current["blocked"] != 0
            or not current["uploads"]
            or current["state"] == "Archived"
        ):
            state = "failed"
        c.execute(
            "update photos set status=?,faces=? where id=?",
            (state, json.dumps(face_ids), pid),
        )
        c.execute("delete from jobs where pid=?", (pid,))
    if state == "failed":
        media.remove(code, pid, face_ids)
    return [code]


def cleanup():
    with db() as c:
        c.execute("delete from sessions where expires<=?", (time.time(),))
        c.execute(
            "delete from photos where status='processing' and created<datetime('now','-2 days') and not exists(select 1 from jobs where pid=photos.id)"
        )
        for e in c.execute("select code from events where expires<=current_date"):
            code = e["code"]
            faces.drop(code)
            for photo in c.execute("select id from photos where code=?", (code,)):
                media.remove(code, photo["id"], [])
            c.execute("delete from events where code=?", (code,))


async def background(fn, seconds):
    while True:
        try:
            for code in await run_in_threadpool(fn) or []:
                notify(code)
        except Exception:
            logging.exception("Background task failed: %s", fn.__name__)
            await asyncio.sleep(5)
        await asyncio.sleep(seconds)


@asynccontextmanager
async def lifespan(app):
    setup()
    tasks = [asyncio.create_task(background(cleanup, 300))]
    tasks.append(asyncio.create_task(background(process, 0.25)))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
