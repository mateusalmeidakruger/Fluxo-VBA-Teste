"""Cartão único por coordenador: evolução dos zerados de indicação + sem conta aberta (sexta x hoje), com selo e
clientes andando. Junta o gerar_evolucao_whatsapp (indicação) e o gerar_evolucao_conta (conta aberta).
Nunca mostra contas negadas.

Saída: saida\\<data>\\evolucao\\Zerados_<Coordenador>.png

Uso: python -B gerar_evolucao_unico.py [pasta_saida]
"""
import html
import sys
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import gerar_zerados_whatsapp as G      # noqa: E402
import gerar_zerados_whatsapp_v2 as V   # noqa: E402
import gerar_evolucao_whatsapp as E     # noqa: E402
import gerar_evolucao_conta as C        # noqa: E402

CSS_UNICO = """
.kpis{grid-template-columns:repeat(4,1fr)}
.secao{font-size:19px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin:4px 0 -18px}
.secao.ind{color:#1c5cab}.secao.cta{color:#006300}
th.grp.ind{color:#1c5cab}th.grp.cta{color:#006300}
table{font-size:21px}
"""


def kpi(rot, antes, hoje, det, bom):
    val = f"{antes}<span class='seta'>→</span>{hoje}" if antes is not None else f'{hoje}'
    return (f"<div class='kpi{' bom' if bom else ''}'><div class='rot'>{rot}</div><div class='val'>{val}</div>"
            f"<div class='det{' bom' if bom else ''}'>{det}</div></div>")


def card(coord, g, a):
    vet, nov = g[~g['exp']], g[g['exp']]
    zi_s, zi_h = E.fila(vet, 'Indicacoes')
    sc_s, sc_h = E.fila(vet, 'Contas abertas')
    nz_s, nz_h = E.fila(nov, 'Indicacoes')
    adm = int(nov['novo'].sum())
    pessoas = {str(p['matricula']): p for p in a['pessoas']}
    com_pipe = sum(1 for m in vet[vet['Contas abertas'] == 0]['Matricula'].astype(str)
                   if m in pessoas and V.tem_pipeline(pessoas[m]))
    n_selo = sum(s['selo_ok'] for s in a['sups'] if s['selo_base'])
    n_base = sum(1 for s in a['sups'] if s['selo_base'])
    k_ind = (kpi('Zerados de indicação', zi_s, zi_h,
                 E.plural(zi_s - zi_h, 'voltou a indicar', 'voltaram a indicar'), zi_h < zi_s)
             + kpi('Novatos zerados', nz_s, nz_h, E.plural(nz_s - nz_h, 'fez a 1ª indicação', 'fizeram a 1ª indicação'),
                   nz_h < nz_s))
    k_cta = (kpi('Sem conta aberta', sc_s, sc_h, E.plural(sc_s - sc_h, 'abriu a 1ª conta', 'abriram a 1ª conta'),
                 sc_h < sc_s)
             + kpi('Selo Conta Aberta', None, f'{n_selo} de {n_base}', 'supervisores com o selo', n_selo > 0))
    por_sup = {s['nome_completo']: s for s in a['sups']}
    linhas = ''
    for sup, s in sorted(g.groupby('Supervisor'), key=lambda x: (-E.fila(x[1][~x[1]['exp']], 'Contas abertas')[1],
                                                                 -E.fila(x[1][~x[1]['exp']], 'Indicacoes')[1])):
        v, n = s[~s['exp']], s[s['exp']]
        a1, h1 = E.fila(v, 'Indicacoes')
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
        linhas += (f"<tr><td class='n'>{html.escape(E.curto(sup))}</td><td>{len(v)}</td><td>{E.seta(a1, h1)}</td>"
                   f"<td>{E.seta(a2, h2)}</td><td>{pipe}</td><td>{selo}</td>"
                   f"<td>{int((n['Indicacoes'] == 0).sum())} de {len(n)}</td></tr>")
    linhas += (f"<tr class='tot'><td>Total</td><td>{len(vet)}</td><td>{E.seta(zi_s, zi_h)}</td><td>{E.seta(sc_s, sc_h)}</td>"
               f"<td>{com_pipe}</td><td>{n_selo} com selo</td><td>{int((nov['Indicacoes'] == 0).sum())} de {len(nov)}</td></tr>")
    titulo = 'Remoto' if 'MARIANA' in coord.upper() else 'Coordenação ' + E.curto(coord)
    adm_txt = f' · {adm} admitido(s) hoje, fora da comparação' if adm else ''
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{G.CSS}{E.CSS_EXTRA}{CSS_UNICO}</style></head><body>
<div class='card'>
  <div class='eyebrow destaque'>Zerados · evolução desde sexta · Novembro 2026</div>
  <h1>{html.escape(titulo)}</h1>
  <div class='sub'>Sexta (FVE de 06/11) x hoje (FVE de 09/11) · prazo do selo: hoje, 09/11{adm_txt}</div>
  <div class='kpis' style='margin-bottom:14px'>{k_ind}{k_cta}</div>
  <h2>Por supervisor</h2>
  <table><thead>
  <tr><th></th><th></th><th class='grp ind'>Indicação</th><th class='grp cta' colspan='3'>Conta aberta</th>
  <th class='grp ind'>Novatos</th></tr>
  <tr><th>Supervisor</th><th>Equipe</th><th>Zerados<br>sexta → hoje</th><th>Sem conta<br>sexta → hoje</th>
  <th>Com cliente<br>andando</th><th>Faltam p/<br>selo</th><th>Zerados<br>hoje</th></tr></thead>
  <tbody>{linhas}</tbody></table>
  <div class='rodape'>Zerados de indicação: nenhuma indicação no mês. Sem conta aberta: nenhuma conta aberta no mês.
  Os dois sem novatos (em experiência, até 90 dias de casa), que ficam à parte. Com cliente andando: sem conta, mas com
  indicação em abertura web, pendência AK ou no banco. Selo Conta Aberta: todos os consultores fora da experiência
  com conta aberta.</div>
</div></body></html>"""


def main():
    prod, usr, fa, fj, ano, mes, _ = G.carrega_base()
    analises = {c: V.analisa_coordenacao(c, p, eqs, prod, usr, fa, fj, ano, mes)
                for c, p, eqs in G.monta_coordenacoes(prod, usr, fa, fj, ano, mes)}
    saida = C.SAIDA
    saida.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for coord, g in E.t.groupby('Coordenador'):
            if coord not in analises:
                print('sem análise v2:', coord)
                continue
            arq = saida / f"Zerados_{E.curto(coord).replace(' ', '_')}.png"
            G.salva_png(card(coord, g, analises[coord]), str(arq), browser)
            print('OK', arq.name)
        browser.close()


if __name__ == '__main__':
    main()
