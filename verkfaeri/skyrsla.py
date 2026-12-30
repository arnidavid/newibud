"""Sameiginlegt fyrir tilbúnu skýrslusíðurnar: arid.py (/arid/<ár>/) og manudur.py (/manudur/<ár>-<mán>/).

Svæðin, gagnasókn með opinbera lyklinum (úr api.js), snið talna og íslenskra setninga, útlit og umgjörð síðunnar.
Ekki keyrt eitt og sér. Eftir breytingu hér þarf að keyra báðar skrifturnar aftur svo síðurnar haldist eins.
"""
import hashlib
import html
import json
import re
import statistics
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
VEFUR = 'https://sumar.silfran.com'
api = (ROT / 'api.js').read_text(encoding='utf-8')
app = (ROT / 'app.js').read_text(encoding='utf-8')
index = (ROT / 'index.html').read_text(encoding='utf-8')
BASE = re.search(r"BASE_URL = '([^']+)'", api).group(1)
KEY = re.search(r"ANON_KEY = '([^']+)'", api).group(1)
IBUDIR = ['Fjölbýli', 'Sérbýli', 'Einbýli']
MAN = ['janúar', 'febrúar', 'mars', 'apríl', 'maí', 'júní', 'júlí', 'ágúst', 'september', 'október', 'nóvember', 'desember']
MAN_ST = ['jan', 'feb', 'mar', 'apr', 'maí', 'jún', 'júl', 'ágú', 'sep', 'okt', 'nóv', 'des']

# Svæðin eins og í SVAEDI og SUMAR í app.js: lykill, nafn, slóð, staðarorð, litir
SVAEDI = [('hofud', 'Höfuðborgarsvæðið', 'hofud', '--k-hofud'), ('akureyri', 'Akureyri', 'akureyri', '--k-aku'),
          ('reykjanesbaer', 'Reykjanesbær', 'reykjanesbaer', '--k-rnb'), ('selfoss', 'Selfoss', 'selfoss', '--k-sel'),
          ('akranes', 'Akranes', 'akranes', '--k-akr')]
SUMAR = [(805, 'Grímsnes', 'grimsnes', '--k-grim'), (806, 'Bláskógabyggð', 'blaskogabyggd', '--k-blask'),
         (311, 'Skorradalur og nágrenni', 'skorradalur', '--k-skorr')]


# ---------------------------------------------------------------- gögn
def opna(slod, body=None):
    req = urllib.request.Request(f'{BASE}/{slod}', data=json.dumps(body).encode() if body is not None else None,
                                 headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json'})
    for tilraun in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:                       # tímamörk undir álagi → reyna aftur
            if tilraun == 3:
                raise
            print(f'  endurtilraun ({e})')
            time.sleep(2 + tilraun * 3)


def solur(bil):
    tegund, fra, til = bil
    ut, sidasta = [], None                           # id er uuid → síða eftir síðu raðað á id
    while True:
        q = [('select', 'id,heimilisfang,gata,postnr,tegund,kaupverd,einflm,byggar,thinglystdags,fasteignamat,fasteignamat_gildandi,fastnum,onothaefur_samningur'),
             ('tegund', f'eq.{tegund}'), ('thinglystdags', f'gte.{fra}'), ('thinglystdags', f'lt.{til}'), ('order', 'id'), ('limit', 1000)]
        if sidasta:
            q.append(('id', f'gt.{sidasta}'))
        d = opna('kaupskra?' + urllib.parse.urlencode(q))
        ut += d
        if len(d) < 1000:
            return ut
        sidasta = d[-1]['id']


def sia(allar):
    """Sama síun og á síðunni: ónothæfir samningar og lóðakaup sumarhúsa (kLodakaup í app.js) út, fermetraverð 10–2.000 þ.kr"""
    S = []
    for r in allar:
        if r['onothaefur_samningur'] == '1' or not (r['einflm'] or 0) > 0 or not (r['kaupverd'] or 0) > 500:
            continue
        r['fm'], r['ar'], r['man'] = r['kaupverd'] / r['einflm'], int(r['thinglystdags'][:4]), int(r['thinglystdags'][5:7])
        r['sumar'] = r['tegund'] == 'Sumarhús'
        if r['sumar'] and r['kaupverd'] < .3 * (r['fasteignamat'] or 0):
            continue
        if 10 < r['fm'] < 2000:
            S.append(r)
    return S


postnr = {k: [int(x) for x in re.search(rf"^  {k}: \{{.*?allt: \[([^\]]+)\]", app, re.S | re.M).group(1).split(',')] for k, *_ in SVAEDI}
nofn = {int(p): n for p, n in re.findall(r"\[(\d{3}), '([^']+)'\]", re.search(r'const VM_POSTNR = \[(.*?)\n\];', app, re.S).group(1))}


# ---------------------------------------------------------------- útreikningar
def krafa(satt, setning):
    if not satt:
        sys.exit(f'HÆTT VIÐ: þessi setning á ekki lengur við um gögnin og þarf að endurskrifa í {Path(sys.argv[0]).name}:\n  {setning}\nEngu var breytt.')


pct = lambda b, a: (b / a - 1) * 100
midg = statistics.median
medal_fm = lambda l: statistics.mean(r['fm'] for r in l)


def mathlutfall(l, byggt_fyrir):
    """Söluverð / gildandi fasteignamat eldri eigna: sama mælistika bæði árin, óháð stærð og gerð þess sem seldist"""
    v = [(r['kaupverd'] / r['fasteignamat_gildandi']) for r in l if (r['fasteignamat_gildandi'] or 0) > 0 and r['byggar'] and r['byggar'] < byggt_fyrir]
    return [x for x in v if .5 < x < 2]


# ---------------------------------------------------------------- snið
e = html.escape
tala = lambda n: f'{round(n):,}'.replace(',', '.')
auka = lambda v: f'{v:.1f}'.replace('.', ',')
merki = lambda v: '+' if round(v) > 0 else '−' if round(v) < 0 else '±'
breyt = lambda v: f'{merki(v)}{abs(round(v))}%'
breyt1 = lambda v: ('+' if v >= .05 else '−' if v <= -.05 else '±') + auka(abs(v)) + '%'
STADUR = {'Reykjavík': 'Reykjavík', 'Garðabær': 'Garðabæ', 'Hafnarfjörður': 'Hafnarfirði', 'Selfoss': 'Selfossi', 'Akranes': 'Akranesi',
          'Kópavogur': 'Kópavogi', 'Mosfellsbær': 'Mosfellsbæ', 'Seltjarnarnes': 'Seltjarnarnesi', 'Reykjanesbær': 'Reykjanesbæ'}
baer = lambda p: re.sub(r'\s*\(.*\)$', '', nofn[p])
i_stad = lambda p: f'{p} {STADUR.get(baer(p), baer(p))}'
og = lambda l: l[0] if len(l) == 1 else ', '.join(l[:-1]) + ' og ' + l[-1]
gata_slod = lambda p, g: f'/gata/{p}/{urllib.parse.quote(g)}'


def reitir(punktar):
    """Ósýnilegir reitir yfir línuriti: tölurnar birtast þegar bent er á punkt eða ýtt á hann í síma"""
    n = len(punktar)
    return ''.join(f'<span class="a-hit{" v" if i < n / 3 else " h" if i >= n * 2 / 3 else ""}" style="left:{l};width:calc((100% - var(--gut)) / {n - 1})"><span>{t}</span></span>' for i, (l, t) in enumerate(punktar))


# ---------------------------------------------------------------- umgjörð síðunnar
merkid = re.search(r'<svg class="brand-mark".*?</svg>', index, re.S).group(0)
stilar = re.search(r'/style\.css\?v=\d+', index).group(0)
letur = re.search(r'<link rel="preconnect".*?rel="stylesheet">', index, re.S).group(0)
kpi = lambda dt, kv, ks: f'<div><dt>{dt}</dt><dd class="k-kv">{kv}</dd><dd class="k-ks">{ks}</dd></div>'
STILL = '''  .tabs a.tab-btn { text-decoration: none; display: inline-flex; align-items: center; }
  main { color: var(--k-ink); }
  .a-hero { padding: 40px 0 30px; display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 20px 40px; }
  .a-hero .k-h1 { font-size: clamp(42px, 7vw, 76px); letter-spacing: -.03em; line-height: 1; margin-bottom: 18px; }
  .a-hero .k-lead { font-size: 20px; max-width: 720px; color: var(--k-ink); }
  .a-deila { font: inherit; font-size: 15px; font-weight: 700; min-height: 48px; padding: 0 20px; border: 1px solid var(--k-ink); background: var(--k-ink); color: var(--k-paper); cursor: pointer; }
  .a-deila:hover { background: #33454f; }
  .a-deila:focus-visible, main a:focus-visible { outline: 3px solid #2f5f8a; outline-offset: 2px; }
  .a-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .a-kpis-h { font-size: 14px; color: var(--k-muted); margin: 0 0 8px; }
  .a-sec { margin-top: 64px; color: var(--k-ink); }
  .a-sec h2 { font-size: 30px; font-weight: 800; letter-spacing: -.5px; line-height: 1.15; border-top: 2px solid var(--k-ink); padding-top: 16px; }
  .a-sec h3 { font-size: 18px; font-weight: 700; }
  .a-p { margin: 10px 0 22px; font-size: 17px; line-height: 1.55; max-width: 680px; }
  .a-smatt { margin-top: 14px; font-size: 14px; line-height: 1.5; color: var(--k-muted); max-width: 680px; }
  .a-sec .k-tall svg { height: clamp(220px, 34vw, 340px); }
  .a-skyr { display: flex; flex-wrap: wrap; gap: 6px 22px; font-size: 14px; color: var(--k-muted); margin-bottom: 26px; }
  .a-skyr i { display: inline-block; width: 22px; height: 0; border-top: 3px solid var(--k-hofud); margin-right: 8px; vertical-align: middle; }
  .a-skyr i.b { border-top: 2px dashed var(--k-ink); } .a-skyr i.k { height: 12px; width: 12px; border: 0; background: var(--k-hofud); } .a-skyr i.k2 { height: 12px; width: 12px; border: 0; background: #D3A583; }
  .a-tbl { width: 100%; border-collapse: collapse; font-size: 16px; }
  .a-tbl thead th { font-size: 13px; font-weight: 500; color: var(--k-muted); text-align: left; padding: 0 10px 8px; vertical-align: bottom; }
  .a-tbl thead th:first-child { font-weight: 500; }
  .a-tbl tbody tr { border-top: 1px solid var(--k-hair); }
  .a-tbl th, .a-tbl td { padding: 12px 10px; } .a-tbl .r { text-align: right; }
  .a-tbl th:first-child { padding-left: 0; text-align: left; } .a-tbl tbody th { font-weight: 700; } .a-tbl td:last-child, .a-tbl th:last-child { padding-right: 0; }
  .a-n { display: flex; gap: 10px; } .a-n i { flex: 0 0 18px; height: 4px; margin-top: .52em; }
  .a-tbl a { color: inherit; text-decoration: none; } .a-tbl a:hover { text-decoration: underline; text-underline-offset: 3px; }
  .a-st { font-size: 24px; font-weight: 800; letter-spacing: -.4px; }
  .a-land { border-top: 1px solid var(--k-ink) !important; }
  .a-hv ol, .a-fm { list-style: none; }
  .a-hv li a, .a-hv .a-vnv, .a-fm li { display: grid; grid-template-columns: 170px 1fr 62px; align-items: center; gap: 14px; min-height: 28px; color: inherit; text-decoration: none; }
  .a-hv li a:hover .a-l { text-decoration: underline; text-underline-offset: 3px; }
  .a-l { font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .a-v { font-size: 15px; font-weight: 700; text-align: right; white-space: nowrap; }
  .a-t { position: relative; display: block; height: 100%; min-height: 28px; }
  .a-t i { position: absolute; top: 7px; height: 14px; }
  .a-hv .a-t::before, .a-hv .a-t::after { content: ""; position: absolute; top: 0; bottom: 0; }
  .a-hv .a-t::before { left: var(--nul); border-left: 1px solid var(--k-ink); }
  .a-hv .a-t::after { left: var(--vnv); border-left: 2px dashed var(--k-ink); }
  .a-vnv b { position: absolute; left: var(--vnv); bottom: 6px; transform: translateX(-100%); padding-right: 10px; font-size: 14px; white-space: nowrap; }
  .a-vnv .a-t::before { display: none; }
  .a-fm { max-width: 760px; } .a-fm li { min-height: 34px; } .a-fm .a-t { min-height: 34px; } .a-fm .a-t i { left: 0; top: 7px; height: 20px; }
  .a-two { display: grid; grid-template-columns: 1fr 1fr; gap: 40px 64px; } .a-two > * { min-width: 0; }
  .a-two .a-p { font-size: 16px; }
  .a-man { display: grid; grid-template-columns: repeat(12, 1fr); gap: 8px; height: 244px; border-bottom: 0; }
  .a-man > div { position: relative; display: flex; align-items: flex-end; gap: 2px; height: 220px; border-bottom: 1px solid var(--k-ink); }
  .a-man i { flex: 1; background: #D3A583; } .a-man i.nu { background: var(--k-hofud); }
  .a-man span { position: absolute; bottom: -22px; left: 50%; transform: translateX(-50%); font-size: 12px; color: var(--k-muted); }
  .a-as { margin: 0 0 26px; } .a-as svg { height: 220px !important; }
  .a-pl { position: absolute; transform: translate(-50%, -165%); font-size: 15px; font-weight: 700; color: var(--k-hofud-tx); } .a-pl.h { transform: translate(-100%, 45%); }
  .a-lok { position: absolute; right: 0; transform: translateY(-100%); font-size: 13px; font-weight: 700; color: var(--k-hofud-tx); }
  main { overflow-x: clip; }   /* snertiflötur síðasta punktsins nær út fyrir grafið og mátti ekki breikka síðuna */
  .a-hit { position: absolute; top: 0; bottom: 0; transform: translateX(-50%); }
  .a-hit::before { content: ""; position: absolute; top: 0; bottom: 0; left: 50%; border-left: 1px solid var(--k-ink); opacity: 0; }
  .a-hit > span, .a-man em { position: absolute; z-index: 2; top: 8px; left: 50%; transform: translateX(-50%); padding: 8px 12px; background: var(--k-ink); color: var(--k-paper); font-size: 13px; font-style: normal; line-height: 1.45; white-space: nowrap; pointer-events: none; opacity: 0; }
  .a-hit.v > span, .a-man .v em { left: calc(50% + 8px); transform: none; } .a-hit.h > span, .a-man .h em { left: auto; right: calc(50% + 8px); transform: none; }
  .k-tall .a-hit > span { top: auto; bottom: 12px; }
  .a-hit:hover::before { opacity: .5; } .a-hit:hover > span, .a-man > div:hover em { opacity: 1; }
  .a-met { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .a-met a { color: var(--k-ink); text-underline-offset: 3px; }
  .a-loka { margin-top: 64px; padding: 26px 0; border-top: 2px solid var(--k-ink); border-bottom: 1px solid var(--k-rule); display: flex; flex-wrap: wrap; gap: 14px 40px; align-items: center; justify-content: space-between; color: var(--k-ink); }
  .a-loka h2 { font-size: 26px; font-weight: 800; letter-spacing: -.4px; } .a-loka p { margin-top: 4px; color: var(--k-muted); font-size: 15px; }
  .a-loka a { display: inline-flex; align-items: center; min-height: 48px; padding: 0 20px; background: var(--k-ink); color: var(--k-paper); font-size: 15px; font-weight: 700; text-decoration: none; }
  @media (max-width: 760px) {
    .a-hero .k-lead { font-size: 18px; } .a-sec { margin-top: 48px; } .a-sec h2 { font-size: 26px; }
    .a-kpis { grid-template-columns: 1fr 1fr; } .a-kpis > div:first-child { grid-column: auto; } .a-lok span { display: none; } .a-met, .a-two { grid-template-columns: 1fr; }
    .a-hv li a, .a-hv .a-vnv, .a-fm li { grid-template-columns: 130px 1fr 50px; gap: 8px; } .a-l, .a-v { font-size: 14px; }
    .a-man { gap: 4px; } .a-man i { min-width: 0; }
    .a-tbl { font-size: 15px; } .a-tbl th, .a-tbl td { padding: 11px 5px; } .a-tbl thead th { font-size: 12px; padding: 0 5px 8px; }
    .a-n { gap: 6px; } .a-n i { flex-basis: 10px; } .a-st { font-size: 19px; }
    .a-sv .a-nh { display: none; } .a-sv { font-size: 14px; } .a-sv th, .a-sv td { padding-left: 3px; padding-right: 3px; }
  }
  @media (max-width: 350px) { .a-tbl, .a-sv { font-size: 13px; } .a-tbl thead th { font-size: 11px; } .a-n i { display: none; } .a-tbl th, .a-tbl td { padding-left: 2px; padding-right: 2px; } .a-st { font-size: 16px; } }
'''


def mynd_slod(mappa, slod):
    """Slóð deilingarmyndar með ?v úr innihaldi hennar (Cloudflare geymir myndir í 30 daga)"""
    mynd = mappa / 'deilimynd.png'
    return f"{slod}deilimynd.png?v={hashlib.sha1(mynd.read_bytes()).hexdigest()[:8] if mynd.exists() else '0'}"


def sida(skipun, slod, titill, lysing, mynd, mynd_alt, efni, still=''):
    """Öll HTML-síðan utan um efnið (það sem fer í <main>)"""
    return f'''<!DOCTYPE html>
<!-- Búið til með {skipun} – ekki breyta hér -->
<html lang="is">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{titill} – Fasteignavaktin</title>
<meta name="description" content="{lysing}">
<link rel="canonical" href="{slod}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#F2F4F1">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Fasteignavaktin">
<meta property="og:url" content="{slod}">
<meta property="og:title" content="{titill}">
<meta property="og:description" content="{lysing}">
<meta property="og:image" content="{mynd}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{mynd_alt}">
<meta property="og:locale" content="is_IS">
<meta name="twitter:card" content="summary_large_image">
<script defer data-domain="sumar.silfran.com" src="/js/script.js"></script>
{letur}
<link rel="stylesheet" href="{stilar}">
<style>
{STILL}{still}</style>
</head>
<body>
<header class="site-hd">
  <div class="hd-in">
    <a class="brand" href="/" aria-label="Fasteignavaktin – yfirlit">
      {merkid}
      <span class="brand-name">Fasteignavaktin</span>
    </a>
    <nav class="tabs" aria-label="Aðalvalmynd">
      <a class="tab-btn" href="/">Yfirlit</a>
      <a class="tab-btn" href="/hofud">Svæði</a>
      <a class="tab-btn" href="/skorradalur">Sumarhús</a>
      <a class="tab-btn" href="/markadshiti">Markaðshiti</a>
      <a class="tab-btn" href="/verdmat">Verðmat</a>
    </nav>
  </div>
</header>

<main>
{efni}
  <p class="k-uppruni">Byggir á upplýsingum frá HMS og Hagstofu Íslands.</p>
</main>

<script>
(() => {{
  const b = document.getElementById('a-deila'), url = '{slod}', txt = b.textContent;
  if (!navigator.share && !navigator.clipboard) return;
  b.hidden = false;
  b.addEventListener('click', async () => {{
    try {{
      if (navigator.share) return await navigator.share({{ title: document.title, url }});
      await navigator.clipboard.writeText(url);
      b.textContent = 'Slóðin er afrituð';
      setTimeout(() => {{ b.textContent = txt; }}, 2500);
    }} catch {{ /* notandinn hætti við */ }}
  }});
}})();
</script>
</body>
</html>
'''
