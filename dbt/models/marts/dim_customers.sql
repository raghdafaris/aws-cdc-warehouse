with job_stats as (
    select
        j.customer_id,
        min(j.scheduled_for)                                        as first_job_at,
        max(j.scheduled_for)                                        as latest_job_at,
        sum(case when j.job_status = 'completed' then 1 else 0 end) as completed_jobs,
        sum(f.amount_paid)                                          as lifetime_paid
    from {{ ref('stg_jobs') }} j
    left join {{ ref('int_job_financials') }} f on f.job_id = j.job_id
    group by j.customer_id
)

select
    c.customer_id,
    c.customer_name,
    c.email,
    c.city,
    c.province,
    c.segment,
    c.created_at,
    s.first_job_at,
    s.latest_job_at,
    coalesce(s.completed_jobs, 0) as completed_jobs,
    coalesce(s.lifetime_paid, 0)  as lifetime_paid
from {{ ref('stg_customers') }} c
left join job_stats s on s.customer_id = c.customer_id
