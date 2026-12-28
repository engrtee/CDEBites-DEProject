-- One row per GPS ping. Duplicate pings (same ping_id) are removed.
with cleaned as (
    select
        {{ clean_text('ping_id') }}                     as ping_id,
        {{ safe_int('courier_id') }}                    as courier_id,
        {{ safe_int('order_id') }}                      as order_id,
        {{ safe_timestamp('ping_timestamp') }}          as pinged_at,
        {{ safe_timestamp('received_at') }}             as received_at,
        {{ safe_numeric('latitude') }}                  as latitude,
        {{ safe_numeric('longitude') }}                 as longitude,
        {{ safe_numeric('speed_kmh') }}                 as speed_kmh,
        {{ safe_numeric('heading_deg') }}               as heading_deg,
        {{ safe_numeric('accuracy_m') }}                as accuracy_m,
        lower({{ clean_text('courier_status') }})      as courier_status,
        {{ safe_numeric('battery_pct') }}               as battery_pct,
        _extracted_at
    from {{ source('raw_data', 'driver_gps_pings') }}
),

deduplicated as (
    select *, row_number() over (partition by ping_id order by received_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where ping_id is not null
)

select ping_id, courier_id, order_id, pinged_at, received_at, latitude, longitude,
       speed_kmh, heading_deg, accuracy_m, courier_status, battery_pct
from deduplicated
where rn = 1
