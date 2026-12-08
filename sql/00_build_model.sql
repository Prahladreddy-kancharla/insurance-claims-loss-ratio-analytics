-- Build the analysis model from the raw CSVs.
-- Run first; every other query reads these tables.
-- As-of date for the whole analysis: 2025-12-31.

create or replace table customers as
select * from read_csv('data/raw/customers.csv', header = true, auto_detect = true);

create or replace table policies as
select
    policy_id,
    customer_id,
    term_number,
    cast(effective_date as date)     as effective_date,
    cast(expiration_date as date)    as expiration_date,
    cast(cancellation_date as date)  as cancellation_date,
    written_premium,
    -- the date coverage actually stopped (cancellation, expiry, or as-of date)
    least(
        coalesce(cast(cancellation_date as date), cast(expiration_date as date)),
        cast(expiration_date as date),
        date '2026-01-01'
    ) as coverage_end_date
from read_csv('data/raw/policies.csv', header = true, auto_detect = true);

create or replace table claims as
select
    claim_id,
    policy_id,
    coverage_type,
    cast(loss_date as date)      as loss_date,
    cast(reported_date as date)  as reported_date,
    status,
    paid_amount,
    case_reserve,
    paid_amount + case_reserve   as incurred_amount
from read_csv('data/raw/claims.csv', header = true, auto_detect = true);

-- Earned premium and exposure by policy and calendar month.
-- Premium is earned evenly over the 365-day term, so a policy that starts on
-- 15 March earns 17/365 of its premium in March. Cancelled policies stop
-- earning on the cancellation date. This is the denominator for every loss
-- ratio and frequency number in the project.
create or replace table policy_month as
with months as (
    select
        p.*,
        unnest(generate_series(
            date_trunc('month', p.effective_date),
            date_trunc('month', p.coverage_end_date - interval 1 day),
            interval 1 month
        )) as month_start
    from policies p
    where p.coverage_end_date > p.effective_date
)
select
    policy_id,
    customer_id,
    cast(month_start as date) as month_start,
    datediff(
        'day',
        greatest(effective_date, cast(month_start as date)),
        least(coverage_end_date, cast(month_start + interval 1 month as date))
    ) as earned_days,
    written_premium * earned_days / 365.0  as earned_premium,
    earned_days / 365.0                    as earned_car_years
from months;

-- One wide table that the segment queries join to.
create or replace table policy_dim as
select
    p.policy_id,
    p.customer_id,
    p.term_number,
    p.effective_date,
    p.expiration_date,
    p.cancellation_date,
    p.written_premium,
    c.state,
    c.driver_age_band,
    c.vehicle_type,
    c.channel,
    c.coverage,
    c.prior_claims,
    case when p.term_number = 1 then 'new_business' else 'renewal' end as business_type
from policies p
join customers c using (customer_id);
