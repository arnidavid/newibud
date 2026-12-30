-- Næturhreinsun á kaupskra (KEYRT 30. des. 2026)
--
-- Vélin heldur aðeins litlum hluta gagnanna í minni, svo hraði kalls ræðst af fjölda blaðsíðna sem það les.
-- Nýjar sölur koma inn um kl. 02:30 en sjálfvirk hreinsun fór aðeins af stað á nokkurra vikna fresti (síðast
-- 22. nóv.). Á meðan voru síður með nýjustu sölunum ekki merktar „allar línur sýnilegar“ (54 % voru það) og
-- index-only scan fletti þá upp í töflunni fyrir hverja sölu.
--
-- Mælt fyrir / eftir (blaðsíður; ms með kalt minni):
--   get_verdmat Fjölbýli 108         1.361 →   378 síður, 1.082 →   361 ms
--   get_verdmat Sumarhús 311           443 →    36 síður,   256 →    26 ms
--   gata_yfirlit Fellsmúli           2.368 → 1.612 síður, 1.285 →   997 ms
--   get_verd_staerd_aldur (hofud)    5.714 → 3.297 síður, 1.502 → 1.068 ms
--   forsida_yfirlit                  7.347 → 6.763 síður, óbreytt (2,2–2,7 sek.)
--   sumarhus_samanburdur, saga_eignar: óbreytt
--
-- VACUUM má ekki vera inni í transaction: keyra hvora skipun fyrir sig (ekki með apply_migration).
-- Cron er í UTC (Ísland = UTC). 03:00 er á eftir innlestrinum og á undan mv_manadarsolur (03:35).
--
-- Bakka:
--   select cron.unschedule('hreinsa-kaupskra');

vacuum (analyze) public.kaupskra;

select cron.schedule('hreinsa-kaupskra', '0 3 * * *', 'vacuum (analyze) public.kaupskra');
