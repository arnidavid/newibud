-- Mánaðarsamantektin geymd í röð eftir póstnúmeri (KEYRT 30. des. 2026)
--
-- mv_manadarsolur var geymd í handahófskenndri röð, svo ársverð eins póstnúmers var dreift um ~370 blaðsíður.
-- Í röð eru það um 13. Eignasíðan (saga_eignar) les þá 22 blaðsíður í stað 256, götusíðan 390 færri.
-- Skilgreiningin er óbreytt (2026-12-30_lodakaup.sql) nema síðasta línan, „order by 1, 2, 3, 4“. Næturverkið
-- refresh-mv-manadarsolur (03:35) skrifar í sömu röð.
--
-- Búin til við hliðina og skipt um í lokin svo síðan bíði ekki á meðan.
-- Bakka: keyra lið 4 í 2026-12-30_lodakaup.sql aftur.

begin;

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
group by 1, 2, 3, 4
order by 1, 2, 3, 4;

create index mv_manadarsolur_ny_idx on public.mv_manadarsolur_ny (postnr, tegund, ar);
analyze public.mv_manadarsolur_ny;
revoke all on public.mv_manadarsolur_ny from anon, authenticated;
grant select on public.mv_manadarsolur_ny to anon, authenticated;
grant all on public.mv_manadarsolur_ny to service_role;

drop materialized view public.mv_manadarsolur;
alter materialized view public.mv_manadarsolur_ny rename to mv_manadarsolur;
alter index public.mv_manadarsolur_ny_idx rename to mv_manadarsolur_postnr_tegund_ar_idx;

commit;
