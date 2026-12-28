"""
Central configuration. The ONLY place in the project that reads environment variables.

- Locally: values come from the .env file (loaded once by python-dotenv).
- In Docker/Airflow: values come from real environment variables. python-dotenv's
  default override=False means real environment variables always win.

Docs: https://github.com/theskumar/python-dotenv
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()  # finds .env by walking up from the current directory; override=False


class ConfigError(RuntimeError):
    """Raised at startup when a required setting is missing."""


def _required(name: str) -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        raise ConfigError(f"Missing required environment variable: {name}")
    return value.strip()


def _optional(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


@dataclass(frozen=True)
class Settings:
    # Runtime
    environment: str
    log_level: str

    # Source account (CDE) - read only
    # Profile is optional: empty in Docker, where credentials come from env vars instead.
    source_aws_profile: str | None
    source_aws_region: str
    source_bucket_name: str
    source_app_events_prefix: str
    source_gps_pings_prefix: str

    # Supabase credentials live in CDE's SSM Parameter Store as ONE parameter
    # (JSON or a postgres:// connection string). We only store its NAME.
    ssm_supabase_credentials_param: str
    supabase_schema: str

    # Target account (yours) - the pipeline user writes here
    target_aws_profile: str | None
    target_aws_region: str
    raw_bucket_name: str

    # Redshift (used by the loader / dbt)
    redshift_host: str | None
    redshift_port: int
    redshift_database: str | None
    redshift_secret_arn: str | None
    redshift_iam_role_arn: str | None


def load_settings() -> Settings:
    return Settings(
        environment=_optional("ENVIRONMENT", "local"),
        log_level=_optional("LOG_LEVEL", "INFO"),
        source_aws_profile=_optional("SOURCE_AWS_PROFILE"),
        source_aws_region=_optional("SOURCE_AWS_REGION", "eu-central-1"),
        source_bucket_name=_required("SOURCE_BUCKET_NAME"),
        source_app_events_prefix=_required("SOURCE_APP_EVENTS_PREFIX"),
        source_gps_pings_prefix=_required("SOURCE_GPS_PINGS_PREFIX"),
        ssm_supabase_credentials_param=_required("SSM_SUPABASE_CREDENTIALS_PARAM"),
        supabase_schema=_optional("SUPABASE_SCHEMA", "cde_capstone_project"),
        target_aws_profile=_optional("TARGET_AWS_PROFILE"),
        target_aws_region=_optional("TARGET_AWS_REGION", "eu-central-1"),
        raw_bucket_name=_required("RAW_BUCKET_NAME"),
        redshift_host=_optional("REDSHIFT_HOST"),
        redshift_port=int(_optional("REDSHIFT_PORT", "5439")),
        redshift_database=_optional("REDSHIFT_DATABASE"),
        redshift_secret_arn=_optional("REDSHIFT_SECRET_ARN"),
        redshift_iam_role_arn=_optional("REDSHIFT_IAM_ROLE_ARN"),
    )
