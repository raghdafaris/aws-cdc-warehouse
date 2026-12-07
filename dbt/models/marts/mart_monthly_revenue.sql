-- Invoiced (by issue month) vs collected (by payment month) vs jobs completed.
with invoiced as (
    select cast(date_trunc('month', issued_at) as date) as month_start,
           sum(invoice_total)                           as invoiced_amount
    from {{ ref('int_job_financials') }}
    where issued_at is not null and invoice_status <> 'void'
    group by 1
),

collected as (
    select cast(date_trunc('month', paid_at) as date) as month_start,
           sum(amount)                                as collected_amount,
           count(*)                                   as payments
    from {{ ref('fct_payments') }}
    group by 1
),

completed as (
    select cast(date_trunc('month', completed_at) as date) as month_start,
           count(*)                                         as jobs_completed
    from {{ ref('stg_jobs') }}
    where job_status = 'completed'
    group by 1
),

months as (
    select month_start from invoiced
    union
    select month_start from collected
    union
    select month_start from completed
)

select
    m.month_start,
    coalesce(c.jobs_completed, 0)   as jobs_completed,
    coalesce(i.invoiced_amount, 0)  as invoiced_amount,
    coalesce(p.collected_amount, 0) as collected_amount,
    coalesce(p.payments, 0)         as payments
from months m
left join invoiced  i on i.month_start = m.month_start
left join collected p on p.month_start = m.month_start
left join completed c on c.month_start = m.month_start
