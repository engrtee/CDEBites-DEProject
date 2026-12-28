-- One row per payment ATTEMPT (retries kept on purpose: fct_orders decides which counts).
with cleaned as (
    select
        {{ safe_int('payment_id') }}                    as payment_id,
        {{ safe_int('order_id') }}                      as order_id,
        lower({{ clean_text('payment_method') }})      as payment_method,
        lower({{ clean_text('payment_status') }})      as payment_status,
        {{ safe_numeric('amount') }}                   as amount,
        upper({{ clean_text('currency') }})            as currency,
        {{ clean_text('provider_txn_ref') }}           as provider_txn_ref,
        {{ safe_int('attempt_number') }}               as attempt_number,
        {{ safe_timestamp('created_at') }}             as created_at,
        {{ safe_timestamp('updated_at') }}             as updated_at,
        _extracted_at
    from {{ source('raw_data', 'payments') }}
),

deduplicated as (
    select *,
        row_number() over (partition by payment_id order by updated_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where payment_id is not null
)

select payment_id, order_id, payment_method, payment_status, amount, currency,
       provider_txn_ref, attempt_number, created_at, updated_at
from deduplicated
where rn = 1
