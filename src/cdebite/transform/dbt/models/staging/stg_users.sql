-- One row per user (latest version). Cleans emails, phones, city and status.
with source as (
    select * from {{ source('raw_data', 'users') }}
),

cleaned as (
    select
        {{ safe_int('user_id') }}                               as user_id,
        initcap({{ clean_text('full_name') }})                 as full_name,
        lower({{ clean_text('email') }})                       as email,
        -- keep digits and a leading + only
        regexp_replace({{ clean_text('phone_number') }}, '[^0-9+]', '') as phone_number,
        initcap({{ clean_text('city') }})                      as city,
        lower({{ clean_text('account_status') }})              as account_status,
        {{ safe_timestamp('signup_at') }}                      as signup_at,
        {{ safe_timestamp('updated_at') }}                     as updated_at,
        _extracted_at
    from source
),

deduplicated as (
    -- incremental extracts can contain the same user more than once: keep the latest
    select *,
        row_number() over (partition by user_id order by updated_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where user_id is not null
)

select
    user_id, full_name, email, phone_number, city, account_status, signup_at, updated_at,
    case when email ~ '^[^@ ]+@[^@ ]+[.][^@ ]+$' then true else false end as is_valid_email
from deduplicated
where rn = 1
