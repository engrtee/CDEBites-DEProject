-- Business question: WHERE do delivery delays come from?
-- GRAIN: one row per city x cuisine x order hour.
select
    city,
    cuisine_type,
    order_hour,
    count(*)                                                    as orders,
    sum(case when is_delivered then 1 else 0 end)               as delivered_orders,
    sum(case when is_cancelled then 1 else 0 end)               as cancelled_orders,
    round(avg(case when is_cancelled then 1.0 else 0 end), 4)  as cancellation_rate,
    round(avg(case when is_delivered then (case when is_late then 1.0 else 0 end) end), 4) as late_rate,
    round(avg(mins_to_accept), 1)                               as avg_mins_to_accept,
    round(avg(mins_preparing), 1)                               as avg_mins_preparing,
    round(avg(mins_in_transit), 1)                              as avg_mins_in_transit,
    round(avg(mins_total_delivery), 1)                          as avg_mins_total_delivery,
    round(avg(avg_prep_time_mins), 1)                           as expected_prep_mins
from {{ ref('fct_orders') }}
group by city, cuisine_type, order_hour
