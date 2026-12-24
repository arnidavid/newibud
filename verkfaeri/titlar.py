#!/usr/bin/env python3
"""Titlar og lýsingar sem nginx setur beint í HTML-ið (fyrir Facebook, Messenger og leitarvélar sem keyra ekki JS).

index.html er eins fyrir allar slóðir og app.js setur réttan titil eftir á. Þessi skrifta býr til nginx-stillingu
sem skiptir almenna titlinum út með sub_filter: flipar, götur og eignir fá sama titil og app.js gefur þeim.

    python3 verkfaeri/titlar.py <mappa>      → maps.conf, server.conf og gogn.map í möppuna

Á VPS sér verkfaeri/setja_titla.sh um að keyra þetta og setja skrárnar í /etc/nginx/titlar/. Keyra aftur þegar titli/lýsingu er
breytt í index.html eða app.js, þegar flipi bætist við, og öðru hvoru til að fá nýjar eignir (eign sem vantar fær
„Eign F2283842 – Fasteignavaktin“). Gleymist það birtist almenni titillinn; síðan sjálf bilar ekki.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROT = Path(__file__).resolve().parent.parent
api = (ROT / 'api.js').read_text(encoding='utf-8')
BASE = re.search(r"BASE_URL = '([^']+)'", api).group(1)
KEY = re.search(r"ANON_KEY = '([^']+)'", api).group(1)
ENDIR = ' – Fasteignavaktin'
# Sama og gata_yfirlit telur með; aðrar götur hafa enga götusíðu
TEGUNDIR = {'Fjölbýli', 'Sérbýli', 'Einbýli', 'Sumarhús'}
# Stafir sem mega ekki fara í HTML eða nginx-streng
BANNAD = re.compile(r'[<>&"\'\\$;{}\x00-\x1f\x7f]')


def saekja(params):
    url = f"{BASE}/kaupskra?{urllib.parse.urlencode(params, safe='(),.')}"
    req = urllib.request.Request(url, headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}'})
    for tilraun in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:                       # tímamörk undir álagi → reyna aftur
            if tilraun == 4:
                raise
            print(f'  endurtilraun ({e})')
            time.sleep(2 + tilraun * 3)


def flipar(app):
    """{slóð: (titill, lýsing)} úr VIEW_HASH, VIEW_TITLE og VIEW_LYSING í app.js"""
    def hlutur(nafn):
        return re.search(rf'^const {nafn} = \{{(.*?)\}};', app, re.S | re.M).group(1)
    par = r"(\w+): '([^']*)'"
    hash_, titlar = dict(re.findall(par, hlutur('VIEW_HASH'))), dict(re.findall(par, hlutur('VIEW_TITLE')))
    lys = dict(re.findall(par, hlutur('VIEW_LYSING')))
    for lykill, fall, stadur in re.findall(r"(\w+): (k\w+Lys)\('([^']*)'\)", hlutur('VIEW_LYSING')):
        snid = re.search(rf'^const {fall} = stadur => `([^`]*)`;', app, re.M).group(1)
        lys[lykill] = snid.replace('${stadur}', stadur)
    ut = {'/' + hash_[v]: (titlar[v] + ENDIR, lys[v]) for v in hash_ if v not in ('yfirlit', 'gata')}
    assert len(ut) >= 12 and not any('${' in t + l for t, l in ut.values()), 'flipar í app.js lásust ekki rétt'
    return ut


def lesa_bil(b):
    """Allar sölur með id sem byrjar á hex-stafnum b (id er uuid → síða eftir síðu raðað á id)"""
    ut, fra = [], f'gte.{b:x}0000000-0000-0000-0000-000000000000'
    til = [('id', f'lt.{b + 1:x}0000000-0000-0000-0000-000000000000')] if b < 15 else []
    while True:
        rows = saekja([('select', 'id,fastnum,heimilisfang,postnr,gata,tegund,thinglystdags,kaupverd,einflm,onothaefur_samningur'),
                       ('order', 'id'), ('limit', 1000), ('id', fra), *til])
        ut += rows
        if len(rows) < 1000:
            return ut
        fra = f"gt.{rows[-1]['id']}"


def eignir_og_gotur():
    eignir, gotur = {}, {}
    with ThreadPoolExecutor(4) as ex:                # fjögur köll í einu, svo gagnagrunnurinn finni lítið fyrir þessu
        allar = [r for bil in ex.map(lesa_bil, range(16)) for r in bil]
    for r in allar:
        h, p, f, g = r['heimilisfang'], r['postnr'], str(r['fastnum'] or ''), r['gata']
        dags = r['thinglystdags'] or ''
        if h and p and re.fullmatch(r'\d{7}', f) and dags >= eignir.get(f, ('',))[0]:
            eignir[f] = (dags, f'{h.strip()}, {p}')
        if (g and p and r['tegund'] in TEGUNDIR and r['onothaefur_samningur'] != '1'
                and (r['kaupverd'] or 0) > 0 and (r['einflm'] or 0) > 0):
            gotur[f'/gata/{p}/{g}'] = f'{g}, {p}'
    print(f'  {len(allar)} sölur lesnar')
    return eignir, gotur


def main():
    ut = Path(sys.argv[1])
    ut.mkdir(parents=True, exist_ok=True)
    html, app = (ROT / 'index.html').read_text(encoding='utf-8'), (ROT / 'app.js').read_text(encoding='utf-8')
    titill = re.search(r'<title>(.*?)</title>', html).group(1)
    lysing = re.search(r'<meta name="description" content="(.*?)">', html).group(1)
    merki = [(f'<title>{titill}</title>', '<title>$deili_titill</title>'),
             (f'<meta property="og:title" content="{titill}">', '<meta property="og:title" content="$deili_titill">'),
             (f'<meta name="description" content="{lysing}">', '<meta name="description" content="$deili_lysing">'),
             (f'<meta property="og:description" content="{lysing}">', '<meta property="og:description" content="$deili_lysing">')]
    for leita, _ in merki:
        assert html.count(leita) == 1, f'fannst ekki einu sinni í index.html: {leita[:60]}'
    fl = flipar(app)
    for t in [titill, lysing, *(x for v in fl.values() for x in v)]:
        assert not BANNAD.search(t), f'óleyfilegur stafur: {t}'

    print('Les sölur …')
    eignir, gotur = eignir_og_gotur()
    assert len(eignir) > 100000 and len(gotur) > 5000, f'of fáar línur: {len(eignir)} eignir, {len(gotur)} götur'
    linur, sleppt, sed = [], 0, set()
    for slod, nafn, vidbot in [*((f'/eign/{f}', v[1], f' (F{f})') for f, v in sorted(eignir.items())),
                               *((s, v, '') for s, v in sorted(gotur.items()))]:
        lykill = slod.encode().lower()               # nginx ber saman lykla án tillits til há-/lágstafa (ASCII)
        if BANNAD.search(slod + nafn) or lykill in sed:
            sleppt += 1
            continue
        sed.add(lykill)
        linur.append(f'"{slod}" "{nafn}{vidbot}{ENDIR}";')

    maps = ['# Búið til með verkfaeri/titlar.py – ekki breyta hér', '',
            'map_hash_max_size 524288;', 'map_hash_bucket_size 256;', '',
            'map $sida $deili_titill {', f'    default "{titill}";',
            '    include /etc/nginx/titlar/gogn.map;',
            *(f'    "{s}" "{t}";' for s, (t, _) in fl.items()),
            f'    "~^/eign/(?<deili_fnr>[0-9]{{7}})$" "Eign F$deili_fnr{ENDIR}";', '}', '',
            'map $sida $deili_lysing {', f'    default "{lysing}";',
            *(f'    "{s}" "{l}";' for s, (_, l) in fl.items()),
            '    "~^/eign/(?<deili_fnr2>[0-9]{7})$" "Sölusaga og verðmat fasteignar F$deili_fnr2: þinglýstar sölur, fermetraverð borið saman við hverfið og fasteignamat.";',
            # Gatan kemur úr slóðinni: allt sem gæti brotist út úr content="…" er útilokað
            '    "~^/gata/(?<deili_pn>[0-9]{3})/(?<deili_gata>[^/<>&\\"\'\\x00-\\x1f]{1,60})$" "$deili_gata í póstnúmeri $deili_pn: fasteignaverð, þinglýstar sölur, fermetraverð og eignir á sölu í götunni.";',
            '}', '']
    server = ['# Búið til með verkfaeri/titlar.py – ekki breyta hér',
              '# $sida geymir upphaflegu slóðina (try_files breytir $uri í /index.html)',
              'set $sida $uri;', *(f"sub_filter '{a}' '{b}';" for a, b in merki), '']
    for nafn, efni in [('gogn.map', linur + ['']), ('maps.conf', maps), ('server.conf', server)]:
        (ut / nafn).write_text('\n'.join(efni), encoding='utf-8')
    print(f'{len(eignir)} eignir, {len(gotur)} götur, {len(fl)} flipar → {ut} ({sleppt} sleppt)')


if __name__ == '__main__':
    main()
