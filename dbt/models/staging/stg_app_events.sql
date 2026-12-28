-- One row per app event. Duplicate deliveries of the same event_id are removed.
with cleaned as (
    select
        {{ clean_text('event_id') }}                    as event_id,
        {{ clean_text('session_id') }}                  as session_id,
        {{ safe_int('user_id') }}                       as user_id,
        {{ safe_int('order_id') }}                      as order_id,
        {{ safe_int('restaurant_id') }}                 as restaurant_id,
        lower({{ clean_text('event_name') }})          as event_name,
        {{ safe_timestamp('event_timestamp') }}        as event_at,
        {{ safe_timestamp('ingested_at') }}            as ingested_at,
        upper({{ clean_text('promo_code') }})          as promo_code,
        lower({{ clean_text('device_platform') }})     as device_platform,
        {{ clean_text('app_version') }}                as app_version,
        initcap({{ clean_text('city') }})              as city,
        event_properties,                                 -- JSON text, parse in marts if needed
        _extracted_at
    from {{ source('raw_data', 'app_events') }}
),

deduplicated as (
    select *, row_number() over (partition by event_id order by ingested_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where event_id is not null
)

select event_id, session_id, user_id, order_id, restaurant_id, event_name, event_at, ingested_at,
       promo_code, device_platform, app_version, city, event_properties,
       -- late-arriving events: how long after they happened did we receive them?
       {{ minutes_between('event_at', 'ingested_at') }} as ingestion_delay_mins
from deduplicated
where rn = 1
