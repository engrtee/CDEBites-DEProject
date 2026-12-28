"""
Raw S3 (Parquet) -> Redshift `raw` schema, using COPY.

How it works
  1. Get the Redshift admin password from Secrets Manager (Redshift manages it;
     Terraform set manage_admin_password = true). Nothing is hard-coded.
  2. Create the `raw` schema and one table per entity. Every column is VARCHAR,
     matching the raw Parquet files (all text). Types are cast in dbt staging.
  3. TRUNCATE + COPY each table from its S3 prefix.

Why TRUNCATE + COPY (full reload of the raw layer)?
  - Idempotent: running it twice gives exactly the same result, never duplicates.
  - The raw bucket keeps the full history (incremental files + watermarks), so
    the raw tables can always be rebuilt from it.
  - dbt staging then deduplicates (latest version per primary key).
  Trade-off: reloads all files each run. Fine at this data size; at scale you would
  COPY only new prefixes or use Spectrum external tables.

COPY from Parquet maps columns by POSITION, which is why the extractors enforce a
fixed column order per entity (raw_io.EXPECTED_COLUMNS).
Docs: https://docs.aws.amazon.com/redshift/latest/dg/copy-usage_notes-copy-from-columnar.html

Run:  python -m cdebite.load.redshift_loader
"""

import json
import logging
import sys

import redshift_connector

from cdebite.config.settings import Settings, load_settings
from cdebite.utils.aws import target_session
from cdebite.utils.logger import setup_logging
from cdebite.utils.raw_io import EXPECTED_COLUMNS, METADATA_COLUMNS

logger = logging.getLogger(__name__)

RAW_SCHEMA = "raw_data"

# entity -> S3 prefix inside the raw bucket (written by the extractors)
PREFIXES: dict[str, str] = {
    "users": "supabase/users/",
    "restaurants": "supabase/restaurants/",
    "orders": "supabase/orders/",
    "order_items": "supabase/order_items/",
    "payments": "supabase/payments/",
    "couriers": "supabase/couriers/",
    "app_events": "app_events/",
    "driver_gps_pings": "driver_gps_pings/",
}


def get_connection(settings: Settings):
    """Connect to Redshift with the admin credentials stored in Secrets Manager."""
    if not (settings.redshift_host and settings.redshift_secret_arn and settings.redshift_database):
        raise RuntimeError("REDSHIFT_HOST, REDSHIFT_DATABASE and REDSHIFT_SECRET_ARN must be set")
    sm = target_session(settings).client("secretsmanager")
    secret = json.loads(sm.get_secret_value(SecretId=settings.redshift_secret_arn)["SecretString"])
    return redshift_connector.connect(
        host=settings.redshift_host,
        port=settings.redshift_port,
        database=settings.redshift_database,
        user=secret["username"],
        password=secret["password"],
    )


def create_table_sql(entity: str) -> str:
    cols = EXPECTED_COLUMNS[entity] + METADATA_COLUMNS
    col_defs = ",\n  ".join(f'"{c}" VARCHAR(65535)' for c in cols)
    return f'CREATE TABLE IF NOT EXISTS {RAW_SCHEMA}."{entity}" (\n  {col_defs}\n)'


def copy_sql(entity: str, settings: Settings) -> str:
    s3_path = f"s3://{settings.raw_bucket_name}/{PREFIXES[entity]}"
    return (f'COPY {RAW_SCHEMA}."{entity}" FROM \'{s3_path}\' '
            f"IAM_ROLE '{settings.redshift_iam_role_arn}' FORMAT AS PARQUET")


def prefix_has_files(s3, bucket: str, prefix: str) -> bool:
    resp = s3.list_objects_v2(Bucket=bucket, Prefix=prefix, MaxKeys=1)
    return resp.get("KeyCount", 0) > 0


def run(settings: Settings) -> dict[str, int]:
    if not settings.redshift_iam_role_arn:
        raise RuntimeError("REDSHIFT_IAM_ROLE_ARN must be set (terraform output redshift_role_arn)")
    s3 = target_session(settings).client("s3")
    conn = get_connection(settings)
    conn.autocommit = False
    cur = conn.cursor()
    results = {}
    try:
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")
        for entity in PREFIXES:
            cur.execute(create_table_sql(entity))
            if not prefix_has_files(s3, settings.raw_bucket_name, PREFIXES[entity]):
                logger.warning("%s: no files in raw bucket yet, skipping", entity)
                results[entity] = 0
                continue
            # TRUNCATE commits implicitly in Redshift, so commit before and after COPY.
            conn.commit()
            cur.execute(f'TRUNCATE {RAW_SCHEMA}."{entity}"')
            cur.execute(copy_sql(entity, settings))
            cur.execute(f'SELECT COUNT(*) FROM {RAW_SCHEMA}."{entity}"')
            results[entity] = cur.fetchone()[0]
            conn.commit()
            logger.info("%s: %d rows loaded into %s.%s", entity, results[entity], RAW_SCHEMA, entity)
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
    logger.info("Redshift load finished: %s", results)
    return results


def main() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)
    try:
        run(settings)
        return 0
    except Exception:
        logger.exception("Redshift load failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
