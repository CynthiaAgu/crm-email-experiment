-- Headline experiment results: one row per arm, with lift against the no-email control.
with customers as (
    select * from {{ ref('stg_hillstrom__customers') }}
),

by_arm as (
    select
        arm,
        count(*)                       as customers,
        sum(visited)                   as visits,
        sum(converted)                 as conversions,
        sum(spend)                     as revenue,
        avg(visited)                   as visit_rate,
        avg(converted)                 as conversion_rate,
        avg(spend)                     as revenue_per_customer
    from customers
    group by arm
),

control as (
    select * from by_arm where arm = 'control'
)

select
    a.*,
    a.visit_rate - c.visit_rate                         as visit_rate_lift,
    a.conversion_rate - c.conversion_rate               as conversion_rate_lift,
    a.revenue_per_customer - c.revenue_per_customer     as revenue_per_customer_lift,
    (a.revenue_per_customer - c.revenue_per_customer) * 1000 as incremental_revenue_per_1000_emails
from by_arm a
cross join control c
