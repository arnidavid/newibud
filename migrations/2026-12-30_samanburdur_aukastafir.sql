-- Samanburðartafla sumarhúsasvæða: fermetraverð með tveimur aukastöfum, 30. des. 2026
--
-- Taflan reiknaði breytingu út frá námunduðum tölum. Kjós sýndi því +2 % í töflunni en +1 % efst á síðunni (587,74 / 579,41 = +1,44 %).
-- Síðan námundar sjálf við birtingu (fmtInt), svo app.js er óbreytt. Aðeins þrír dálkar breytast úr int í numeric; þess vegna drop.
-- Bakka: drop function og keyra 1. hluta 2026-12-30_lodakaup.sql ásamt grant-línunum hér að neðan.

begin;

drop function public.sumarhus_samanburdur(jsonb);

create function public.sumarhus_samanburdur(p_sumar jsonb)
returns table (sv text, til date, n_12 int, n_fyrra int, fm_12 numeric, fm_fyrra numeric, fm_5ar numeric,
               midg_verd int, mat_pct int, yfir_pct int, n_mat int, a_solu int, dagar int,
               mat_naesta_pct numeric)
language sql
stable
set search_path = public
as $$
  with t as (select max(thinglystdags) as d from kaupskra),
  s as (
    select key as sv, value::text::int as pn from jsonb_each(p_sumar)
    union all select 'landid', null
  ),
  k as (
    select s.sv, k.kaupverd, k.einflm, k.fasteignamat, k.fastnum, k.thinglystdags as t,
           k.fasteignamat_gildandi as g, k.fyrirhugad_fasteignamat as f,
           k.byggar < extract(year from k.thinglystdags) - 1 as eldra,
           case when k.thinglystdags >  t.d - interval '1 year'  then 0
                when k.thinglystdags >  t.d - interval '2 years' then 1
                when k.thinglystdags <= t.d - interval '5 years' then 5 end as w,
           k.einflm > 0 and k.kaupverd / k.einflm > 10 and k.kaupverd / k.einflm < 2000 as fm_ok
      from s cross join t
      join kaupskra k on k.tegund = 'Sumarhús' and (s.pn is null or k.postnr = s.pn)
     where k.kaupverd > 500 and k.onothaefur_samningur is distinct from '1'
       and k.kaupverd >= 0.3 * coalesce(k.fasteignamat, 0)
       and k.thinglystdags > t.d - interval '6 years'
  ),
  a as (
    select s.sv, count(*)::int as a_solu,
           round(percentile_cont(.5) within group (order by extract(epoch from now() - m.fyrst_birt) / 86400)
                 filter (where m.fyrst_birt is not null))::int as dagar
      from s join mv_a_solu m on m.tegund = 'sumarhus' and (s.pn is null or m.postnr = s.pn)
     group by s.sv
  ),
  e as (   -- hver eign einu sinni (nýjasta sala síðustu 6 ára)
    select distinct on (sv, fastnum) sv, g, f from k
     where fastnum is not null and g > 0
     order by sv, fastnum, t desc
  ),
  m as (
    select sv,
           case when count(*) filter (where f > 0 and f is distinct from g) * 2 > count(*)
                then round((100 * (percentile_cont(.5) within group (order by f::numeric / g)
                                   filter (where f > 0)) - 100)::numeric, 1) end as mat_naesta_pct
      from e group by sv
  )
  select k.sv, (select d from t),
         (count(*) filter (where w = 0))::int,
         (count(*) filter (where w = 1))::int,
         round(avg(kaupverd / einflm) filter (where w = 0 and fm_ok), 2),
         round(avg(kaupverd / einflm) filter (where w = 1 and fm_ok), 2),
         round(avg(kaupverd / einflm) filter (where w = 5 and fm_ok), 2),
         round(percentile_cont(.5) within group (order by kaupverd) filter (where w = 0))::int,
         round(100 * percentile_cont(.5) within group (order by kaupverd::numeric / fasteignamat)
                     filter (where w = 0 and eldra and fasteignamat > 0))::int,
         round(100 * avg((kaupverd > fasteignamat)::int) filter (where w = 0 and eldra and fasteignamat > 0))::int,
         (count(*) filter (where w = 0 and eldra and fasteignamat > 0))::int,
         a.a_solu, a.dagar, m.mat_naesta_pct
    from k left join a on a.sv = k.sv left join m on m.sv = k.sv
   group by k.sv, a.a_solu, a.dagar, m.mat_naesta_pct;
$$;

revoke all on function public.sumarhus_samanburdur(jsonb) from public;
grant execute on function public.sumarhus_samanburdur(jsonb) to anon, authenticated, service_role;

commit;
