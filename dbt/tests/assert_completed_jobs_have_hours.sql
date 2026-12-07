-- Completed jobs must record completion time and labour hours.
select job_id
from {{ ref('stg_jobs') }}
where job_status = 'completed' and (completed_at is null or labour_hours is null)
