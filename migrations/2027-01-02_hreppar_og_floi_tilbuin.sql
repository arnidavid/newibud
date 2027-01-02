-- Hreppar og Flói (803, 804, 845, 846): tilbúin svör fyrir áttunda sumarhúsasvæðið (KEYRT 2. jan. 2027)
--
-- Engin föll eða töflur breytast. Tvær nýjar línur í tilbuin_svor, sem næturverkið (03:50) uppfærir svo sjálft:
--   sumarhus_samanburdur: samanburðartaflan með átta svæðum (sami listi og SUMAR í app.js)
--   sumarhus_solur:       allar sölur nýja svæðisins
-- Án þeirra virkar síðan rétt en reiknar á staðnum (hægar). Keyra ÁÐUR en app.js?v=124 fer í loftið.
-- Eldri útgáfa síðunnar les áfram sína línu (sjö svæði), svo ekkert breytist fyrr en nýja útgáfan er komin.
--
-- Bakka:
--   delete from public.tilbuin_svor where fall = 'sumarhus_solur' and inntak = '[803,804,845,846]'::jsonb;
--   delete from public.tilbuin_svor where fall = 'sumarhus_samanburdur' and inntak ? 'hreppar';

begin;

insert into public.tilbuin_svor (fall, inntak, svar)
select 'sumarhus_samanburdur', i, (select json_agg(r) from public.sumarhus_samanburdur_reikna(i) r)
  from (values ('{"sumar":311,"grimsnes":805,"blaskogar":806,"kjos":276,"hvalfj":301,"eyjafj":[600,601,603,604,605,606,607],"rang":[850,851,860,861],"hreppar":[803,804,845,846]}'::jsonb)) v(i)
on conflict (fall, inntak) do update set svar = excluded.svar, reiknad = now();

insert into public.tilbuin_svor (fall, inntak, svar)
select 'sumarhus_solur', i, public.sumarhus_solur_reikna(array(select jsonb_array_elements_text(i)::int))
  from (values ('[803,804,845,846]'::jsonb)) v(i)
on conflict (fall, inntak) do update set svar = excluded.svar, reiknad = now();

commit;

-- Seinna, þegar nýja útgáfan er staðfest í loftinu: gamla línan með sjö svæðum er þá óþörf.
--   delete from public.tilbuin_svor where fall = 'sumarhus_samanburdur' and not inntak ? 'hreppar';
