-- Forsíðan: svarið reiknað einu sinni á nóttu og geymt tilbúið (KEYRT 30. des. 2026)
--
-- forsida_yfirlit las ~6.800 blaðsíður í hverri heimsókn (2–3 sek. eftir hlé) þótt tölurnar breytist aðeins einu
-- sinni á sólarhring. Nú les hún svarið úr tilbuin_svor (16 síður). Síðan sjálf er óbreytt: sama fall, sama svar.
--
-- Reiknað er í rauntíma eins og áður ef svarið er ekki til (t.d. svæðalista í app.js breytt) eða er eldra en 48 klst.
-- (næturverkið bregst). Prófað í bráðabirgðatöflu: svarið er staf fyrir staf eins í öllum tilvikum.
--
-- Útreikningurinn er hér eftir í forsida_yfirlit_reikna. Breytingar á tölunum fara þangað, EKKI í forsida_yfirlit.
-- Eftir breytingu á gögnum eða útreikningi að degi til:  select public.uppfaera_tilbuin_svor();
--
-- Bakka:
--   select cron.unschedule('uppfaera-tilbuin-svor');
--   drop function public.forsida_yfirlit(jsonb, jsonb);
--   alter function public.forsida_yfirlit_reikna(jsonb, jsonb) rename to forsida_yfirlit;
--   drop function public.uppfaera_tilbuin_svor();
--   drop table public.tilbuin_svor;

begin;

-- 1. Geymslan. inntak er listinn yfir svæðin eins og app.js sendir hann.
create table public.tilbuin_svor (
  fall     text not null,
  inntak   jsonb not null,
  svar     json not null,
  reiknad  timestamptz not null default now(),
  primary key (fall, inntak)
);
alter table public.tilbuin_svor enable row level security;
create policy "lesa tilbuin_svor" on public.tilbuin_svor for select to anon, authenticated using (true);
grant select on public.tilbuin_svor to anon, authenticated;

-- 2. Útreikningurinn sjálfur: óbreyttur, fær aðeins nýtt nafn.
alter function public.forsida_yfirlit(jsonb, jsonb) rename to forsida_yfirlit_reikna;

-- 3. Fallið sem síðan kallar á: tilbúna svarið, annars reiknað á staðnum.
create function public.forsida_yfirlit(p_ibud jsonb, p_sumar jsonb)
returns json
language sql
stable
set search_path = public
as $$
  select coalesce(
    (select t.svar from tilbuin_svor t
      where t.fall = 'forsida_yfirlit' and t.inntak = jsonb_build_array(p_ibud, p_sumar)
        and t.reiknad > now() - interval '48 hours'),
    forsida_yfirlit_reikna(p_ibud, p_sumar))
$$;
revoke all on function public.forsida_yfirlit(jsonb, jsonb) from public;
grant execute on function public.forsida_yfirlit(jsonb, jsonb) to anon, authenticated, service_role;

-- 4. Næturverkið: reiknar geymdu svörin aftur. Enginn utanaðkomandi getur kallað á það.
create function public.uppfaera_tilbuin_svor()
returns void
language sql
set search_path = public
as $$
  update tilbuin_svor set svar = forsida_yfirlit_reikna(inntak->0, inntak->1), reiknad = now()
   where fall = 'forsida_yfirlit';
$$;
revoke all on function public.uppfaera_tilbuin_svor() from public, anon, authenticated;

-- 5. Fyrsta svarið (sömu svæði og í app.js).
insert into public.tilbuin_svor (fall, inntak, svar)
select 'forsida_yfirlit', jsonb_build_array(i, s), public.forsida_yfirlit_reikna(i, s)
  from (values (
    '{"hofud":[101,102,103,104,105,107,108,109,110,111,112,113,116,161,162,170,200,201,202,203,206,210,212,220,221,222,225,270],"akureyri":[600,603],"reykjanesbaer":[230,233,260,262],"selfoss":[800,801],"akranes":[300]}'::jsonb,
    '{"grimsnes":805,"sumar":311,"blaskogar":806}'::jsonb)) v(i, s);

-- 6. Kl. 03:50: eftir innlestur (~02:30), hreinsun (03:00) og mv_manadarsolur (03:35).
select cron.schedule('uppfaera-tilbuin-svor', '50 3 * * *', 'select public.uppfaera_tilbuin_svor()');

commit;
