-- Samanburður sumarhúsasvæða og miðgildi póstnúmera: reiknað einu sinni á nóttu (KEYRT 30. des. 2026)
--
-- Framhald af 2026-12-30_forsida_tilbuin.sql, sama tafla (tilbuin_svor) og sama næturverk (03:50).
--   sumarhus_samanburdur: las 2.322 blaðsíður í hverri heimsókn á sumarhúsaflipa
--   gata_yfirlit:         las allar sölur póstnúmersins síðustu 2 ár til að finna eitt miðgildi (fm_pn)
-- Vanti geymda svarið, eða sé það eldra en 48 klst., er reiknað á staðnum eins og áður.
--
-- Eina talan sem fer eftir klukkunni er „dagar á sölu“ í samanburðinum: hún miðast nú við 03:50 (getur munað 1 degi).
-- Breytingar á samanburðinum fara hér eftir í sumarhus_samanburdur_reikna. Ef svæðalistanum SUMAR í app.js er breytt
-- þarf nýja línu í töfluna (sjá lið 4), annars reiknar síðan á staðnum.
--
-- Bakka:
--   drop function public.sumarhus_samanburdur(jsonb);
--   alter function public.sumarhus_samanburdur_reikna(jsonb) rename to sumarhus_samanburdur;
--   keyra gata_yfirlit úr 2026-12-30_lodakaup.sql og uppfaera_tilbuin_svor úr 2026-12-30_forsida_tilbuin.sql
--   delete from public.tilbuin_svor where fall in ('sumarhus_samanburdur', 'fm_pn');

begin;

-- 1. Samanburðurinn: útreikningurinn óbreyttur undir nýju nafni, og fall með gamla nafninu sem les tilbúna svarið.
alter function public.sumarhus_samanburdur(jsonb) rename to sumarhus_samanburdur_reikna;

create function public.sumarhus_samanburdur(p_sumar jsonb)
returns table(sv text, til date, n_12 integer, n_fyrra integer, fm_12 numeric, fm_fyrra numeric, fm_5ar numeric,
              midg_verd integer, mat_pct integer, yfir_pct integer, n_mat integer, a_solu integer, dagar integer,
              mat_naesta_pct numeric)
language sql
stable
set search_path = public
as $$
  with g as (
    select t.svar from tilbuin_svor t
     where t.fall = 'sumarhus_samanburdur' and t.inntak = p_sumar and t.reiknad > now() - interval '48 hours'
  )
  select r.* from g, json_to_recordset(g.svar) as r(sv text, til date, n_12 integer, n_fyrra integer, fm_12 numeric,
         fm_fyrra numeric, fm_5ar numeric, midg_verd integer, mat_pct integer, yfir_pct integer, n_mat integer,
         a_solu integer, dagar integer, mat_naesta_pct numeric)
  union all
  select r.* from sumarhus_samanburdur_reikna(p_sumar) r where not exists (select 1 from g)
$$;
revoke all on function public.sumarhus_samanburdur(jsonb) from public;
grant execute on function public.sumarhus_samanburdur(jsonb) to anon, authenticated, service_role;

-- 2. Götusíðan: óbreytt nema fm_pn (miðgildi póstnúmersins) kemur úr geymslunni ef það er til.
create or replace function public.gata_yfirlit(p_postnr integer, p_gata text)
returns json
language sql
stable
set search_path = public
as $$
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
      coalesce(
        (select (t.svar #>> '{}')::float8 from tilbuin_svor t
          where t.fall = 'fm_pn' and t.inntak = jsonb_build_array(p_postnr, (select flokkur from fl))
            and t.reiknad > now() - interval '48 hours'),
        (select round(percentile_cont(0.5) within group (order by k.kaupverd / k.einflm))
           from kaupskra k
          where k.postnr = p_postnr and k.tegund in (select tegund from teg) and k.thinglystdags > current_date - 730
            and k.onothaefur_samningur is distinct from '1' and k.einflm > 0 and k.kaupverd / k.einflm between 10 and 2000
            and not (k.tegund = 'Sumarhús' and k.kaupverd < 0.3 * coalesce(k.fasteignamat, 0)))) as fm_pn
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
$$;

-- 3. Næturverkið (03:50) reiknar nú allt þrennt.
create or replace function public.uppfaera_tilbuin_svor()
returns void
language sql
set search_path = public
as $$
  update tilbuin_svor set svar = forsida_yfirlit_reikna(inntak->0, inntak->1), reiknad = now()
   where fall = 'forsida_yfirlit';

  update tilbuin_svor set svar = (select json_agg(r) from sumarhus_samanburdur_reikna(inntak) r), reiknad = now()
   where fall = 'sumarhus_samanburdur';

  -- Miðgildi fermetraverðs síðustu 2 ár í hverju póstnúmeri, íbúðir og sumarhús sér (sömu skilyrði og í gata_yfirlit)
  insert into tilbuin_svor (fall, inntak, svar, reiknad)
  select 'fm_pn', jsonb_build_array(k.postnr, f.flokkur),
         to_json(round(percentile_cont(0.5) within group (order by k.kaupverd / k.einflm))), now()
    from kaupskra k
    cross join lateral (select case when k.tegund = 'Sumarhús' then 'sumar' else 'ibud' end as flokkur) f
   where k.postnr is not null and k.tegund in ('Fjölbýli', 'Sérbýli', 'Einbýli', 'Sumarhús')
     and k.thinglystdags > current_date - 730
     and k.onothaefur_samningur is distinct from '1' and k.einflm > 0 and k.kaupverd / k.einflm between 10 and 2000
     and not (k.tegund = 'Sumarhús' and k.kaupverd < 0.3 * coalesce(k.fasteignamat, 0))
   group by k.postnr, f.flokkur
  on conflict (fall, inntak) do update set svar = excluded.svar, reiknad = excluded.reiknad;
$$;
revoke all on function public.uppfaera_tilbuin_svor() from public, anon, authenticated;

-- 4. Fyrstu svörin (sömu svæði og SUMAR í app.js), svo er allt reiknað.
insert into public.tilbuin_svor (fall, inntak, svar)
select 'sumarhus_samanburdur', i, (select json_agg(r) from public.sumarhus_samanburdur_reikna(i) r)
  from (values ('{"sumar":311,"grimsnes":805,"blaskogar":806,"kjos":276,"hvalfj":301,"eyjafj":[600,601,603,604,605,606,607],"rang":[850,851,860,861]}'::jsonb)) v(i);

select public.uppfaera_tilbuin_svor();

commit;
