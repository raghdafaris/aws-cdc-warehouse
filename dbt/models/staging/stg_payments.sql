select
    payment_id,
    invoice_id,
    amount,
    method      as payment_method,
    paid_at,
    created_at,
    updated_at
from {{ source('ops', 'payments') }}
