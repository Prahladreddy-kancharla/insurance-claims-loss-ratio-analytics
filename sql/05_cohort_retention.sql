-- Customer cohorts by the quarter they first bought a policy:
-- what share are still customers at each later term.
with first_term as (
    select
        customer_id,
        date_trunc('quarter', effective_date) as cohort_quarter
    from policies
    where term_number = 1
),
terms as (
    select f.cohort_quarter, p.customer_id, p.term_number
    from policies p
    join first_term f using (customer_id)
),
cohort_size as (
    select cohort_quarter, count(distinct customer_id) as customers
    from terms
    where term_number = 1
    group by 1
),
active as (
    select cohort_quarter, term_number, count(distinct customer_id) as active_customers
    from terms
    -- only terms the whole cohort could have reached by the as-of date
    where cohort_quarter + to_years(term_number - 1) + interval 3 month <= date '2026-01-01'
    group by 1, 2
)
select
    strftime(a.cohort_quarter, '%Y') || '-Q' || quarter(a.cohort_quarter) as cohort,
    s.customers                                                as cohort_customers,
    a.term_number,
    a.active_customers,
    round(100.0 * a.active_customers / s.customers, 1)         as pct_of_cohort
from active a
join cohort_size s using (cohort_quarter)
-- only cohorts old enough to have reached term 2 by the as-of date
where a.cohort_quarter <= date '2024-10-01'
order by a.cohort_quarter, a.term_number;
