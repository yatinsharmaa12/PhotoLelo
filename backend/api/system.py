import io

import qrcode
from fastapi import APIRouter, Response

from ..database import db
from ..security import require

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health():
    with db() as c:
        c.execute("select 1")
    return {
        "database": "ok",
        "queueConfigured": True,
        "worker": "local",
        "storage": "S3",
        "faces": "Rekognition",
    }


@router.get("/qr")
def qr(link: str):
    require(len(link) <= 512)
    buf = io.BytesIO()
    qrcode.make(link).save(buf)
    return Response(buf.getvalue(), media_type="image/png")
