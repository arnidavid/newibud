-- Núverandi stærð eigna sem hafa stækkað (eða minnkað) frá síðustu sölu.
-- einflm í kaupskra er stærðin við söluna og á að standa þannig: fermetraverð sölunnar miðast við hana, og endurhleðsla
-- kaupskrár skrifar hana hvort sem er aftur. Eignasíðan og leitin sýna stærðina héðan ef hún er til, annars úr sölunni.
-- Ný eign: insert í eign_staerd með stærðinni úr fasteignaskrá.

create table public.eign_staerd (
  fastnum    text primary key,
  einflm     numeric not null check (einflm > 0),
  uppfaert   date not null default current_date
);
alter table public.eign_staerd enable row level security;
create policy "lesa eign_staerd" on public.eign_staerd for select to anon, authenticated using (true);
grant select on public.eign_staerd to anon, authenticated;
grant select, insert, update, delete on public.eign_staerd to service_role;

insert into public.eign_staerd (fastnum, einflm) values ('2029936', 162);

-- Nýtt fasteignamat sömu eignar (þ.kr). Endurhleðsla kaupskrár tekur við af þessu. Var 106950 og 107750.
update public.kaupskra set fasteignamat_gildandi = 114150, fyrirhugad_fasteignamat = 115550 where fastnum = '2029936';

-- Óbreytt nema einflm í „e“ (sölurnar sjálfar halda sinni stærð)
create or replace function public.saga_eignar(p_fastnum text)
returns json
language sql
stable
set search_path = public
as $$
  with s as (
    select * from kaupskra
     where fastnum = p_fastnum and onothaefur_samningur is distinct from '1' and kaupverd > 0
  ), e as (
    select distinct on (k.fastnum) k.fastnum, k.heimilisfang, k.postnr, k.tegund, coalesce(st.einflm, k.einflm) as einflm, k.byggar, k.fjherb,
           nullif(k.fasteignamat_gildandi, 0) as fasteignamat, nullif(k.fyrirhugad_fasteignamat, 0) as fasteignamat_2027
      from kaupskra k left join eign_staerd st on st.fastnum = k.fastnum
     where k.fastnum = p_fastnum
     order by k.fastnum, k.thinglystdags desc
  ), h as (
    select m.ar, round(sum(m.sum_fm) / nullif(sum(m.n_fm), 0)) as fm, sum(m.n_fm) as n
      from mv_manadarsolur m, e
     where m.postnr = e.postnr and m.tegund = e.tegund and m.ar >= 2006
     group by m.ar
  )
  select json_build_object(
    'eign', (select row_to_json(e) from e),
    'solur', coalesce((select json_agg(json_build_object(
                 'dags', s.thinglystdags, 'kaupverd', s.kaupverd, 'einflm', s.einflm,
                 'fm', case when s.einflm > 0 then round(s.kaupverd / s.einflm) end,
                 'mat', nullif(s.fasteignamat, 0)) order by s.thinglystdags) from s), '[]'::json),
    'hverfi', coalesce((select json_agg(json_build_object('ar', h.ar, 'fm', h.fm, 'n', h.n) order by h.ar) from h), '[]'::json),
    'augl', coalesce((select json_agg(json_build_object(
                 'fra', l.coalesce_fyrst, 'til', l.last_seen::date, 'virk', not l.removed,
                 'verd', l.verd, 'haest', l.haest_verd, 'linkur', l.linkur) order by l.coalesce_fyrst desc)
               from (select distinct on (coalesce(journey_id::text, id)) *, coalesce(fyrst_birt, first_seen)::date as coalesce_fyrst
                       from fastinn_listings where fastnum = p_fastnum
                      order by coalesce(journey_id::text, id), first_seen desc) l), '[]'::json)
  );
$$;

-- Óbreytt nema einflm
create or replace function public.eignir_a_heimilisfangi(p_heimilisfang text, p_postnr integer)
returns table(fastnum text, tegund text, einflm numeric, fjherb integer, byggar integer,
              fasteignamat bigint, fasteignamat_2027 bigint, solur bigint, sidasta_sala date)
language sql
stable
set search_path = public
as $$
  select distinct on (k.fastnum)
         k.fastnum, k.tegund, coalesce(st.einflm, k.einflm), k.fjherb, k.byggar, k.fasteignamat_gildandi,
         nullif(max(k.fyrirhugad_fasteignamat) over (partition by k.fastnum), 0),
         count(*) over (partition by k.fastnum), max(k.thinglystdags) over (partition by k.fastnum)
    from kaupskra k left join eign_staerd st on st.fastnum = k.fastnum
   where lower(k.heimilisfang) = lower(p_heimilisfang) and k.postnr = p_postnr
     and k.tegund in ('Fjölbýli', 'Sérbýli', 'Einbýli', 'Sumarhús') and k.fasteignamat_gildandi > 0
   order by k.fastnum, k.thinglystdags desc
$$;

-- Bakka: keyra föllin aftur úr 2026-10-20_saga_eignar.sql, svo drop table public.eign_staerd;
