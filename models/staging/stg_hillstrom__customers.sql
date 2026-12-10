-- One row per customer in the experiment, with clean labels.
-- Customers were randomly assigned to one of three arms in March 2008.
with source as (
    select * from {{ ref('raw_hillstrom') }}
)

select
    row_number() over ()                                  as customer_id,
    case segment
        when 'Mens E-Mail'   then 'mens_email'
        when 'Womens E-Mail' then 'womens_email'
        when 'No E-Mail'     then 'control'
    end                                                   as arm,
    recency                                               as months_since_last_purchase,
    history                                               as spend_last_12m,
    regexp_replace(history_segment, '^[0-9]\) ', '')      as spend_band,
    cast(substr(history_segment, 1, 1) as integer)        as spend_band_order,
    case
        when mens = 1 and womens = 1 then 'both'
        when mens = 1               then 'mens_only'
        when womens = 1             then 'womens_only'
        else 'neither'
    end                                                   as past_purchase_category,
    case when newbie = 1 then 'new' else 'existing' end   as customer_tenure,
    case zip_code when 'Surburban' then 'Suburban' else zip_code end as area_type,
    channel                                               as purchase_channel,
    visit                                                 as visited,
    conversion                                            as converted,
    spend
from source
