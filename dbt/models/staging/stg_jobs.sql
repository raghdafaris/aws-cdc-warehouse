select
    job_id,
    customer_id,
    technician_id,
    service_type,
    status          as job_status,
    scheduled_for,
    completed_at,
    labour_hours,
    created_at,
    updated_at
from {{ source('ops', 'jobs') }}
