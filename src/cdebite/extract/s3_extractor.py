"""
CDE source S3 (App_Events, Driver_gps_pings) -> your raw S3 bucket, as Parquet.

Two accounts, two sessions:
  - READ  with the CDE session  (source bucket)
  - WRITE with the target session (your raw bucket)
A direct S3-to-S3 copy would need ONE identity with access to both buckets,
which we don't have, so each file is downloaded into memory and re-uploaded.

Incremental + late-arriving partitions
  A manifest (_state/s3/<entity>.json) remembers every source key already copied,
  with its ETag (a fingerprint of the file's content). Each run lists the source
  prefix and copies only keys that are NEW or CHANGED. A file that lands late in an
  old partition (e.g. day=01 arriving on day=05) is still picked up, because we
  compare keys, not dates.

Idempotency
  The target key mirrors the source key, so re-copying a file overwrites it
  instead of duplicating it. The manifest is saved after every file.

Run:  python -m cdebite.extract.s3_extractor
"""

import io
import logging
import re
import sys
from datetime import datetime, timezone

import pyarrow.parquet as pq

from cdebite.config.settings import Settings, load_settings
from cdebite.utils.aws import source_session, target_session
from cdebite.utils.logger import setup_logging
from cdebite.utils.raw_io import prepare_for_raw, read_state, write_parquet_to_s3, write_state

logger = logging.getLogger(__name__)

SOURCE_SYSTEM = "cde_s3"
PARTITION_RE = re.compile(r"(year|month|day)=([^/]+)")


def entities(settings: Settings) -> dict[str, str]:
    """entity name -> source prefix (from config, so no paths are hard-coded)."""
    return {
        "app_events": settings.source_app_events_prefix.rstrip("/") + "/",
        "driver_gps_pings": settings.source_gps_pings_prefix.rstrip("/") + "/",
    }


def list_parquet_objects(src_s3, bucket: str, prefix: str):
    """List every .parquet object under a prefix (paginated: S3 returns max 1000 per call)."""
    paginator = src_s3.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            if obj["Key"].endswith(".parquet"):
                yield obj


def copy_entity(src_s3, tgt_s3, settings: Settings, entity: str, prefix: str,
                batch_id: str) -> int:
    manifest_key = f"_state/s3/{entity}.json"
    manifest = read_state(tgt_s3, settings.raw_bucket_name, manifest_key)
    copied = skipped = 0

    for obj in list_parquet_objects(src_s3, settings.source_bucket_name, prefix):
        key, etag = obj["Key"], obj["ETag"]
        if manifest.get(key) == etag:
            skipped += 1
            continue

        body = src_s3.get_object(Bucket=settings.source_bucket_name, Key=key)["Body"].read()
        # integer_object_nulls keeps ints as ints when a column has NULLs
        df = pq.read_table(io.BytesIO(body)).to_pandas(integer_object_nulls=True)

        # Partition values live in the PATH (year=/month=/day=); make sure they are columns.
        for part, value in PARTITION_RE.findall(key):
            if part not in df.columns:
                df[part] = value

        raw = prepare_for_raw(df, entity=entity, source_system=SOURCE_SYSTEM,
                              source_object=f"s3://{settings.source_bucket_name}/{key}",
                              batch_id=batch_id)
        relative = key[len(prefix):]  # keep the year=/month=/day= layout
        target_key = f"{entity}/{relative}"
        write_parquet_to_s3(raw, tgt_s3, settings.raw_bucket_name, target_key)

        manifest[key] = etag
        write_state(tgt_s3, settings.raw_bucket_name, manifest_key, manifest)
        copied += 1

    logger.info("%s: %d files copied, %d already up to date", entity, copied, skipped)
    return copied


def run(settings: Settings) -> dict[str, int]:
    batch_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    src_s3 = source_session(settings).client("s3")
    tgt_s3 = target_session(settings).client("s3")
    results = {e: copy_entity(src_s3, tgt_s3, settings, e, p, batch_id)
               for e, p in entities(settings).items()}
    logger.info("S3 extract finished: %s", results)
    return results


def main() -> int:
    settings = load_settings()
    setup_logging(settings.log_level)
    try:
        run(settings)
        return 0
    except Exception:
        logger.exception("S3 extract failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
