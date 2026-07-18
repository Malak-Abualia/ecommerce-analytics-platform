{#
  Override dbt's default schema macro so custom schemas (staging, marts)
  are used as-is rather than concatenated with the target schema
  (dbt's default behavior of `<target_schema>_<custom_schema>` is rarely
  what you want outside sandboxed dev environments).
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
