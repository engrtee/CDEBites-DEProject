-- Business question: which promo codes bring REPEAT customers vs one-time discount users?
-- GRAIN: one row per promo code.
with promo_orders as (
    select user_id, promo_code, order_id, placed_at, discount_amount, total_amount
    from {{ ref('fct_orders') }}
    where promo_code is not null
),

first_promo_use as (
    select user_id, promo_code, min(placed_at) as first_used_at
    from promo_orders
    group by user_id, promo_code
),

later_orders as (
    -- did the user order again (with any or no promo) after first using this code?
    select f.user_id, f.promo_code,
           count(o.order_id) as orders_after_promo
    from first_promo_use f
    left join {{ ref('fct_orders') }} o
           on o.user_id = f.user_id and o.placed_at > f.first_used_at
    group by f.user_id, f.promo_code
)

select
    p.promo_code,
    count(distinct p.order_id)                                       as promo_orders,
    count(distinct p.user_id)                                        as promo_users,
    sum(p.discount_amount)                                           as total_discount_given,
    sum(p.total_amount)                                              as revenue_on_promo_orders,
    count(distinct case when l.orders_after_promo > 0 then l.user_id end) as users_who_reordered,
    round(count(distinct case when l.orders_after_promo > 0 then l.user_id end)::decimal
          / nullif(count(distinct p.user_id), 0), 4)                as repeat_rate
from promo_orders p
left join later_orders l on l.user_id = p.user_id and l.promo_code = p.promo_code
group by p.promo_code
