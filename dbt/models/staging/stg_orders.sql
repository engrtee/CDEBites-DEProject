-- One row per order (latest version), with amounts and lifecycle timestamps cast.
with cleaned as (
    select
        {{ safe_int('order_id') }}                       as order_id,
        {{ safe_int('user_id') }}                        as user_id,
        {{ safe_int('restaurant_id') }}                  as restaurant_id,
        {{ safe_int('courier_id') }}                     as courier_id,
        upper({{ clean_text('promo_code') }})           as promo_code,
        lower({{ clean_text('order_status') }})         as order_status,
        {{ safe_numeric('subtotal_amount') }}           as subtotal_amount,
        {{ safe_numeric('delivery_fee') }}              as delivery_fee,
        coalesce({{ safe_numeric('discount_amount') }}, 0) as discount_amount,
        {{ safe_numeric('total_amount') }}              as total_amount,
        {{ safe_timestamp('placed_at') }}               as placed_at,
        {{ safe_timestamp('preparing_at') }}            as preparing_at,
        {{ safe_timestamp('picked_up_at') }}            as picked_up_at,
        {{ safe_timestamp('delivered_at') }}            as delivered_at,
        {{ safe_timestamp('cancelled_at') }}            as cancelled_at,
        {{ safe_timestamp('updated_at') }}              as updated_at,
        _extracted_at
    from {{ source('raw_data', 'orders') }}
),

deduplicated as (
    select *,
        row_number() over (partition by order_id order by updated_at desc nulls last, _extracted_at desc) as rn
    from cleaned
    where order_id is not null
)

select order_id, user_id, restaurant_id, courier_id, promo_code, order_status,
       subtotal_amount, delivery_fee, discount_amount, total_amount,
       placed_at, preparing_at, picked_up_at, delivered_at, cancelled_at, updated_at
from deduplicated
where rn = 1
