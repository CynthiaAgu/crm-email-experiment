-- The arm summary must add back to the customer-level totals.
with mart as (
    select sum(customers) as customers, sum(revenue) as revenue from {{ ref('fct_arm_results') }}
),
base as (
    select count(*) as customers, sum(spend) as revenue from {{ ref('stg_hillstrom__customers') }}
)
select *
from mart, base
where mart.customers <> base.customers
   or abs(mart.revenue - base.revenue) > 0.01
