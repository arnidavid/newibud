-- „Á sölu núna“: lóðir sem eru auglýstar sem sumarhús teljast ekki með (KEYRT 2. jan. 2027)
--
-- Tíu lóðir í Hvítárbyggð (803/804) eru skráðar sem „sumarhús“, 10.700–12.200 m² á 16–24 m.kr. Hreppar og Flói sýndu því
-- 28 sumarhús á sölu en þau eru 18. Sama gildir um Selása 17 (311).
-- Regla: sumarhús stærra en 2.000 m² er lóð ef byggingarárið vantar eða er auglýsingarárið (sjálfgefið gildi á óbyggðu).
-- Byggt hús þar sem landið er talið með stærðinni (Gata lóð 8: 31,5 m² hús, skráð 1.180.031,5) telst áfram; app.js sýnir
-- þá „–“ í stað stærðarinnar. Lóðir með enga skráða stærð (stærð 0) þekkjast ekki og eru áfram með.
--
-- Óbreytt frá 2026-12-23_a_solu_tvitalning.sql nema síðasta skilyrðið í „virkar“. Sömu dálkar, svo engin föll breytast.
-- Nýja samantektin er búin til til hliðar og skipt um nafn í lokin, svo síðan bíður aðeins augnablik.
--
-- Keyra á undan 2027-01-02_hreppar_og_floi_tilbuin.sql.
-- Bakka: keyra 2026-12-23_a_solu_tvitalning.sql aftur.

begin;

create materialized view public.mv_a_solu_ny as
with virkar as materialized (
  select coalesce(l.journey_id::text, l.id) as ferill, l.*,
         case when l.fyrst_birt is null and l.id like 'visir:%' and l.first_seen < '2026-11-04'
              then null else coalesce(l.fyrst_birt, l.first_seen) end as birt
    from fastinn_listings l
   where not l.removed
     and not (l.heimilisfang ~* '(til\s+leigu|ósk\w*\s+eftir|test\s+property)' and l.heimilisfang !~* 'sölu')
     and not (l.tegund = 'sumarhus' and coalesce(l.staerd, 0) > 2000
              and coalesce(l.byggar >= extract(year from l.first_seen), true))
), ferlar as (
  select distinct on (ferill) ferill, heimilisfang, tegund, postnr, verd, staerd, linkur, birt, haest_verd, first_seen,
         max(fastnum) over (partition by ferill) as fastnum
    from virkar
   order by ferill, first_seen desc
), eign as materialized (
  select f.*, coalesce(f.fastnum || '|' || f.staerd, f.ferill) as eign from ferlar f
), h as (
  select eign, min(birt) as birt, bool_or(birt is null) as othekkt, max(haest_verd) as haest
    from eign group by eign
)
select distinct on (e.eign)
       e.ferill, e.heimilisfang, e.tegund, e.postnr, e.verd, e.staerd, e.linkur,
       case when h.othekkt and h.birt >= '2026-11-04' then null else h.birt end as fyrst_birt,
       h.haest as haest_verd
  from eign e join h using (eign)
 order by e.eign, e.first_seen desc, e.ferill;

drop materialized view public.mv_a_solu;
alter materialized view public.mv_a_solu_ny rename to mv_a_solu;

create unique index mv_a_solu_ferill on public.mv_a_solu (ferill);   -- þarf fyrir refresh concurrently
create index mv_a_solu_postnr on public.mv_a_solu (postnr, tegund);
grant select on public.mv_a_solu to anon, authenticated;
grant select, insert, update, delete on public.mv_a_solu to service_role;

commit;

-- Forsíðan og samanburðartaflan lesa tilbúin svör: reikna þau aftur svo fjöldinn á sölu sé réttur strax.
select public.uppfaera_tilbuin_svor();
