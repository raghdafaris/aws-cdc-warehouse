with spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2023-01-01' as date)",
        end_date=dbt.dateadd('day', 90, 'current_date')
    ) }}
)

select
    cast(date_day as date)                         as date_day,
    extract(year from date_day)                    as year,
    extract(quarter from date_day)                 as quarter,
    extract(month from date_day)                   as month,
    cast(date_trunc('month', date_day) as date)    as month_start,
    extract(dow from date_day)                     as day_of_week,  -- 0 = Sunday
    extract(dow from date_day) in (0, 6)           as is_weekend
from spine
