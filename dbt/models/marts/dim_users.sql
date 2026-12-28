-- User dimension: one row per user, plus lifetime order behaviour.
with orders as (
    select user_id,
           count(*)                                        as lifetime_orders,
           sum(case when is_delivered then 1 else 0 end)   as delivered_orders,
           min(placed_at)                                  as first_order_at,
           max(placed_at)                                  as last_order_at
    from {{ ref('fct_orders') }}
    group by user_id
)

select
    u.user_id, u.full_name, u.email, u.is_valid_email, u.phone_number, u.city,
    u.account_status, u.signup_at,
    coalesce(o.lifetime_orders, 0)  as lifetime_orders,
    coalesce(o.delivered_orders, 0) as delivered_orders,
    o.first_order_at, o.last_order_at,
    case when coalesce(o.lifetime_orders, 0) > 1 then true else false end as is_repeat_customer
from {{ ref('stg_users') }} u
left join orders o on o.user_id = u.user_id
