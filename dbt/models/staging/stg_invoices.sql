select
    invoice_id,
    job_id,
    subtotal,
    tax,
    subtotal + tax  as total_amount,
    status          as invoice_status,
    issued_at,
    due_at,
    created_at,
    updated_at
from {{ source('ops', 'invoices') }}
