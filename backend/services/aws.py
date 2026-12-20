import os
from functools import lru_cache

import boto3
from botocore.config import Config


@lru_cache
def client(service):
    if service == "s3":
        return boto3.client(
            service,
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
            endpoint_url=f"https://s3.{os.environ['AWS_DEFAULT_REGION']}.amazonaws.com",
        )
    return boto3.client(service)
