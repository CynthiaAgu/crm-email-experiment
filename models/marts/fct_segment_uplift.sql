-- Uplift of each email against control, within customer segments.
-- Long format: one row per dimension, segment value and email arm.
with customers as (
    select * from {{ ref('stg_hillstrom__customers') }}
),

long as (
    select arm, visited, converted, spend, 'past_purchase_category' as dimension, past_purchase_category as segment_value from customers
    union all
    select arm, visited, converted, spend, 'customer_tenure', customer_tenure from customers
    union all
    select arm, visited, converted, spend, 'purchase_channel', purchase_channel from customers
    union all
    select arm, visited, converted, spend, 'area_type', area_type from customers
    union all
    select arm, visited, converted, spend, 'spend_band', spend_band from customers
),

stats as (
    select
        dimension,
        segment_value,
        arm,
        count(*)        as customers,
        avg(visited)    as visit_rate,
        avg(converted)  as conversion_rate,
        avg(spend)      as revenue_per_customer
    from long
    group by 1, 2, 3
),

control as (
    select * from stats where arm = 'control'
)

select
    s.dimension,
    s.segment_value,
    s.arm,
    s.customers,
    c.customers                                              as control_customers,
    s.visit_rate,
    c.visit_rate                                             as control_visit_rate,
    s.visit_rate - c.visit_rate                              as visit_rate_lift,
    s.conversion_rate - c.conversion_rate                    as conversion_rate_lift,
    s.revenue_per_customer - c.revenue_per_customer          as revenue_per_customer_lift
from stats s
join control c
  on s.dimension = c.dimension
 and s.segment_value = c.segment_value
where s.arm <> 'control'
