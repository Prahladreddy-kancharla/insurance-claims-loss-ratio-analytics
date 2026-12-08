-- Claim reporting lag and open-claim aging: inputs for reserving and claims ops.
select
    coverage_type,
    count(*)                                                    as claims,
    round(avg(datediff('day', loss_date, reported_date)), 1)    as avg_report_lag_days,
    quantile_cont(datediff('day', loss_date, reported_date), 0.5)  as median_lag_days,
    quantile_cont(datediff('day', loss_date, reported_date), 0.9)  as p90_lag_days,
    count(*) filter (where status = 'open')                     as open_claims,
    round(100.0 * count(*) filter (where status = 'open') / count(*), 1) as open_pct,
    round(sum(case_reserve) / 1e6, 2)                           as open_reserves_m,
    round(avg(datediff('day', loss_date, date '2025-12-31'))
          filter (where status = 'open'), 0)                    as avg_open_age_days
from claims
group by 1
order by avg_report_lag_days desc;
