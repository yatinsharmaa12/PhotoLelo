"""Integration test using real local API, SQLite, worker and AWS SDK stubs."""

import hashlib
import io
import os
import tempfile
import time
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

import boto3
from botocore.stub import ANY, Stubber
from fastapi.testclient import TestClient
from PIL import Image

from backend import database, main
from backend.services import aws


def run_flow():
    aws.client.cache_clear()
    bucket = "photolelo-test-bucket"
    session = boto3.Session(
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
        region_name="ap-southeast-2",
    )
    clients = {name: session.client(name) for name in ("rekognition", "s3")}
    raw = io.BytesIO()
    Image.new("RGB", (700, 550), "white").save(raw, "JPEG")
    data = raw.getvalue()
    with (
        tempfile.TemporaryDirectory() as directory,
        patch.object(database, "DATA", Path(directory)),
        patch.dict(
            os.environ,
            AWS_DEFAULT_REGION="ap-southeast-2",
            BUCKET=bucket,
            PREFIX="demo",
        ),
        patch.object(aws.boto3, "client", lambda name, **kwargs: clients[name]),
        Stubber(clients["rekognition"]) as rek,
        Stubber(clients["s3"]) as s3,
        TestClient(main.app) as api,
    ):

        def post(path, token="", status=200, **kw):
            response = api.post(
                "/api/" + path, headers={"Authorization": "Bearer " + token}, **kw
            )
            assert response.status_code == status, (
                path,
                response.status_code,
                response.text[:300],
            )
            if status == 200:
                return response.json()

        assert api.get("/").status_code == 200
        qr = api.get("/api/qr", params={"link": "http://localhost:8000/?join=1234ABCD"})
        assert Image.open(io.BytesIO(qr.content)).format == "PNG"
        assert api.get("/api/health").json()["database"] == "ok"
        owner = post(
            "auth",
            json=dict(
                mode="signup",
                name="Host",
                email="host@example.org",
                password="Winter12",
            ),
        )["token"]
        guest = post("auth", json=dict(mode="guest"))["token"]
        auth = {"Authorization": "Bearer " + guest}
        rek.add_response(
            "create_collection", {"StatusCode": 200}, {"CollectionId": ANY}
        )
        code = post(
            "events",
            owner,
            json=dict(name="Winter wedding", day=str(date.today()), passcode="1234"),
        )["code"]
        path = "events/" + code
        collection = "demo-" + code
        post(path + "/access", guest, 403, json={"passcode": "0000"})
        post(path + "/access", guest, json={"passcode": "1234"})
        body = dict(size=len(data), checksum=hashlib.sha256(data).hexdigest())
        post(path + "/prepare", guest, 403, json=body)
        upload = post(path + "/prepare", owner, json=body)["upload"]
        pid = upload.split("/")[-1]
        photo = "/api/" + path + "/photo/" + pid
        post(upload, owner, 400, content=b"x" * len(data))
        prefix = "media/" + code + "/" + pid
        for ext in ("", ".jpg"):
            s3.add_response(
                "put_object",
                {},
                dict(
                    Bucket=bucket, Key=prefix + ext, Body=ANY, ContentType="image/jpeg"
                ),
            )
        face = "12345678-1234-1234-1234-123456789012"
        rek.add_response(
            "index_faces",
            {"FaceRecords": [{"Face": {"FaceId": face}}]},
            dict(
                CollectionId=collection,
                Image={"Bytes": ANY},
                ExternalImageId=pid,
                QualityFilter="AUTO",
            ),
        )
        post(upload, owner, content=data)
        for _ in range(60):
            photos = api.get(
                "/api/" + path, headers={"Authorization": "Bearer " + owner}
            ).json()["photos"]
            if photos[0]["status"] != "processing":
                break
            time.sleep(0.05)
        assert photos[0]["status"] == "approved", photos
        assert post(path + "/prepare", owner, json=body)["duplicate"]
        assert api.get(photo, headers=auth).status_code == 403
        assert api.get("/api/" + path, headers=auth).json()["photos"] == []
        post(path + "/match?split=1", guest, 403, content=b"ab")
        for i, angle in enumerate((0, 22)):
            rek.add_response(
                "detect_faces",
                {"FaceDetails": [{"Pose": {"Roll": float(angle)}}]},
                {"Image": {"Bytes": b"ab"[i : i + 1]}},
            )
        rek.add_response("compare_faces", {"FaceMatches": [{"Similarity": 99.8}]})
        rek.add_response(
            "search_faces_by_image",
            {"FaceMatches": [{"Face": {"ExternalImageId": pid}}]},
            dict(
                CollectionId=collection,
                Image={"Bytes": b"a"},
                FaceMatchThreshold=98,
                MaxFaces=4096,
            ),
        )
        post(path + "/match?split=1&consent=true", guest, content=b"ab")
        assert api.get("/api/" + path, headers=auth).json()["photos"][0]["matched"]
        assert prefix + ".jpg" in api.get(photo, headers=auth).json()["url"]
        for _ in range(2):
            s3.add_response(
                "get_object",
                {"Body": io.BytesIO(data)},
                dict(Bucket=bucket, Key=prefix),
            )
        assert api.get(photo + "?original=true", headers=auth).content == data
        archive = api.post("/api/" + path + "/zip", headers=auth, json=[pid])
        assert zipfile.ZipFile(io.BytesIO(archive.content)).testzip() is None
        rek.add_response(
            "delete_faces", {}, dict(CollectionId=collection, FaceIds=[face])
        )
        for ext in ("", ".jpg"):
            s3.add_response("delete_object", {}, dict(Bucket=bucket, Key=prefix + ext))
        post(path + "/photo/" + pid + "?action=remove", owner, json={})
        assert api.get(photo, headers=auth).status_code == 403
        rek.assert_no_pending_responses()
        s3.assert_no_pending_responses()
        print(
            "PASS: guest isolation, passcode, upload, checksum, queue, indexing, matching, download, ZIP and deletion"
        )


class FlowTest(unittest.TestCase):
    def test_album(self):
        self.addCleanup(aws.client.cache_clear)
        run_flow()


if __name__ == "__main__":
    unittest.main()
