-- One row per courier. Full-load table: dedupe on the most recent extract.
with cleaned as (
    select
        {{ safe_int('courier_id') }}                    as courier_id,
        initcap({{ clean_text('full_name') }})         as full_name,
        regexp_replace({{ clean_text('phone_number') }}, '[^0-9+]', '') as phone_number,
        initcap({{ clean_text('city') }})              as city,
        lower({{ clean_text('vehicle_type') }})        as vehicle_type,
        {{ safe_timestamp('created_at') }}             as created_at,
        _extracted_at
    from {{ source('raw_data', 'couriers') }}
),

deduplicated as (
    select *, row_number() over (partition by courier_id order by _extracted_at desc) as rn
    from cleaned
    where courier_id is not null
)

select courier_id, full_name, phone_number, city, vehicle_type, created_at
from deduplicated
where rn = 1
