"""Read-only checks before starting the local server."""

import os

from backend.services.aws import client


def check():
    account = client("sts").get_caller_identity()["Account"]
    if account != os.environ["PHOTOLELO_ACCOUNT"]:
        raise SystemExit("Wrong AWS profile. Choose the PhotoLelo project.")
    client("s3").head_bucket(Bucket=os.environ["BUCKET"], ExpectedBucketOwner=account)
    client("rekognition").list_collections(MaxResults=1)
    print("AWS account, S3 and Rekognition read checks passed.")


if __name__ == "__main__":
    check()
