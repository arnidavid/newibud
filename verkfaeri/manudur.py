#!/usr/bin/env python3
"""Býr til mánaðarskýrsluna /manudur/<ár>-<mán>/ – tilbúna HTML-síðu eins og ársyfirlitið (arid.py).

    python3 verkfaeri/manudur.py 2026-11     → manudur/2026-11/index.html, verkfaeri/manudur_mynd.json og tengill á forsíðu
    python3 verkfaeri/manudur.py             → síðasti heili mánuður
    … --drog                                 → skrifar aðeins síðuna, þótt mánuðurinn sé ekki nógu heill (til prófana)

Keyra eftir 10. næsta mánaðar: þá eru um 96 % kaupsamninga mánaðarins þinglýst. Endurgera svo myndina
(verkfaeri/arid_mynd.html?gogn=manudur_mynd) og keyra einu sinni enn svo slóð hennar fái nýtt ?v.

Setningarnar semur skriftan eftir tölunum. Reglurnar að baki (mælt á 27 mánuðum, des. 2026):
  * Verðbreyting er aldrei reiknuð á einn mánuð, heldur síðustu þrjá á móti sömu þremur árið áður, og miðað við
    fasteignamat. Meðalfermetraverð eins mánaðar hoppar um 10–19 % á Akureyri eftir því hvað selst.
  * Sé breytingin innan óvissu „stóð verðið nánast í stað“.
  * Svæði fá verðbreytingu aðeins með ≥ 80 mældar sölur á báðum tímabilum, annars strik.
"""
import json
import random
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date

sys.dont_write_bytecode = True
from skyrsla import *   # svæðin, gagnasókn, snið og umgjörð (sameiginlegt með arid.py)

DROG = '--drog' in sys.argv
valid = [a for a in sys.argv[1:] if re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])', a)]
rong = [a for a in sys.argv[1:] if a != '--drog' and a not in valid]
if rong:
    sys.exit(f'Skil ekki {" ".join(rong)}. Mánuðurinn er skrifaður svona: 2026-11')
idag = date.today()
AR, MANN = map(int, valid[0].split('-')) if valid else (idag.year - (idag.month == 1), (idag.month - 2) % 12 + 1)


def faera(ar, man, d):
    """Mánuður d mánuðum síðar (eða fyrr): faera(2026, 1, -2) → (2025, 11)"""
    t = ar * 12 + man - 1 + d
    return t // 12, t % 12 + 1


lykill = lambda am: f'{am[0]}-{am[1]:02d}'
NU, FYRRA_M, NAESTI = (AR, MANN), (AR - 1, MANN), faera(AR, MANN, 1)
FYRRA, NAFN = AR - 1, MAN[MANN - 1]
i_fyrra = f'í {NAFN} {FYRRA}'

# Bæir utan listans í verðmatinu (app.js), svo póstnúmer standi ekki ein og sér á síðunni
for p, n in {240: 'Grindavík', 320: 'Reykholt', 340: 'Stykkishólmur', 350: 'Grundarfjörður', 355: 'Ólafsvík', 360: 'Hellissandur', 370: 'Búðardalur',
             400: 'Ísafjörður', 415: 'Bolungarvík', 450: 'Patreksfjörður', 530: 'Hvammstangi', 540: 'Blönduós', 550: 'Sauðárkrókur', 580: 'Siglufjörður',
             606: 'Akureyri', 607: 'Akureyri', 620: 'Dalvík', 625: 'Ólafsfjörður', 640: 'Húsavík', 641: 'Húsavík', 690: 'Vopnafjörður', 700: 'Egilsstaðir', 701: 'Egilsstaðir',
             710: 'Seyðisfjörður', 730: 'Reyðarfjörður', 735: 'Eskifjörður', 740: 'Neskaupstaður', 750: 'Fáskrúðsfjörður', 780: 'Höfn', 781: 'Höfn', 801: 'Selfoss',
             803: 'Selfoss', 804: 'Selfoss', 810: 'Hveragerði', 815: 'Þorlákshöfn', 816: 'Ölfus', 820: 'Eyrarbakki', 825: 'Stokkseyri', 840: 'Laugarvatn', 845: 'Flúðir',
             850: 'Hella', 851: 'Hella', 860: 'Hvolsvöllur', 861: 'Hvolsvöllur', 870: 'Vík', 880: 'Kirkjubæjarklaustur', 900: 'Vestmannaeyjar'}.items():
    nofn.setdefault(p, n)

# ---------------------------------------------------------------- gögn
upphaf = faera(AR, MANN, -26)                        # 13 punktar × 3 mánaða gluggi × sami tími árið áður
bil = [(t, lykill(faera(*upphaf, d)) + '-01', lykill(faera(*upphaf, d + 3)) + '-01') for t in IBUDIR + ['Sumarhús'] for d in range(0, 28, 3)]
with ThreadPoolExecutor(4) as ex:
    allar = [r for hluti in ex.map(solur, bil) for r in hluti]
S = sia(allar)
TIL = max(r['thinglystdags'] for r in S)
if TIL < f'{lykill(NAESTI)}-08' and not DROG:
    sys.exit(f'HÆTT VIÐ: síðasta þinglýsta sala er frá {TIL}. Bíða þar til sölur eru komnar fram yfir {lykill(NAESTI)}-08, '
             'því hluti kaupsamninga mánaðarins er enn óþinglýstur (eða keyra með --drog).\nEngu var breytt.')

# Fasteignamatið verður að vera frá sama ári í öllum röðum. Sölur á gildandi matsári hafa sama mat við sölu og núna
# (91–99 %), önnur ár 0 %. Séu tvö ár þannig er matið blandað: nýjar raðir með nýju mati en þær eldri óuppfærðar.
sama = defaultdict(list)
for r in S:
    if r['fasteignamat'] and r['fasteignamat_gildandi']:
        sama[r['thinglystdags'][:7]].append(r['fasteignamat'] == r['fasteignamat_gildandi'])
hlutfoll = {k: sum(v) / len(v) for k, v in sama.items() if len(v) >= 20}
if any(.2 < h < .8 for h in hlutfoll.values()) or len({k[:4] for k, h in hlutfoll.items() if h >= .8}) > 1:
    sys.exit('HÆTT VIÐ: fasteignamat í kaupskránni er frá tveimur árum í bland. Endurhlaða þarf kaupskrána fyrst '
             '(sjá VERKEFNI.md, „Eftir 1. jan.“).\nEngu var breytt.')

man = defaultdict(list)                              # (svæði, ár, mánuður) → sölur; 'land' = öll sumarhús
for r in S:
    if r['sumar']:
        man['land', r['ar'], r['man']].append(r)
    else:
        for k, *_ in SVAEDI:
            if r['postnr'] in postnr[k]:
                man[k, r['ar'], r['man']].append(r)
hiti = {h['timabil'][:7]: h for h in opna(f'markadshiti?select=timabil,n,yfir_asettu,soluhlutfall,dagar&svaedi=eq.hofud&gerd=eq.manudur&timabil=lte.{lykill(NU)}-01&order=timabil')
        if h['yfir_asettu'] is not None}

if lykill(NU) not in hiti or len(hiti) < 2:
    sys.exit(f'HÆTT VIÐ: tölur um ásett verð vantar fyrir {NAFN} {AR} (þær ná aftur til janúar 2025, svo febrúar 2025 er elsta skýrslan).\nEngu var breytt.')


def verdlagsvisitala():
    fyrirspurn = {'query': [{'code': 'Vísitala', 'selection': {'filter': 'item', 'values': ['CPI']}},
                            {'code': 'Liður', 'selection': {'filter': 'item', 'values': ['index']}}], 'response': {'format': 'json'}}
    req = urllib.request.Request('https://px.hagstofa.is/pxis/api/v1/is/Efnahagur/visitolur/1_vnv/1_vnv/VIS01000.px',
                                 data=json.dumps(fyrirspurn).encode(), headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.loads(r.read().decode('utf-8-sig'))['data']
    return {(int(x['key'][0][:4]), int(x['key'][0][5:])): float(x['values'][0]) for x in d if re.fullmatch(r'[\d.]+', x['values'][0])}


VNV = verdlagsvisitala()
if NU not in VNV:
    sys.exit(f'HÆTT VIÐ: vísitala neysluverðs fyrir {NAFN} {AR} er ekki komin.\nEngu var breytt.')


# ---------------------------------------------------------------- útreikningar
gluggi = lambda am: [faera(*am, -d) for d in range(3)]
ari_fyrr = lambda am: (am[0] - 1, am[1])


def verdbreyting(k, am):
    """Ársbreyting verðs miðað við fasteignamat, þrír mánuðir saman. Skilar (breyting, fjöldi, óvissa) með 90 % óvissubili"""
    b, a = ([x for m in gl for x in mathlutfall(man[(k, *m)], am[0] - 3)] for gl in (gluggi(am), gluggi(ari_fyrr(am))))
    if min(len(a), len(b)) < 80:
        return None, min(len(a), len(b)), None
    slembi = random.Random(1)                        # fast fræ: sömu gögn gefa alltaf sömu síðu
    l = sorted(pct(midg(slembi.choices(b, k=len(b))), midg(slembi.choices(a, k=len(a)))) for _ in range(300)) if am == NU else None
    return pct(midg(b), midg(a)), min(len(a), len(b)), (l[284] - l[15]) / 2 if l else None


def verdlagsbreyting(am):
    return pct(sum(VNV[m] for m in gluggi(am)), sum(VNV[m] for m in gluggi(ari_fyrr(am))))


MANUDIR = [faera(AR, MANN, -d) for d in range(12, -1, -1)]
verd = {m: verdbreyting('hofud', m)[0] for m in MANUDIR}
verdlag = {m: verdlagsbreyting(m) for m in MANUDIR}
V, _, OV = verdbreyting('hofud', NU)
VL, RAUN = verdlag[NU], pct(1 + V / 100, 1 + verdlag[NU] / 100)
fra_aramotum = lambda k, ar: sum(len(man[k, ar, m]) for m in range(1, MANN + 1))
svaedi = []
for k, nafn, slod, litur in SVAEDI:
    v, _, o = verdbreyting(k, NU)
    svaedi.append(dict(nafn=nafn, slod=slod, litur=litur, n=len(man[(k, *NU)]), f=len(man[(k, *FYRRA_M)]), v=v, o=o,
                       aramot=pct(fra_aramotum(k, AR), fra_aramotum(k, FYRRA))))
H = svaedi[0]
h, hf = hiti[lykill(NU)], hiti.get(lykill(FYRRA_M))
fjolb = [r for r in man[('hofud', *NU)] if r['tegund'] == 'Fjölbýli']

gotur = defaultdict(dict)                            # sama eign á sama verði = sama salan, þótt samningurinn sé skráður tvisvar
for r in S:
    if (r['ar'], r['man']) == NU and not r['sumar'] and r['gata']:
        gotur[(r['postnr'], r['gata'])][(r['fastnum'], r['kaupverd'])] = r['fm']
gotur = sorted(((p, g, len(v), midg(v.values())) for (p, g), v in gotur.items() if len(v) >= 3), key=lambda g: (-g[2], -g[3]))[:6]
hrein = {}
for r in allar:                                      # stærra en 600 m² í fjölbýli = heilt hús með mörgum íbúðum
    if (r['thinglystdags'][:7] == lykill(NU) and r['onothaefur_samningur'] != '1' and (r['einflm'] or 0) > 0
            and not (r['tegund'] == 'Fjölbýli' and r['einflm'] >= 600)):
        hrein[r['fastnum']] = max(r, hrein.get(r['fastnum'], r), key=lambda x: x['kaupverd'])
dyrast = lambda sumar, n: sorted((r for r in hrein.values() if (r['tegund'] == 'Sumarhús') == sumar), key=lambda r: -r['kaupverd'])[:n]
land, land_f = man[('land', *NU)], man[('land', *FYRRA_M)]


# ---------------------------------------------------------------- setningar
eintala = lambda n: n % 10 == 1 and n % 100 != 11
seldust = lambda n, et, ft: f'{tala(n)} {et} seldist' if eintala(n) else f'{tala(n)} {ft} seldust'
dagar = lambda n: f'{tala(n)} ' + ('dag' if eintala(n) else 'daga')


def samanburdur(n, f, timi, alika='álíka margar og'):
    p = pct(n, f)
    return f'{alika} {timi}' if abs(p) < 3 else f'{abs(round(p))}% {"fleiri" if p > 0 else "færri"} en {timi}'


KYRRT = abs(V) < max(OV, .5)                         # breytingin er innan óvissu
verd_so = 'stóð nánast í stað' if KYRRT else f'{"hækkaði" if V > 0 else "lækkaði"} um {auka(abs(V))}%'
if not KYRRT and V > VL:
    verd_setning = f'Verðið {verd_so} á einu ári, meira en verðlag, sem hækkaði um {auka(VL)}%.'
else:
    verd_setning = f'Verðið {verd_so} á einu ári en verðlag {"" if not KYRRT and V > 0 else "hækkaði "}um {auka(VL)}%.'
krafa(VL > .5, 'Verðlag hækkaði.')                   # verðhjöðnun kallar á annað orðalag
yfir, yfir_f = float(h['yfir_asettu']), float(hf['yfir_asettu']) if hf else None
yfir_setning = f'{yfir:.0f}% eigna seldust á eða yfir ásettu verði' + (
    '' if yfir_f is None else f', svipað og fyrir ári' if abs(yfir - yfir_f) < 2 else f', á móti {yfir_f:.0f}% fyrir ári') + '.'
inngangur = f'{seldust(H["n"], "íbúð", "íbúðir")} á höfuðborgarsvæðinu í {NAFN}, {samanburdur(H["n"], H["f"], i_fyrra)}. {verd_setning} {yfir_setning}'

halft = MANUDIR[6]                                   # fyrir hálfu ári
munur = V - verd[halft]
if abs(munur) < 1:
    throun = f'Það er svipaður taktur og í {MAN[halft[1] - 1]}, þegar ársbreytingin var {breyt1(verd[halft])}.'
else:
    throun = f'Í {MAN[halft[1] - 1]} var ársbreytingin {breyt1(verd[halft])}, svo {"hækkunin hefur sótt í sig veðrið" if munur > 0 and V > 0 else "það hefur dregið úr lækkuninni" if munur > 0 else "það hefur hægt á hækkuninni" if V > 0 or KYRRT else "verðið er farið að lækka" if verd[halft] > 0 else "lækkunin hefur aukist"}.'
if abs(RAUN) < .5:
    raun_setning = 'Að raunvirði er verðið því nánast það sama og fyrir ári.'
else:
    raun_setning = f'Að raunvirði er verðið því {auka(abs(RAUN))}% {"hærra" if RAUN > 0 else "lægra"} en fyrir ári.'

solu_br = pct(H['n'], H['f'])
solu_fyrirsogn = 'Álíka margar sölur og fyrir ári' if abs(solu_br) < 3 else f'Sölum {"fjölgaði" if solu_br > 0 else "fækkaði"} um {abs(round(solu_br))}%'
aramot_setning = '' if MANN == 1 else f' Frá áramótum hafa selst {tala(fra_aramotum("hofud", AR))}, {samanburdur(fra_aramotum("hofud", AR), fra_aramotum("hofud", FYRRA), "á sama tíma árið áður")}.' \
    if MANN < 12 else f' Allt árið seldust {tala(fra_aramotum("hofud", AR))}, {samanburdur(fra_aramotum("hofud", AR), fra_aramotum("hofud", FYRRA), f"árið {FYRRA}")}.'
asett_setning = f'Í {NAFN} seldist dæmigerð eign á {auka(float(h["soluhlutfall"]))}% af ásettu verði' + (f' eftir {dagar(h["dagar"])} á sölu.' if h['dagar'] is not None else '.')

svm = {p: (n, s) for p, n, s, _ in SUMAR}
SUMAR_I = {805: 'í Grímsnesi', 806: 'í Bláskógabyggð', 311: 'í Skorradal og nágrenni'}
sumar_n = sorted(((sum(r['postnr'] == p for r in land), p) for p in SUMAR_I), reverse=True)
sumar_n = [(n, p) for n, p in sumar_n if n]
sumar_setning = f'{seldust(len(land), "sumarhús", "sumarhús")} á landinu, ' + (   # fáar sölur → tala, ekki prósenta
    f'jafnmörg og {i_fyrra}.' if len(land) == len(land_f) else f'á móti {len(land_f)} {i_fyrra}.')
if sumar_n:
    sumar_setning += ' Þar af ' + ('var' if eintala(sumar_n[0][0]) else 'voru') + ' ' + og([f'{n} <a href="/{svm[p][1]}">{SUMAR_I[p]}</a>' for n, p in sumar_n]) + '.'
if len(land) >= 10:
    sumar_setning += f' Miðgildi kaupverðs var {auka(midg(r["kaupverd"] for r in land) / 1000)} m.kr.'
if dyrast(True, 1):
    d = dyrast(True, 1)[0]
    hvar = SUMAR_I.get(d['postnr'], f'({d["postnr"]}{" " + e(baer(d["postnr"])) if d["postnr"] in nofn else ""})')
    sumar_setning += f' Dýrast var <a href="/eign/{d["fastnum"]}">{e(d["heimilisfang"])}</a> {hvar}, {tala(d["einflm"])} m² á {tala(d["kaupverd"] / 1000)} m.kr.'


# ---------------------------------------------------------------- myndir
man_ar = lambda m: f'{MAN[m[1] - 1].capitalize()} {m[0]}'
stutt = lambda m, ar=True: f'{MAN_ST[m[1] - 1]}{"." if len(MAN[m[1] - 1]) > 3 else ""}' + (f' {m[0]}' if ar else '')


def linurit(manudir, radir, bil, lysing, merki_vid=()):
    """Línurit eftir mánuðum. radir: (gildi eftir mánuði, litur, strikalína, heiti). Eyður rjúfa línuna."""
    W, B = 1000, 240
    oll = [v for g, *_ in radir for v in g.values() if v is not None]
    top, botn = bil * (int(max(oll) / bil) + 1), min(0, bil * int(min(oll) / bil - (min(oll) < 0)))
    if botn == 0 and min(oll) < .35 * bil:           # annars lendir síðasta talan ofan í mánaðarheitinu undir grafinu
        botn = -bil
    x, y = lambda i: i * W / (len(manudir) - 1), lambda v: B - (v - botn) / (top - botn) * B
    vinstri = lambda i: f'calc(var(--gut) + (100% - var(--gut)) * {x(i) / W:.4f})'
    grid = range(botn, top + 1, bil)
    linur = ''
    for g, litur, strik, _ in radir:
        d = ' '.join(f'{"L" if i and g.get(manudir[i - 1]) is not None else "M"}{x(i):.1f} {y(g[m]):.1f}' for i, m in enumerate(manudir) if g.get(m) is not None)
        gerd = 'stroke-width="1.5" stroke-dasharray="5 5"' if strik else 'stroke-width="2.5"'
        linur += f'<path d="{d}" fill="none" stroke="{litur}" {gerd} stroke-linejoin="round" vector-effect="non-scaling-stroke"/>'
    sidast = sorted(((g[manudir[-1]], litur, strik) for g, litur, strik, _ in radir), reverse=True)
    merki_ = ''.join(f'<span class="k-dot" style="left:{vinstri(i)};top:{y(g[m]) / B * 100:.1f}%;background:var(--k-hofud)"></span>'
                     f'<span class="a-pl{" m-v" if i == 0 else " m-u" if i < len(manudir) - 1 else " m-n" if g[m] < g[manudir[i - 1]] else " m-e"}" style="left:{vinstri(i)};top:{y(g[m]) / B * 100:.1f}%">{g[m]:.0f}%</span>'
                     for g, *_ in radir[:1] for i, m in enumerate(manudir) if m in merki_vid)
    if not merki_vid:
        merki_ = ''.join(f'<span class="m-lok{" m-undir" if j else ""}" style="top:{y(v) / B * 100:.1f}%;color:{"var(--k-ink)" if strik else "var(--k-hofud-tx)"}">{breyt1(v)}</span>' for j, (v, _, strik) in enumerate(sidast))
    merki_ += reitir([(vinstri(i), f'<b>{man_ar(m)}</b>' + ''.join(f'<br>{heiti} {breyt1(g[m]) if len(radir) > 1 else f"{g[m]:.0f}%"}' for g, _, _, heiti in radir if g.get(m) is not None)) for i, m in enumerate(manudir)])
    midja = len(manudir) // 2
    return f'''<div class="k-chart k-gut m-lina"><svg viewBox="0 0 {W} {B}" preserveAspectRatio="none" role="img" aria-label="{lysing}">
      {''.join(f'<line x1="0" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{"#1C2B33" if v == 0 else "#D5DCDC"}" vector-effect="non-scaling-stroke"/>' for v in grid)}{linur}</svg>
      {''.join(f'<span class="k-yl" style="top:{y(v) / B * 100:.1f}%">{str(v).replace("-", "−")}%</span>' for v in grid)}{merki_}
      <span class="k-xl k-xl-start" style="left:{vinstri(0)}">{stutt(manudir[0])}</span><span class="k-xl" style="left:{vinstri(midja)}">{stutt(manudir[midja])}</span><span class="k-xl k-xl-end" style="left:{vinstri(len(manudir) - 1)}">{stutt(manudir[-1])}</span></div>'''


verd_graf = linurit(MANUDIR, [(verd, '#B8652A', False, 'Íbúðaverð'), (verdlag, '#1C2B33', True, 'Verðlag')], 2,
                    'Ársbreyting íbúðaverðs og verðlags: ' + ', '.join(f'{MAN[m[1] - 1]} {m[0]} {breyt1(verd[m])} og {breyt1(verdlag[m])}' for m in MANUDIR) + '.')
hm = [tuple(map(int, k.split('-'))) for k in sorted(hiti)][-24:]
yfir_rod = {m: float(hiti[lykill(m)]['yfir_asettu']) for m in hm}
asett_graf = linurit(hm, [(yfir_rod, '#B8652A', False, 'Á eða yfir ásettu:')], 10,
                     'Hlutfall eigna sem seldust á eða yfir ásettu verði: ' + ', '.join(f'{MAN[m[1] - 1]} {m[0]} {yfir_rod[m]:.0f}%' for m in hm) + '.', (NU, FYRRA_M))

fjoldi = [(m, len(man[('hofud', *m)])) for m in MANUDIR]
mx = max(n for _, n in fjoldi)
solu_graf = f'<div class="m-sol" role="img" aria-label="Seldar íbúðir á höfuðborgarsvæðinu eftir mánuðum: {", ".join(f"{MAN[m[1] - 1]} {m[0]} {n}" for m, n in fjoldi)}.">' + ''.join(
    f'<div class="{"nu" if m == NU else "fy" if m == FYRRA_M else ""}{" v" if i < 4 else " h" if i > 8 else ""}"><i style="height:{n / mx * 100:.1f}%">{f"<b>{tala(n)}</b>" if m in (NU, FYRRA_M) else ""}</i><span>{MAN_ST[m[1] - 1]}</span><em><b>{man_ar(m)}</b><br>{tala(n)} {"sala" if eintala(n) else "sölur"}</em></div>'
    for i, (m, n) in enumerate(fjoldi)) + '</div>'

med_aramot = MANN > 1
svaeda_tafla = ''.join(f'''<tr><th scope="row"><span class="a-n"><i style="background:var({s['litur']})"></i><a href="/{s['slod']}">{s['nafn'].replace('borgars', 'borgar&shy;s')}</a></span></th>
        <td class="r a-st" style="color:var({s['litur']}-tx)">{tala(s['n'])}</td><td class="r">{tala(s['f'])}</td>{f'<td class="r m-br">{breyt(s["aramot"])}</td>' if med_aramot else ''}
        <td class="r"><b>{'–' if s['v'] is None else breyt1(s['v']) if s is H else breyt(s['v'])}</b></td></tr>''' for s in svaedi)
an_verds = [s['nafn'] for s in svaedi if s['v'] is None]
STADIR = {'Akureyri': 'á Akureyri', 'Reykjanesbær': 'í Reykjanesbæ', 'Selfoss': 'á Selfossi', 'Akranes': 'á Akranesi'}


def stadir(nofn_):
    """„í Reykjanesbæ, á Selfossi og Akranesi“: forsetningin er aðeins endurtekin þegar hún breytist"""
    l = [STADIR[n].split(' ', 1) for n in nofn_]
    return og([st if i and l[i - 1][0] == fs else f'{fs} {st}' for i, (fs, st) in enumerate(l)])


svaeda_smatt = f'{stadir(an_verds)[0].upper()}{stadir(an_verds)[1:]} seljast of fáar íbúðir til að mæla verðbreytingu. ' if an_verds else ''
maeld = [s for s in svaedi[1:] if s['o']]
if maeld:
    o1, o2 = (round(f(s['o'] for s in maeld)) for f in (min, max))
    svaeda_smatt += f'Óvissan í verðbreytingunni er um {o1 if o1 == o2 else f"{o1}–{o2}"} prósentustig {stadir([s["nafn"] for s in maeld])}. '

gotu_tafla = ''.join(f'<tr><th scope="row"><a href="{gata_slod(p, g)}">{e(g)}</a><span class="k-sub">{p} {e(baer(p)) if p in nofn else ""}</span></th><td class="r">{tala(fm)}</td><td class="r"><b>{n}</b></td></tr>' for p, g, n, fm in gotur)
GERD = {'Fjölbýli': 'íbúð', 'Sérbýli': 'sérbýli', 'Einbýli': 'einbýlishús'}
dyr_tafla = ''.join(f'<tr><th scope="row"><a href="/eign/{r["fastnum"]}">{e(r["heimilisfang"])}</a><span class="k-sub">{r["postnr"]} {e(baer(r["postnr"])) + ", " if r["postnr"] in nofn else ""}{GERD[r["tegund"]]}</span></th><td class="r">{tala(r["einflm"])}</td><td class="r"><b>{tala(r["kaupverd"] / 1000)}</b></td></tr>' for r in dyrast(False, 6))

# ---------------------------------------------------------------- síðan
mappa = ROT / 'manudur' / lykill(NU)
slod = f'{VEFUR}/manudur/{lykill(NU)}/'
titill = f'Fasteignamarkaðurinn í {NAFN} {AR}'
lysing = (f'{seldust(H["n"], "íbúð", "íbúðir")} á höfuðborgarsvæðinu, {samanburdur(H["n"], H["f"], i_fyrra)}. {verd_setning} '
          'Svæðin, dýrustu eignirnar og sumarhúsin.')
eldri = sorted((m.parent.name for m in ROT.glob('manudur/20*/index.html') if m.parent.name < lykill(NU)), reverse=True)[:12]
eldri_tenglar = [f'<a href="/manudur/{k}/">{man_ar(tuple(map(int, k.split("-"))))}</a>' for k in eldri] \
    + [f'<a href="/arid/{m.parent.name}/">Árið {m.parent.name}</a>' for m in sorted(ROT.glob('arid/*/index.html'), reverse=True)]

STILL_M = '''  .a-hero .k-h1 { font-size: clamp(26px, 8vw, 60px); line-height: 1.04; }
  .m-lina { margin: 14px 0 36px; } .m-lina svg { height: clamp(200px, 26vw, 260px) !important; }
  .m-lok { position: absolute; right: 0; transform: translateY(-150%); line-height: 1.2; font-size: 15px; font-weight: 700; } .m-lok.m-undir { transform: translateY(35%); background: var(--k-paper); }
  .a-pl.m-u { transform: translate(-50%, -150%); } .a-pl.m-v { transform: translate(-20%, -150%); }
  .a-pl.m-e { transform: translate(-100%, -150%); } .a-pl.m-n { transform: translate(-100%, 45%); } .k-xl { white-space: nowrap; }
  .m-sol { display: grid; grid-template-columns: repeat(13, 1fr); gap: 8px; margin-bottom: 30px; }
  .m-sol > div { position: relative; display: flex; align-items: flex-end; height: 230px; border-bottom: 1px solid var(--k-ink); }
  .m-sol i { position: relative; flex: 1; background: #E3D3C5; font-style: normal; max-height: 88%; } .m-sol .nu i { background: var(--k-hofud); } .m-sol .fy i { background: #D3A583; }
  .m-sol i b { position: absolute; bottom: 100%; left: 50%; transform: translateX(-50%); padding-bottom: 3px; font-size: 15px; }
  .m-sol span { position: absolute; bottom: -22px; left: 50%; transform: translateX(-50%); font-size: 12px; color: var(--k-muted); }
  .m-sol .nu span, .m-sol .fy span { color: var(--k-ink); font-weight: 700; }
  .m-sol em { position: absolute; z-index: 2; top: -44px; left: 50%; transform: translateX(-50%); padding: 8px 12px; background: var(--k-ink); color: var(--k-paper); font-size: 13px; font-style: normal; line-height: 1.45; white-space: nowrap; pointer-events: none; opacity: 0; }
  .m-sol .v em { left: 0; transform: none; } .m-sol .h em { left: auto; right: 0; transform: none; } .m-sol > div:hover em { opacity: 1; }
  .a-p a { color: inherit; text-underline-offset: 3px; }
  .m-eldri { margin-top: 26px; display: flex; flex-wrap: wrap; gap: 4px 20px; font-size: 15px; } .m-eldri span { color: var(--k-muted); } .m-eldri a { color: var(--k-ink); text-underline-offset: 3px; }
  @media (max-width: 520px) { .m-br { display: none; } }
  @media (max-width: 760px) { .m-sol { gap: 3px; } .m-sol span { font-size: 11px; } .m-sol > div:nth-child(even) span { display: none; } }
'''

gotur_hluti = f'''<div>
      <h2>Mest seldu göturnar</h2>
      <p class="a-p">Götur með minnst þrjár sölur í mánuðinum.</p>
      <table class="a-tbl"><thead><tr><th scope="col">Gata</th><th scope="col" class="r">Þ.kr/m²</th><th scope="col" class="r">Sölur</th></tr></thead>
      <tbody>{gotu_tafla}</tbody></table>
    </div>''' if len(gotur) >= 3 else ''

efni = f'''  <div class="a-hero">
    <div>
      <h1 class="k-h1">{titill}</h1>
      <p class="k-lead">{inngangur}</p>
    </div>
    <button type="button" class="a-deila" id="a-deila" hidden>Deila síðunni</button>
  </div>

  <p class="a-kpis-h">Höfuðborgarsvæðið</p>
  <dl class="k-kpis a-kpis">
    {kpi('Seldar íbúðir', tala(H['n']), f'{breyt(solu_br)} frá {NAFN} {FYRRA}')}
    {kpi('Verðbreyting á einu ári', breyt1(V), f'verðlag {breyt1(VL)}')}
    {kpi('Seldust á eða yfir ásettu', f'{yfir:.0f}%', f'{yfir_f:.0f}% í {NAFN} {FYRRA}' if yfir_f is not None else 'af auglýstum eignum')}
    {kpi('Dæmigerð íbúð í fjölbýli', f'{auka(midg(r["kaupverd"] for r in fjolb) / 1000)} m.kr', f'{tala(midg(r["einflm"] for r in fjolb))} m², miðgildi')}
  </dl>

  <section class="a-sec" aria-labelledby="m1">
    <h2 id="m1">Verðið {verd_so} á einu ári</h2>
    <p class="a-p">{raun_setning} {throun}</p>
    <p class="a-skyr"><span><i></i>Íbúðaverð</span><span><i class="b"></i>Verðlag</span></p>
    {verd_graf}
    <p class="a-smatt">Breyting frá sama tíma árið áður, höfuðborgarsvæðið. Hver punktur nær yfir þrjá mánuði, því einn mánuður er of lítið úrtak. Verðið er borið saman við fasteignamat eignanna, svo það skekkir ekki myndina þótt stærri eða dýrari eignir seljist annað árið. Óvissan í síðasta punktinum er um {auka(OV)} prósentustig.</p>
  </section>

  <section class="a-sec" aria-labelledby="m2">
    <h2 id="m2">{solu_fyrirsogn}</h2>
    <p class="a-p">{seldust(H['n'], 'íbúð', 'íbúðir')} á höfuðborgarsvæðinu í {NAFN}, á móti {tala(H['f'])} í sama mánuði árið áður.{aramot_setning}</p>
    {solu_graf}
    <table class="a-tbl" style="margin-top:44px">
      <thead><tr><th scope="col">Svæði</th><th scope="col" class="r">Sölur í {NAFN}</th><th scope="col" class="r">{NAFN.capitalize()} {FYRRA}</th>{f'<th scope="col" class="r m-br">{"Allt árið" if MANN == 12 else "Frá áramótum"}</th>' if med_aramot else ''}<th scope="col" class="r">Verð á einu ári</th></tr></thead>
      <tbody>{svaeda_tafla}</tbody>
    </table>
    <p class="a-smatt">{svaeda_smatt}{('<span class="m-br">' + ('„Allt árið“' if MANN == 12 else '„Frá áramótum“') + f' er breyting á fjölda sölna frá {"árinu" if MANN == 12 else "sama tíma"} {FYRRA}.</span>') if med_aramot else ''}</p>
  </section>

  <section class="a-sec" aria-labelledby="m3">
    <h2 id="m3">{yfir:.0f}% seldust á eða yfir ásettu verði</h2>
    <p class="a-p">{asett_setning}</p>
    {asett_graf}
    <p class="a-smatt">Auglýstar íbúðir á höfuðborgarsvæðinu, eftir dagsetningu kaupsamnings.</p>
  </section>

  <section class="a-sec{' a-two' if gotur_hluti else ''}" aria-label="Göturnar og dýrustu eignirnar">
    {gotur_hluti}
    <div>
      <h2>Dýrustu eignirnar</h2>
      <p class="a-p">Hæsta kaupverð einstakra eigna í mánuðinum.</p>
      <table class="a-tbl"><thead><tr><th scope="col">Eign</th><th scope="col" class="r">m²</th><th scope="col" class="r">M.kr</th></tr></thead>
      <tbody>{dyr_tafla}</tbody></table>
    </div>
  </section>

  <section class="a-sec" aria-labelledby="m5">
    <h2 id="m5">Sumarhúsin</h2>
    <p class="a-p">{sumar_setning}</p>
  </section>

  <div class="a-loka">
    <div><h2>Hvað er eignin þín virði?</h2><p>Áætlað söluverð út frá fasteignamati og nýlegum sölum í hverfinu.</p></div>
    <a href="/verdmat">Reikna verðmat</a>
  </div>
  {f'<p class="m-eldri"><span>Eldra:</span>{"".join(eldri_tenglar)}</p>' if eldri_tenglar else ''}

  <p class="a-smatt">Sölur teljast til þess mánaðar þegar kaupsamningi var þinglýst. Íbúðir eru fjölbýli, sérbýli og einbýli. Samningar sem endurspegla ekki markaðsverð eru ekki taldir með.</p>
'''
html_sida = sida(f'verkfaeri/manudur.py {lykill(NU)}', slod, titill, lysing, mynd_slod(mappa, slod),
                 f'{man_ar(NU)} á höfuðborgarsvæðinu: seldar íbúðir {tala(H["n"])}, verðbreyting á einu ári {breyt1(V)}, á eða yfir ásettu verði {yfir:.0f}%.', efni, STILL_M)

mappa.mkdir(parents=True, exist_ok=True)
(mappa / 'index.html').write_text(html_sida, encoding='utf-8')
print(f'manudur/{lykill(NU)}/index.html: {len(html_sida) // 1024} KB')
print(f'  {inngangur}\n  {raun_setning} {throun}\n  {solu_fyrirsogn}.{aramot_setning}\n  {asett_setning}\n  {svaeda_smatt}\n  {re.sub("<[^>]+>", "", sumar_setning)}')
if not DROG:
    (ROT / 'verkfaeri' / 'manudur_mynd.json').write_text(json.dumps({
        'titill': man_ar(NU), 'undir': 'Fasteignamarkaðurinn á höfuðborgarsvæðinu', 'sulur': [n for _, n in fjoldi],
        'tolur': [[tala(H['n']), 'seldar íbúðir'], [breyt1(V), 'verð á einu ári'], [f'{yfir:.0f}%', 'á eða yfir ásettu']]}, ensure_ascii=False) + '\n', encoding='utf-8')
    # Tengillinn á forsíðunni vísar alltaf á nýjustu skýrsluna
    if not any(m.name > lykill(NU) for m in (ROT / 'manudur').glob('20*')):
        tengill = f'<a class="k-arid" href="/manudur/{lykill(NU)}/"><b>{man_ar(NU)}</b> <span>{seldust(H["n"], "íbúð", "íbúðir")} á höfuðborgarsvæðinu, verðið {breyt1(V)} á einu ári</span></a>'
        nytt, k = re.subn(r'<a class="k-arid" href="/manudur/.*?</a>', lambda _: tengill, index)
        if not k:
            nytt = re.sub(r'( *)<a class="k-arid" href="/arid/', lambda m: f'{m[1]}{tengill}\n{m[1]}<a class="k-arid" style="margin-top:10px" href="/arid/', index, count=1)
        (ROT / 'index.html').write_text(nytt, encoding='utf-8')
        print('  Tengill á forsíðu uppfærður')
    if not (mappa / 'deilimynd.png').exists():
        print('  Deilingarmyndina vantar: sjá verkfaeri/arid_mynd.html')
