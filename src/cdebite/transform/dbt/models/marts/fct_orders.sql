{#
  GRAIN: one row per order.
  Joins items and payments, works out what was actually paid (ignoring failed
  retries), and splits delivery time into stages so delays can be explained.
#}
with items as (
    select order_id,
           count(*)          as item_lines,
           sum(quantity)     as item_quantity,
           sum(line_total)   as items_total
    from {{ ref('stg_order_items') }}
    group by order_id
),

payments as (
    select order_id,
           count(*)                                                     as payment_attempts,
           max(attempt_number)                                          as max_attempt_number,
           sum(case when payment_status in ('succeeded', 'success', 'successful', 'paid',
                                            'completed', 'captured')
                    then amount else 0 end)                            as amount_paid,
           -- the payment method of the successful attempt (or the last attempt)
           max(payment_method)                                          as payment_method
    from {{ ref('stg_payments') }}
    group by order_id
),

orders as (
    select o.*,
           r.cuisine_type,
           r.city                    as restaurant_city,
           r.avg_prep_time_mins
    from {{ ref('stg_orders') }} o
    left join {{ ref('stg_restaurants') }} r on r.restaurant_id = o.restaurant_id
)

select
    o.order_id,
    o.user_id,
    o.restaurant_id,
    o.courier_id,
    o.promo_code,
    o.order_status,
    o.cuisine_type,
    o.restaurant_city                                            as city,

    -- money
    o.subtotal_amount,
    o.discount_amount,
    o.delivery_fee,
    o.total_amount,
    coalesce(p.amount_paid, 0)                                   as amount_paid,
    coalesce(p.payment_attempts, 0)                              as payment_attempts,
    case when coalesce(p.payment_attempts, 0) > 1 then true else false end as had_payment_retry,
    p.payment_method,
    i.item_lines,
    i.item_quantity,
    i.items_total,
    -- reconciliation: does the order total match its parts?
    round(o.subtotal_amount - o.discount_amount + o.delivery_fee - o.total_amount, 2) as total_mismatch,

    -- lifecycle
    o.placed_at,
    o.preparing_at,
    o.picked_up_at,
    o.delivered_at,
    o.cancelled_at,
    case when o.delivered_at is not null then true else false end              as is_delivered,
    case when o.cancelled_at is not null or o.order_status like 'cancel%' then true else false end as is_cancelled,

    -- delivery time broken into stages (minutes) -> explains WHERE delays happen
    {{ minutes_between('o.placed_at', 'o.preparing_at') }}      as mins_to_accept,
    {{ minutes_between('o.preparing_at', 'o.picked_up_at') }}   as mins_preparing,
    {{ minutes_between('o.picked_up_at', 'o.delivered_at') }}   as mins_in_transit,
    {{ minutes_between('o.placed_at', 'o.delivered_at') }}      as mins_total_delivery,
    o.avg_prep_time_mins,
    -- late = total delivery over 45 minutes (assumption; adjust with the business)
    case when {{ minutes_between('o.placed_at', 'o.delivered_at') }} > 45 then true else false end as is_late,

    -- time dimensions for peak-hour analysis
    trunc(o.placed_at)                                           as order_date,
    extract(hour from o.placed_at)                               as order_hour,
    case when extract(dow from o.placed_at) in (0, 6) then true else false end as is_weekend
from orders o
left join items i    on i.order_id = o.order_id
left join payments p on p.order_id = o.order_id
