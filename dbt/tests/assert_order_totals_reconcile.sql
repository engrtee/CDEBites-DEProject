-- Reconciliation test: subtotal - discount + delivery_fee should equal total_amount.
-- Returns the orders that DON'T reconcile. Warn (not fail): the source is known to be messy,
-- and this shows the business how many orders need attention.
{{ config(severity='warn') }}

select order_id, subtotal_amount, discount_amount, delivery_fee, total_amount, total_mismatch
from {{ ref('fct_orders') }}
where abs(total_mismatch) > 0.01
