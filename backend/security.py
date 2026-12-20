import hashlib
import secrets

from fastapi import HTTPException


def require(ok, msg="Access denied.", status=403):
    if not ok:
        raise HTTPException(status, msg)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password(value, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + hashlib.scrypt(value.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()
    )


def check(value, stored):
    return secrets.compare_digest(stored, password(value, stored[:32]))
