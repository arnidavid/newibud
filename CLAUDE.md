# ibud v2 — Sumarhúsavaktin

Icelandic real estate dashboard for the Skorradalssvæðið area (postal code 311). Shows price trends, market listings, and sales data for summer houses.

## Stack

- **Frontend:** Vanilla HTML/CSS/JS — no build step, loaded directly in browser
- **Gögn:** Supabase Cloud (`nzuwplawwnlnjnbdpmei`, eu-central-2)
- **CDN/Proxy:** Cloudflare (`sumar.silfran.com`)
- **Hosting:** Hetzner VPS — `/home/arnisk/web/newibud/`

## Development Workflow

- Unnið staðbundið á Mac í `~/Projects/newibud/`
- Prófa staðbundið: `python3 verkfaeri/thjonn.py` → http://localhost:8000 (talar við **sömu** Supabase Cloud gögn og raunsíðan). Ekki `python3 -m http.server` – hann skilar 404 á síðuslóðum eins og /gata/…
- Git: `git push` frá Mac → GitHub (`github.com/arnidavid/newibud`, SSH) → `git pull` á VPS → strax live
- **Enginn Docker/scp** — síðan keyrir beint á VPS úr git repo

## Architecture

- `index.html` — layout and Chart.js canvases, script tags með `?v=N` cache-busters. Slóðir á skrár byrja á `/` (síðan er líka þjónuð á /gata/101/…)
- **Slóðir:** `/`, `/hofud`, `/skorradalur` … (`VIEW_HASH`), `/eign/<fastanúmer>`, `/gata/<postnr>/<gata>`. nginx skilar index.html fyrir þær (`verkfaeri/nginx_slodir.conf`); gamlar `#`-slóðir eru fluttar í app.js. Nýr flipi = bæta í `VIEW_HASH`, `verkfaeri/nginx_slodir.conf`, `verkfaeri/thjonn.py` og `verkfaeri/sitemap.py`; á VPS bætir `verkfaeri/setja_titla.sh` slóðinni sjálfkrafa við (les `VIEW_HASH`)
- `sitemap.xml`, `robots.txt` — búið til með `python3 verkfaeri/sitemap.py` (götur með ≥3 sölur); keyra aftur öðru hvoru
- **Ársyfirlit** `/arid/<ár>/` — tilbúin HTML-síða með tölunum í (engin köll í gagnagrunn), búin til með `python3 verkfaeri/arid.py 2026`; nginx þjónar möppunni `arid/` beint. Aldrei breyta `arid/<ár>/index.html` í höndunum. Skriftan stoppar ef setning á síðunni á ekki lengur við um gögnin (`krafa`). Deilingarmynd: `verkfaeri/arid_mynd.html`. Keyra `arid.py` aftur ef `?v` á style.css hækkar
- **Mánaðarskýrsla** `/manudur/<ár>-<mán>/` – sama aðferð: `python3 verkfaeri/manudur.py 2026-11`, eftir 10. næsta mánaðar. Setningarnar semur skriftan eftir tölunum og hún uppfærir líka tengilinn á forsíðunni. Deilingarmynd: `verkfaeri/arid_mynd.html?gogn=manudur_mynd`, keyra svo skriftuna aftur og `sitemap.py`. Hún stoppar ef mánuðurinn er ekki allur þinglýstur eða mat tveggja ára er í bland. Útlit og hjálparföll beggja skýrslna eru í `verkfaeri/skyrsla.py`
- **Titlar í HTML** (Facebook, leitarvélar án JS): nginx skiptir almenna titlinum/lýsingunni út með sub_filter. `verkfaeri/setja_titla.sh` (á VPS, notar `titlar.py`) býr það til; keyra aftur ef titli/lýsingu er breytt í index.html eða app.js, ef flipi bætist við, og öðru hvoru til að fá nýjar eignir. `K_LYSING` í app.js verður að vera eins og lýsingin í index.html
- `api.js` — Supabase/PostgREST API module (IIFE pattern, exposed as `API`)
- `app.js` — all chart rendering, data processing, UI logic
- `style.css` — styles

## Data Sources

- **Supabase** (kaupskrá) — registered property sales, materialized views for price trends
- **fasteignir.visir.is** — auglýsingar á sölu síðan 3. nóv. 2026: n8n `visir_listings_scraper` (daglega 01:30) les leitarsíður og vistar í `fastinn_listings` með `id = 'visir:<nr>'` (RPC `vista_visir`, `merkja_fjarlaegdar_visir`; sjá `migrations/2026-11-03_visir_safnari.sql`). Ný visir-lína erfir fastnum/journey_id/fyrst_birt frá samsvarandi fastinn-línu.
- **fastinn.is** (Algolia) — HÆTT 3. nóv. 2026: fastinn fór yfir í Findlane-leit sem krefst áskriftar. `fastinn_listings_scraper` óvirkt; ~154 þús. eldri fastinn-línur eru geymdar í töflunni. `fastinn_fastanumer` les enn stakar fastinn-síður (sleppir visir-línum).
- mbl.is: robots.txt bannar `/fasteignir/api/*` og `/fasteignir/leit/*` – ekki notað.

## Supabase breytingar

- `migrations/` — SQL fyrir views/RPC föll sem búin eru til í Supabase. Vista nýjar breytingar hér svo saga sé í git.
- Supabase Cloud er raunkerfi — sýna SQL og fá samþykki áður en DDL/gögnum er breytt.

## Supabase Auth

```javascript
const SUPABASE_URL = 'https://nzuwplawwnlnjnbdpmei.supabase.co/rest/v1';
// Auth: Authorization: Bearer ANON_KEY + apikey: ANON_KEY headers
// EKKI ?apikey= query param — það er legacy self-hosted pattern
```

## Deploy

```bash
# Á Mac:
git push origin master

# Á VPS:
cd /home/arnisk/web/newibud
git pull --ff-only
```

Skrárnar eru þjónaðar beint af VPS úr `/home/arnisk/web/newibud/`. Live at `https://sumar.silfran.com`.

Eftir breytingar á JS/CSS: bæta `?v=N` við script/link tags í `index.html` til cache-busting.

## Key Concepts

- `POSTNR = 311` — Skorradalssvæðið postal code
- `SUMAR` í app.js — sumarhúsasvæðin átta. `postnr` er eitt póstnúmer eða listi (`kPnr`), t.d. Eyjafjörður og Þingeyjarsveit 600–607, Rangárvallasýsla 850–861 og Hreppar og Flói 803, 804, 845, 846
- `HVERFI` — list of neighbourhoods within the area (Fitjahlíð, Dagverðarnes, Vatnsendahlíð, etc.)
- `VNV` — Icelandic CPI values by year, used for real price calculations
- **Líðandi ár:** nota `kLastYear(by)` / `kLastYearN(rows)`, aldrei hæsta ártalið beint – fyrri hluta árs sýnir síðan síðasta heila ár þar til nógu margar sölur eru komnar (`kArNog`)
- Fermetraverð (fm.verð) = price per square meter in thousands of ISK (þ.kr/m²)
- `onothaefur_samningur` — invalid/non-arm's-length contracts, filtered out
- `kaupverd` er í þúsundum ISK (þ.kr) — fastinn.is Algolia skilar fullu ISK → deila með 1000

## Þekktar gildrur

- `tegund=in.(...)` — virkar EKKI, nota `tegund=eq.Sumarhús`
- `Prefer: count=exact` — sleppa, veldur CORS preflight
- `onothaefur_samningur` — geymt sem string, nota `neq.1` ekki `is.null`
- `einflm` í kaupskrá er stærðin við söluna. Hafi eign stækkað síðan fer nýja stærðin í töfluna `eign_staerd` (fastnum, einflm), sem `saga_eignar` og `eignir_a_heimilisfangi` lesa; ekki breyta sölufærslunni
- Outlier filter alltaf: `einflm > 0 && kaupverd/einflm < 2000 && kaupverd/einflm > 10`
- **Lóðakaup:** sumarhús með kaupverð undir 30% af `fasteignamat` (mat við söluna) er líklega aðeins kaup á lóðinni og fer ekki í verð né fjölda sala. Vanti matið helst salan. Sama regla á þremur stöðum: `kLodakaup` í app.js, `sia` í `verkfaeri/skyrsla.py` og föllin í `migrations/2026-12-30_lodakaup.sql`. Ný samantekt á sumarhúsum þarf hana líka
- **Lóðir auglýstar sem sumarhús** teljast ekki „á sölu“: `mv_a_solu` sleppir sumarhúsum yfir 2.000 m² ef byggingarár vantar eða er auglýsingarárið (`migrations/2027-01-02_a_solu_lodir.sql`). Halda skilyrðinu ef hún er búin til aftur
- **Nýjar töflur/samantektir í `public` (frá 30. okt. 2026):** Supabase gefur ekki lengur sjálfkrafa aðgang. Sama migration þarf `grant select on public.X to anon;` (ef síðan les hana) og `grant select, insert, update, delete on public.X to service_role;` (ef n8n skrifar). Annars „permission denied“. Föll: `grant execute` eins og áður. Á líka við ef tafla er felld og búin til aftur
- **Tilbúin svör (`tilbuin_svor`, reiknuð kl. 03:50 með `uppfaera_tilbuin_svor`):** `forsida_yfirlit`, `sumarhus_samanburdur`, `sumarhus_solur` (allar sölur sumarhúsaflipans) og miðgildi póstnúmers í `gata_yfirlit` (`fm_pn`). Útreikningurinn er í `forsida_yfirlit_reikna`, `sumarhus_samanburdur_reikna` og `sumarhus_solur_reikna` – breyta þar, aldrei í föllunum með upphaflega nafninu. Skilyrðin fyrir `fm_pn` eru á tveimur stöðum (`gata_yfirlit` og `uppfaera_tilbuin_svor`). Eftir breytingu á gögnum eða útreikningi: `select public.uppfaera_tilbuin_svor();`. Ef svæðalistum forsíðunnar eða `SUMAR` í app.js er breytt finnst svarið ekki og reiknað er á staðnum (rétt en hægt) – þá þarf nýja línu í töfluna, sjá `migrations/2026-12-30_forsida_tilbuin.sql`, `…_sumarhus_og_gotur_tilbuin.sql`, `2026-12-31_sumarhus_solur.sql` og `2027-01-02_hreppar_og_floi_tilbuin.sql` (nýtt svæði)
- **`mv_manadarsolur` endar á `order by 1, 2, 3, 4`** – halda því ef hún er búin til aftur, annars les hver eignasíða ~250 blaðsíður í stað ~20
- **Ekki sækja nýja skráarslóð (`?v=N`) fyrr en hún er komin í loftið** – Cloudflare geymir svarið í 30 daga (`immutable`)

## API Module (`API.*`)

- `API.query(endpoint, params, options)` — single paginated GET
- `API.fetchAll(endpoint, params, options)` — auto-fetches all pages (max 50 pages safety limit). Röðunin þarf að enda á `id` (t.d. `thinglystdags.asc,id.asc`), annars getur sama lína komið á tveimur síðum og önnur týnst (Grímsnes 2014, lagað 31. des. 2026)
- `API.rpc(functionName, body)` — POST to Supabase RPC functions
- Convenience methods: `getManadarsolur` (RPC, mánaðarsamantekt), `getSolurGotur` (RPC, sölur á götum), `getKaupskra`. Auglýsingar með `API.rpc` (`auglysingar_a_solu`, `auglysing_fyrir_solu`) – aldrei sækja allar auglýsingar póstnúmers
