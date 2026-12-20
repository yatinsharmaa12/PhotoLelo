import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DATA = Path(os.getenv("PHOTOLELO_DATA", ".data"))


@contextmanager
def db():
    c = sqlite3.connect(DATA / "album.sqlite", timeout=10, check_same_thread=False)
    c.row_factory = lambda cur, row: dict(zip([x[0] for x in cur.description], row))
    c.execute("pragma foreign_keys=on")
    try:
        with c:
            yield c
    finally:
        c.close()


def setup():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    with db() as c:
        c.execute("pragma journal_mode=wal")
        c.executescript(Path(__file__).with_name("schema.sql").read_text())
