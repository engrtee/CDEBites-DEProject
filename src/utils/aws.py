"""
AWS sessions. The pipeline talks to TWO accounts, so it uses TWO sessions:
  - source session: CDE account (read S3 + SSM)
  - target session: your account (write the raw bucket)

profile_name=None lets boto3 use its normal credential chain (env vars, then
config files, then roles), which is what happens inside Docker.
Docs: https://boto3.amazonaws.com/v1/documentation/api/latest/guide/credentials.html
"""

import boto3

from cdebite.config.settings import Settings


def source_session(settings: Settings) -> boto3.Session:
    return boto3.Session(
        profile_name=settings.source_aws_profile,
        region_name=settings.source_aws_region,
    )


def target_session(settings: Settings) -> boto3.Session:
    return boto3.Session(
        profile_name=settings.target_aws_profile,
        region_name=settings.target_aws_region,
    )
