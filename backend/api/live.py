import asyncio
from collections import defaultdict

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from ..database import db
from ..sessions import Context

router = APIRouter(prefix="/api", tags=["live"])
listeners = defaultdict(set)


def notify(code):
    for event in listeners.get(code, ()):
        event.set()


@router.websocket("/live/{code}")
async def live(ws: WebSocket, code: str):
    await ws.accept()
    signal = asyncio.Event()
    try:
        token = await asyncio.wait_for(ws.receive_text(), 10)
        while True:
            with db() as c:
                Context(c, token).event(code)
            listeners[code].add(signal)
            try:
                await asyncio.wait_for(signal.wait(), 25)
            except asyncio.TimeoutError:
                pass
            await ws.send_text("refresh" if signal.is_set() else "ping")
            signal.clear()
    except (HTTPException, asyncio.TimeoutError):
        await ws.close(code=1008)
    except WebSocketDisconnect:
        pass
    finally:
        listeners[code].discard(signal)
        if not listeners[code]:
            del listeners[code]
