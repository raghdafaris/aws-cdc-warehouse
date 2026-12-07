-- Every invoice marked paid must have at least one payment.
select job_id, invoice_id
from {{ ref('int_job_financials') }}
where invoice_status = 'paid' and payment_count = 0
