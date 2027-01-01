-- Sumarhúsaflipinn: allar sölur svæðisins í einu kalli
--
-- Flipinn sótti sölurnar beint úr kaupskra, 500 í senn og hverja síðu á eftir annarri (Grímsnes 4 köll, ~3 sek. eftir
-- hlé). Nú er eitt kall, sumarhus_solur, sem les svarið úr tilbuin_svor eins og forsíðan (reiknað kl. 03:50).
-- Vanti geymda svarið, eða sé það eldra en 48 klst., er það sótt á staðnum.
-- Lóðakaupin eru síuð í app.js (kLodakaup) eins og áður.
--
-- Keyra ÁÐUR en app.js?v=123 fer í loftið. Eldri útgáfa síðunnar virkar áfram með eða án þessa.
-- Bakka: bakka app.js fyrst, svo
--   keyra uppfaera_tilbuin_svor úr 2026-12-30_sumarhus_og_gotur_tilbuin.sql
--   drop function public.sumarhus_solur(integer[]);
--   drop function public.sumarhus_solur_reikna(integer[]);
--   delete from public.tilbuin_svor where fall = 'sumarhus_solur';

create function public.sumarhus_solur_reikna(p_postnrs integer[])
returns json
language sql
stable
set search_path = public
as $$
  select coalesce(json_agg(json_build_object(
           'heimilisfang', k.heimilisfang, 'postnr', k.postnr, 'kaupverd', k.kaupverd, 'einflm', k.einflm,
           'byggar', k.byggar, 'thinglystdags', k.thinglystdags, 'fasteignamat', k.fasteignamat,
           'fasteignamat_gildandi', k.fasteignamat_gildandi, 'fastnum', k.fastnum) order by k.thinglystdags, k.id), '[]'::json)
    from kaupskra k
   where k.postnr = any(p_postnrs) and k.tegund = 'Sumarhús' and k.kaupverd > 500
     and k.onothaefur_samningur is distinct from '1'
$$;

create function public.sumarhus_solur(p_postnrs integer[])
returns json
language sql
stable
set search_path = public
as $$
  select coalesce(
    (select t.svar from tilbuin_svor t
      where t.fall = 'sumarhus_solur' and t.inntak = to_jsonb(p_postnrs) and t.reiknad > now() - interval '48 hours'),
    sumarhus_solur_reikna(p_postnrs))
$$;
revoke all on function public.sumarhus_solur_reikna(integer[]), public.sumarhus_solur(integer[]) from public;
grant execute on function public.sumarhus_solur_reikna(integer[]), public.sumarhus_solur(integer[]) to anon, authenticated, service_role;

-- Næturverkið (03:50): óbreytt nema sumarhus_solur bætist við.
create or replace function public.uppfaera_tilbuin_svor()
returns void
language sql
set search_path = public
as $$
  update tilbuin_svor set svar = forsida_yfirlit_reikna(inntak->0, inntak->1), reiknad = now()
   where fall = 'forsida_yfirlit';

  update tilbuin_svor set svar = (select json_agg(r) from sumarhus_samanburdur_reikna(inntak) r), reiknad = now()
   where fall = 'sumarhus_samanburdur';

  update tilbuin_svor set svar = sumarhus_solur_reikna(array(select jsonb_array_elements_text(inntak)::int)), reiknad = now()
   where fall = 'sumarhus_solur';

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

-- Fyrstu svörin: ein lína á hvert svæði í SUMAR í app.js.
insert into public.tilbuin_svor (fall, inntak, svar)
select 'sumarhus_solur', i, public.sumarhus_solur_reikna(array(select jsonb_array_elements_text(i)::int))
  from (values ('[311]'::jsonb), ('[805]'), ('[806]'), ('[276]'), ('[301]'),
               ('[600,601,603,604,605,606,607]'), ('[850,851,860,861]')) v(i);
