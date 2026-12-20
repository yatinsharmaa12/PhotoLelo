"""Optional real AWS round trip with two consented photos. Never prints credentials."""

import io
import secrets
import sys
from pathlib import Path

from PIL import Image, ImageOps

from backend.services import aws, faces, media, storage

if len(sys.argv) != 3:
    raise SystemExit('Usage: bash run.sh check "group.jpg" "selfie.jpg"')
photo, selfie = map(Path, sys.argv[1:])
if photo.stat().st_size > 25 * 1024**2:
    raise SystemExit("Choose a JPEG or PNG up to 25 MB.")
with Image.open(selfie, formats=["JPEG", "PNG"]) as source:
    frame = ImageOps.exif_transpose(source).convert("RGB")
    frame.thumbnail((1600, 1600))
    buf = io.BytesIO()
    frame.save(buf, "JPEG", quality=90)
code = "check-" + secrets.token_hex(10)
pid = secrets.token_hex(16)
print("Temporary collection:", faces.collection(code), "S3 prefix: media/" + code + "/")
faces.create(code)
try:
    ids = media.index(code, pid, photo.read_bytes())
    if not ids:
        raise SystemExit("No faces indexed. Use a sharper photo with larger faces.")
    if storage.read(code, pid) != photo.read_bytes():
        raise SystemExit("S3 round trip failed")
    result = aws.client("rekognition").search_faces_by_image(
        CollectionId=faces.collection(code),
        Image={"Bytes": buf.getvalue()},
        FaceMatchThreshold=98,
    )
    matches = [
        x for x in result["FaceMatches"] if x["Face"].get("ExternalImageId") == pid
    ]
    print("Indexed faces:", len(ids))
    if not matches:
        raise SystemExit(
            "No match at 98%. Try a clearer photo of the same consenting person."
        )
    print("S3 and Rekognition passed. Similarity: %.2f%%" % matches[0]["Similarity"])
finally:
    try:
        media.remove(code, pid, [])
    finally:
        faces.drop(code)
