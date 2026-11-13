import sys, json, re, html

DADOS, MOLDE, SAIDA = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(DADOS, encoding='utf-8'))
molde = open(MOLDE, encoding='utf-8').read()
head = molde[:molde.index('<body>')]
head = re.sub(r'<title>.*?</title>', '<title>Equipe Natalia Ago–Out</title>', head)
head = head.replace('</style>', '''
.mv.exp{background:#FFF1CF;color:#8A5A00}.mv.dn{background:#F6E4E1;color:#9A3328}
.hcards{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:16px}
.hcard{background:#fff;border:1px solid var(--line);border-radius:16px;padding:13px 16px 12px;box-shadow:0 4px 16px rgba(20,27,77,.05)}
.hcard h3{font-size:16.5px;font-weight:800;color:var(--navy);display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.hcard h3 .sp{flex:1}
.hcard .meta{font-size:11px;color:var(--muted);margin-top:2px}
.mini{width:100%;border-collapse:collapse;margin-top:8px;font-variant-numeric:tabular-nums}
.mini th{font-size:10px;letter-spacing:1px;text-transform:uppercase;color:var(--muted);font-weight:800;text-align:right;padding:2px 6px}
.mini th:first-child,.mini td:first-child{text-align:left}
.mini td{font-size:13px;font-weight:700;text-align:right;padding:2.5px 6px;border-top:1px solid var(--line)}
.mini td:first-child{font-weight:600;color:var(--muted);font-size:12px}
.mini td small{font-size:10.5px;color:var(--muted);font-weight:600}
.mini td.tr{font-size:11.5px;font-weight:800}
.mini td.tr.up{color:var(--green)}.mini td.tr.dn{color:var(--red)}.mini td.tr.eq{color:var(--muted)}
.mini tr.pts td{color:var(--navy)}
.leit2{font-size:12px;font-weight:700;color:var(--gold-d);margin-top:7px;line-height:1.35}
.two{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin-top:16px}
.two h3{font-size:15px;font-weight:800;color:var(--navy);margin-bottom:8px}
.heat td{font-size:12.5px;padding:8px 0}
.heat td.ok{background:#E3F2EA;color:#22694A}.heat td.no{background:#F6E4E1;color:#9A3328}.heat td.na{background:#F4F5F8;color:#A3AABB}
.heat th{font-size:10px;line-height:1.2}
.front{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:18px}
.fcard{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:0 6px 22px rgba(20,27,77,.06);display:flex;flex-direction:column;gap:9px}
.fcard .fn{font-size:40px;font-weight:800;color:var(--gold-d);line-height:1}
.fcard h3{font-size:17px;font-weight:800;color:var(--navy)}
.fcard p{font-size:12.5px;color:var(--ink);line-height:1.45}
.fcard .names{display:flex;flex-wrap:wrap;gap:4px}
.fcard .act{margin-top:auto}
.bul{margin-top:14px;display:flex;flex-direction:column;gap:8px;font-size:14px;line-height:1.45}
.bul div{background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 16px}
.bul b{color:var(--navy)}
</style>''')
tail = molde[molde.index('<div class="dots">'):]
tail = tail.replace('Math.min(1,(t-t0)/dur)', 'Math.max(0,Math.min(1,(t-t0)/dur))')

MS = ['2026-08', '2026-09', '2026-10']
AB = {'2026-08': 'Ago', '2026-09': 'Set', '2026-10': 'Out'}
E = D['equipe']
esc = html.escape


def n(v, d=0):
    return f'{v:,.{d}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def na(v):
    return n(v, 1) if abs(v % 1) > 0.001 else n(v)


def pct(a, b):
    return round(a / b * 100) if b else 0


def curto(nome):
    p = nome.split()
    return p[0] + ' ' + p[-1] if len(p) > 1 else p[0]


IC = {
    'trofeu': '<path d="M6 2h12v3h4v2c0 3-2.2 5.4-5.1 5.9A7 7 0 0 1 13 16.9V19h4v2H7v-2h4v-2.1a7 7 0 0 1-3.9-3.99C4.2 12.4 2 10 2 7V5h4V2zm-2 5c0 1.8 1.1 3.3 2.7 3.8A13 13 0 0 1 6 7H4zm16 0h-2c0 1.4-.2 2.7-.7 3.8C18.9 10.3 20 8.8 20 7z"/>',
    'sobe': '<path d="M3 17.5l6-6 4 4L20 8h-5V6h8v8h-2v-4.6l-8 8.6-4-4-4.6 4.5z"/>',
    'estrela': '<path d="M12 2l2.9 6.9 7.1.6-5.4 4.7 1.6 7-6.2-3.8-6.2 3.8 1.6-7L2 9.5l7.1-.6z"/>',
    'foguete': '<path d="M13.2 2.5c3.6.6 7.1 3.2 8.3 8.2l-3.9 1.2-5.2 5.2-1.2 3.9c-5-1.2-7.6-4.7-8.2-8.3l4-.8 5.4-5.4zM5 16.5L7.5 19 5 21.5 2.5 19z"/>',
    'chama': '<path d="M12 2s5 4 5 9a5 5 0 0 1-10 0c0-1.5.5-2.9 1.2-4.1.4 1 1.1 1.9 1.8 2.3C10 6.6 11 4 12 2zm0 20a7 7 0 0 1-7-7h2a5 5 0 0 0 10 0h2a7 7 0 0 1-7 7z"/>',
    'alvo': '<path d="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zm0 2a6 6 0 1 1 0 12 6 6 0 0 1 0-12zm0 3a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"/>',
    'pessoas': '<path d="M9 5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7zm7 1a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM2 19c0-3 3.1-5 7-5s7 2 7 5v1H2zm15.5 1v-1c0-1.6-.7-3-1.9-4 .5-.1 1-.2 1.4-.2 3 0 5.5 1.6 5.5 4.2v1z"/>',
    'lista': '<path d="M4 5h2v2H4zm4 0h12v2H8zM4 11h2v2H4zm4 0h12v2H8zm-4 6h2v2H4zm4 0h12v2H8z"/>',
}


def ic(nome, cor, tam=22):
    return f'<span class="ic {cor}"><svg width="{tam}" height="{tam}" viewBox="0 0 24 24" fill="currentColor">{IC[nome]}</svg></span>'


def capa(kicker, icn, titulo, tag):
    return f'''<section class="slide dark cover"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
<div class="content"><div class="kicker anim">{ic(icn, 'gold-circle', 26)}{kicker}</div><h1 class="anim d1">{titulo}</h1><p class="tag anim d2">{tag}</p></div></section>'''


def light(titulo, sub, corpo, foot='', extra=''):
    f = f'<p class="foot anim d4">{foot}</p>' if foot else ''
    return f'<section class="slide light {extra}"><div class="content"><h2 class="anim">{titulo}</h2><p class="sub anim d1">{sub}</p>{corpo}{f}</div></section>'


# ---------- consultores ----------
desl_nov = [c for c in D['consultores'] if c['nome'].startswith('Lilia')]
C = []
for c in D['consultores']:
    if c['situacao'] == 'AFASTAMENTO' or c in desl_nov:
        continue
    r = dict(c)
    ms = c['meses']
    at = [m for m in MS if ms[m]['ativo_no_mes']]
    s = lambda k, mm=MS: sum(ms[m][k] for m in mm)
    r.update(curto=curto(c['nome']), at=at,
             m0={m: ms[m]['pts_conta'] + ms[m]['pts_get'] for m in MS},
             m2={m: ms[m]['pts_conta_m2'] + ms[m]['pts_get_m2'] for m in MS},
             p0={m: ms[m]['pts_m0'] for m in MS}, p1={m: ms[m]['pts_m1'] for m in MS})
    r['m0t'] = sum(r['m0'].values()); r['m2t'] = sum(r['m2'].values()); r['total'] = r['m0t'] + r['m2t']
    r['p0t'] = sum(r['p0'].values()); r['p1t'] = sum(r['p1'].values())
    r['contas'] = s('contas_ativas'); r['abertas'] = s('contas_abertas'); r['b1'] = s('contas_b1')
    r['gets'] = s('gets_ativas'); r['cred'] = s('gets_cred'); r['com_get'] = s('contas_com_get')
    r['m2gt'] = s('m2_get_total', MS[:2]); r['m2ga'] = s('m2_get_ativas', MS[:2])
    r['ind'] = s('indicacoes'); r['neg'] = s('negadas'); r['par'] = s('paradas')
    r['bateu'] = sum(1 for m in at if ms[m]['bateu'])
    r['dias'] = sum(ms[m]['dias'] or 0 for m in at)
    r['pdia'] = sum(r['m0'][m] for m in at) / r['dias'] if r['dias'] else 0
    r['conv'] = r['com_get'] / r['abertas'] if r['abertas'] else None
    r['atget'] = r['gets'] / r['cred'] if r['cred'] else None
    r['m2g'] = r['m2ga'] / r['m2gt'] if r['m2gt'] else None
    r['negp'] = r['neg'] / r['ind'] if r['ind'] else None
    r['indm'] = sum(ms[m]['indicacoes'] for m in at) / len(at) if at else 0
    r['gatG'] = sum(1 for m in at if ms[m]['pts_get'] < ms[m]['gat_get'])
    r['gatC'] = sum(1 for m in at if ms[m]['pts_conta'] < ms[m]['gat_conta'])
    r['sem_get'] = r['abertas'] - r['com_get']
    # pontos e quantidade pelas mesmas linhas (mês da base, linha que pontuou)
    r['ppc'] = s('pts_conta') / s('n_conta_pont') if s('n_conta_pont') else 0
    r['ppg'] = s('pts_get') / s('n_get_pont') if s('n_get_pont') else 0
    C.append(r)

# Régua do diagnóstico (absoluta, declarada no slide)
REG = [
    ('conv', 'Contas com GET', lambda r: r['conv'], lambda v: v >= 0.70, '≥ 70%'),
    ('atget', 'Ativação de GET', lambda r: r['atget'], lambda v: v >= 0.80, '≥ 80%'),
    ('m2g', 'Reativação GET M2', lambda r: r['m2g'], lambda v: v >= 0.70, '≥ 70%'),
    ('negp', 'Indicações negadas', lambda r: r['negp'], lambda v: v <= 0.15, '≤ 15%'),
    ('indm', 'Indicações por mês', lambda r: r['indm'], lambda v: v >= 8, '≥ 8'),
    ('gatC', 'Gatilho de conta', lambda r: r['gatC'], lambda v: v == 0, 'todo mês'),
    ('gatG', 'Gatilho de GET', lambda r: r['gatG'], lambda v: v == 0, 'todo mês'),
]
for r in C:
    r['falhas'] = [k for k, _, g, ok, _ in REG if g(r) is not None and not ok(g(r))]

FR = [
    ('M2', 'Reativar o GET M2', lambda r: 'm2g' in r['falhas'],
     'O cliente que já tem a máquina precisa voltar a vender nela no 2º mês. É o ponto mais fácil — e o que mais escapa.',
     'Ligar para a base que vira M2 no mês, antes do fim do mês'),
    ('VOL', 'Mais indicações, conta no gatilho', lambda r: 'indm' in r['falhas'] or 'gatC' in r['falhas'],
     'Quem fica abaixo de 8 indicações por mês não chega nos 16 pontos de conta. O volume vem da agenda.',
     'Meta de 2 indicações por dia útil na primeira quinzena'),
    ('GET', 'Toda conta sai com GET ativa', lambda r: 'conv' in r['falhas'] or 'atget' in r['falhas'] or 'gatG' in r['falhas'],
     'Conta sem GET, ou GET que não vende, deixa na mesa o produto que mais pontua: até 6 pontos por cliente.',
     'Oferecer GET em toda visita e acompanhar a primeira venda na máquina'),
]
for r in C:
    r['frentes'] = [k for k, _, f, _, _ in FR if f(r)]

S = []
o = E['2026-10']
eq_m0 = {m: E[m]['pts_conta'] + E[m]['pts_get'] for m in MS}
eq_m2 = {m: E[m]['pts_conta_m2'] + E[m]['pts_get_m2'] for m in MS}
gat_eq = {m: sum(1 for c in D['consultores'] if c['meses'][m]['bateu']) for m in MS}
pts_por_get = sum(E[m]['pts_get'] for m in MS) / max(1, sum(E[m]['gets_ativas'] for m in MS))
pts_por_m2g = sum(E[m]['pts_get_m2'] for m in MS[:2]) / max(1, sum(E[m]['m2_get_ativas'] for m in MS[:2]))
sem_get_eq = sum(E[m]['contas_abertas'] - E[m]['contas_com_get'] for m in MS)
m2_perd = sum(E[m]['m2_get_perdidas'] for m in MS)

# 1 capa
S.append(f'''<section class="slide dark cover"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
<div class="content"><div class="kicker anim">{ic('trofeu', 'gold-circle', 26)}REUNIÃO MENSAL · AGOSTO A OUTUBRO 2026</div>
<h1 class="anim d1">O que está por trás de cada resultado</h1><div class="team-name anim d2">Equipe Natalia Barcelos</div>
<p class="tag anim d3">Coordenação Leandro Fidelis · Presencial. Onde crescemos, onde estamos perdendo oportunidade e o que cada um pode fazer para elevar o resultado em novembro.</p>
<div class="hint anim d4">Use as setas ← → do teclado, os botões ou deslize para navegar</div></div></section>''')

# 2 roteiro
rows = [('1', 'Histórico de desempenho', 'Os últimos 3 meses de cada consultor: contas, GETs, pontos M0, M1 e M2, crescimento ou queda'),
        ('2', 'Ranking de consultores', 'Contas PJ, GET e pontuação total · maiores evoluções · quem precisa de acompanhamento'),
        ('3', 'Análise individual', 'Ativação, credenciamento e conversão de conta em GET: onde cada um tem mais a ganhar'),
        ('4', 'Visão geral da equipe', 'Evolução, gargalos, potencial de crescimento e prioridades de novembro')]
S.append(light('O que vamos ver', 'Quatro blocos · outubro ainda parcial na base de 05/11',
               '<div class="rows">' + ''.join(f'<div class="row anim" style="--i:{i}"><span class="ic {"gold-circle" if i == 0 else "navy-circle"}"><b style="font-size:18px">{a}</b></span><div class="row-main"><div class="row-name">{b}</div><div class="row-sub">{c}</div></div></div>' for i, (a, b, c) in enumerate(rows)) + '</div>',
               'Nosso objetivo não é só olhar números: é entender o que está por trás deles.'))

# ---------- BLOCO 1 ----------
S.append(capa('BLOCO 1 · HISTÓRICO DE DESEMPENHO', 'lista', 'Três meses de cada um',
              f'Contas PJ abertas e ativadas, GETs credenciadas e ativadas, pontos M0, M1 e M2 — mês a mês, com o crescimento ou a queda de agosto para outubro.'))


def tend(a, z):
    if a == z:
        return '<td class="tr eq">=</td>'
    if a == 0:
        return f'<td class="tr up">▲ novo</td>' if z > 0 else '<td class="tr eq">=</td>'
    p_ = round((z - a) / a * 100)
    return f'<td class="tr {"up" if z > a else "dn"}">{"▲" if z > a else "▼"} {abs(p_)}%</td>'


def leitura(r):
    ms = r['meses']; a, z = ms['2026-08'], ms['2026-10']
    if not ms['2026-08']['ativo_no_mes']:
        return f'Entrou em {r["admissao"][8:10]}/{r["admissao"][5:7]} e já bateu o gatilho em {r["bateu"]} de {len(r["at"])} meses.'
    partes = []
    dm0 = r['m0']['2026-10'] - r['m0']['2026-08']
    partes.append(f'M0 + M1 {"subiu" if dm0 > 0 else "caiu" if dm0 < 0 else "estável"} {na(abs(dm0)) + " pts" if dm0 else ""} de agosto para outubro'.replace('  ', ' '))
    if z['gets_cred'] > a['gets_cred']:
        partes.append(f'GETs: {a["gets_cred"]} → {z["gets_cred"]} credenciadas')
    elif z['gets_cred'] < a['gets_cred']:
        partes.append(f'menos GET ({a["gets_cred"]} → {z["gets_cred"]})')
    if ms['2026-09']['dias'] and ms['2026-09']['dias'] < 15:
        partes.append(f'setembro com {int(ms["2026-09"]["dias"])} dias trabalhados')
    return ' · '.join(partes) + '.'


def hcard(r, i):
    ms = r['meses']
    def cel(m, a, b):
        if not ms[m]['ativo_no_mes']:
            return '<td>–</td>'
        return f'<td>{ms[m][a]}<small> / {ms[m][b]}</small></td>'
    def celp(m, d):
        if not ms[m]['ativo_no_mes']:
            return '<td>–</td>'
        return f'<td>{na(d[m])}</td>'
    gt = ''.join('<td>' + ('<span class="pill ok">✓</span>' if ms[m]['bateu'] else ('<span class="pill no">✗</span>' if ms[m]['ativo_no_mes'] else '–')) + '</td>' for m in MS)
    first = r['at'][0] if r['at'] else MS[0]
    b = []
    if r['experiencia']: b.append('<span class="mv exp">⚠️ Experiência</span>')
    if 'RIAS' in r['situacao']: b.append('<span class="mv eq">férias</span>')
    tr = lambda a, z: tend(a, z)
    return f'''<div class="hcard anim" style="--i:{i}"><h3>{esc(r["curto"])}{"".join(b)}<span class="sp"></span><span class="pill {"gd" if r["bateu"] == len(r["at"]) else "nv"}">{r["bateu"]} de {len(r["at"])} no gatilho</span></h3>
<div class="meta">na casa desde {r["admissao"][8:10]}/{r["admissao"][5:7]}/{r["admissao"][:4]} · trimestre: {na(r["p0t"])} pts M0 · {na(r["p1t"])} pts M1 · {na(r["m2t"])} pts M2</div>
<table class="mini"><thead><tr><th></th><th>Ago</th><th>Set</th><th>Out*</th><th>Ago→Out</th></tr></thead><tbody>
<tr><td>Contas abertas / ativas</td>{cel('2026-08', 'contas_abertas', 'contas_ativas')}{cel('2026-09', 'contas_abertas', 'contas_ativas')}{cel('2026-10', 'contas_abertas', 'contas_ativas')}{tr(ms[first]['contas_ativas'], ms['2026-10']['contas_ativas'])}</tr>
<tr><td>GETs credenciadas / ativas</td>{cel('2026-08', 'gets_cred', 'gets_ativas')}{cel('2026-09', 'gets_cred', 'gets_ativas')}{cel('2026-10', 'gets_cred', 'gets_ativas')}{tr(ms[first]['gets_ativas'], ms['2026-10']['gets_ativas'])}</tr>
<tr class="pts"><td>Pontos M0</td>{celp('2026-08', r['p0'])}{celp('2026-09', r['p0'])}{celp('2026-10', r['p0'])}{tr(r['p0'][first], r['p0']['2026-10'])}</tr>
<tr class="pts"><td>Pontos M1</td>{celp('2026-08', r['p1'])}{celp('2026-09', r['p1'])}{celp('2026-10', r['p1'])}<td></td></tr>
<tr class="pts"><td>Pontos M2</td>{celp('2026-08', r['m2'])}{celp('2026-09', r['m2'])}{celp('2026-10', r['m2'])}{tr(r['m2'][first], r['m2']['2026-10'])}</tr>
<tr><td>Gatilho</td>{gt}<td></td></tr></tbody></table>
<div class="leit2">{esc(leitura(r))}</div></div>'''


ordem = sorted(C, key=lambda r: -r['total'])
npag = (len(ordem) + 3) // 4
for k in range(0, len(ordem), 4):
    pg = k // 4 + 1
    S.append(light(f'Histórico de desempenho <span style="font-size:18px;color:var(--muted)">{pg}/{npag}</span>',
                   'Contas e GETs pela data de abertura e de credenciamento · pontos pelo mês da base · M0: pontuou no mês do CNPJ · M1: pontuou no mês seguinte',
                   '<div class="hcards">' + ''.join(hcard(r, i) for i, r in enumerate(ordem[k:k + 4])) + '</div>',
                   '* Outubro parcial: ainda recebe ativações. A comparação Ago→Out usa o primeiro mês na casa de quem entrou depois.' if pg == npag else '* Outubro parcial: ainda recebe ativações.'))

# ---------- BLOCO 2 ----------
S.append(capa('BLOCO 2 · RANKING DE CONSULTORES', 'trofeu', 'Quem puxou o time no trimestre',
              'Contas PJ, GET e pontuação total de agosto a outubro. Logo depois, as duas maiores evoluções e quem vamos acompanhar de perto.'))


def podio(titulo, sub, lista, val, valtxt, subtxt, foot):
    top = lista[:5]; mx = val(top[0]) or 1
    cls = {0: 'goldp', 1: 'silver', 2: 'bronze', 3: 'navy5', 4: 'navy5'}
    cols = ''
    for pos in [3, 1, 0, 2, 4]:
        if pos >= len(top): continue
        r = top[pos]
        badge = '<div class="p5-badge"><span class="nacb">★ líder</span></div>' if pos == 0 else ''
        if r['experiencia']: badge = '<div class="p5-badge"><span class="mv exp">⚠️ Experiência</span></div>'
        cols += f'<div class="p5-col anim" style="--i:{pos}"><div class="p5-medal {cls[pos]}">{pos + 1}º</div><div class="p5-name">{esc(r["curto"])}</div><div class="p5-sub">{subtxt(r)}</div>{badge}<div class="p5-val">{valtxt(r)}</div><div class="p5-base {cls[pos]}" style="--h:{70 + 140 * val(r) / mx:.0f}px"><span>{pos + 1}</span></div></div>'
    resto = ''.join(f'<div class="chip-card anim" style="--i:{5 + i};padding:7px 12px"><span class="p5-li-rank">{6 + i}º</span><div class="chip-main"><div class="chip-name">{esc(r["curto"])}</div></div><div class="chip-val">{valtxt(r)}</div></div>' for i, r in enumerate(lista[5:]))
    return f'''<section class="slide light podslide"><div class="content"><h2 class="anim">{titulo}</h2><p class="sub anim d1">{sub}</p>
<div class="p5-stage">{cols}</div><div class="chips c3 anim d3" style="grid-template-columns:repeat(5,1fr);gap:6px;margin-top:14px">{resto}</div>
<p class="foot anim d4" style="text-align:center;margin-top:10px">{foot}</p></div></section>'''


S.append(podio('Ranking por contas PJ', 'Contas PJ ativadas de agosto a outubro · entre parênteses, abertas e quantas eram B1',
               sorted(C, key=lambda r: (-r['contas'], -r['total'])), lambda r: r['contas'], lambda r: f"{r['contas']} ativas",
               lambda r: f"({r['abertas']} abertas · {r['b1']} B1)", 'B1 é o segmento que mais pontua. Empresa com mais de 1 ano também vale mais.'))
S.append(podio('Ranking por GET', 'GETs ativadas de agosto a outubro · entre parênteses, as credenciadas',
               sorted(C, key=lambda r: (-r['gets'], -r['total'])), lambda r: r['gets'], lambda r: f"{r['gets']} ativas",
               lambda r: f"({r['cred']} credenciadas)", 'GET é o produto que mais pontua — e conta com GET no mesmo cliente é o pacote completo.'))
S.append(podio('Ranking por pontuação total', 'Pontos M0 + M1 + M2 de agosto a outubro · abaixo do nome, quanto veio de cada um',
               sorted(C, key=lambda r: -r['total']), lambda r: r['total'], lambda r: f"{na(r['total'])} pts",
               lambda r: f"M0 {na(r['p0t'])} · M1 {na(r['p1t'])} · M2 {na(r['m2t'])}", 'Quem entrou em junho ainda tem pouco M2 para colher: o M2 vem do que foi plantado dois meses antes.'))

# destaques e acompanhamento
ev = sorted([r for r in C if r['meses']['2026-08']['ativo_no_mes'] and not r['experiencia']],
            key=lambda r: -(r['m0']['2026-10'] - r['m0']['2026-08']))[:2]
dest = ''
for i, r in enumerate(ev):
    a, z = r['m0']['2026-08'], r['m0']['2026-10']
    ma, mz = r['meses']['2026-08'], r['meses']['2026-10']
    dest += f'''<div class="row anim" style="--i:{i}">{ic('sobe', 'gold-circle', 20)}<div class="row-main"><div class="row-name">{esc(r["curto"])}<span class="mv up">▲ {pct(z - a, a)}%</span></div>
<div class="row-sub">M0/M1 {na(a)} → {na(z)} pts · contas ativas {ma["contas_ativas"]} → {mz["contas_ativas"]} · GETs ativas {ma["gets_ativas"]} → {mz["gets_ativas"]}</div></div><div class="row-val">+{na(z - a)} <small>pts</small></div></div>'''
acomp = sorted([r for r in C if not r['experiencia'] and r['bateu'] <= 1], key=lambda r: (r['bateu'], r['pdia']))
ac = ''
for i, r in enumerate(acomp):
    mot = []
    if r['conv'] is not None and r['conv'] < 0.7: mot.append(f'{pct(r["com_get"], r["abertas"])}% das contas com GET')
    if r['atget'] is not None and r['atget'] < 0.8: mot.append(f'{pct(r["gets"], r["cred"])}% das GETs ativas')
    if r['m2g'] is not None and r['m2g'] < 0.7: mot.append(f'{pct(r["m2ga"], r["m2gt"])}% de reativação M2')
    if r['indm'] < 8: mot.append(f'{n(r["indm"], 1)} indicações/mês')
    extra = ' <span class="mv eq">férias</span>' if 'RIAS' in r['situacao'] else ''
    ac += f'''<div class="row anim" style="--i:{2 + i}">{ic('alvo', 'navy-circle', 20)}<div class="row-main"><div class="row-name">{esc(r["curto"])}{extra}<span class="mv dn">{r["bateu"]} de {len(r["at"])} no gatilho</span></div>
<div class="row-sub">{" · ".join(mot[:3])}</div></div><div class="row-val">{n(r["pdia"], 2)} <small>pts/dia</small></div></div>'''
S.append(light('Destaques do trimestre', 'Maior crescimento de M0/M1 de agosto para outubro · e quem bateu o gatilho em no máximo 1 dos 3 meses',
               f'<div class="two"><div><h3 class="anim">As duas maiores evoluções</h3><div class="rows" style="margin-top:0">{dest}</div></div><div><h3 class="anim">Vamos acompanhar de perto</h3><div class="rows" style="margin-top:0;gap:9px">{ac}</div></div></div>',
               'Acompanhar é apoio, não cobrança: cada nome à direita tem um ponto específico — e ele está no bloco 3.'))

# movimentação
mv = D['movimentacao']
desl = [x for x in mv if x['desligamento'] and x['situacao_atual'] == 'FORA DA BASE ATUAL']
entr = [x for x in mv if x['admissao'] >= '2026-08-01']
afa = [x for x in mv if x['situacao_atual'] == 'AFASTAMENTO']
fb = D['fora_base']
chip = lambda nm, sub, cor: f'<div class="chip-card anim"><span class="ic {cor}" style="width:30px;height:30px"></span><div class="chip-main"><div class="chip-name">{esc(curto(nm))}</div><div class="chip-sub">{sub}</div></div></div>'
mv_html = '<div class="two">'
mv_html += '<div><h3 class="anim">Saíram</h3><div class="chips c1" style="margin-top:0">' + ''.join(chip(x['nome'], f'desligamento em {x["desligamento"][8:10]}/{x["desligamento"][5:7]}', 'silver-circle') for x in desl)
mv_html += ''.join(chip(x['nome'], 'data de desligamento 03/11 na base atual — fora da análise individual', 'silver-circle') for x in desl_nov) + '</div>'
mv_html += '<h3 class="anim" style="margin-top:14px">Afastadas no período</h3><div class="chips c1" style="margin-top:0">' + ''.join(chip(x['nome'], 'sem produção de agosto a outubro', 'silver-circle') for x in afa) + '</div></div>'
mv_html += '<div><h3 class="anim">Entraram</h3><div class="chips c1" style="margin-top:0">' + ''.join(chip(x['nome'], f'admissão em {x["admissao"][8:10]}/{x["admissao"][5:7]}', 'purple-circle') for x in entr) + '</div>'
mv_html += f'<h3 class="anim" style="margin-top:14px">Produção de quem já tinha saído</h3><div class="chips c1" style="margin-top:0">' + ''.join(chip(x['nome'], f'{x["linhas"]} linhas · {na(x["pontos"])} pts em {"/".join(AB[m] for m in x["meses"])} · fora da base de usuários', 'bronze-circle') for x in fb) + '</div></div></div>'
S.append(light('Quem entrou, quem saiu', f'Base de usuários de agosto, setembro, outubro e atual · equipe de {E["2026-08"]["consultores"]} → {E["2026-09"]["consultores"]} → {E["2026-10"]["consultores"]} consultores',
               mv_html, 'Os rankings e o bloco 3 consideram só quem está hoje na equipe. A produção de matrículas fora da base fica de fora — vale conferir com o RH.'))

# ---------- BLOCO 3 ----------
S.append(capa('BLOCO 3 · ANÁLISE INDIVIDUAL', 'alvo', 'Onde cada um tem mais a ganhar',
              'Sete indicadores para cada consultor. Em vez de quinze planos diferentes, procuramos os pontos que se repetem — para que três frentes cubram o time inteiro.'))

hdr = ''.join(f'<th>{lb}<br><small style="font-weight:600">{rg}</small></th>' for _, lb, _, _, rg in REG)
fmt = {'conv': lambda v: f'{round(v * 100)}%', 'atget': lambda v: f'{round(v * 100)}%', 'm2g': lambda v: f'{round(v * 100)}%',
       'negp': lambda v: f'{round(v * 100)}%', 'indm': lambda v: n(v, 1), 'gatC': lambda v: '✓' if v == 0 else f'✗ {v}', 'gatG': lambda v: '✓' if v == 0 else f'✗ {v}'}
linhas = ''
for r in sorted(C, key=lambda r: (-len(r['falhas']), r['curto'])):
    tds = ''
    for k, _, g, ok, _ in REG:
        v = g(r)
        if v is None:
            tds += '<td class="na">–</td>'
        else:
            tds += f'<td class="{"ok" if ok(v) else "no"}">{fmt[k](v)}</td>'
    exp = ' ⚠️' if r['experiencia'] else ''
    linhas += f'<tr><td class="nm">{esc(r["curto"])}{exp}</td>{tds}<td class="tt">{len(r["falhas"])}</td></tr>'
cont = ''.join(f'<td class="md">{sum(1 for r in C if k in r["falhas"])}</td>' for k, _, _, _, _ in REG)
S.append(light('Diagnóstico do time', 'Agosto a outubro · verde dentro da régua, vermelho fora · última coluna: quantos pontos fora da régua',
               f'<table class="heat anim d2" style="margin-top:12px"><thead><tr><th class="nmh">Consultor</th>{hdr}<th>Fora</th></tr></thead><tbody>{linhas}<tr class="tot"><td class="nm">Consultores fora da régua</td>{cont}<td></td></tr></tbody></table>',
               'Reativação M2 olha agosto e setembro (outubro ainda está em aberto). Ativação de GET inclui outubro parcial. Gatilho: meses abaixo do gatilho do Presencial. Régua proposta para esta análise.', 'uni'))

# onde a maioria se encaixa
nC = len(C)
bars = ''
cnt = sorted([(sum(1 for r in C if k in r['falhas']), lb, k) for k, lb, _, _, _ in REG], reverse=True)
mx = cnt[0][0]
for i, (q, lb, k) in enumerate(cnt):
    sem = [r for r in C if dict((kk, g) for kk, _, g, _, _ in REG)[k](r) is None]
    obs = f' · {len(sem)} ainda sem GET M2 ({", ".join(r["curto"].split()[0] for r in sem)})' if sem else ''
    bars += f'<div class="bar-row anim" style="--i:{i}"><div class="bar-label">{lb}<div class="bar-sublabel">{q} de {nC} consultores{obs}</div></div><div class="bar-track"><div class="bar-fill{" lead" if i < 3 else ""}" style="--w:{q / nC * 100:.0f}%"></div></div><div class="bar-val">{pct(q, nC)}%</div></div>'
S.append(light('Onde a maioria se encaixa', 'Quantos consultores estão fora da régua em cada indicador · dourado: os três que mais se repetem',
               f'<div class="bars">{bars}</div>', 'Os indicadores mais repetidos viram as frentes do time: uma ação, muitas pessoas.'))

# frentes
fc = ''
cob = sum(1 for r in C if r['frentes'])
for i, (k, tit, f, txt, act) in enumerate(FR):
    nomes = [r for r in C if k in r['frentes']]
    fc += f'''<div class="fcard anim" style="--i:{i}"><div class="fn">{len(nomes)}<small style="font-size:14px;color:var(--muted)"> de {nC}</small></div><h3>{tit}</h3><p>{txt}</p>
<div class="names">{"".join(f'<span class="pill nv">{esc(r["curto"])}</span>' for r in nomes)}</div><div class="act">{act}</div></div>'''
livres = [r for r in C if not r['frentes']]
S.append(light('Três frentes para o time inteiro', f'As três frentes cobrem {cob} dos {nC} consultores · cada um sabe em qual (ou quais) está',
               f'<div class="front">{fc}</div>',
               (f'{" e ".join(r["curto"] for r in livres)} não {"aparece" if len(livres) == 1 else "aparecem"} em nenhuma frente: {"é a referência" if len(livres) == 1 else "são as referências"} do time para compartilhar o que funciona.' if livres else 'Todo o time está em pelo menos uma frente.')))


def barras(lista, val, txt, sub, lead_ok, col2=True):
    h = ''
    for i, r in enumerate(lista):
        v = val(r)
        h += f'<div class="bar-row anim" style="--i:{i};grid-template-columns:150px 1fr 52px;gap:12px"><div class="bar-label">{esc(r["curto"])}<div class="bar-sublabel">{sub(r)}</div></div><div class="bar-track" style="height:22px"><div class="bar-fill{" lead" if lead_ok(v) else ""}" style="--w:{max(2, min(100, v * 100)):.0f}%"></div></div><div class="bar-val">{txt(v)}</div></div>'
    return f'<div class="bars" style="display:grid;grid-template-columns:1fr 1fr;gap:9px 34px;margin-top:16px">{h}</div>'


# conversão conta → GET
lst = sorted([r for r in C if r['abertas']], key=lambda r: -r['conv'])
S.append(light('Conversão de conta em GET', f'Contas abertas de agosto a outubro que já têm GET · dourado: 70% ou mais · {sem_get_eq} contas da equipe ainda sem GET',
               f'''<div class="banner anim d1"><div class="lock">🎯</div><div class="bn">{sem_get_eq} contas</div><div class="bt">abertas no trimestre <b>sem GET</b>. Cada GET ativa rendeu em média <b>{n(pts_por_get, 1)} pontos</b> para a equipe — mais que a própria conta. {D["pendentes"]["total"]} delas já estão na lista de pendentes de credenciamento.</div></div>''' +
               barras(lst, lambda r: r['conv'], lambda v: f'{round(v * 100)}%', lambda r: f'{r["com_get"]} de {r["abertas"]} contas · {r["sem_get"]} sem GET', lambda v: v >= 0.7)))

# reativação M2
lst = sorted([r for r in C if r['m2gt']], key=lambda r: -r['m2g'])
S.append(light('Reativação do GET M2: o ponto que mais escapa', 'GETs que voltaram como M2 em agosto e setembro e foram reativadas · dourado: 70% ou mais',
               f'''<div class="banner anim d1"><div class="lock">🔁</div><div class="bn">{m2_perd} GETs</div><div class="bt">M2 <b>cancelaram sem reativar</b> de agosto a outubro. Cada GET M2 reativada rendeu <b>{n(pts_por_m2g, 1)} pontos</b> — perto de <b>{n(m2_perd * pts_por_m2g)} pontos</b> que já eram do time. Em outubro ainda há <b>{na(o["opp_get_m2"])} pontos</b> de GET M2 esperando.</div></div>''' +
               barras(lst, lambda r: r['m2g'], lambda v: f'{round(v * 100)}%', lambda r: f'{r["m2ga"]} de {r["m2gt"]} reativadas', lambda v: v >= 0.7),
               'A conta M2 reativa quase sempre (97%). O GET M2 depende de o cliente voltar a vender na máquina — é contato com a base, não cliente novo.'))

# produtividade
lst = sorted([r for r in C if r['dias']], key=lambda r: -r['pdia'])
mxp = max(r['pdia'] for r in lst)
h = ''
for i, r in enumerate(lst):
    h += f'<div class="bar-row anim" style="--i:{i};grid-template-columns:150px 1fr 52px;gap:12px"><div class="bar-label">{esc(r["curto"])}<div class="bar-sublabel">{n(r["ppc"], 1)} pts/conta · {n(r["ppg"], 1)} pts/GET · {pct(r["gets"], r["cred"])}% GET ativa</div></div><div class="bar-track" style="height:22px"><div class="bar-fill{" lead" if i < 3 else ""}" style="--w:{r["pdia"] / mxp * 100:.0f}%"></div></div><div class="bar-val">{n(r["pdia"], 2)}</div></div>'
negs = sum(E[m]['negadas'] for m in MS); inds = sum(E[m]['indicacoes'] for m in MS)
S.append(light('O que está impactando a produtividade', 'Pontos M0/M1 por dia trabalhado, de agosto a outubro · embaixo: quanto rende cada conta e cada GET ativa, e quantas GETs ativaram',
               f'<div class="bars" style="display:grid;grid-template-columns:1fr 1fr;gap:9px 34px;margin-top:16px">{h}</div>',
               f'Volume parecido, resultado diferente: o que separa é o perfil do cliente (B1 e empresa com mais de 1 ano pontuam mais) e a GET que ativa. Teto: 4 pts por conta e 6 por GET. E {negs} das {inds} indicações do trimestre ({pct(negs, inds)}%) foram negadas pelo banco.'))

# ---------- BLOCO 4 ----------
S.append(capa('BLOCO 4 · VISÃO GERAL DA EQUIPE', 'pessoas', 'O time como um todo',
              'Como evoluímos nos últimos meses, onde estão os gargalos, quanto ainda podemos crescer e o que priorizar em novembro.'))

lin = [('Consultores na equipe', lambda m: n(E[m]['consultores'])), ('Dias trabalhados', lambda m: n(E[m]['dias'])),
       ('Indicações no FVE', lambda m: n(E[m]['indicacoes'])), ('Contas abertas / ativas', lambda m: f"{E[m]['contas_abertas']}<small> / {E[m]['contas_ativas']}</small>"),
       ('GETs credenciadas / ativas', lambda m: f"{E[m]['gets_cred']}<small> / {E[m]['gets_ativas']}</small>"), ('Contas com GET', lambda m: f"{pct(E[m]['contas_com_get'], E[m]['contas_abertas'])}%"),
       ('Pontos M0', lambda m: na(E[m]['pts_m0'])), ('Pontos M1', lambda m: na(E[m]['pts_m1'])), ('Pontos M2', lambda m: na(eq_m2[m])),
       ('Pontos M0/M1 por dia', lambda m: n(eq_m0[m] / E[m]['dias'], 2)), ('Consultores no gatilho', lambda m: n(gat_eq[m]))]
best = {'Pontos M0': max(MS, key=lambda m: E[m]['pts_m0'])}
tb = ''.join(f'<tr class="anim" style="--i:{i}"><td>{lb}</td>' + ''.join(f'<td class="{"best" if best.get(lb) == m else ("proj" if m == MS[-1] else "")}"><div class="cv">{f(m)}</div></td>' for m in MS) + '</tr>' for i, (lb, f) in enumerate(lin))
S.append(light('Evolução dos resultados', 'A equipe mês a mês · listrado: outubro parcial',
               f'''<div class="two" style="grid-template-columns:1.25fr 1fr;align-items:start"><table class="mx anim d2" style="margin-top:0"><thead><tr><th></th><th>Agosto</th><th>Setembro</th><th>Outubro</th></tr></thead><tbody>{tb}</tbody></table>
<div class="bul anim d3" style="margin-top:6px">
<div><b>Setembro caiu {pct(eq_m0['2026-08'] - eq_m0['2026-09'], eq_m0['2026-08'])}% em M0/M1.</b> Foi o mês de colher M2: {E['2026-09']['m2_conta_total'] + E['2026-09']['m2_get_total']} reativações para trabalhar, contra {E['2026-08']['m2_conta_total'] + E['2026-08']['m2_get_total']} em agosto. E foram {n(E['2026-08']['dias'] - E['2026-09']['dias'])} dias trabalhados a menos.</div>
<div><b>Outubro cresceu porque indicamos mais.</b> Foram {E['2026-10']['indicacoes']} indicações, contra {E['2026-09']['indicacoes']} em setembro, e {pct(E['2026-10']['contas_com_get'], E['2026-10']['contas_abertas'])}% das contas já saíram com GET.</div>
<div><b>O gatilho da supervisão foi batido nos três meses</b> (160 conta + 120 GET), e outubro ainda recebe ativações.</div></div></div>'''))

# gargalos
fun = [('Indicações', inds, 'no FVE'), ('Contas abertas', sum(E[m]['fve_abertas'] for m in MS), f"{pct(sum(E[m]['fve_abertas'] for m in MS), inds)}% <i>das indicações</i>"),
       ('Contas ativas', sum(E[m]['contas_ativas'] for m in MS), 'na Produção'), ('GETs ativas', sum(E[m]['gets_ativas'] for m in MS), f"{pct(sum(E[m]['gets_ativas'] for m in MS), sum(E[m]['contas_ativas'] for m in MS))}% <i>das contas ativas</i>")]
cc = ''.join(f'<div class="col-item anim" style="--i:{i}"><div class="col-val">{n(v)}</div><div class="col-track" style="height:180px"><div class="col-fill{" lead" if i == 3 else ""}" style="--h:{v / inds * 100:.0f}%"></div></div><div class="col-lb">{l}</div><div class="col-prod">{s}</div></div>' for i, (l, v, s) in enumerate(fun))
par = sum(E[m]['paradas'] for m in MS)
S.append(light('Principais gargalos comerciais', 'Funil de agosto a outubro · indicações e aberturas pelo FVE, ativações pela Produção',
               f'''<div class="cols c4" style="height:265px;margin-top:14px">{cc}</div>
<div class="expl anim d3" style="grid-template-columns:repeat(4,1fr)">
<div><b>{negs}</b>indicações negadas pelo banco ({pct(negs, inds)}%) — revisar o perfil do cliente antes de indicar</div>
<div><b>{par}</b>indicações paradas com o cliente — o link vale 30 dias, é ligar e ajudar a concluir</div>
<div class="g"><b>{sem_get_eq}</b>contas abertas sem GET — o produto que mais pontua ficou de fora</div>
<div class="g"><b>{m2_perd}</b>GETs M2 cancelados sem reativar — ponto que já era nosso</div></div>'''))

# potencial
pend_pts = o['opp_get'] + o['opp_conta'] + o['opp_get_m2'] + o['opp_conta_m2']
gap = 0
for r in C:
    z = r['meses']['2026-10']
    gap += max(0, z['gat_conta'] - z['pts_conta']) + max(0, z['gat_get'] - z['pts_get'])
pot = [('alvo', 'gold-circle', pend_pts, 'pontos de outubro esperando ativação — conta, GET e GET M2'),
       ('sobe', 'gold-circle', sem_get_eq * pts_por_get, f'pontos se as {sem_get_eq} contas do trimestre sem GET ganharem GET ativa'),
       ('estrela', 'navy-circle', m2_perd * pts_por_m2g, f'pontos que deixaram de entrar com os {m2_perd} GETs M2 cancelados'),
       ('pessoas', 'navy-circle', gap, 'pontos que faltaram em outubro para todo o time bater o gatilho de conta e de GET')]
t = ''.join(f'<div class="tile anim" style="--i:{i}"><div class="ic {cor}"><svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">{IC[icn]}</svg></div><div class="v count" data-v="{round(v)}" data-dec="0">0</div><div class="l">{l}</div></div>' for i, (icn, cor, v, l) in enumerate(pot))
S.append(light('Potencial de crescimento da equipe', f'Quanto ainda dá para ganhar com o que já temos · para comparar: outubro fez {na(eq_m0["2026-10"])} pontos M0/M1',
               f'<div class="tiles" style="display:grid;grid-template-columns:1fr 1fr;gap:16px">{t}</div>',
               f'Pontos médios usados: {n(pts_por_get, 1)} por GET ativa e {n(pts_por_m2g, 1)} por GET M2 reativada, da própria equipe no trimestre. Os potenciais não se somam: são caminhos diferentes para o mesmo crescimento.'))

# prioridades
pri = [('Reativar o GET M2', f'{sum(1 for r in C if "M2" in r["frentes"])} consultores nessa frente · {na(o["opp_get_m2"])} pts de GET M2 abertos em outubro', 'ligar para a base M2 do mês até o dia 20'),
       ('Toda conta sai com GET ativa', f'{sum(1 for r in C if "GET" in r["frentes"])} consultores nessa frente · {sem_get_eq} contas do trimestre sem GET', 'oferecer GET em toda visita e acompanhar a 1ª venda'),
       ('Agenda cheia na primeira quinzena', f'{sum(1 for r in C if "VOL" in r["frentes"])} consultores nessa frente · outubro mostrou que mais indicação vira mais ponto', '2 indicações por dia útil')]
S.append(light('Pontos prioritários para novembro', 'As três frentes do bloco 3 viram a meta do time',
               '<div class="rows">' + ''.join(f'<div class="row anim" style="--i:{i}"><span class="ic {"gold-circle" if i == 0 else "navy-circle"}"><b style="font-size:18px">{i + 1}</b></span><div class="row-main"><div class="row-name">{a}</div><div class="row-sub">{b}</div></div><div class="row-val" style="font-size:15px;color:var(--gold-d);max-width:260px;white-space:normal;text-align:right">{c}</div></div>' for i, (a, b, c) in enumerate(pri)) + '</div>',
               'Sugestões para a Natalia validar com o time: as metas de ação podem ser ajustadas na reunião.'))

S.append(f'''<section class="slide dark cover"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
<div class="content"><div class="kicker anim">{ic('chama', 'gold-circle', 26)}NOVEMBRO 2026</div><h1 class="anim d1">O que construímos hoje é o resultado de amanhã</h1>
<div class="person-stats anim d2"><div class="pstat"><div class="v">{na(eq_m0["2026-10"])}</div><div class="l">pontos M0/M1 em outubro, o melhor do trimestre</div></div>
<div class="pstat"><div class="v">{gat_eq["2026-10"]}</div><div class="l">consultores no gatilho em outubro</div></div>
<div class="pstat"><div class="v">{n(pend_pts)}</div><div class="l">pontos esperando ativação</div></div></div>
<p class="tag anim d3">Outubro mostrou do que esta equipe é capaz. Novembro é para repetir — e transformar em ponto tudo o que já está na nossa mão.</p></div></section>''')

ESQ = '<div class="esq">OUTUBRO PARCIAL · base de 05/11 · atualiza com o fechamento</div>'
body = '<body><div class="pbar"></div>' + ESQ + '<div class="deck">\n' + '\n'.join(S) + '\n</div>\n<button class="navbtn prev" aria-label="Anterior">&#8592;</button><button class="navbtn next" aria-label="Próximo">&#8594;</button>\n'
open(SAIDA, 'w', encoding='utf-8').write(head + body + tail)
print('slides', len(S), '| consultores', len(C), '| frentes', {k: sum(1 for r in C if k in r['frentes']) for k, *_ in FR}, '| livres', [r['curto'] for r in livres])
print('pend', pend_pts, 'semget', sem_get_eq, 'pts/get', round(pts_por_get, 2), 'm2perd', m2_perd, 'pts/m2', round(pts_por_m2g, 2), 'gap', gap)
print('evol', [(r['curto'], r['m0']['2026-08'], r['m0']['2026-10']) for r in ev], 'acomp', [r['curto'] for r in acomp])
