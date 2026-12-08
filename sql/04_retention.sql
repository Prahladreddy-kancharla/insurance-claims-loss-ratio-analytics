-- Renewal (retention) rates.
-- A term "could renew" if it ran to expiry on or before the as-of date
-- without being cancelled. It renewed if the same customer has a next term.

create or replace temp view renewal_base as
select
    d.*,
    year(d.expiration_date)                                 as expiry_year,
    exists (select 1 from claims c where c.policy_id = d.policy_id
            and c.status <> 'closed_no_pay')                as had_paid_claim,
    exists (select 1 from policies n
            where n.customer_id = d.customer_id
              and n.term_number = d.term_number + 1)        as renewed
from policy_dim d
where d.cancellation_date is null
  and d.expiration_date <= date '2025-12-31';

-- Retention by expiry year, channel, and whether the customer had a claim.
select
    expiry_year,
    channel,
    had_paid_claim,
    count(*)                                   as eligible_terms,
    round(100.0 * avg(renewed::int), 1)        as retention_pct
from renewal_base
group by all
order by expiry_year, channel, had_paid_claim;
