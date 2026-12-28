-- Business question: where do users drop off in the app-to-checkout funnel?
-- GRAIN: one row per day x event name, with sessions reaching that step.
select
    trunc(event_at)                              as event_date,
    event_name,
    count(*)                                     as events,
    count(distinct session_id)                   as sessions,
    count(distinct user_id)                      as users,
    round(avg(ingestion_delay_mins), 1)          as avg_ingestion_delay_mins
from {{ ref('stg_app_events') }}
where event_at is not null
group by trunc(event_at), event_name
