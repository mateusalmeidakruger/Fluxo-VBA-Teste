import sys, json, re, html

DADOS, MOLDE, SAIDA = sys.argv[1], sys.argv[2], sys.argv[3]
BASE_DT = sys.argv[4] if len(sys.argv) > 4 else '05/11'
D = json.load(open(DADOS, encoding='utf-8'))
molde = open(MOLDE, encoding='utf-8').read()
head = molde[:molde.index('<body>')]
head = re.sub(r'<title>.*?</title>', '<title>Equipe Natalia Ago–Out</title>', head)
head = head.replace('</style>', '''
.mv.exp{background:#FFF1CF;color:#8A5A00}.mv.dn{background:#F6E4E1;color:#9A3328}
.two{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin-top:16px}
.two h3{font-size:15px;font-weight:800;color:var(--navy);margin-bottom:8px}
/* linha do tempo */
.tl{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-top:14px}
.tlc{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 14px 10px;box-shadow:0 4px 16px rgba(20,27,77,.05)}
.tlc h4{font-size:13.5px;font-weight:800;color:var(--navy)}
.tlc .lg{font-size:10.5px;color:var(--muted);margin-top:1px;display:flex;gap:10px;flex-wrap:wrap}
.tlc .lg i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:4px;vertical-align:-1px}
.tlc .gr{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;align-items:end;height:118px;margin-top:8px;border-bottom:1px solid var(--line)}
.tlc .gm{display:flex;gap:4px;align-items:flex-end;justify-content:center;height:100%}
.tlc .bb{width:26px;border-radius:5px 5px 0 0;position:relative;height:var(--h);min-height:2px;animation:grow .9s ease both}
.tlc .bb b{position:absolute;top:-16px;left:50%;transform:translateX(-50%);font-size:11px;font-weight:800;color:var(--ink);white-space:nowrap}
.tlc .bb.c1{background:var(--navy)}.tlc .bb.c2{background:var(--gold)}.tlc .bb.c3{background:#8E99AB}
.tlc .bb.pv{background-image:repeating-linear-gradient(135deg,rgba(255,255,255,.35) 0 5px,transparent 5px 10px)}
.tlc .xl{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;text-align:center;font-size:11px;font-weight:800;color:var(--muted);margin-top:4px}
.tlc .nt{font-size:11.5px;color:var(--gold-d);font-weight:700;margin-top:6px;line-height:1.3}
@keyframes grow{from{height:0}}
/* tabelas do diagnóstico */
.dg{width:100%;border-collapse:collapse;margin-top:10px;font-variant-numeric:tabular-nums}
.dg th{font-size:9.5px;letter-spacing:.6px;text-transform:uppercase;color:var(--muted);font-weight:800;padding:3px 4px;text-align:center;line-height:1.2}
.dg th.grp{font-size:10.5px;color:var(--navy);border-bottom:2px solid var(--ice2)}
.dg td{font-size:12px;font-weight:700;text-align:center;padding:3.5px 4px;border-top:1px solid var(--line)}
.dg td.nm{text-align:left;font-weight:800;color:var(--navy);white-space:nowrap}
.dg td.ad{font-size:11px;color:var(--muted);font-weight:600}
.dg td small{font-size:10px;color:var(--muted);font-weight:600}
.dg td.sep,.dg th.sep{border-left:2px solid var(--ice2)}
.dg td.top{background:#FDEBC0;color:var(--gold-d)}
.dg td.low{color:var(--red)}
.dg td.pv{background:repeating-linear-gradient(135deg,#FFFFFF 0 6px,#FBF6EA 6px 12px)}
.dg td.pv.top{background:#FDEBC0}
.dg tr.tot td{background:var(--ice);font-weight:800}
.gk{display:inline-block;width:19px;height:19px;border-radius:50%;font-size:11px;line-height:19px;font-weight:800}
.gk.ok{background:#E3F2EA;color:#22694A}.gk.no{background:#F6E4E1;color:#9A3328}.gk.na{color:#B8BFCE}
/* rankings em coluna */
.rk3{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin-top:14px}
.rk h3{font-size:14.5px;font-weight:800;color:var(--navy);margin-bottom:6px}
.rk h3 small{display:block;font-size:10.5px;color:var(--muted);font-weight:600}
.rkl{display:flex;flex-direction:column;gap:3px}
.rki{display:grid;grid-template-columns:26px 1fr auto;gap:8px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:9px;padding:4px 10px}
.rki .ps{font-size:11.5px;font-weight:800;color:var(--muted)}
.rki .nmr{font-size:12.5px;font-weight:700;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rki .nmr small{font-size:10px;color:var(--muted);font-weight:600}
.rki .vl{font-size:13px;font-weight:800;color:var(--navy)}
.rki.t3{background:linear-gradient(90deg,#FFF6DF,#fff);border-color:#F1D48A}.rki.t3 .ps{color:var(--gold-d)}
.rki .st{color:var(--gold);font-size:11px;margin-left:3px}
/* destaques */
.ba{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;align-items:end;height:150px;margin-top:10px;border-bottom:1px solid var(--line)}
.ba .gm{display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%}
.ba .bb{width:56px;border-radius:7px 7px 0 0;height:var(--h);background:var(--navy);position:relative;animation:grow .9s ease both}
.ba .bb.lst{background:var(--gold)}
.ba .bb b{position:absolute;top:-19px;left:50%;transform:translateX(-50%);font-size:13px;font-weight:800;color:var(--ink)}
.ba .bb.pv{background-image:repeating-linear-gradient(135deg,rgba(255,255,255,.35) 0 5px,transparent 5px 10px)}
.ba-x{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;text-align:center;font-size:11.5px;font-weight:800;color:var(--muted);margin-top:4px}
.dcard{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:0 6px 22px rgba(20,27,77,.06)}
.dcard h3{font-size:18px;font-weight:800;color:var(--navy);display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.dcard .k{font-size:11px;letter-spacing:1px;text-transform:uppercase;font-weight:800;color:var(--gold-d)}
.dcard p{font-size:13px;line-height:1.45;margin-top:6px}
/* barras em coluna (leitura de cima para baixo) */
.bcol{display:grid;grid-auto-flow:column;grid-template-columns:1fr 1fr;gap:8px 34px;margin-top:14px}
/* frentes no layout de tiles */
.ftiles{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}
.ftile{background:#fff;border:1px solid var(--line);border-radius:16px;padding:14px 18px;box-shadow:0 6px 22px rgba(20,27,77,.06);display:grid;grid-template-columns:auto 1fr;gap:4px 14px;align-items:start}
.ftile .ic{grid-row:span 3}
.ftile .v{font-size:30px;font-weight:800;color:var(--gold-d);line-height:1}
.ftile .v small{font-size:13px;color:var(--muted);font-weight:700}
.ftile .l{font-size:13px;line-height:1.4;color:var(--ink)}
.ftile .l b{color:var(--navy)}
.ftile .names{display:flex;flex-wrap:wrap;gap:3px}
.ftile.nov{border:2px solid var(--gold-l);background:linear-gradient(180deg,#FFFBF0,#fff)}
.lost{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:16px}
.lc{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px}
.lc.pv{background:repeating-linear-gradient(135deg,#FFFFFF 0 10px,#FFF9EC 10px 20px);border:2px dashed #F1D48A}
.lc .mt{font-size:12px;letter-spacing:1.2px;text-transform:uppercase;font-weight:800;color:var(--muted)}
.lc .big{font-size:40px;font-weight:800;color:var(--navy);line-height:1.1;margin-top:4px}
.lc.pv .big{color:var(--gold-d)}
.lc .big small{font-size:14px;color:var(--muted)}
.lc .ln{display:flex;justify-content:space-between;font-size:13px;border-top:1px solid var(--line);padding:6px 0;margin-top:2px}
.lc .ln b{color:var(--navy)}
.lc .tg{font-size:11.5px;color:var(--muted);margin-top:6px;line-height:1.35}
</style>''')
tail = molde[molde.index('<div class="dots">'):]
tail = tail.replace('Math.min(1,(t-t0)/dur)', 'Math.max(0,Math.min(1,(t-t0)/dur))')

MS = ['2026-08', '2026-09', '2026-10']
AB = {'2026-08': 'Ago', '2026-09': 'Set', '2026-10': 'Out*'}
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


def dt(s):
    return f'{s[8:10]}/{s[5:7]}/{s[2:4]}' if s else '–'


IC = {
    'trofeu': '<path d="M6 2h12v3h4v2c0 3-2.2 5.4-5.1 5.9A7 7 0 0 1 13 16.9V19h4v2H7v-2h4v-2.1a7 7 0 0 1-3.9-3.99C4.2 12.4 2 10 2 7V5h4V2zm-2 5c0 1.8 1.1 3.3 2.7 3.8A13 13 0 0 1 6 7H4zm16 0h-2c0 1.4-.2 2.7-.7 3.8C18.9 10.3 20 8.8 20 7z"/>',
    'sobe': '<path d="M3 17.5l6-6 4 4L20 8h-5V6h8v8h-2v-4.6l-8 8.6-4-4-4.6 4.5z"/>',
    'estrela': '<path d="M12 2l2.9 6.9 7.1.6-5.4 4.7 1.6 7-6.2-3.8-6.2 3.8 1.6-7L2 9.5l7.1-.6z"/>',
    'chama': '<path d="M12 2s5 4 5 9a5 5 0 0 1-10 0c0-1.5.5-2.9 1.2-4.1.4 1 1.1 1.9 1.8 2.3C10 6.6 11 4 12 2zm0 20a7 7 0 0 1-7-7h2a5 5 0 0 0 10 0h2a7 7 0 0 1-7 7z"/>',
    'alvo': '<path d="M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zm0 2a6 6 0 1 1 0 12 6 6 0 0 1 0-12zm0 3a3 3 0 1 0 0 6 3 3 0 0 0 0-6z"/>',
    'pessoas': '<path d="M9 5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7zm7 1a3 3 0 1 1 0 6 3 3 0 0 1 0-6zM2 19c0-3 3.1-5 7-5s7 2 7 5v1H2zm15.5 1v-1c0-1.6-.7-3-1.9-4 .5-.1 1-.2 1.4-.2 3 0 5.5 1.6 5.5 4.2v1z"/>',
    'lista': '<path d="M4 5h2v2H4zm4 0h12v2H8zM4 11h2v2H4zm4 0h12v2H8zm-4 6h2v2H4zm4 0h12v2H8z"/>',
    'repete': '<path d="M7 7h10v3l4-4-4-4v3H5v6h2zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2z"/>',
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
C = []
for c in D['consultores']:
    if c['situacao'] == 'AFASTAMENTO' or c['nome'].startswith('Lilia'):
        continue
    r = dict(c)
    ms = c['meses']
    at = [m for m in MS if ms[m]['ativo_no_mes']]
    s = lambda k, mm=MS: sum(ms[m][k] for m in mm)
    r.update(curto=curto(c['nome']), at=at,
             pc={m: ms[m]['pts_conta'] for m in MS}, pg={m: ms[m]['pts_get'] for m in MS},
             m0={m: ms[m]['pts_conta'] + ms[m]['pts_get'] for m in MS},
             m2={m: ms[m]['pts_conta_m2'] + ms[m]['pts_get_m2'] for m in MS})
    r['pct'] = sum(r['pc'].values()); r['pgt'] = sum(r['pg'].values())
    r['m0t'] = r['pct'] + r['pgt']; r['m2t'] = sum(r['m2'].values()); r['total'] = r['m0t'] + r['m2t']
    r['abertas'] = s('co_contas'); r['contas'] = s('co_contas_at')
    r['cred'] = s('co_gets'); r['gets'] = s('co_gets_at')
    r['sem_get'] = s('co_sem_get'); r['com_get'] = r['abertas'] - r['sem_get']
    r['m2gt'] = s('m2_get_total', MS[:2]); r['m2ga'] = s('m2_get_ativas', MS[:2])
    r['bateu'] = sum(1 for m in at if ms[m]['bateu'])
    r['dias'] = sum(ms[m]['dias'] or 0 for m in at)
    r['pdia'] = sum(r['m0'][m] for m in at) / r['dias'] if r['dias'] else 0
    r['conv'] = r['com_get'] / r['abertas'] if r['abertas'] else None
    r['atget'] = r['gets'] / r['cred'] if r['cred'] else None
    r['m2g'] = r['m2ga'] / r['m2gt'] if r['m2gt'] else None
    r['ind'] = sum(ms[m]['indicacoes'] for m in at)
    # indicações por mês cheio: ritmo por dia trabalhado x 21 dias úteis
    r['ind21'] = r['ind'] / r['dias'] * 21 if r['dias'] else 0
    r['ind_baixo'] = [m for m in at if ms[m]['dias'] and ms[m]['indicacoes'] < 8 * ms[m]['dias'] / 21 - 0.01]
    r['ppc'] = s('pts_conta') / s('n_conta_pont') if s('n_conta_pont') else 0
    r['ppg'] = s('pts_get') / s('n_get_pont') if s('n_get_pont') else 0
    C.append(r)
nC = len(C)

S = []
o = E['2026-10']
eq_m0 = {m: E[m]['pts_conta'] + E[m]['pts_get'] for m in MS}
eq_m2 = {m: E[m]['pts_conta_m2'] + E[m]['pts_get_m2'] for m in MS}
gat_eq = {m: sum(1 for r in C if r['meses'][m]['bateu']) for m in MS}
ativos_eq = {m: sum(1 for r in C if r['meses'][m]['ativo_no_mes']) for m in MS}

# 1 capa
S.append(f'''<section class="slide dark cover"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
<div class="content"><div class="kicker anim">{ic('trofeu', 'gold-circle', 26)}REUNIÃO MENSAL · AGOSTO A OUTUBRO 2026</div>
<h1 class="anim d1">O que está por trás de cada resultado</h1><div class="team-name anim d2">Equipe Natalia Barcelos</div>
<p class="tag anim d3">Coordenação Leandro Fidelis · Presencial. Primeiro o time como um todo, depois cada um na mesma tela — e o que fazer em novembro.</p>
<div class="hint anim d4">Outubro é uma prévia: o relatório final ainda não fechou. Use as setas ← → para navegar</div></div></section>''')


# 2 linha do tempo
def mini(tit, series, nota='', fmt=n, leg=None):
    mx = (max(max(v.values()) for _, _, v in series) or 1) * 1.12
    cols = ''
    for m in MS:
        bars = ''.join(f'<div class="bb {cl}{" pv" if m == MS[-1] else ""}" style="--h:{max(2, v[m] / mx * 100):.0f}%"><b>{fmt(v[m])}</b></div>' for _, cl, v in series)
        cols += f'<div class="gm">{bars}</div>'
    lg = ''.join(f'<span><i class="" style="background:var(--{"navy" if cl == "c1" else "gold" if cl == "c2" else "silver"})"></i>{lb}</span>' for lb, cl, _ in series) if len(series) > 1 else ''
    return f'''<div class="tlc anim"><h4>{tit}</h4><div class="lg">{lg}</div><div class="gr">{cols}</div>
<div class="xl">{''.join(f'<span>{AB[m]}</span>' for m in MS)}</div>{f'<div class="nt">{nota}</div>' if nota else ''}</div>'''


ind_eq = {m: E[m]['indicacoes'] for m in MS}
pc_ = lambda v: f'{v}%'
tl = ''.join([
    mini('Indicações no FVE', [('Indicações', 'c2', ind_eq)],
         f'Outubro: +{pct(ind_eq["2026-10"] - ind_eq["2026-09"], ind_eq["2026-09"])}% sobre setembro'),
    mini('Contas PJ: abertas e ativas até M1', [('Abertas', 'c3', {m: E[m]['co_contas'] for m in MS}), ('Ativas', 'c1', {m: E[m]['co_contas_at'] for m in MS})]),
    mini('Ativação de contas', [('% ativa até M1', 'c1', {m: pct(E[m]['co_contas_at'], E[m]['co_contas']) for m in MS})], 'Conta aberta no mês que ativou até o mês seguinte', pc_),
    mini('GETs: credenciadas e ativas até M1', [('Credenciadas', 'c3', {m: E[m]['co_gets'] for m in MS}), ('Ativas', 'c1', {m: E[m]['co_gets_at'] for m in MS})]),
    mini('Ativação de GET', [('% ativa até M1', 'c1', {m: pct(E[m]['co_gets_at'], E[m]['co_gets']) for m in MS})], 'GET credenciada no mês que ativou até o mês seguinte', pc_),
    mini('Pontos', [('M0/M1', 'c1', eq_m0), ('M2', 'c2', eq_m2)], 'M0/M1 e M2 lado a lado, sem somar', na),
])
S.append(light('Linha do tempo da equipe', 'Agosto, setembro e outubro · listrado: outubro é prévia, ainda recebe ativações',
               f'<div class="tl">{tl}</div>',
               f'Contas pela data de abertura e GETs pela data de credenciamento, contando como ativas as que ativaram até o mês seguinte. Pontos pelo mês da base. {gat_eq["2026-08"]} → {gat_eq["2026-09"]} → {gat_eq["2026-10"]} consultores bateram os dois gatilhos.'))


# 3-4 diagnóstico (contas / GET)
def top_set(vals, k=3):
    vs = sorted({v for v in vals if v is not None and v > 0}, reverse=True)[:k]
    return set(vs)


ordem = sorted(C, key=lambda r: -r['total'])


def gk(r, m):
    x = r['meses'][m]
    if not x['ativo_no_mes']:
        return '<span class="gk na">–</span>'
    return f'<span class="gk {"ok" if x["bateu"] else "no"}">{"✓" if x["bateu"] else "✗"}</span>'


def tabela(cols_def):
    # cols_def: (grupo, [(rótulo_mês, função(r)->valor, função texto, destacar?, classe extra)])
    th1 = '<th></th><th></th>' + ''.join(f'<th class="grp sep" colspan="{len(cs)}">{g}</th>' for g, cs in cols_def)
    th2 = '<th style="text-align:left">Consultor</th><th>Admissão</th>' + ''.join(
        ''.join(f'<th class="{"sep" if i == 0 else ""}">{lb}</th>' for i, (lb, *_) in enumerate(cs)) for g, cs in cols_def)
    tops = {}
    for g, cs in cols_def:
        for lb, fv, ft, dest, *_ in cs:
            if dest:
                tops[(g, lb)] = top_set([fv(r) for r in ordem])
    trs = ''
    for r in ordem:
        tds = f'<td class="nm">{esc(r["curto"])}{" ⚠️" if r["experiencia"] else ""}</td><td class="ad">{dt(r["admissao"])}</td>'
        for g, cs in cols_def:
            for i, (lb, fv, ft, dest, *ex) in enumerate(cs):
                v = fv(r)
                cl = ['sep'] if i == 0 else []
                if lb.startswith('Out'): cl.append('pv')
                if dest and v is not None and v in tops[(g, lb)]: cl.append('top')
                if ex and ex[0] and v is not None and ex[0](r, v): cl.append('low')
                tds += f'<td class="{" ".join(cl)}">{ft(r, v)}</td>'
        trs += f'<tr>{tds}</tr>'
    return f'<table class="dg anim d2"><thead><tr>{th1}</tr><tr>{th2}</tr></thead><tbody>{trs}</tbody></table>'


def mcell(k_a, k_b):
    return lambda r, v, m=None: v


def ab_at(m, ka, kb):
    return (AB[m], lambda r: r['meses'][m][kb] if r['meses'][m]['ativo_no_mes'] else None,
            lambda r, v: '–' if v is None else f'{r["meses"][m][ka]}<small>/{r["meses"][m][kb]}</small>', False)


def pts(m, key):
    return (AB[m], lambda r: r['meses'][m][key] if r['meses'][m]['ativo_no_mes'] else None,
            lambda r, v: '–' if v is None else na(v), True)


def ind_col(m):
    return (AB[m], lambda r: r['meses'][m]['indicacoes'] if r['meses'][m]['ativo_no_mes'] else None,
            lambda r, v: '–' if v is None else str(v), True, lambda r, v: m in r['ind_baixo'])


tab_c = tabela([
    ('Indicações', [ind_col(m) for m in MS]),
    ('Contas abertas / ativas', [ab_at(m, 'co_contas', 'co_contas_at') for m in MS]),
    ('Pontos de conta (M0/M1)', [pts(m, 'pts_conta') for m in MS]),
    ('Gatilho (conta + GET)', [(AB[m], lambda r, m=m: None, lambda r, v, m=m: gk(r, m), False) for m in MS]),
])
S.append(light('Diagnóstico do time · contas', 'Todos na mesma tela, na ordem da pontuação total · dourado: os três melhores de cada mês · vermelho: indicações abaixo do ritmo de 8 por mês',
               tab_c, 'Gatilho ✓ só quando bateu conta e GET no mesmo mês. Indicações: 8 por mês cheio, proporcional aos dias trabalhados (quem trabalhou 10 dias precisa de 4). Out* = prévia.', 'uni'))


def m2col():
    return ('Reativadas', lambda r: r['m2g'], lambda r, v: '–' if v is None else f'{r["m2ga"]}<small>/{r["m2gt"]}</small>', True, lambda r, v: v is not None and v < 0.7)


tab_g = tabela([
    ('GETs credenciadas / ativas', [ab_at(m, 'co_gets', 'co_gets_at') for m in MS]),
    ('Pontos de GET (M0/M1)', [pts(m, 'pts_get') for m in MS]),
    ('Contas com GET', [('Trimestre', lambda r: r['conv'], lambda r, v: '–' if v is None else f'{round(v * 100)}%', True, lambda r, v: v < 0.7)]),
    ('GET M2 (ago e set)', [m2col()]),
    ('Pontos M2', [pts(m, 'pts_get_m2') if False else (AB[m], (lambda r, m=m: r['m2'][m] if r['meses'][m]['ativo_no_mes'] else None), (lambda r, v: '–' if v is None else na(v)), True) for m in MS]),
])
S.append(light('Diagnóstico do time · GET e M2', 'Mesma ordem da tela anterior · dourado: os três melhores · vermelho: contas com GET abaixo de 70% ou reativação de GET M2 abaixo de 70%',
               tab_g, 'GET M2 olha agosto e setembro (outubro ainda em aberto); quem entrou depois de julho ainda não tem GET M2. Out* = prévia.', 'uni'))

# 5 rankings em coluna
RK = [('Pontos de conta PJ', 'M0/M1 de agosto a outubro · entre parênteses, contas abertas', lambda r: r['pct'], lambda r: f'({r["abertas"]} abertas)'),
      ('Pontos de GET', 'M0/M1 de agosto a outubro · entre parênteses, GETs credenciadas', lambda r: r['pgt'], lambda r: f'({r["cred"]} cred.)'),
      ('Pontuação total', 'M0/M1 + M2 de agosto a outubro', lambda r: r['total'], lambda r: f'(M2 {na(r["m2t"])})')]
top5 = {}
for _, _, f, _ in RK:
    for r in sorted(C, key=lambda r: -f(r))[:5]:
        top5[r['curto']] = top5.get(r['curto'], 0) + 1
cols = ''
for tit, sub, f, extra in RK:
    lst = sorted(C, key=lambda r: (-f(r), r['curto']))
    it = ''
    for i, r in enumerate(lst):
        star = '<span class="st">★</span>' if top5.get(r['curto'], 0) >= 2 and i < 5 else ''
        it += f'<div class="rki anim{" t3" if i < 3 else ""}" style="--i:{i}"><span class="ps">{i + 1}º</span><span class="nmr">{esc(r["curto"])}{star} <small>{extra(r)}</small></span><span class="vl">{na(f(r))}</span></div>'
    cols += f'<div class="rk"><h3>{tit}<small>{sub}</small></h3><div class="rkl">{it}</div></div>'
multi = [k for k, v in top5.items() if v >= 2]
S.append(light('Rankings do trimestre', 'Ordenados por pontos, não por quantidade · ★ aparece no top 5 de mais de um ranking',
               f'<div class="rk3">{cols}</div>',
               f'{", ".join(multi)} {"estão" if len(multi) > 1 else "está"} no top 5 de mais de um ranking. Outubro é prévia.'))

# 6 destaques
velhos = [r for r in C if r['meses']['2026-08']['ativo_no_mes'] and r['meses']['2026-07' if False else '2026-08']['mes_casa'] and r['meses']['2026-08']['mes_casa'] > 1]
evo = sorted(velhos, key=lambda r: -(r['m0']['2026-10'] - r['m0']['2026-08']))
ev1 = evo[0]
entr = sorted([r for r in C if r['admissao'] and r['admissao'] >= '2026-08-01'], key=lambda r: r['admissao'])
best_entr = max(entr, key=lambda r: r['m0t'])


def ba(r):
    mx = max(r['m0'].values()) or 1
    bars = ''.join(f'<div class="gm"><div class="bb{" lst" if m == MS[-1] else ""}{" pv" if m == MS[-1] else ""}" style="--h:{max(3, r["m0"][m] / mx * 100):.0f}%"><b>{na(r["m0"][m])}</b></div></div>' for m in MS)
    return f'<div class="ba">{bars}</div><div class="ba-x">{"".join(f"<span>{AB[m]}</span>" for m in MS)}</div>'


a, z = ev1['meses']['2026-08'], ev1['meses']['2026-10']
de1 = f'''<div class="dcard anim d2"><div class="k">Maior evolução</div><h3>{esc(ev1["curto"])}<span class="mv up">▲ {pct(ev1["m0"]["2026-10"] - ev1["m0"]["2026-08"], ev1["m0"]["2026-08"])}%</span></h3>
<p>Pontos M0/M1 de {na(ev1["m0"]["2026-08"])} em agosto para {na(ev1["m0"]["2026-10"])} em outubro. Indicações {a["indicacoes"]} → {z["indicacoes"]} · contas ativas {a["co_contas_at"]} → {z["co_contas_at"]} · GETs ativas {a["co_gets_at"]} → {z["co_gets_at"]}.</p>{ba(ev1)}</div>'''
outros = [x for x in entr if x is not best_entr]
de2 = f'''<div class="dcard anim d3"><div class="k">Destaque entre quem entrou</div><h3>{esc(best_entr["curto"])}<span class="pill nv">admissão {dt(best_entr["admissao"])}</span></h3>
<p>No terceiro mês de casa fez {na(best_entr["m0"]["2026-10"])} pontos M0/M1 e bateu os dois gatilhos em {best_entr["bateu"]} de {len(best_entr["at"])} meses. {" · ".join(f'{esc(x["curto"])} (desde {dt(x["admissao"])}): {x["bateu"]} de {len(x["at"])} no gatilho' for x in outros)}.</p>{ba(best_entr)}</div>'''
S.append(light('Destaques do trimestre', 'Evolução entre quem já estava na casa em agosto · entrantes avaliados à parte, sem comparar com quem partiu do zero',
               f'<div class="two">{de1}{de2}</div>', 'Pontos M0/M1 por mês · outubro listrado: prévia.'))

# 7 conversão conta → GET
def barras_col(lista, val, txt, sub, lead_ok):
    h = ''
    for i, r in enumerate(lista):
        v = val(r)
        h += f'<div class="bar-row anim" style="--i:{i};grid-template-columns:150px 1fr 52px;gap:12px"><div class="bar-label">{esc(r["curto"])}<div class="bar-sublabel">{sub(r)}</div></div><div class="bar-track" style="height:20px"><div class="bar-fill{" lead" if lead_ok(v) else ""}" style="--w:{max(2, min(100, v * 100)):.0f}%"></div></div><div class="bar-val">{txt(v)}</div></div>'
    rows = (len(lista) + 1) // 2
    return f'<div class="bars bcol" style="grid-template-rows:repeat({rows},auto)">{h}</div>'


sem_m = {m: E[m]['co_sem_get'] for m in MS}
lst = sorted([r for r in C if r['abertas']], key=lambda r: -r['conv'])
S.append(light('Conversão de conta em GET', f'Contas abertas de agosto a outubro que têm GET credenciada · dourado: 70% ou mais',
               f'''<div class="banner anim d1"><div class="lock">🎯</div><div class="bn">{sum(sem_m.values())} contas</div><div class="bt">abertas <b>sem GET</b>: {sem_m["2026-08"]} em agosto, {sem_m["2026-09"]} em setembro e {sem_m["2026-10"]} em outubro (prévia). No mesmo período a equipe credenciou {E["2026-08"]["co_gets"]}, {E["2026-09"]["co_gets"]} e {E["2026-10"]["co_gets"]} GETs. {D["pendentes"]["total"]} contas estão hoje na lista de pendentes de credenciamento.</div></div>''' +
               barras_col(lst, lambda r: r['conv'], lambda v: f'{round(v * 100)}%', lambda r: f'{r["com_get"]} de {r["abertas"]} contas · {r["sem_get"]} sem GET', lambda v: v >= 0.7)))

# 8 reativação M2
pts_por_m2g = sum(E[m]['pts_get_m2'] for m in MS[:2]) / max(1, sum(E[m]['m2_get_ativas'] for m in MS[:2]))
lst = sorted([r for r in C if r['m2gt']], key=lambda r: -r['m2g'])
m2p = sum(E[m]['n_get_m2_perd'] for m in MS[:2])
S.append(light('Reativação do GET M2', 'GETs que voltaram como M2 em agosto e setembro e foram reativadas · dourado: 70% ou mais',
               f'''<div class="banner anim d1"><div class="lock">🔁</div><div class="bn">{m2p} GETs M2</div><div class="bt">não reativaram em agosto e setembro. Cada GET M2 reativada rendeu em média <b>{n(pts_por_m2g, 1)} pontos</b>. O cliente já tem a máquina: é contato com a base, não cliente novo.</div></div>''' +
               barras_col(lst, lambda r: r['m2g'], lambda v: f'{round(v * 100)}%', lambda r: f'{r["m2ga"]} de {r["m2gt"]} reativadas', lambda v: v >= 0.7),
               f'{", ".join(r["curto"].split()[0] for r in C if r["m2g"] is None)} ainda não {"têm" if sum(1 for r in C if r["m2g"] is None) > 1 else "tem"} GET M2: entraram depois de julho.'))

# 9 produtividade
lst = sorted([r for r in C if r['dias']], key=lambda r: -r['pdia'])
mxp = max(r['pdia'] for r in lst)
h = ''
for i, r in enumerate(lst):
    h += f'<div class="bar-row anim" style="--i:{i};grid-template-columns:150px 1fr 52px;gap:12px"><div class="bar-label">{i + 1}º {esc(r["curto"])}<div class="bar-sublabel">{n(r["ppc"], 1)} pts/conta · {n(r["ppg"], 1)} pts/GET · {pct(r["gets"], r["cred"])}% GET ativa</div></div><div class="bar-track" style="height:20px"><div class="bar-fill{" lead" if i < 3 else ""}" style="--w:{r["pdia"] / mxp * 100:.0f}%"></div></div><div class="bar-val">{n(r["pdia"], 2)}</div></div>'
S.append(light('O que está impactando a produtividade', 'Pontos M0/M1 por dia trabalhado, de agosto a outubro (outubro parcial) · leitura de cima para baixo, coluna da esquerda e depois a da direita',
               f'<div class="bars bcol" style="grid-template-rows:repeat({(len(lst) + 1) // 2},auto)">{h}</div>',
               'Volume parecido, resultado diferente: o que separa é o perfil do cliente (B1 e empresa com mais de 1 ano pontuam mais) e a GET que ativa. Teto: 4 pts por conta e 6 por GET.'))

# 10 indicações paradas
par = sorted([r for r in C if sum(r['meses'][m]['etapa_cliente'] + r['meses'][m]['abertura_web'] for m in MS)],
             key=lambda r: -sum(r['meses'][m]['etapa_cliente'] + r['meses'][m]['abertura_web'] for m in MS))
ec = {m: E[m]['etapa_cliente'] for m in MS}; aw = {m: E[m]['abertura_web'] for m in MS}
chips = ''.join(f'<div class="chip-card anim" style="--i:{i};padding:6px 10px"><div class="chip-main"><div class="chip-name">{esc(r["curto"])}</div><div class="chip-sub">' +
                ' · '.join(f'{AB[m].rstrip("*")}: {r["meses"][m]["etapa_cliente"]} cliente / {r["meses"][m]["abertura_web"]} web' for m in MS if r['meses'][m]['etapa_cliente'] + r['meses'][m]['abertura_web']) +
                f'</div></div><div class="chip-val">{sum(r["meses"][m]["etapa_cliente"] + r["meses"][m]["abertura_web"] for m in MS)}</div></div>' for i, r in enumerate(par))
tot_par = sum(ec.values()) + sum(aw.values())
S.append(light('Indicações paradas no meio do caminho', 'Status atual no FVE das indicações de agosto a outubro · etapa cliente e em abertura web',
               f'''<div class="two" style="grid-template-columns:.9fr 1.1fr;align-items:start">
<div>{mini("Indicações paradas por mês", [("Etapa cliente", "c2", ec), ("Abertura web", "c1", aw)])}
<div class="bul anim d3" style="margin-top:12px;font-size:13.5px;line-height:1.45"><b style="color:var(--navy)">{tot_par} indicações</b> pararam com o cliente. O link vale 30 dias: as de outubro ainda dá para recuperar com uma ligação; as de agosto e setembro precisam de nova indicação.</div></div>
<div class="chips" style="margin-top:0;display:grid;grid-template-columns:1fr 1fr;gap:6px">{chips}</div></div>'''))

# 11 pontos perdidos por mês
cards = ''
for m in MS:
    e = E[m]
    pv = m == MS[-1]
    if pv:
        tot = o['opp_conta'] + o['opp_conta_m2'] + o['opp_get'] + o['opp_get_m2']
        cards += f'''<div class="lc anim pv"><div class="mt">Outubro · prévia</div>
<div class="big">{na(tot)} <small>pts em aberto</small></div>
<div class="ln"><span>Contas ainda sem ativação</span><b>{na(o["opp_conta"] + o["opp_conta_m2"])} pts</b></div>
<div class="ln"><span>GETs ainda sem ativação</span><b>{na(o["opp_get"])} pts</b></div>
<div class="ln"><span>GETs M2 ainda sem reativação</span><b>{na(o["opp_get_m2"])} pts</b></div>
<div class="tg">Oportunidade de pontos que o sistema ainda mostra para outubro. Só vira "perdido" com o relatório final: o que ativar até o fechamento ainda entra.</div></div>'''
        continue
    tot = e['perd_conta'] + e['perd_get'] + e['perd_get_m2']
    cards += f'''<div class="lc anim"><div class="mt">{ {"2026-08": "Agosto · fechado", "2026-09": "Setembro · fechado"}[m]}</div>
<div class="big">{na(tot)} <small>pts</small></div>
<div class="ln"><span>Contas abertas que não ativaram</span><b>{e["co_contas_perd"]} · {na(e["perd_conta"])} pts</b></div>
<div class="ln"><span>GETs credenciadas que não ativaram</span><b>{e["co_gets_perd"]} · {na(e["perd_get"])} pts</b></div>
<div class="ln"><span>GETs M2 sem reativação</span><b>{e["n_get_m2_perd"]} · {na(e["perd_get_m2"])} pts</b></div>
<div class="tg">Mês fechado: são pontos que não entram mais.</div></div>'''
S.append(light('Pontos perdidos por falta de ativação', 'Contas e GETs pela coorte de abertura e credenciamento (ativou até M1) · GET M2 pelo mês da base',
               f'<div class="lost">{cards}</div>',
               'Agosto e setembro: valor estimado de cada item pela mediana de pontos dos itens ativos do mesmo produto, segmento e tempo de constituição. Contas derivadas, antigas encerradas e sem rastro não entram: não pagam por regra, não por falta de ativação. Outubro: número do próprio sistema, ainda em aberto.'))

# 12 frentes e prioridades (layout dos tiles)
F_M2 = [r for r in C if r['m2g'] is not None and r['m2g'] < 0.7]
F_IND = [r for r in C if r['ind21'] < 8]
F_GET = sorted([r for r in C if r['conv'] is not None and r['conv'] < 0.7], key=lambda r: r['conv'])
NOV = [r for r in C if r['at'] and r['bateu'] == 0]
pill = lambda r, extra='': f'<span class="pill nv">{esc(r["curto"])}{extra}</span>'
tiles = [
    ('repete', 'gold-circle', f'{len(F_M2)} <small>de {nC}</small>', f'<b>Reativar o GET M2.</b> Reativação abaixo de 70% em agosto e setembro ({sum(1 for r in C if r["m2g"] is None)} ainda sem GET M2). Ação: ligar para a base que vira M2 no mês até o dia 20.',
     ''.join(pill(r, f' {round(r["m2g"] * 100)}%') for r in sorted(F_M2, key=lambda r: r['m2g'])), ''),
    ('sobe', 'gold-circle', f'{len(F_IND)} <small>de {nC}</small>', f'<b>Mais indicações.</b> Ritmo abaixo de 8 por mês cheio (indicações ÷ dias trabalhados × 21). Ação: 2 indicações por dia útil na primeira quinzena.',
     ''.join(pill(r, f' {n(r["ind21"], 1)}') for r in sorted(F_IND, key=lambda r: r['ind21'])), ''),
    ('alvo', 'navy-circle', f'{len(F_GET)} <small>de {nC}</small>', f'<b>Toda conta sai com GET.</b> Menos de 70% das contas com GET credenciada. Ação: oferecer GET em toda visita e acompanhar a primeira venda.',
     ''.join(pill(r, f' {round(r["conv"] * 100)}%') for r in F_GET), ''),
    ('chama', 'navy-circle', f'{len(NOV)}', f'<b>Prioridade de novembro: bater conta e GET no mesmo mês.</b> {"Não bateu" if len(NOV) == 1 else "Não bateram"} os dois gatilhos juntos em nenhum dos meses analisados — acompanhamento semanal com a Natalia.',
     ''.join(pill(r) for r in NOV), ' nov'),
]
t = ''.join(f'<div class="ftile anim{x}" style="--i:{i}"><div class="ic {cor}"><svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">{IC[icn]}</svg></div><div class="v">{v}</div><div class="l">{l}</div><div class="names">{nm}</div></div>' for i, (icn, cor, v, l, nm, x) in enumerate(tiles))
S.append(light('Frentes do time e prioridades de novembro', 'Cada frente com os nomes e o número que a justifica · um nome pode estar em mais de uma',
               f'<div class="ftiles">{t}</div>', 'Sugestões para a Natalia validar com o time: as metas de ação podem ser ajustadas na reunião.'))

# 13 fechamento
S.append(f'''<section class="slide dark cover"><div class="orb o1"></div><div class="orb o2"></div><div class="orb o3"></div>
<div class="content"><div class="kicker anim">{ic('chama', 'gold-circle', 26)}NOVEMBRO 2026</div><h1 class="anim d1">O que construímos hoje é o resultado de amanhã</h1>
<div class="person-stats anim d2"><div class="pstat"><div class="v">{ind_eq["2026-10"]}</div><div class="l">indicações em outubro, o maior volume do trimestre</div></div>
<div class="pstat"><div class="v">{gat_eq["2026-10"]} de {ativos_eq["2026-10"]}</div><div class="l">consultores bateram conta e GET em outubro (prévia)</div></div>
<div class="pstat"><div class="v">{pct(E["2026-10"]["co_contas"] - E["2026-10"]["co_sem_get"], E["2026-10"]["co_contas"])}%</div><div class="l">das contas de outubro já saíram com GET</div></div></div>
<p class="tag anim d3">Outubro mostrou do que esta equipe é capaz. Novembro é para repetir — e transformar em ponto tudo o que já está na nossa mão.</p></div></section>''')

ESQ = f'<div class="esq">OUTUBRO É PRÉVIA · base de {BASE_DT} · relatório final ainda não fechou</div>'
body = '<body><div class="pbar"></div>' + ESQ + '<div class="deck">\n' + '\n'.join(S) + '\n</div>\n<button class="navbtn prev" aria-label="Anterior">&#8592;</button><button class="navbtn next" aria-label="Próximo">&#8594;</button>\n'
open(SAIDA, 'w', encoding='utf-8').write(head + body + tail)
print('slides', len(S), '| consultores', nC)
print('M2', [r['curto'] for r in F_M2]); print('IND', [(r['curto'], round(r['ind21'], 1)) for r in F_IND])
print('GET', [(r['curto'], round(r['conv'] * 100)) for r in F_GET]); print('NOV', [r['curto'] for r in NOV])
print('evo', [(r['curto'], r['m0']['2026-08'], r['m0']['2026-10']) for r in evo[:4]], 'entr', best_entr['curto'], 'top5 multi', multi)
print('gat', gat_eq, ativos_eq)
