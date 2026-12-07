{#
  SCD type 2 history of customers. The source keeps only the current address;
  this snapshot keeps every version (dbt_valid_from / dbt_valid_to), so moves
  made by `simulate.py changes` become history rows.
#}
{% snapshot snap_customers %}
{{ config(
    target_schema='snapshots',
    unique_key='customer_id',
    strategy='timestamp',
    updated_at='updated_at',
    invalidate_hard_deletes=True
) }}
select * from {{ ref('stg_customers') }}
{% endsnapshot %}
