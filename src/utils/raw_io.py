"""
Shared helpers for writing to the raw layer.

Raw-layer rules (decisions logged in DECISIONS.md):
  1. Parquet, written straight from memory to S3 (no local files, no CSV).
  2. Column names normalised to snake_case (brief: "messy column naming").
  3. Every value stored as TEXT. The sources have mixed date formats and
     messy values; casting happens later in dbt staging, where a bad value
     is visible and testable instead of crashing the extract.
  4. Metadata columns added to every row: when, from where, which batch.
  5. A fixed column order per entity (the contract below), because Redshift
     COPY from Parquet maps columns by POSITION.

Docs: https://arrow.apache.org/docs/python/parquet.html
"""

import io
import json
import logging
import re
from datetime import date, datetime, timezone
from decimal import Decimal

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

logger = logging.getLogger(__name__)

METADATA_COLUMNS = ["_source_system", "_source_object", "_extracted_at", "_batch_id"]

# Column contracts, taken from the project brief. Order matters (see rule 5).
EXPECTED_COLUMNS: dict[str, list[str]] = {
    "users": ["user_id", "full_name", "email", "phone_number", "city", "signup_at",
              "account_status", "updated_at"],
    "restaurants": ["restaurant_id", "restaurant_name", "cuisine_type", "city",
                    "street_address", "latitude", "longitude", "avg_prep_time_mins",
                    "is_active", "created_at", "updated_at"],
    "orders": ["order_id", "user_id", "restaurant_id", "courier_id", "promo_code",
               "order_status", "subtotal_amount", "delivery_fee", "discount_amount",
               "total_amount", "placed_at", "preparing_at", "picked_up_at",
               "delivered_at", "cancelled_at", "updated_at"],
    "order_items": ["order_item_id", "order_id", "item_name", "item_category", "quantity",
                    "unit_price", "line_total", "created_at"],
    "payments": ["payment_id", "order_id", "payment_method", "payment_status", "amount",
                 "currency", "provider_txn_ref", "attempt_number", "created_at",
                 "updated_at"],
    "couriers": ["courier_id", "full_name", "phone_number", "city", "vehicle_type",
                 "created_at"],
    "app_events": ["event_id", "session_id", "user_id", "order_id", "restaurant_id",
                   "event_name", "event_timestamp", "ingested_at", "promo_code",
                   "device_platform", "app_version", "city", "event_properties",
                   "year", "month", "day"],
    "driver_gps_pings": ["ping_id", "courier_id", "order_id", "ping_timestamp",
                         "received_at", "latitude", "longitude", "speed_kmh",
                         "heading_deg", "accuracy_m", "courier_status", "battery_pct",
                         "year", "month", "day"],
}


def normalise_column_name(name: str) -> str:
    """'  User ID ' -> 'user_id', 'orderStatus' -> 'order_status'."""
    name = str(name).strip()
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)  # camelCase -> camel_Case
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name)           # spaces, dashes -> _
    return name.strip("_").lower()


def _to_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, default=str)  # nested structs -> JSON text
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, float) and value.is_integer():
        # pandas turns integer columns with NULLs into floats (1 -> 1.0); undo that
        # so IDs stay "1", not "1.0" (which would fail an INT cast in dbt).
        return str(int(value))
    if hasattr(value, "tolist"):  # numpy arrays inside cells
        return json.dumps(value.tolist(), default=str)
    return str(value)


def prepare_for_raw(df: pd.DataFrame, entity: str, source_system: str,
                    source_object: str, batch_id: str) -> pd.DataFrame:
    """Normalise names, enforce the column contract, stringify, add metadata."""
    df = df.copy()
    df.columns = [normalise_column_name(c) for c in df.columns]

    expected = EXPECTED_COLUMNS[entity]
    missing = [c for c in expected if c not in df.columns]
    extra = [c for c in df.columns if c not in expected]
    if missing:
        logger.warning("%s: source is missing columns %s (filled with NULL)", entity, missing)
        for col in missing:
            df[col] = None
    if extra:
        logger.warning("%s: dropping unexpected columns %s", entity, extra)

    df = df[expected]
    for col in expected:
        df[col] = df[col].map(_to_text).astype(object)

    df["_source_system"] = source_system
    df["_source_object"] = source_object
    df["_extracted_at"] = datetime.now(timezone.utc).isoformat()
    df["_batch_id"] = batch_id
    return df


def write_parquet_to_s3(df: pd.DataFrame, s3_client, bucket: str, key: str) -> None:
    """Write a DataFrame as Parquet straight from memory to S3 (all columns as string)."""
    schema = pa.schema([(c, pa.string()) for c in df.columns])
    table = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
    buffer = io.BytesIO()
    pq.write_table(table, buffer, compression="snappy")
    s3_client.put_object(Bucket=bucket, Key=key, Body=buffer.getvalue())
    logger.info("Wrote %d rows to s3://%s/%s", len(df), bucket, key)


def read_state(s3_client, bucket: str, key: str) -> dict:
    """Small JSON state files (watermarks, manifests) live in the raw bucket under _state/."""
    try:
        obj = s3_client.get_object(Bucket=bucket, Key=key)
        return json.loads(obj["Body"].read())
    except s3_client.exceptions.NoSuchKey:
        return {}


def write_state(s3_client, bucket: str, key: str, state: dict) -> None:
    s3_client.put_object(Bucket=bucket, Key=key,
                         Body=json.dumps(state, indent=2, default=str).encode("utf-8"))
