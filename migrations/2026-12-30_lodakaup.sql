-- Lóðakaup út úr sumarhúsaverði, 30. des. 2026
--
-- Leigjendur kaupa lóðina undir húsinu sínu og salan er þinglýst á húsið, á broti af fasteignamati þess (t.d. sex hús í
-- Jötnagarðsási á 3,2–5,0 m.kr, metin á 24–54). Þetta var oftast 1–4 % sumarhúsasala til 2024, en 6 % árið 2025 og 8 % árið 2026,
-- og dró meðalverðið niður (Skorradalur 12 mán.: 462 → 501 þ.kr/m²).
-- Regla: sumarhús með kaupverð undir 30 % af fasteignamati við söluna fer ekki í verð né fjölda sala. Vanti matið helst salan.
-- Sama regla er í app.js (kLodakaup) og verkfaeri/skyrsla.py (sia). Íbúðarhúsnæði er óbreytt.
--
-- Föllin eru óbreytt nema skilyrðið; create or replace heldur grant-heimildum. gata_yfirlit sýnir söluna áfram, merkta 'lod'.
-- Bakka: keyra skilgreiningarnar aftur úr 2026-11-08 (samanburdur), 2026-10-21 (forsida), 2026-11-23 (gata), 2026-10-13_matshlutfall (mv).

begin;

-- 1. Samanburðartafla sumarhúsasvæða
create or replace function public.sumarhus_samanburdur(p_sumar jsonb)
returns table (sv text, til date, n_12 int, n_fyrra int, fm_12 int, fm_fyrra int, fm_5ar int,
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
         round(avg(kaupverd / einflm) filter (where w = 0 and fm_ok))::int,
         round(avg(kaupverd / einflm) filter (where w = 1 and fm_ok))::int,
         round(avg(kaupverd / einflm) filter (where w = 5 and fm_ok))::int,
         round(percentile_cont(.5) within group (order by kaupverd) filter (where w = 0))::int,
         round(100 * percentile_cont(.5) within group (order by kaupverd::numeric / fasteignamat)
                     filter (where w = 0 and eldra and fasteignamat > 0))::int,
         round(100 * avg((kaupverd > fasteignamat)::int) filter (where w = 0 and eldra and fasteignamat > 0))::int,
         (count(*) filter (where w = 0 and eldra and fasteignamat > 0))::int,
         a.a_solu, a.dagar, m.mat_naesta_pct
    from k left join a on a.sv = k.sv left join m on m.sv = k.sv
   group by k.sv, a.a_solu, a.dagar, m.mat_naesta_pct;
$$;

-- 2. Forsíða: ársmeðaltöl og nýjustu sölur sumarhúsasvæðanna
create or replace function public.forsida_yfirlit(p_ibud jsonb, p_sumar jsonb)
returns json
language sql
stable
set search_path = public
as $$
  with ib as (
    select key as sv, array(select jsonb_array_elements_text(value)::int) as pn from jsonb_each(p_ibud)
  ), sm as (
    select key as sv, value::text::int as pn from jsonb_each(p_sumar)
  ), ib_ar as (
    select ib.sv, m.ar, sum(m.n_allt)::bigint as n_allt, sum(m.n_fm)::bigint as n_fm, sum(m.sum_fm) as sum_fm
      from ib join mv_manadarsolur m on m.postnr = any(ib.pn) and m.tegund in ('Fjölbýli', 'Sérbýli', 'Einbýli')
     group by ib.sv, m.ar
  ), sm_ar as (
    select sm.sv, extract(year from k.thinglystdags)::int as ar, count(*) as n_allt,
           count(*) filter (where k.einflm > 0 and k.kaupverd / k.einflm > 10 and k.kaupverd / k.einflm < 2000) as n_fm,
           sum(k.kaupverd / k.einflm) filter (where k.einflm > 0 and k.kaupverd / k.einflm > 10 and k.kaupverd / k.einflm < 2000) as sum_fm
      from sm join kaupskra k on k.postnr = sm.pn
     where k.tegund = 'Sumarhús' and k.kaupverd > 500 and k.onothaefur_samningur is distinct from '1'
       and k.kaupverd >= 0.3 * coalesce(k.fasteignamat, 0)
     group by 1, 2
  ), svaedi as (
    select ib.sv,
           (select json_agg(json_build_object('ar', a.ar, 'n_allt', a.n_allt, 'n_fm', a.n_fm, 'sum_fm', a.sum_fm) order by a.ar)
              from ib_ar a where a.sv = ib.sv) as ar,
           (select count(*) from mv_a_solu m
             where m.postnr = any(ib.pn) and m.tegund in ('fjolb', 'einb', 'einbýlishús', 'raðpar', 'hæðir')) as ls,
           (select json_agg(s order by s.thinglystdags desc) from (
              select k.heimilisfang, k.postnr, k.tegund, k.kaupverd, k.einflm, k.thinglystdags, k.fastnum, k.heinum
                from kaupskra k
               where k.postnr = any(ib.pn) and k.tegund in ('Fjölbýli', 'Sérbýli', 'Einbýli')
                 and k.kaupverd > 5000 and k.einflm > 20 and k.onothaefur_samningur is distinct from '1'
               order by k.thinglystdags desc
               limit case when ib.sv = 'hofud' then 5 else 3 end) s) as solur
      from ib
    union all
    select sm.sv,
           (select json_agg(json_build_object('ar', a.ar, 'n_allt', a.n_allt, 'n_fm', a.n_fm, 'sum_fm', a.sum_fm) order by a.ar)
              from sm_ar a where a.sv = sm.sv),
           (select count(*) from mv_a_solu m where m.postnr = sm.pn and m.tegund = 'sumarhus'),
           (select json_agg(s order by s.thinglystdags desc) from (
              select k.heimilisfang, k.postnr, k.tegund, k.kaupverd, k.einflm, k.thinglystdags, k.fastnum, k.heinum
                from kaupskra k
               where k.postnr = sm.pn and k.tegund = 'Sumarhús' and k.kaupverd > 500 and k.einflm > 10
                 and k.kaupverd >= 0.3 * coalesce(k.fasteignamat, 0)
                 and k.onothaefur_samningur is distinct from '1'
               order by k.thinglystdags desc
               limit 3) s)
      from sm
  )
  select json_object_agg(sv, json_build_object('ar', coalesce(ar, '[]'::json), 'ls', ls, 'solur', coalesce(solur, '[]'::json)))
    from svaedi;
$$;

-- 3. Götusíða: meðaltöl án lóðakaupa, salan sjálf merkt
create or replace function public.gata_yfirlit(p_postnr integer, p_gata text)
returns json
language sql
stable
set search_path = public
as $function$
  with allt as (
    select * from kaupskra
     where gata = p_gata and postnr = p_postnr
       and onothaefur_samningur is distinct from '1' and kaupverd > 0 and einflm > 0
       and tegund in ('Fjölbýli', 'Sérbýli', 'Einbýli', 'Sumarhús')
  ), fl as (
    select case when count(*) filter (where tegund = 'Sumarhús') * 2 > count(*) then 'sumar' else 'ibud' end as flokkur,
           max(gata) as gata
      from allt
  ), teg as (
    select unnest(case when (select flokkur from fl) = 'sumar' then array['Sumarhús'] else array['Fjölbýli', 'Sérbýli', 'Einbýli'] end) as tegund
  ), s as (
    select a.*, round(a.kaupverd / a.einflm) as fm,
           a.tegund = 'Sumarhús' and a.kaupverd < 0.3 * coalesce(a.fasteignamat, 0) as lod
      from allt a
     where a.tegund in (select tegund from teg) and a.kaupverd / a.einflm between 10 and 2000
  ), ar_gata as (
    select extract(year from thinglystdags)::int as ar, round(avg(fm)) as fm, count(*) as n from s where not lod group by 1
  ), ar_pn as (
    select m.ar, round(sum(m.sum_fm) / nullif(sum(m.n_fm), 0)) as fm, sum(m.n_fm) as n
      from mv_manadarsolur m
     where m.postnr = p_postnr and m.tegund in (select tegund from teg) and m.ar >= 2006
     group by m.ar
  ), nylegt as (
    select
      (select round(percentile_cont(0.5) within group (order by fm)) from s where not lod and thinglystdags > current_date - 730) as fm_gata,
      (select count(*) from s where not lod and thinglystdags > current_date - 730) as n_gata,
      (select round(percentile_cont(0.5) within group (order by k.kaupverd / k.einflm))
         from kaupskra k
        where k.postnr = p_postnr and k.tegund in (select tegund from teg) and k.thinglystdags > current_date - 730
          and k.onothaefur_samningur is distinct from '1' and k.einflm > 0 and k.kaupverd / k.einflm between 10 and 2000
          and not (k.tegund = 'Sumarhús' and k.kaupverd < 0.3 * coalesce(k.fasteignamat, 0))) as fm_pn
  )
  select json_build_object(
    'gata', (select gata from fl), 'postnr', p_postnr, 'flokkur', (select flokkur from fl),
    'n', (select count(*) from s), 'eignir', (select count(distinct fastnum) from s),
    'nylegt', (select row_to_json(nylegt) from nylegt),
    'solur', coalesce((select json_agg(json_build_object(
                 'fastnum', x.fastnum, 'heimilisfang', x.heimilisfang, 'tegund', x.tegund, 'dags', x.thinglystdags,
                 'kaupverd', x.kaupverd, 'einflm', x.einflm, 'fm', x.fm, 'lod', x.lod) order by x.thinglystdags desc)
               from (select * from s order by thinglystdags desc limit 300) x), '[]'::json),
    'ar_gata', coalesce((select json_agg(json_build_object('ar', ar, 'fm', fm, 'n', n) order by ar) from ar_gata), '[]'::json),
    'ar_pn', coalesce((select json_agg(json_build_object('ar', ar, 'fm', fm, 'n', n) order by ar) from ar_pn), '[]'::json),
    'a_solu', coalesce((select json_agg(json_build_object(
                 'heimilisfang', m.heimilisfang, 'verd', m.verd, 'staerd', m.staerd, 'linkur', m.linkur,
                 'fyrst_birt', m.fyrst_birt::date, 'haest', m.haest_verd) order by m.fyrst_birt desc nulls last)
               from mv_a_solu m
              where m.postnr = p_postnr
                and (m.heimilisfang = p_gata or left(m.heimilisfang, length(p_gata) + 1) = p_gata || ' ')
                and case when (select flokkur from fl) = 'sumar' then m.tegund = 'sumarhus'
                         else m.tegund in ('fjolb', 'einb', 'einbýlishús', 'raðpar', 'hæðir', 'parhús') end), '[]'::json)
  );
$function$;

-- 4. Mánaðarsamantektin (lína hverfisins á eigna- og götusíðum). Búin til við hliðina og skipt um í lokin,
--    svo síðan bíði ekki á meðan. Cron-verkið refresh-mv-manadarsolur notar nafnið og heldur áfram.
create materialized view public.mv_manadarsolur_ny as
select
  postnr,
  tegund,
  extract(year  from thinglystdags)::int as ar,
  extract(month from thinglystdags)::int as man,
  count(*)                                              as n_allt,
  count(*)                       filter (where fm_ok)   as n_fm,
  sum(kaupverd / nullif(einflm, 0)) filter (where fm_ok) as sum_fm,
  count(*)                       filter (where mat_ok)  as n_mat,
  sum(kaupverd::numeric / fasteignamat * 100) filter (where mat_ok) as sum_mat
from (
  select postnr, tegund, thinglystdags, kaupverd, einflm, fasteignamat, fm_ok,
         fm_ok and fasteignamat > 0 and kaupverd::numeric / fasteignamat between 0.5 and 2 as mat_ok
  from (
    select *, coalesce(kaupverd / nullif(einflm, 0) between 50 and 5000, false) as fm_ok
    from public.kaupskra
    where kaupverd > 1000 and onothaefur_samningur <> '1' and thinglystdags is not null
      and not (tegund = 'Sumarhús' and kaupverd < 0.3 * coalesce(fasteignamat, 0))
  ) a
) k
group by 1, 2, 3, 4;
create index mv_manadarsolur_ny_idx on public.mv_manadarsolur_ny (postnr, tegund, ar);
revoke all on public.mv_manadarsolur_ny from anon, authenticated;
grant select on public.mv_manadarsolur_ny to anon, authenticated;
grant all on public.mv_manadarsolur_ny to service_role;
drop materialized view public.mv_manadarsolur;
alter materialized view public.mv_manadarsolur_ny rename to mv_manadarsolur;
alter index public.mv_manadarsolur_ny_idx rename to mv_manadarsolur_postnr_tegund_ar_idx;

commit;
