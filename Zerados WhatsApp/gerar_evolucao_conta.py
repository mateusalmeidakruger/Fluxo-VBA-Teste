"""Evolução de CONTA ABERTA (sexta x hoje) por coordenador, para WhatsApp: imagem no estilo do cartão v2 e
resumo de dados (resumo_conta_<coord>.txt) para escrever o texto. Nunca mostra contas negadas.

Junta as fotos do zerados_evolucao.py (sem conta na sexta e hoje) com o retrato do v2 da base do dia
(selo Conta Aberta e o que cada consultor tem andando: abertura web, pendência AK, banco).
Saída: saida\\<data>\\evolucao\\Conta_<Coordenador>.png e resumo_conta_<Coordenador>.txt

Uso: python -B gerar_evolucao_conta.py [pasta_saida]
"""
import html
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import gerar_zerados_whatsapp as G      # noqa: E402  (base, coordenações, CSS, png; só leitura)
import gerar_zerados_whatsapp_v2 as V   # noqa: E402  (análise pessoa a pessoa)
import gerar_evolucao_whatsapp as E     # noqa: E402  (fotos sexta x hoje, helpers)

PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / 'saida' / date.today().isoformat()
SAIDA = PASTA / 'evolucao'


def andando(p):
    partes = [(p['web'], 'abertura web'), (p['ak'], 'pendência AK'), (p['banco'], 'no banco')]
    return ', '.join(f'{n} {t}' for n, t in partes if n)


def card(coord, g, a):
    vet, nov = g[~g['exp']], g[g['exp']]
    sc_s, sc_h = E.fila(vet, 'Contas abertas')
    ns_s, ns_h = E.fila(nov, 'Contas abertas')
    n_selo = sum(s['selo_ok'] for s in a['sups'] if s['selo_base'])
    n_base = sum(1 for s in a['sups'] if s['selo_base'])
    pessoas = {str(p['matricula']): p for p in a['pessoas']}
    titulo = 'Remoto' if 'MARIANA' in coord.upper() else 'Coordenação ' + E.curto(coord)
    kh = (f"<div class='kpi{' bom' if sc_h < sc_s else ''}'><div class='rot'>Sem conta aberta</div>"
          f"<div class='val'>{sc_s}<span class='seta'>→</span>{sc_h}</div>"
          f"<div class='det{' bom' if sc_h < sc_s else ''}'>{E.plural(sc_s - sc_h, 'abriu a 1ª conta', 'abriram a 1ª conta')}</div></div>")
    sem_hoje = vet[vet['Contas abertas'] == 0]
    com_pipe = sum(1 for m in sem_hoje['Matricula'].astype(str) if m in pessoas and V.tem_pipeline(pessoas[m]))
    kh += (f"<div class='kpi'><div class='rot'>Sem conta com cliente andando</div><div class='val'>{com_pipe}</div>"
           f"<div class='det'>de {sc_h} sem conta hoje</div></div>")
    kh += (f"<div class='kpi{' bom' if n_selo else ''}'><div class='rot'>Selo Conta Aberta</div>"
           f"<div class='val'>{n_selo} de {n_base}</div><div class='det'>supervisores com o selo</div></div>")
    kh += (f"<div class='kpi'><div class='rot'>Novatos sem conta</div>"
           f"<div class='val'>{ns_s}<span class='seta'>→</span>{ns_h}</div>"
           f"<div class='det'>{E.plural(ns_s - ns_h, 'abriu a 1ª conta', 'abriram a 1ª conta')}</div></div>")
    por_sup = {s['nome_completo']: s for s in a['sups']}
    linhas = ''
    for sup, s in sorted(g.groupby('Supervisor'), key=lambda x: -E.fila(x[1][~x[1]['exp']], 'Contas abertas')[1]):
        v, n = s[~s['exp']], s[s['exp']]
        a2, h2 = E.fila(v, 'Contas abertas')
        sv = por_sup.get(sup)
        if sv is None or not sv['selo_base']:
            selo = 'fora do selo'
        elif sv['selo_ok']:
            selo = "<span class='ok'>conquistado</span>"
        else:
            selo = f"{sv['selo_falta']} de {sv['selo_base']}"
        pipe = sum(1 for m in v[v['Contas abertas'] == 0]['Matricula'].astype(str)
                   if m in pessoas and V.tem_pipeline(pessoas[m]))
        linhas += (f"<tr><td class='n'>{html.escape(E.curto(sup))}</td><td>{len(v)}</td><td>{E.seta(a2, h2)}</td>"
                   f"<td>{pipe}</td><td>{selo}</td><td>{int((n['Contas abertas'] == 0).sum())} de {len(n)}</td></tr>")
    linhas += (f"<tr class='tot'><td>Total</td><td>{len(vet)}</td><td>{E.seta(sc_s, sc_h)}</td><td>{com_pipe}</td>"
               f"<td>{n_selo} com selo</td><td>{int((nov['Contas abertas'] == 0).sum())} de {len(nov)}</td></tr>")
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{G.CSS}{E.CSS_EXTRA}
.eyebrow.verde{{font-size:28px;color:#006300;font-weight:700;letter-spacing:.05em}}</style></head><body>
<div class='card'>
  <div class='eyebrow verde'>Conta aberta · evolução desde sexta · Novembro 2026</div>
  <h1>{html.escape(titulo)}</h1>
  <div class='sub'>Sexta (FVE de 06/11) x hoje (FVE de 09/11) · prazo do selo: hoje, 09/11</div>
  <div class='kpis'>{kh}</div>
  <h2>Por supervisor</h2>
  <table><thead>
  <tr><th></th><th></th><th class='grp'>Sexta → hoje</th><th class='grp' colspan='2'>Hoje</th><th class='grp'>Novatos</th></tr>
  <tr><th>Supervisor</th><th>Equipe</th><th>Sem conta<br>aberta</th><th>Com cliente<br>andando</th>
  <th>Faltam p/<br>selo</th><th>Sem conta<br>hoje</th></tr></thead><tbody>{linhas}</tbody></table>
  <div class='rodape'>Sem conta aberta: nenhuma conta aberta no mês (equipe sem novatos). Com cliente andando: sem conta,
  mas com indicação em abertura web, pendência AK ou no banco. Selo Conta Aberta: todo consultor ativo (experiência e
  férias não contam) com ao menos 1 conta aberta até o 5º dia útil. Admitidos hoje não entram na comparação.</div>
</div></body></html>"""


def resumo(coord, g, a):
    pessoas = {str(p['matricula']): p for p in a['pessoas']}
    vet = g[~g['exp'] & ~g['novo']]
    nov = g[g['exp'] & ~g['novo']]
    L = [f'# {coord}']
    ab = vet[(vet['Contas abertas_s'] == 0) & (vet['Contas abertas'] > 0)]
    L.append('ABRIRAM 1ª CONTA: ' + E.nomes(ab))
    cont = vet[(vet['Contas abertas_s'] == 0) & (vet['Contas abertas'] == 0)]
    L.append(f'CONTINUAM SEM CONTA ({len(cont)}):')
    for sup, x in cont.groupby('Supervisor'):
        itens = []
        for r in x.itertuples():
            p = pessoas.get(str(r.Matricula))
            st = andando(p) if p else ''
            itens.append(f"{E.primeiro(r.Consultor)} [{r.Indicacoes} ind{'; ' + st if st else ''}{'; ' + r.Situacao.lower() if 'RIAS' in r.Situacao else ''}]")
        L.append(f'  {E.curto(sup)} ({len(x)}/{len(vet[vet["Supervisor"] == sup])}): ' + ', '.join(itens))
    L.append('SELO:')
    for s in a['sups']:
        if not s['selo_base']:
            L.append(f"  {s['nome']}: fora do selo")
            continue
        falt = V.faltantes(s)
        L.append(f"  {s['nome']}: {'CONQUISTADO' if s['selo_ok'] else f'faltam {s['selo_falta']} de {s['selo_base']}'}"
                 + ('' if s['selo_ok'] else ' -> ' + ', '.join(f"{p['apelido']} ({andando(p) or 'nada andando'}; {p['indicacoes']} ind)" for p in falt)))
    ns = nov[nov['Contas abertas'] == 0]
    L.append(f"NOVATOS sem conta: sexta {int((nov['Contas abertas_s'] == 0).sum())} -> hoje {len(ns)}; abriram: "
             + E.nomes(nov[(nov['Contas abertas_s'] == 0) & (nov['Contas abertas'] > 0)]))
    L.append('  novatos sem conta com cliente andando: ' + ', '.join(
        f"{E.primeiro(r.Consultor)} ({andando(pessoas[str(r.Matricula)])}; {E.curto(r.Supervisor).split()[0]})"
        for r in ns.itertuples() if str(r.Matricula) in pessoas and V.tem_pipeline(pessoas[str(r.Matricula)])))
    L.append('  novatos que indicam e não têm conta: ' + ', '.join(
        f"{E.primeiro(r.Consultor)} {r.Indicacoes} ind ({E.curto(r.Supervisor).split()[0]})"
        for r in ns[ns['Indicacoes'] > 0].itertuples()))
    return '\n'.join(L) + '\n'


def main():
    prod, usr, fa, fj, ano, mes, _ = G.carrega_base()
    analises = {c: V.analisa_coordenacao(c, p, eqs, prod, usr, fa, fj, ano, mes)
                for c, p, eqs in G.monta_coordenacoes(prod, usr, fa, fj, ano, mes)}
    SAIDA.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for coord, g in E.t.groupby('Coordenador'):
            a = analises.get(coord)
            if a is None:
                print('sem análise v2:', coord)
                continue
            nome = E.curto(coord).replace(' ', '_')
            G.salva_png(card(coord, g, a), str(SAIDA / f'Conta_{nome}.png'), browser)
            (SAIDA / f'resumo_conta_{nome}.txt').write_text(resumo(coord, g, a), encoding='utf-8')
            print('OK', coord)
        browser.close()
    print(SAIDA)


if __name__ == '__main__':
    main()
