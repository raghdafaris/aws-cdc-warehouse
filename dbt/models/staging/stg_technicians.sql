select
    technician_id,
    full_name   as technician_name,
    region,
    hourly_rate,
    is_active,
    created_at,
    updated_at
from {{ source('ops', 'technicians') }}
