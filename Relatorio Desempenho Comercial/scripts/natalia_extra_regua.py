import sys, runpy

# Reaproveita os dados e o visual da v5 e gera, à parte, o slide "Onde a maioria se encaixa" para a Natalia.
DADOS, MOLDE, V5, SAIDA = sys.argv[1:5]
sys.argv = ['natalia_build5.py', DADOS, MOLDE, V5] + sys.argv[5:6]  # 6º argumento opcional: data da base
G = runpy.run_path(__file__.replace('natalia_extra_regua.py', 'natalia_build5.py'))
C, nC, n, pct, esc, light, head, tail = (G[k] for k in ['C', 'nC', 'n', 'pct', 'esc', 'light', 'head', 'tail'])

gat_c = lambda r: sum(1 for m in r['at'] if r['meses'][m]['pts_conta'] < r['meses'][m]['gat_conta'])
gat_g = lambda r: sum(1 for m in r['at'] if r['meses'][m]['pts_get'] < r['meses'][m]['gat_get'])
REG = [
    ('Ativação de contas', '80% ou mais até o mês seguinte', lambda r: r['contas'] / r['abertas'] if r['abertas'] else None, lambda v: v >= 0.8, lambda v: f'{round(v * 100)}%'),
    ('Contas com GET', '70% ou mais', lambda r: r['conv'], lambda v: v >= 0.7, lambda v: f'{round(v * 100)}%'),
    ('Ativação de GET', '80% ou mais até o mês seguinte', lambda r: r['atget'], lambda v: v >= 0.8, lambda v: f'{round(v * 100)}%'),
    ('Reativação de GET M2', '70% ou mais (agosto e setembro)', lambda r: r['m2g'], lambda v: v >= 0.7, lambda v: f'{round(v * 100)}%'),
    ('Indicações por mês', '8 por mês cheio, proporcional aos dias', lambda r: r['ind21'], lambda v: v >= 8, lambda v: n(v, 1)),
    ('Gatilho de conta', 'bateu em todos os meses', lambda r: gat_c(r) if r['at'] else None, lambda v: v == 0, lambda v: f'faltou {v}'),
    ('Gatilho de GET', 'bateu em todos os meses', lambda r: gat_g(r) if r['at'] else None, lambda v: v == 0, lambda v: f'faltou {v}'),
]
linhas = []
for lb, regra, g, ok, fm in REG:
    fora = sorted([r for r in C if g(r) is not None and not ok(g(r))], key=lambda r: g(r))
    sem = [r for r in C if g(r) is None]
    linhas.append((len(fora), lb, regra, fora, sem, g, fm))
linhas.sort(key=lambda x: -x[0])

bars = ''
for i, (q, lb, regra, fora, sem, g, fm) in enumerate(linhas):
    nomes = ''.join(f'<span class="pill nv">{esc(r["curto"])} · {fm(g(r))}</span>' for r in fora)
    obs = f'<div class="ob">{len(sem)} ainda sem dado: {", ".join(r["curto"].split()[0] for r in sem)}</div>' if sem else ''
    bars += f'''<div class="rg anim" style="--i:{i}"><div class="rl"><b>{lb}</b><small>régua: {regra}</small></div>
<div><div class="bar-track" style="height:18px"><div class="bar-fill{" lead" if i < 3 else ""}" style="--w:{q / nC * 100:.0f}%"></div></div><div class="nm">{nomes}</div>{obs}</div>
<div class="rv">{q}<small> de {nC}</small></div></div>'''

css = '''<style>.rg{display:grid;grid-template-columns:230px 1fr 70px;gap:14px;align-items:start;padding:4px 0;border-top:1px solid var(--line)}
.rl b{display:block;font-size:14px;color:var(--navy)}.rl small{font-size:11px;color:var(--muted)}
.rg .nm{display:flex;flex-wrap:wrap;gap:3px;margin-top:5px}.rg .ob{font-size:10.5px;color:var(--muted);margin-top:3px}
.rv{font-size:22px;font-weight:800;color:var(--navy);text-align:right}.rv small{font-size:12px;color:var(--muted)}
.como{background:#fff;border:1px solid var(--line);border-radius:12px;padding:8px 14px;font-size:12.5px;line-height:1.4;margin-top:8px}.como b{color:var(--navy)}</style>'''
slide = light('Onde a maioria se encaixa', 'Material de apoio para a Natalia · quantos consultores estão abaixo da régua em cada indicador, e quem são',
              '<div class="como anim d1"><b>Como ler:</b> cada linha é um indicador. A barra mostra quantos dos 15 consultores estão abaixo da régua; embaixo, os nomes com o número de cada um. '
              'Os três indicadores com mais gente (em dourado) são os que valem uma ação para o time inteiro, e não conversas individuais.</div>'
              f'<div style="margin-top:4px">{bars}</div>',
              'Agosto a outubro; outubro é prévia. Contas pela data de abertura e GETs pela de credenciamento, ativas até o mês seguinte. Régua proposta para esta análise.')
ESQ = '<div class="esq">USO INTERNO · NATALIA · outubro é prévia</div>'
h = head.replace('<title>Equipe Natalia Ago–Out</title>', '<title>Natalia · Onde a maioria se encaixa</title>').replace('</head>', css + '</head>')
open(SAIDA, 'w', encoding='utf-8').write(h + '<body><div class="pbar"></div>' + ESQ + '<div class="deck">\n' + slide + '\n</div>\n<button class="navbtn prev" aria-label="Anterior">&#8592;</button><button class="navbtn next" aria-label="Próximo">&#8594;</button>\n' + tail)
for q, lb, *_ in linhas:
    print(q, lb)
