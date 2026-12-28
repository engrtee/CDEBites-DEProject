"""
Supabase (Postgres) -> raw S3 bucket, as Parquet.

How it works
  1. Read the Supabase credentials (one SSM parameter: JSON or a postgres:// URL)
     from CDE's SSM Parameter Store (source session), decrypted.
  2. For each table:
       - INCREMENTAL tables (have updated_at): pull only rows changed since the last
         saved watermark. First run = full pull.
       - FULL tables (no updated_at: order_items, couriers): pull everything each run.
  3. Write Parquet to the raw bucket (target session), then save the new watermark.

Idempotency
  - The watermark is saved ONLY after the file is written. If a run fails midway,
    the next run starts from the same watermark and writes to the same file name
    (overwrite), so a rerun never creates duplicates.
  - Rows that change again later are re-extracted on purpose; dbt staging keeps the
    latest version of each primary key.

Run:  python -m cdebite.extract.supabase_extractor
"""

import json
import logging
import sys
from datetime import datetime, timezone
import os

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

from cdebite.config.settings import Settings, load_settings
from cdebite.utils.aws import source_session, target_session
from cdebite.utils.logger import setup_logging
from cdebite.utils.raw_io import prepare_for_raw, read_state, write_parquet_to_s3, write_state

logger = logging.getLogger(__name__)

SOURCE_SYSTEM = "supabase"

# table -> column used as the incremental watermark (None = full load every run)
TABLES: dict[str, str | None] = {
    "users": "updated_at",
    "restaurants": "updated_at",
    "orders": "updated_at",
    "payments": "updated_at",
    "order_items": None,  # no updated_at in the source
    "couriers": None,     # no updated_at in the source
}


# Possible key names inside the JSON secret -> the field SQLAlchemy needs.
KEY_ALIASES = {
    "host": ["host", "hostname", "db_host", "server"],
    "port": ["port", "db_port"],
    "database": ["database_name", "dbname", "db_name", "db", "databasename"],
    "username": ["username", "user", "db_user", "usr"],
    "password": ["password", "pass", "pwd", "db_password"],
}


def parse_credentials(raw_value: str) -> dict:
    """Turn the SSM value into host/port/database/username/password.

    Supports the two common formats:
      - JSON:  {"host": "...", "port": 5432, "dbname": "...", "user": "...", "password": "..."}
      - URL:   postgresql://user:password@host:port/database
    Never logs the values; only the KEY names when something is missing.
    """
    raw_value = raw_value.strip()
    if raw_value.startswith(("postgres://", "postgresql://")):
        url = make_url(raw_value)
        return {"host": url.host, "port": url.port or 5432, "database": url.database,
                "username": url.username, "password": url.password}

    data = json.loads(raw_value)
    lowered = {str(k).lower().replace("-", "_"): v for k, v in data.items()}
    creds = {}
    for field, aliases in KEY_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                creds[field] = lowered[alias]
                break
    creds.setdefault("port", os.getenv("SUPABASE_PORT", "5432"))
    missing = [f for f in KEY_ALIASES if f not in creds]
    if missing:
        raise RuntimeError(f"Could not find {missing} in the SSM secret. "
                           f"Keys present: {sorted(lowered.keys())}")
    return creds


def get_supabase_url(settings: Settings) -> URL:
    """Fetch the credentials parameter from CDE's SSM (decrypted) and build a connection URL."""
    ssm = source_session(settings).client("ssm")
    response = ssm.get_parameter(Name=settings.ssm_supabase_credentials_param,
                                 WithDecryption=True)
    creds = parse_credentials(response["Parameter"]["Value"])
    return URL.create(
        drivername="postgresql+psycopg2",
        host=creds["host"],
        port=int(creds["port"]),
        database=creds["database"],
        username=creds["username"],
        password=creds["password"],
        query={"sslmode": "require"},  # Supabase requires SSL
    )


def extract_table(engine, s3, settings: Settings, table: str,
                  cursor_column: str | None, batch_id: str, run_date: str) -> int:
    schema = settings.supabase_schema
    state_key = f"_state/supabase/{table}.json"
    state = read_state(s3, settings.raw_bucket_name, state_key)
    watermark = state.get("watermark") if cursor_column else None

    if cursor_column and watermark:
        query = text(f'SELECT * FROM "{schema}"."{table}" '
                     f'WHERE "{cursor_column}" > :watermark ORDER BY "{cursor_column}"')
        params = {"watermark": watermark}
        file_tag = "since_" + watermark.replace(":", "").replace("+", "").replace(" ", "T")
    else:
        query = text(f'SELECT * FROM "{schema}"."{table}"')
        params = {}
        file_tag = "full" if cursor_column is None else "initial"

    # numpy_nullable keeps integer columns as integers even when they contain NULLs
    df = pd.read_sql(query, engine, params=params, dtype_backend="numpy_nullable")
    logger.info("%s: %d rows read (mode=%s, watermark=%s)",
                table, len(df), "incremental" if cursor_column else "full", watermark)

    if df.empty:
        return 0

    # Compute the next watermark from the ORIGINAL values, before they become text.
    new_watermark = None
    if cursor_column and cursor_column in df.columns:
        new_watermark = pd.to_datetime(df[cursor_column], utc=True, errors="coerce").max()

    raw = prepare_for_raw(df, entity=table, source_system=SOURCE_SYSTEM,
                          source_object=f"{schema}.{table}", batch_id=batch_id)
    key = f"supabase/{table}/extract_date={run_date}/{table}__{file_tag}.parquet"
    write_parquet_to_s3(raw, s3, settings.raw_bucket_name, key)

    # Save the watermark only AFTER the write succeeded.
    if new_watermark is not None and not pd.isna(new_watermark):
        write_state(s3, settings.raw_bucket_name, state_key,
                    {"watermark": new_watermark.isoformat(), "last_batch_id": batch_id})
    return len(raw)


def run(settings: Settings) -> dict[str, int]:
    now = datetime.now(timezone.utc)
    batch_id = now.strftime("%Y%m%dT%H%M%SZ")
    run_date = now.strftime("%Y-%m-%d")

    engine = create_engine(get_supabase_url(settings), pool_pre_ping=True)
    s3 = target_session(settings).client("s3")

    results = {}
    for table, cursor_column in TABLES.items():
        results[table] = extract_table(engine, s3, settings, table, cursor_column,
                                       batch_id, run_date)
    engine.dispose()
    logger.info("Supabase extract finished: %s", results)
    return results


def main() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)
    try:
        run(settings)
        return 0
    except Exception:
        logger.exception("Supabase extract failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
