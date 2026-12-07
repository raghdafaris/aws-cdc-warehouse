-- One row per job with its invoice and what has been paid against it.
with payments_per_invoice as (
    select
        invoice_id,
        sum(amount)  as amount_paid,
        max(paid_at) as last_paid_at,
        count(*)     as payment_count
    from {{ ref('stg_payments') }}
    group by invoice_id
)

select
    j.job_id,
    i.invoice_id,
    i.invoice_status,
    i.issued_at,
    i.due_at,
    coalesce(i.subtotal, 0)                                  as invoice_subtotal,
    coalesce(i.tax, 0)                                       as invoice_tax,
    coalesce(i.total_amount, 0)                              as invoice_total,
    coalesce(p.amount_paid, 0)                               as amount_paid,
    coalesce(i.total_amount, 0) - coalesce(p.amount_paid, 0) as balance_due,
    p.last_paid_at,
    coalesce(p.payment_count, 0)                             as payment_count
from {{ ref('stg_jobs') }} j
left join {{ ref('stg_invoices') }} i on i.job_id = j.job_id
left join payments_per_invoice p on p.invoice_id = i.invoice_id
