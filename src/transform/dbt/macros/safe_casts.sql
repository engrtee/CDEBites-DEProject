{#
  Raw columns are all TEXT (see the extractor design). These macros cast safely:
  a value that doesn't match the expected pattern becomes NULL instead of failing the
  whole model, and tests then show how many values were bad.
  Redshift regex docs: https://docs.aws.amazon.com/redshift/latest/dg/pattern-matching-conditions-posix.html
#}

{% macro clean_text(col) -%}
    nullif(trim({{ col }}), '')
{%- endmacro %}

{% macro safe_numeric(col) -%}
    case
        when trim({{ col }}) ~ '^-?[0-9]+([.][0-9]+)?$' then trim({{ col }})::decimal(18, 4)
    end
{%- endmacro %}

{% macro safe_int(col) -%}
    case
        when trim({{ col }}) ~ '^-?[0-9]+([.]0+)?$' then split_part(trim({{ col }}), '.', 1)::bigint
    end
{%- endmacro %}

{% macro safe_bool(col) -%}
    case
        when lower(trim({{ col }})) in ('true', 't', '1', 'yes', 'y') then true
        when lower(trim({{ col }})) in ('false', 'f', '0', 'no', 'n') then false
    end
{%- endmacro %}

{#
  Handles the date formats seen in the sources:
    2026-10-01T10:00:00[.ffffff][+00:00]  (ISO, with T or space)  -> first 19 chars
    2026-10-01                            (date only)
    01/10/2026 10:00[:00]                 (day/month/year)
  Anything else becomes NULL. Times are treated as UTC.
#}
{% macro safe_timestamp(col) -%}
    case
        when trim({{ col }}) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}:[0-9]{2}'
            then left(replace(trim({{ col }}), 'T', ' '), 19)::timestamp
        when trim({{ col }}) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            then trim({{ col }})::timestamp
        when trim({{ col }}) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}$'
            then to_timestamp(trim({{ col }}), 'DD/MM/YYYY HH24:MI:SS')::timestamp
        when trim({{ col }}) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4} [0-9]{2}:[0-9]{2}$'
            then to_timestamp(trim({{ col }}), 'DD/MM/YYYY HH24:MI')::timestamp
        when trim({{ col }}) ~ '^[0-9]{2}/[0-9]{2}/[0-9]{4}$'
            then to_timestamp(trim({{ col }}), 'DD/MM/YYYY')::timestamp
    end
{%- endmacro %}

{# Minutes between two timestamps (NULL if either is NULL). #}
{% macro minutes_between(start_ts, end_ts) -%}
    datediff(second, {{ start_ts }}, {{ end_ts }}) / 60.0
{%- endmacro %}
