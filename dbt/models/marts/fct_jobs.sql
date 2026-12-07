-- Grain: one row per job. Rebuilt in full on every run, so hard deletes in the
-- source (replicated by zero-ETL) disappear here too.
-- Redshift's DATEDIFF doesn't accept TIMESTAMPTZ, so values are cast to TIMESTAMP (UTC).
select
    j.job_id,
    j.customer_id,
    j.technician_id,
    cast(j.scheduled_for as date)                                     as scheduled_date,
    j.service_type,
    j.job_status,
    j.scheduled_for,
    j.completed_at,
    j.labour_hours,
    {{ dbt.datediff('cast(j.created_at as timestamp)', 'cast(j.scheduled_for as timestamp)', 'day') }}      as days_booked_ahead,
    f.invoice_id,
    f.invoice_status,
    f.invoice_total,
    f.amount_paid,
    f.balance_due,
    f.invoice_status = 'paid'                                         as is_paid,
    case when f.last_paid_at is not null and f.issued_at is not null
         then {{ dbt.datediff('cast(f.issued_at as timestamp)', 'cast(f.last_paid_at as timestamp)', 'day') }} end as days_to_pay
from {{ ref('stg_jobs') }} j
left join {{ ref('int_job_financials') }} f on f.job_id = j.job_id
