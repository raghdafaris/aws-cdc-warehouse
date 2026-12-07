-- Grain: one row per payment. Incremental: each run only processes payments
-- changed since the last run (payments are never deleted in the source).
{{ config(
    materialized='incremental',
    unique_key='payment_id',
    incremental_strategy='delete+insert'
) }}

select
    p.payment_id,
    p.invoice_id,
    i.job_id,
    j.customer_id,
    j.technician_id,
    cast(p.paid_at as date) as paid_date,
    p.paid_at,
    p.amount,
    p.payment_method,
    p.updated_at
from {{ ref('stg_payments') }} p
join {{ ref('stg_invoices') }} i on i.invoice_id = p.invoice_id
join {{ ref('stg_jobs') }} j on j.job_id = i.job_id
{% if is_incremental() %}
where p.updated_at > (select max(updated_at) from {{ this }})
{% endif %}
