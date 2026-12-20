from pathlib import Path

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api import auth, events, live, matching, photos, system, uploads
from .middleware import limits, unavailable
from .worker import lifespan

app = FastAPI(title="PhotoLelo", lifespan=lifespan)
app.middleware("http")(limits)
for error in (ClientError, BotoCoreError):
    app.add_exception_handler(error, unavailable)
for module in (auth, events, uploads, photos, matching, live, system):
    app.include_router(module.router)
app.mount(
    "/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "out", html=True)
)
