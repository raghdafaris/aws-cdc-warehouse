select
    customer_id,
    full_name       as customer_name,
    lower(email)    as email,
    city,
    province,
    segment,
    created_at,
    updated_at
from {{ source('ops', 'customers') }}
