-- No invoice should have been paid more than its total (allowing 1 cent of rounding).
select job_id, invoice_id, invoice_total, amount_paid
from {{ ref('int_job_financials') }}
where amount_paid > invoice_total + 0.01
