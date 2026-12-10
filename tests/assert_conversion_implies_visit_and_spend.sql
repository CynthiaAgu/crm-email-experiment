-- A customer can only buy after visiting, and spend must be positive only for buyers.
select *
from {{ ref('stg_hillstrom__customers') }}
where (converted = 1 and visited = 0)
   or (converted = 0 and spend > 0)
   or (converted = 1 and spend <= 0)
