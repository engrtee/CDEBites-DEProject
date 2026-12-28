-- One row per order item.
with cleaned as (
    select
        {{ safe_int('order_item_id') }}                 as order_item_id,
        {{ safe_int('order_id') }}                      as order_id,
        {{ clean_text('item_name') }}                  as item_name,
        initcap({{ clean_text('item_category') }})    as item_category,
        {{ safe_int('quantity') }}                     as quantity,
        {{ safe_numeric('unit_price') }}               as unit_price,
        {{ safe_numeric('line_total') }}               as line_total,
        {{ safe_timestamp('created_at') }}             as created_at,
        _extracted_at
    from {{ source('raw_data', 'order_items') }}
),

deduplicated as (
    select *, row_number() over (partition by order_item_id order by _extracted_at desc) as rn
    from cleaned
    where order_item_id is not null
)

select order_item_id, order_id, item_name, item_category, quantity, unit_price, line_total, created_at
from deduplicated
where rn = 1
