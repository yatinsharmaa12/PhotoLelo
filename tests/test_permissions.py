import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import database, main, middleware
from backend.services import faces, media


class AlbumAccess(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(database, "DATA", Path(directory)))
        self.enterContext(patch.dict(middleware.attempts, clear=True))
        self.enterContext(patch.object(faces, "create"))
        self.api = self.enterContext(TestClient(main.app))
        self.owner = self.account("owner")
        self.member = self.account("member")
        self.event = {
            "name": "Winter party",
            "day": str(date.today()),
            "passcode": "1234",
            "review": True,
        }
        self.code = self.api.post(
            "/api/events", headers=self.owner, json=self.event
        ).json()["code"]
        self.base = "/api/events/" + self.code
        self.api.post(
            self.base + "/access",
            headers=self.member,
            json={"passcode": "1234", "join": True},
        ).raise_for_status()

    def account(self, name):
        data = {
            "mode": "signup",
            "email": name + "@example.org",
            "name": name,
            "password": "test1234",
        }
        return {
            "Authorization": "Bearer "
            + self.api.post("/api/auth", json=data).json()["token"]
        }

    def test_blocked_member_cannot_read_or_upload(self):
        uid = self.api.get(self.base, headers=self.owner).json()["members"][0]["uid"]
        self.api.post(
            self.base + "/membership?action=remove&uid=" + str(uid),
            headers=self.owner,
            json={},
        ).raise_for_status()
        self.assertEqual(self.api.get(self.base, headers=self.member).status_code, 403)
        response = self.api.post(
            self.base + "/prepare",
            headers=self.member,
            json={"size": 4, "checksum": "0" * 64},
        )
        self.assertEqual(response.status_code, 403)

    def test_other_event_cannot_leak_through_search(self):
        guest = {
            "Authorization": "Bearer "
            + self.api.post("/api/auth", json={"mode": "guest"}).json()["token"]
        }
        self.api.post(
            self.base + "/access", headers=guest, json={"passcode": "1234"}
        ).raise_for_status()
        other = self.api.post(
            "/api/events", headers=self.owner, json=self.event
        ).json()["code"]
        with database.db() as db:
            for pid, code, status in [
                ("cross", other, "approved"),
                ("review", self.code, "pending"),
                ("mine", self.code, "approved"),
            ]:
                db.execute(
                    "insert into photos(id,code,status) values(?,?,?)",
                    (pid, code, status),
                )
        with patch.object(faces, "search", return_value=["cross", "review", "mine"]):
            self.api.post(
                self.base + "/match?split=1&consent=true", content=b"ab", headers=guest
            ).raise_for_status()
        photos = self.api.get(self.base, headers=guest).json()["photos"]
        self.assertEqual([p["id"] for p in photos], ["mine"])
        for pid in ("review", "cross"):
            path = self.base + "/photo/" + pid
            self.assertEqual(
                self.api.get(path + "?original=true", headers=guest).status_code, 403
            )
            self.assertEqual(
                self.api.post(
                    path + "?action=remove", headers=guest, json={}
                ).status_code,
                403,
            )
            self.assertEqual(
                self.api.post(
                    self.base + "/zip", headers=guest, json=[pid]
                ).status_code,
                403,
            )
        self.assertEqual(
            self.api.post(
                self.base + "/zip", headers=guest, json=["cross"]
            ).status_code,
            403,
        )
        self.api.post(
            self.base + "/settings",
            headers=self.owner,
            json={**self.event, "passcode": "5678"},
        ).raise_for_status()
        self.assertEqual(self.api.get(self.base, headers=guest).status_code, 403)

    def test_reject_corrupt_image_before_storage(self):
        with patch.object(media, "storage") as storage:
            with self.assertRaises(ValueError):
                media.index(self.code, "invalid", b"corrupt")
            storage.put.assert_not_called()

    def test_revoked_session(self):
        self.api.post("/api/logout", headers=self.owner, json={}).raise_for_status()
        self.assertEqual(self.api.get(self.base, headers=self.owner).status_code, 401)

    def test_correct_event_code_grants_only_authorized_access(self):
        guest = {
            "Authorization": "Bearer "
            + self.api.post("/api/auth", json={"mode": "guest"}).json()["token"]
        }
        wrong_code = "DEADBEEF" if self.code != "DEADBEEF" else "A1B2C3D4"
        wrong = self.api.post(
            "/api/events/" + wrong_code + "/access",
            headers=guest,
            json={"passcode": "1234"},
        )
        self.assertEqual(wrong.status_code, 404)
        self.assertIn(wrong_code, wrong.json()["detail"])
        self.assertEqual(wrong.headers["Cache-Control"], "private, no-store")

        self.assertEqual(self.api.get(self.base, headers=guest).status_code, 403)
        self.assertEqual(
            self.api.post(
                self.base + "/access", headers=guest, json={"passcode": "wrong"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.api.post(
                self.base + "/access",
                headers=guest,
                json={"passcode": "1234", "join": True},
            ).status_code,
            403,
        )
        self.api.post(
            self.base + "/access", headers=guest, json={"passcode": "1234"}
        ).raise_for_status()
        album = self.api.get(self.base, headers=guest)
        album.raise_for_status()
        self.assertEqual(album.json()["code"], self.code)
        self.assertEqual(album.json()["state"], "Live")
        self.assertFalse(album.json()["member"])
        self.assertFalse(album.json()["canUpload"])

        member = self.account("new-member")
        self.api.post(
            self.base + "/access",
            headers=member,
            json={"passcode": "1234", "join": True},
        ).raise_for_status()
        joined = self.api.get(self.base, headers=member)
        joined.raise_for_status()
        self.assertTrue(joined.json()["member"])

    def test_frontend_document_revalidates(self):
        for path in ("/", "/index.html"):
            response = self.api.get(path)
            response.raise_for_status()
            self.assertEqual(response.headers["Cache-Control"], "no-cache")
            cached = self.api.get(
                path, headers={"If-None-Match": response.headers["ETag"]}
            )
            self.assertEqual(cached.status_code, 304)
            self.assertEqual(cached.headers["Cache-Control"], "no-cache")
