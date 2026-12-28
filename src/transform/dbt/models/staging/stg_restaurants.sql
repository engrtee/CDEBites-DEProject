-- One row per restaurant (latest version).
with cleaned as (
    select
        {{ safe_int('restaurant_id') }}                 as restaurant_id,
        {{ clean_text('restaurant_name') }}             as restaurant_name,
        initcap({{ clean_text('cuisine_type') }})      as cuisine_type,
        initcap({{ clean_text('city') }})              as city,
        {{ clean_text('street_address') }}             as street_address,
        {{ safe_numeric('latitude') }}                 as latitude,
        {{ safe_numeric('longitude') }}                as longitude,
        {{ safe_numeric('avg_prep_time_mins') }}       as avg_prep_time_mins,
        {{ safe_bool('is_active') }}                   as is_active,
        {{ safe_timestamp('created_at') }}             as created_at,
        {{ safe_timestamp('updated_at') }}             as updated_at,
        _extracted_at
    from {{ source('raw_data', 'restaurants') }}
),

deduplicated as (
    select *,
        row_number() over (partition by restaurant_id order by updated_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where restaurant_id is not null
)

select restaurant_id, restaurant_name, cuisine_type, city, street_address, latitude, longitude,
       avg_prep_time_mins, is_active, created_at, updated_at
from deduplicated
where rn = 1
