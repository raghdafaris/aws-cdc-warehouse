select
    technician_id,
    technician_name,
    region,
    hourly_rate,
    is_active
from {{ ref('stg_technicians') }}
