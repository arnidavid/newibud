-- „Á sölu núna“: sama eignin talin einu sinni (keyrt 23. des. 2026)
--
-- mv_a_solu taldi hvern söluferil (journey_id). Auglýsingar sem hafa komið inn á visir.is eftir 3. nóv. 2026
-- hafa oft ekkert journey_id, svo hver endurbirting varð að nýrri eign: höfuðborgarsvæðið sýndi 5.285 íbúðir
-- en þær eru um 4.183 (23. des. 2026). Dagar á sölu voru líka of fáir (105 → 111).
--
-- Nú teljast virkar auglýsingar með sama fastanúmer OG sömu stærð sem ein eign. Stærðin er höfð með því
-- einstaka nýbyggingar deila fastanúmeri (allt að 10 ólíkar stærðir á einu númeri).
-- Þekktur galli: jafnstórar íbúðir á sameiginlegu númeri renna saman; 7 slíkir hópar fundust á öllu landinu (um 8 eignir).
--   * heimilisfang, verð, tengill: nýjasta birtingin
--   * fyrst_birt: elsta birtingin (null ef hún er óþekkt, þ.e. frá fyrstu visir-keyrslu án pörunar)
--   * haest_verd: hæsta ásetta verð allra birtinga
-- Sömu dálkar og áður, svo auglysingar_a_solu, forsida_yfirlit, gata_yfirlit og sumarhus_samanburdur þurfa enga breytingu.
-- Nýja samantektin er búin til til hliðar og skipt um nafn í lokin, svo síðan bíður aðeins augnablik.

begin;

create materialized view public.mv_a_solu_ny as
with virkar as materialized (
  select coalesce(l.journey_id::text, l.id) as ferill, l.*,
         case when l.fyrst_birt is null and l.id like 'visir:%' and l.first_seen < '2026-11-04'
              then null else coalesce(l.fyrst_birt, l.first_seen) end as birt
    from fastinn_listings l
   where not l.removed
     and not (l.heimilisfang ~* '(til\s+leigu|ósk\w*\s+eftir|test\s+property)' and l.heimilisfang !~* 'sölu')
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

-- Bakka: keyra mv_a_solu-hlutann úr 2026-11-03_a_solu_hreinsun.sql aftur (drop, create, vísar, grant).
