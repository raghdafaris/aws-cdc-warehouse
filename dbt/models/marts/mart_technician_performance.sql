-- Monthly output per technician: completed jobs, hours, billed revenue.
select
    t.technician_id,
    t.technician_name,
    t.region,
    cast(date_trunc('month', f.completed_at) as date) as month_start,
    count(*)                                          as jobs_completed,
    sum(f.labour_hours)                               as labour_hours,
    sum(f.invoice_total)                              as billed_amount,
    round(avg(f.labour_hours), 2)                     as avg_hours_per_job
from {{ ref('fct_jobs') }} f
join {{ ref('dim_technicians') }} t on t.technician_id = f.technician_id
where f.job_status = 'completed'
group by 1, 2, 3, 4
