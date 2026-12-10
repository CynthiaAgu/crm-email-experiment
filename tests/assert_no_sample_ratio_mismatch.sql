-- Sample ratio check: each arm should hold close to a third of customers.
-- Fails if any arm is more than 2% away from an equal split.
with counts as (
    select arm, count(*) as n, sum(count(*)) over () as total
    from {{ ref('stg_hillstrom__customers') }}
    group by arm
)
select *
from counts
where abs(n * 3.0 / total - 1) > 0.02
