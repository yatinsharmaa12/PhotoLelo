import os

from .aws import client


def put(code, pid, raw, mime, thumbnail):
    bucket = os.environ["BUCKET"]
    key = f"media/{code}/{pid}"
    s3 = client("s3")
    s3.put_object(Bucket=bucket, Key=key, Body=raw, ContentType=mime)
    s3.put_object(
        Bucket=bucket, Key=key + ".jpg", Body=thumbnail, ContentType="image/jpeg"
    )


def url(code, pid):
    return client("s3").generate_presigned_url(
        "get_object",
        Params={"Bucket": os.environ["BUCKET"], "Key": f"media/{code}/{pid}.jpg"},
        ExpiresIn=300,
    )


def read(code, pid):
    return (
        client("s3")
        .get_object(Bucket=os.environ["BUCKET"], Key=f"media/{code}/{pid}")["Body"]
        .read()
    )


def remove(code, pid):
    for suffix in ("", ".jpg"):
        client("s3").delete_object(
            Bucket=os.environ["BUCKET"], Key=f"media/{code}/{pid}{suffix}"
        )
