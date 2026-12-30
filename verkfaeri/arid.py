#!/usr/bin/env python3
"""Býr til ársyfirlitið /arid/<ár>/ – tilbúna HTML-síðu með öllum tölum og texta (engin köll í gagnagrunn þegar hún er opnuð).

    python3 verkfaeri/arid.py 2026        → arid/2026/index.html og verkfaeri/arid_mynd.json (tölur í deilingarmyndina)

Les kaupskrána með opinbera lyklinum (sama og vefurinn, úr api.js). nginx þjónar möppunni beint, svo engu þarf að
breyta þar. Keyra aftur þegar síðustu sölur ársins eru komnar (um miðjan janúar), endurgera svo myndina
(verkfaeri/arid_mynd.html) og keyra einu sinni enn svo slóð myndarinnar fái nýtt ?v.

Setningarnar á síðunni eru skrifaðar fyrir árið 2026. Hver fullyrðing er sannreynd með krafa(…): standist hún ekki
lengur þegar tölurnar uppfærast hættir skriftan við og segir hvaða setningu þarf að endurskrifa.
"""
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
from skyrsla import *   # svæðin, gagnasókn, snið og umgjörð (sameiginlegt með manudur.py)

AR = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
FYRRA = AR - 1


# ---------------------------------------------------------------- gögn
fjordungar = [('01-01', '04-01'), ('04-01', '07-01'), ('07-01', '10-01'), ('10-01', None)]
bil = [(t, f'{y}-{a}', f'{y}-{b}' if b else f'{y + 1}-01-01') for t in IBUDIR + ['Sumarhús'] for y in (FYRRA, AR) for a, b in fjordungar]
with ThreadPoolExecutor(4) as ex:
    allar = [r for hluti in ex.map(solur, bil) for r in hluti]

S = sia(allar)
TIL = max(r['thinglystdags'] for r in S)             # síðasta skráða sala ársins
til_dag, til_man = int(TIL[8:]), int(TIL[5:7])
HEILT = TIL[5:] >= '12-29'                           # árið telst komið þegar sölur milli jóla og nýárs eru skráðar
TIL_TXT = f'{til_dag}. {MAN[til_man - 1]}'

yfirlit = opna('rpc/forsida_yfirlit', {'p_ibud': postnr, 'p_sumar': {'grimsnes': 805}})
saga = {k: {a['ar']: a['sum_fm'] / a['n_fm'] for a in v['ar'] if a['n_fm']} for k, v in yfirlit.items()}
vnv = {v['ar']: float(v['vnv']) for v in opna('vnv_ar?select=ar,vnv')}
hiti = opna(f'markadshiti?select=timabil,n,yfir_asettu&svaedi=eq.hofud&gerd=eq.manudur&timabil=gte.{FYRRA}-01-01&timabil=lte.{AR}-12-31&order=timabil')


# ---------------------------------------------------------------- útreikningar
def velja(ar, sumar=False, pn=None, sami_timi=False):
    return [r for r in S if r['ar'] == ar and r['sumar'] == sumar and (pn is None or r['postnr'] in pn)
            and (not sami_timi or r['thinglystdags'][5:] <= TIL[5:])]


verdlag = pct(vnv[AR], vnv[FYRRA])
svaedi = []
for k, nafn, slod, litur in SVAEDI:
    a, b, au = velja(FYRRA, pn=postnr[k]), velja(AR, pn=postnr[k]), velja(FYRRA, pn=postnr[k], sami_timi=True)
    fa, fb = saga[k][FYRRA], saga[k][AR]             # sömu tölur og á forsíðunni
    assert abs(medal_fm(b) / fb - 1) < .005, f'{nafn}: {medal_fm(b):.0f} úr kaupskrá en {fb:.0f} á forsíðunni'
    svaedi.append(dict(k=k, nafn=nafn, slod=slod, litur=litur, fm=fb, br=pct(fb, fa), raun=pct(fb / fa, vnv[AR] / vnv[FYRRA]), n=len(b), nbr=pct(len(b), len(au))))
H, AKU = svaedi[0], svaedi[1]

raun = {y: v * vnv[AR] / vnv[y] for y, v in saga['hofud'].items() if 2008 <= y <= AR}
nafnverd = {y: saga['hofud'][y] for y in raun}
topp_ar = max(raun, key=raun.get)
fra_toppi = pct(raun[AR], raun[topp_ar])

hverfi = []
for p in sorted(set().union(*postnr.values())):
    a, b = velja(FYRRA, pn=[p]), velja(AR, pn=[p])
    ha, hb = mathlutfall(a, FYRRA - 2), mathlutfall(b, FYRRA - 2)
    if min(len(a), len(b)) >= 100 and min(len(ha), len(hb)) >= 60:
        sv = next(s for s in SVAEDI if p in postnr[s[0]])
        hverfi.append(dict(p=p, br=pct(midg(hb), midg(ha)), litur=sv[3], sv=sv[0]))
hverfi.sort(key=lambda h: -h['br'])

hofud26, hofud25 = velja(AR, pn=postnr['hofud']), velja(FYRRA, pn=postnr['hofud'], sami_timi=True)
manudir = [(sum(r['man'] == m for r in hofud25), sum(r['man'] == m for r in hofud26)) for m in range(1, 13)]
hm = {h['timabil'][:7]: (h['yfir_asettu'], h['n']) for h in hiti if h['yfir_asettu'] is not None}
vegid = lambda ar: sum(v * n for k, (v, n) in hm.items() if k[:4] == str(ar)) / sum(n for k, (v, n) in hm.items() if k[:4] == str(ar))
yfir26, yfir25 = vegid(AR), vegid(FYRRA)

fjolbyli = defaultdict(list)
for r in velja(AR):
    if r['tegund'] == 'Fjölbýli':
        fjolbyli[r['postnr']].append(r['fm'])
UPPH = 60000                                         # 60 m.kr
fermetrar = sorted(((UPPH / midg(fjolbyli[p]), p) for p in (101, 105, 111, 200, 210, 221, 230, 300, 600, 800)))

gotur = defaultdict(dict)                            # sama eign á sama verði = sama salan, þótt samningurinn sé skráður tvisvar
for r in velja(AR):
    if r['gata']:
        gotur[(r['postnr'], r['gata'])][(r['fastnum'], r['kaupverd'])] = r['fm']
gotur = [(p, g, len(v), midg(v.values())) for (p, g), v in gotur.items() if len(v) >= 8]
dyrastar, seldar = sorted(gotur, key=lambda g: -g[3])[:8], sorted(gotur, key=lambda g: -g[2])[:8]

land26, land25, land25u = velja(AR, True), velja(FYRRA, True), velja(FYRRA, True, sami_timi=True)
land_fm, land_n = pct(medal_fm(land26), medal_fm(land25)), pct(len(land26), len(land25u))
land_leidr = pct(midg(mathlutfall(land26, FYRRA - 2)), midg(mathlutfall(land25, FYRRA - 2)))
sumar = [dict(nafn=n, slod=s, litur=l, p=p, a=velja(FYRRA, True, [p], True), b=velja(AR, True, [p])) for p, n, s, l in SUMAR]

hrein = [r for r in allar if r['thinglystdags'][:4] == str(AR) and r['onothaefur_samningur'] != '1' and (r['einflm'] or 0) > 0]
dyrust = lambda f: max((r for r in hrein if f(r)), key=lambda r: r['kaupverd'])
met = [('Dýrasta íbúðin', dyrust(lambda r: r['tegund'] == 'Fjölbýli' and r['einflm'] < 600)),       # stærra = heil hús með mörgum íbúðum
       ('Dýrasta einbýlishúsið', dyrust(lambda r: r['tegund'] == 'Einbýli')),
       ('Dýrasta sumarhúsið', dyrust(lambda r: r['tegund'] == 'Sumarhús'))]


# Fullyrðingarnar í textanum
krafa(0 < H['br'] < verdlag, 'Íbúðaverð á höfuðborgarsvæðinu hækkaði, en minna en verðlag.')
krafa(all(s['nbr'] < -5 for s in svaedi), 'Sölum fækkaði á öllum svæðum.')
krafa(AKU['raun'] > 1 and all(s['raun'] < 0 for s in svaedi if s is not AKU), 'Á Akureyri hækkaði verðið umfram verðlag, annars staðar minna en verðlag.')
krafa(yfir26 < yfir25 - 3, 'Færri eignir seldust á eða yfir ásettu verði en árið áður.')
krafa(all(nafnverd[y] > nafnverd[y - 1] for y in range(2011, AR + 1)), 'Verðið hefur hækkað í krónum á hverju ári síðan 2010.')
krafa(topp_ar == 2022 and fra_toppi < -2, 'Fermetrinn var dýrastur 2022 að raunvirði.')
yfir_verdlagi = [h for h in hverfi if h['br'] > verdlag]
krafa([h['p'] for h in yfir_verdlagi] == [603], 'Mest hækkaði norðan Glerár á Akureyri (603), eina póstnúmerinu þar sem verðið hækkaði meira en verðlag.')
i_stad_l = sorted(h['p'] for h in hverfi if abs(h['br']) < .95)
krafa(101 in i_stad_l and 2 <= len(i_stad_l) <= 6, 'Verðið stóð nánast í stað í 101 og fleiri póstnúmerum.')
faerri = sum(b < a for a, b in manudir)
krafa(faerri >= 9, 'Sölur voru færri en árið áður í flestum mánuðum.')
h_man = {k: v for k, (v, n) in hm.items() if k[:4] == str(AR)}
h_topp, h_sid = max(h_man, key=h_man.get), max(h_man)
krafa(h_man[h_sid] == min(h_man.values()) and h_man[h_topp] - h_man[h_sid] >= 10, 'Hlutfallið fór lækkandi og var lægst í lok árs.')
krafa(land_n < -8 and land_fm < -2 and abs(land_leidr) < 2, 'Sumarhúsum fækkaði, fermetraverð lækkaði, en verð miðað við fasteignamat stóð í stað.')
krafa(len({p for p, *_ in seldar[:3]}) == 1, 'Þrjár mest seldu göturnar eru allar í sama póstnúmeri.')


# ---------------------------------------------------------------- myndir
def fjall():
    ar, W, B = sorted(raun), 1000, 300
    top = -(-(max(raun.values()) + 60) // 100) * 100
    x, y = lambda a: (a - ar[0]) * W / (ar[-1] - ar[0]), lambda v: B - v / top * B
    lina = lambda d: ' '.join(f'{"L" if i else "M"}{x(a):.1f} {y(d[a]):.1f}' for i, a in enumerate(ar))
    flotur = lina(raun) + f' L{W} {B} L0 {B} Z'
    haedir = ''.join(f'<line x1="0" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#B8652A" opacity=".55" vector-effect="non-scaling-stroke"/>' for v in range(100, int(top), 100))
    grid = range(200, int(top), 200)
    vinstri = lambda a: f'calc(var(--gut) + (100% - var(--gut)) * {x(a) / W:.4f})'
    ticks = [ar[0], 2012, 2016, 2020, ar[-1]]
    merkt = [a for a in (min(raun, key=raun.get), topp_ar)]
    return f'''<svg viewBox="0 0 {W} {B}" preserveAspectRatio="none" role="img" aria-label="Fermetraverð íbúða á höfuðborgarsvæðinu á verðlagi {AR}: {', '.join(f'{a} {raun[a]:.0f}' for a in ar)} þúsund krónur.">
      <defs><clipPath id="af"><path d="{flotur}"/></clipPath></defs>
      {''.join(f'<line x1="0" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#D5DCDC" vector-effect="non-scaling-stroke"/>' for v in grid)}
      <g clip-path="url(#af)"><path d="{flotur}" fill="#F7EEE6"/>{haedir}</g>
      <path d="{lina(nafnverd)}" fill="none" stroke="#1C2B33" stroke-width="1.5" stroke-dasharray="5 5" vector-effect="non-scaling-stroke"/>
      <path d="{lina(raun)}" fill="none" stroke="#B8652A" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      <line x1="0" x2="{W}" y1="{B}" y2="{B}" stroke="#1C2B33" vector-effect="non-scaling-stroke"/>
    </svg>''' + ''.join(f'<span class="k-yl" style="top:{y(v) / B * 100:.1f}%">{v}</span>' for v in grid) \
        + ''.join(f'<span class="k-xl{" k-xl-start" if i == 0 else " k-xl-end" if i == len(ticks) - 1 else ""}" style="left:{vinstri(a)}">{a}</span>' for i, a in enumerate(ticks)) \
        + ''.join(f'<span class="k-note" style="left:{vinstri(a)};top:{(y(raun[a]) - 8) / B * 100:.1f}%;color:var(--k-hofud-tx)">{a}: {raun[a]:.0f}</span>' for a in merkt) \
        + f'<span class="a-lok" style="top:{(y(raun[AR]) - 8) / B * 100:.1f}%"><span>{AR}: </span>{raun[AR]:.0f}</span>' \
        + reitir([(vinstri(a), f'<b>{a}</b><br>{raun[a]:.0f} þ.kr á verðlagi {AR}<br>{nafnverd[a]:.0f} þ.kr þá') for a in ar])


def hverfi_graf():
    lo, hi = min(0, min(h['br'] for h in hverfi)) - .3, max(verdlag, max(h['br'] for h in hverfi)) + .3
    X = lambda v: (v - lo) / (hi - lo) * 100
    radir = ''.join(f'''<li><a href="/{next(s[2] for s in SVAEDI if s[0] == h['sv'])}"><span class="a-l">{h['p']} {e(baer(h['p']))}</span>
        <span class="a-t"><i style="left:{X(min(0, h['br'])):.2f}%;width:{max(abs(X(h['br']) - X(0)), .4):.2f}%;background:var({h['litur']})"></i></span>
        <span class="a-v">{breyt1(h['br'])}</span></a></li>''' for h in hverfi)
    return f'''<div class="a-hv" style="--nul:{X(0):.2f}%;--vnv:{X(verdlag):.2f}%"><p class="a-vnv" aria-hidden="true"><span></span><span class="a-t"><b>Verðlag {breyt1(verdlag)}</b></span><span></span></p><ol>{radir}</ol></div>'''


def manada_graf():
    mx = max(max(m) for m in manudir)
    sulur = ''.join(f'<div class="{"v" if i < 4 else "h" if i > 7 else ""}"><i style="height:{a / mx * 100:.1f}%"></i><i class="nu" style="height:{b / mx * 100:.1f}%"></i><span>{MAN_ST[i]}</span><em><b>{MAN[i].capitalize()}</b><br>{tala(b)} sölur {AR}<br>{tala(a)} sölur {FYRRA}</em></div>'
                    for i, (a, b) in enumerate(manudir))
    lysing = ', '.join(f'{MAN[i]} {b} ({a})' for i, (a, b) in enumerate(manudir))
    return f'<div class="a-man" role="img" aria-label="Fjöldi sölna á mánuði {AR} og innan sviga {FYRRA}: {lysing}.">{sulur}</div>'


def asett_graf():
    lyklar = sorted(hm)
    W, B, top = 1000, 220, 45
    x, y = lambda i: i * W / (len(lyklar) - 1), lambda v: B - v / top * B
    lina = ' '.join(f'{"L" if i else "M"}{x(i):.1f} {y(hm[k][0]):.1f}' for i, k in enumerate(lyklar))
    vinstri = lambda i: f'calc(var(--gut) + (100% - var(--gut)) * {x(i) / W:.4f})'
    punktar = ''.join(f'<span class="k-dot" style="left:{vinstri(lyklar.index(k))};top:{y(hm[k][0]) / B * 100:.1f}%;background:var(--k-hofud)"></span>'
                      f'<span class="a-pl{" h" if k == h_sid else ""}" style="left:{vinstri(lyklar.index(k))};top:{y(hm[k][0]) / B * 100:.1f}%">{hm[k][0]:.0f}%</span>' for k in (h_topp, h_sid)) \
        + reitir([(vinstri(i), f'<b>{MAN[int(k[5:]) - 1].capitalize()} {k[:4]}</b><br>{hm[k][0]:.0f}% á eða yfir ásettu') for i, k in enumerate(lyklar)])
    return f'''<div class="k-chart k-gut a-as"><svg viewBox="0 0 {W} {B}" preserveAspectRatio="none" role="img" aria-label="Hlutfall eigna sem seldust á eða yfir ásettu verði eftir mánuðum: {', '.join(f'{MAN[int(k[5:]) - 1]} {k[:4]} {hm[k][0]:.0f}%' for k in lyklar)}.">
      {''.join(f'<line x1="0" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="#D5DCDC" vector-effect="non-scaling-stroke"/>' for v in (10, 20, 30, 40))}
      <path d="{lina}" fill="none" stroke="#B8652A" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      <line x1="0" x2="{W}" y1="{B}" y2="{B}" stroke="#1C2B33" vector-effect="non-scaling-stroke"/></svg>
      {''.join(f'<span class="k-yl" style="top:{y(v) / B * 100:.1f}%">{v}%</span>' for v in (10, 20, 30, 40))}{punktar}
      <span class="k-xl k-xl-start" style="left:{vinstri(0)}">jan. {FYRRA}</span><span class="k-xl" style="left:{vinstri(12)}">jan. {AR}</span><span class="k-xl k-xl-end" style="left:{vinstri(len(lyklar) - 1)}">{MAN_ST[int(h_sid[5:]) - 1]}.</span></div>'''


mx_fm = max(f for f, _ in fermetrar)
fermetra_graf = '<ol class="a-fm">' + ''.join(
    f'<li><span class="a-l">{p} {e(baer(p))}</span><span class="a-t"><i style="width:{f / mx_fm * 100:.1f}%;background:var({next(s[3] for s in SVAEDI if p in postnr[s[0]])})"></i></span><span class="a-v">{f:.0f} m²</span></li>'
    for f, p in fermetrar) + '</ol>'

svaeda_tafla = ''.join(f'''<tr><th scope="row"><span class="a-n"><i style="background:var({s['litur']})"></i><a href="/{s['slod']}">{s['nafn'].replace('borgars', 'borgar&shy;s')}</a></span></th>
        <td class="r a-st" style="color:var({s['litur']}-tx)">{tala(s['fm'])}</td><td class="r">{breyt(s['br'])}</td><td class="r"><b>{breyt(s['raun'])}</b></td>
        <td class="r a-nh">{tala(s['n'])}</td><td class="r">{breyt(s['nbr'])}</td></tr>''' for s in svaedi)
gotu_tafla = lambda l, sidast: ''.join(f'<tr><th scope="row"><a href="{gata_slod(p, g)}">{e(g)}</a><span class="k-sub">{p} {e(baer(p)) if p in nofn else ""}</span></th>{sidast(n, fm)}</tr>' for p, g, n, fm in l)
sumar_tafla = ''.join(f'''<tr><th scope="row"><span class="a-n"><i style="background:var({s['litur']})"></i><a href="/{s['slod']}">{s['nafn'].replace('borgars', 'borgar&shy;s')}</a></span></th>
        <td class="r">{len(s['b'])}</td><td class="r">{len(s['a'])}</td><td class="r">{auka(midg(r['kaupverd'] for r in s['b']) / 1000)}</td><td class="r">{tala(medal_fm(s['b']))}</td></tr>''' for s in sumar) \
    + f'''<tr class="a-land"><th scope="row"><span class="a-n"><i style="background:none"></i>Öll sumarhús á landinu</span></th><td class="r">{len(land26)}</td><td class="r">{len(land25u)}</td><td class="r">{auka(midg(r['kaupverd'] for r in land26) / 1000)}</td><td class="r">{tala(medal_fm(land26))}</td></tr>'''
met_listi = ''.join(f'''<div><dt>{t}</dt><dd class="k-kv">{r['kaupverd'] / 1000:.0f} m.kr</dd><dd class="k-ks"><a href="/eign/{r['fastnum']}">{e(r['heimilisfang'])}</a>, {r['postnr']}{' ' + e(baer(r['postnr'])) if r['postnr'] in nofn else ''}, {tala(r['einflm'])} m²</dd></div>''' for t, r in met)

# ---------------------------------------------------------------- síðan
mappa = ROT / 'arid' / str(AR)
slod = f'{VEFUR}/arid/{AR}/'
titill = f'Fasteignaárið {AR} í tölum'
lysing = (f'Íbúðaverð á höfuðborgarsvæðinu hækkaði um {round(H["br"])}% en verðlag um {round(verdlag)}%. Sölum fækkaði um {abs(round(H["nbr"]))}%. '
          f'Hverfin, dýrustu göturnar og sumarhúsin árið {AR}.')
stadur_timi = '' if HEILT else f' Tölurnar ná til {TIL_TXT}.'
efni = f'''  <div class="a-hero">
    <div>
      <h1 class="k-h1">Fasteignaárið {AR}</h1>
      <p class="k-lead">Íbúðaverð á höfuðborgarsvæðinu hækkaði um {round(H['br'])}% en verðlag um {round(verdlag)}%. Sölum fækkaði á öllum svæðum og færri eignir seldust á ásettu verði eða hærra. Á Akureyri hækkaði verðið hins vegar umfram verðlag.{stadur_timi}</p>
    </div>
    <button type="button" class="a-deila" id="a-deila" hidden>Deila síðunni</button>
  </div>

  <p class="a-kpis-h">Höfuðborgarsvæðið</p>
  <dl class="k-kpis a-kpis">
    {kpi('Fermetraverð', tala(H['fm']), f'þ.kr/m², {breyt(H["br"])} frá {FYRRA}')}
    {kpi('Að raunvirði', breyt(H['raun']), f'verðlag hækkaði um {auka(verdlag)}%')}
    {kpi('Seldar íbúðir', tala(H['n']), f'{breyt(H["nbr"])} frá ' + (str(FYRRA) if HEILT else f'sama tíma {FYRRA}'))}
    {kpi('Seldust á eða yfir ásettu', f'{yfir26:.0f}%', f'{yfir25:.0f}% árið {FYRRA}')}
  </dl>

  <section class="a-sec" aria-labelledby="a1">
    <h2 id="a1">Að raunvirði er fermetrinn {abs(round(fra_toppi))}% ódýrari en {topp_ar}</h2>
    <p class="a-p">Verðið hefur hækkað í krónum á hverju ári síðan 2010. Sé það fært á verðlag ársins {AR} var fermetrinn dýrastur {topp_ar}, {raun[topp_ar]:.0f} þúsund krónur, en kostaði {raun[AR]:.0f} þúsund árið {AR}.</p>
    <p class="a-skyr"><span><i></i>Á verðlagi {AR}</span><span><i class="b"></i>Í krónum hvers árs</span></p>
    <div class="k-chart k-gut k-tall">{fjall()}</div>
    <p class="a-smatt" style="margin-top:36px">Þ.kr á fermetra, meðaltal íbúðarhúsnæðis á höfuðborgarsvæðinu. Hver lína í fjallinu er 100 þúsund krónur.</p>
  </section>

  <section class="a-sec" aria-labelledby="a2">
    <h2 id="a2">Akureyri fór sína eigin leið</h2>
    <p class="a-p">Þar hækkaði fermetraverð um {round(AKU['br'])}%, meira en verðlag. Annars staðar hækkaði það minna en verðlag. Sölum fækkaði um {abs(round(max(s['nbr'] for s in svaedi)))}–{abs(round(min(s['nbr'] for s in svaedi)))}%.</p>
    <table class="a-tbl a-sv">
      <thead><tr><th scope="col">Svæði</th><th scope="col" class="r">Þ.kr/m²</th><th scope="col" class="r">Frá {FYRRA}</th><th scope="col" class="r">Að raunvirði</th><th scope="col" class="r a-nh">Sölur</th><th scope="col" class="r">Breyting á sölum</th></tr></thead>
      <tbody>{svaeda_tafla}</tbody>
    </table>
    <p class="a-smatt">Í Reykjanesbæ, á Selfossi og Akranesi eru sölurnar fáar og breytingin því óviss um nokkur prósentustig.</p>
  </section>

  <section class="a-sec" aria-labelledby="a3">
    <h2 id="a3">Hvar hækkaði verðið mest?</h2>
    <p class="a-p">Mest norðan Glerár á Akureyri (603), eina póstnúmerinu þar sem verðið hækkaði meira en verðlag. Í póstnúmerunum {og([str(p) for p in i_stad_l])} stóð það nánast í stað.</p>
    {hverfi_graf()}
    <p class="a-smatt">Breyting á söluverði miðað við fasteignamat, miðgildi eldri eigna. Þannig skekkir það ekki samanburðinn þótt stærri eða dýrari eignir hafi selst annað árið. Póstnúmer með minnst 100 sölur hvort ár. Munur upp á eitt til tvö prósentustig er innan skekkjumarka.</p>
  </section>

  <section class="a-sec a-two" aria-label="Sölur og ásett verð">
    <div>
      <h2>Færri sölur nánast allt árið</h2>
      <p class="a-p">Sölur á höfuðborgarsvæðinu voru færri en árið áður í {faerri} af 12 mánuðum.</p>
      <p class="a-skyr"><span><i class="k2"></i>{FYRRA}</span><span><i class="k"></i>{AR}</span></p>
      {manada_graf()}
      {'' if HEILT else f'<p class="a-smatt">Desember til og með {til_dag}. bæði árin.</p>'}
    </div>
    <div>
      <h2>Færri fengu ásett verð</h2>
      <p class="a-p">Í {MAN[int(h_topp[5:]) - 1]} seldust {h_man[h_topp]:.0f}% eigna á eða yfir ásettu verði, {'í' if HEILT else 'það sem af er'} {MAN[int(h_sid[5:]) - 1]} {h_man[h_sid]:.0f}%.</p>
      <p class="a-skyr"><span><i></i>Seldust á eða yfir ásettu verði</span></p>
      {asett_graf()}
    </div>
  </section>

  <section class="a-sec" aria-labelledby="a5">
    <h2 id="a5">Hvað fæst fyrir 60 milljónir?</h2>
    <p class="a-p">Í {i_stad(fermetrar[0][1])} dugar upphæðin fyrir {fermetrar[0][0]:.0f} m² íbúð, í {i_stad(fermetrar[-1][1])} fyrir {fermetrar[-1][0]:.0f} m².</p>
    {fermetra_graf}
    <p class="a-smatt">Miðað við miðgildi fermetraverðs íbúða í fjölbýli {AR}.</p>
  </section>

  <section class="a-sec a-two" aria-label="Göturnar">
    <div>
      <h2>Dýrustu göturnar</h2>
      <p class="a-p">Miðgildi fermetraverðs í götum með minnst átta sölum á árinu.</p>
      <table class="a-tbl"><thead><tr><th scope="col">Gata</th><th scope="col" class="r">Sölur</th><th scope="col" class="r">Þ.kr/m²</th></tr></thead>
      <tbody>{gotu_tafla(dyrastar, lambda n, fm: f'<td class="r">{n}</td><td class="r"><b>{tala(fm)}</b></td>')}</tbody></table>
    </div>
    <div>
      <h2>Mest seldu göturnar</h2>
      <p class="a-p">Þrjár efstu eru allar í {i_stad(seldar[0][0])}.</p>
      <table class="a-tbl"><thead><tr><th scope="col">Gata</th><th scope="col" class="r">Þ.kr/m²</th><th scope="col" class="r">Sölur</th></tr></thead>
      <tbody>{gotu_tafla(seldar, lambda n, fm: f'<td class="r">{tala(fm)}</td><td class="r"><b>{n}</b></td>')}</tbody></table>
    </div>
  </section>

  <section class="a-sec" aria-labelledby="a7">
    <h2 id="a7">Sumarhúsin: færri sölur, óbreytt verð</h2>
    <p class="a-p">{len(land26)} sumarhús seldust á landinu, {abs(round(land_n))}% færri en {'árið áður' if HEILT else f'á sama tíma {FYRRA}'}. Meðalverð á fermetra var {abs(round(land_fm))}% lægra, en miðað við fasteignamat stóð verðið í stað. Munurinn ræðst því af hvaða hús seldust.</p>
    <table class="a-tbl">
      <thead><tr><th scope="col">Svæði</th><th scope="col" class="r">Sölur {AR}</th><th scope="col" class="r">Sölur {FYRRA}</th><th scope="col" class="r">Miðgildi verðs, m.kr</th><th scope="col" class="r">Þ.kr/m²</th></tr></thead>
      <tbody>{sumar_tafla}</tbody>
    </table>
  </section>

  <section class="a-sec" aria-labelledby="a8">
    <h2 id="a8" style="border-top:0;padding-top:0;margin-bottom:14px">Dýrustu eignir ársins</h2>
    <dl class="k-kpis a-met">{met_listi}</dl>
  </section>

  <div class="a-loka">
    <div><h2>Hvað er eignin þín virði?</h2><p>Áætlað söluverð út frá fasteignamati og nýlegum sölum í hverfinu.</p></div>
    <a href="/verdmat">Reikna verðmat</a>
  </div>

  <p class="a-smatt">Þinglýstar sölur til og með {TIL_TXT} {AR}. Fermetraverð er meðaltal ársins og íbúðir eru fjölbýli, sérbýli og einbýli. Samningar sem endurspegla ekki markaðsverð eru ekki taldir með.{'' if HEILT else f' Fjöldi sölna {FYRRA} miðast við sömu dagsetningu.'}</p>'''
html_sida = sida(f'verkfaeri/arid.py {AR}', slod, titill, lysing, mynd_slod(mappa, slod),
                 f'Fasteignaárið {AR} á höfuðborgarsvæðinu: fermetraverð {breyt(H["br"])}, að raunvirði {breyt(H["raun"])}, sölur {breyt(H["nbr"])}.', efni)

mappa.mkdir(parents=True, exist_ok=True)
(mappa / 'index.html').write_text(html_sida, encoding='utf-8')
(ROT / 'verkfaeri' / 'arid_mynd.json').write_text(json.dumps({
    'ar': AR, 'raun': [round(raun[a]) for a in sorted(raun)],
    'tolur': [[breyt(H['br']), 'fermetraverð'], [breyt(H['raun']), 'að raunvirði'], [breyt(H['nbr']), 'seldar íbúðir']]},
    ensure_ascii=False) + '\n', encoding='utf-8')
print(f'arid/{AR}/index.html: {len(html_sida) // 1024} KB, sölur til og með {TIL}{"" if HEILT else " (árið er ekki heilt)"}')
print(f'  höfuðborgarsvæðið {H["fm"]:.0f} ({breyt1(H["br"])}, raun {breyt1(H["raun"])}), sölur {H["n"]} ({breyt1(H["nbr"])}), verðlag {breyt1(verdlag)}')
print(f'  sumarhús: sölur {breyt1(land_n)}, fm {breyt1(land_fm)}, miðað við mat {breyt1(land_leidr)}')
if not (mappa / 'deilimynd.png').exists():
    print('  Deilingarmyndina vantar: sjá verkfaeri/arid_mynd.html')
