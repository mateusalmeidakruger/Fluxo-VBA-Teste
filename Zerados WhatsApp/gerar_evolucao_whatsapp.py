"""Evolução dos Zerados (sexta x hoje) por coordenador, para WhatsApp: imagem de recorte no mesmo estilo do
cartão v2 + resumo de dados (resumo_<coord>.txt) para escrever o texto. Nunca mostra contas negadas.

Lê as fotos do zerados_evolucao.py (saida\\<data>\\_foto_antes.csv e _foto_depois.csv).
Saída: saida\\<data>\\evolucao\\<Coordenador>.png e resumo_<Coordenador>.txt

Uso: python -B gerar_evolucao_whatsapp.py [pasta_saida]
"""
import html
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import gerar_zerados_whatsapp as G  # noqa: E402  (só o CSS e o salva_png)

PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / 'saida' / date.today().isoformat()
SAIDA = PASTA / 'evolucao'
EXP = 'EM EXPERIÊNCIA'
PARTICULAS = {'de', 'da', 'do', 'das', 'dos', 'e'}

CSS_EXTRA = """
.eyebrow.destaque{font-size:28px;color:#1c5cab;font-weight:700;letter-spacing:.05em}
.kpi .val .seta{font-size:30px;color:#898781;font-weight:600;margin:0 6px}
.kpi .det.bom{color:#1e6b1e;font-weight:600}
.kpi.bom{border-color:#0ca30c;box-shadow:inset 4px 0 0 #0ca30c}
td .mesmo{color:#a32020;font-weight:600}
td .caiu{color:#1e6b1e;font-weight:600}
td .seta{color:#898781;margin:0 4px}
th.grp{text-align:center;border-bottom:none;padding-bottom:2px;color:#1c5cab}
"""


def curto(nome):
    p = [x for x in str(nome).title().split() if x.lower() not in PARTICULAS]
    return f'{p[0]} {p[-1]}' if len(p) > 1 else p[0]


def primeiro(nome):
    return str(nome).title().split()[0]


a = pd.read_csv(PASTA / '_foto_antes.csv')
d = pd.read_csv(PASTA / '_foto_depois.csv')
t = d.merge(a[['Matricula', 'Indicacoes', 'Contas abertas']], on='Matricula', how='left', suffixes=('', '_s'))
t['novo'] = t['Indicacoes_s'].isna()
t['exp'] = t['Situacao'] == EXP
t['ferias'] = t['Situacao'].str.contains('RIAS', na=False)
t['Coordenador'] = t['Coordenador'].fillna('(sem coordenador)')


def fila(s, campo):
    """(sexta, hoje) de zerados em `campo`, só quem já estava na base de sexta."""
    v = s[~s['novo']]
    return int((v[campo + '_s'] == 0).sum()), int((v[campo] == 0).sum())


def plural(n, um, varios):
    return 'ninguém saiu' if n <= 0 else f'{n} {um if n == 1 else varios}'


def seta(antes, hoje):
    cls = 'caiu' if hoje < antes else ('mesmo' if hoje > 0 else '')
    return f"{antes}<span class='seta'>→</span><span class='{cls}'>{hoje}</span>"


def card(coord, g):
    vet, nov = g[~g['exp']], g[g['exp']]
    zi_s, zi_h = fila(vet, 'Indicacoes')
    sc_s, sc_h = fila(vet, 'Contas abertas')
    nz_s, nz_h = fila(nov, 'Indicacoes')
    adm = int(nov['novo'].sum())
    titulo = 'Remoto' if 'MARIANA' in coord.upper() else 'Coordenação ' + curto(coord)
    kpis = [
        ('Zerados de indicação', zi_s, zi_h, plural(zi_s - zi_h, 'voltou a indicar', 'voltaram a indicar'), True),
        ('Sem conta aberta', sc_s, sc_h, plural(sc_s - sc_h, 'abriu a 1ª conta', 'abriram a 1ª conta'), True),
        ('Novatos zerados', nz_s, nz_h, plural(nz_s - nz_h, 'fez a 1ª indicação', 'fizeram a 1ª indicação'), True),
    ]
    kh = ''.join(
        f"<div class='kpi{' bom' if (s_ - h_) > 0 else ''}'><div class='rot'>{r}</div>"
        f"<div class='val'>{s_}<span class='seta'>→</span>{h_}</div>"
        f"<div class='det{' bom' if (s_ - h_) > 0 else ''}'>{det}</div></div>" for r, s_, h_, det, _ in kpis)
    kh += (f"<div class='kpi'><div class='rot'>Admitidos hoje</div><div class='val'>{adm}</div>"
           f"<div class='det'>fora da comparação</div></div>")
    linhas = ''
    for sup, s in sorted(g.groupby('Supervisor'), key=lambda x: -fila(x[1][~x[1]['exp']], 'Indicacoes')[1]):
        v, n = s[~s['exp']], s[s['exp']]
        a1, h1 = fila(v, 'Indicacoes')
        a2, h2 = fila(v, 'Contas abertas')
        nz = int((n['Indicacoes'] == 0).sum())
        linhas += (f"<tr><td class='n'>{html.escape(curto(sup))}</td><td>{len(v)}</td><td>{seta(a1, h1)}</td>"
                   f"<td>{seta(a2, h2)}</td><td>{nz} de {len(n)}</td></tr>")
    linhas += (f"<tr class='tot'><td>Total</td><td>{len(vet)}</td><td>{seta(zi_s, zi_h)}</td>"
               f"<td>{seta(sc_s, sc_h)}</td><td>{int((nov['Indicacoes'] == 0).sum())} de {len(nov)}</td></tr>")
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{G.CSS}{CSS_EXTRA}</style></head><body>
<div class='card'>
  <div class='eyebrow destaque'>Evolução desde sexta · Novembro 2026</div>
  <h1>{html.escape(titulo)}</h1>
  <div class='sub'>Sexta (FVE de 06/11) x hoje (FVE de 09/11) · prazo do selo: hoje, 09/11</div>
  <div class='kpis'>{kh}</div>
  <h2>Por supervisor</h2>
  <table><thead>
  <tr><th></th><th></th><th class='grp' colspan='2'>Sexta → hoje (sem novatos)</th><th class='grp'>Novatos</th></tr>
  <tr><th>Supervisor</th><th>Equipe</th><th>Zerados de<br>indicação</th><th>Sem conta<br>aberta</th>
  <th>Zerados<br>hoje</th></tr></thead><tbody>{linhas}</tbody></table>
  <div class='rodape'>Zerados de indicação: nenhuma indicação no mês. Sem conta aberta: nenhuma conta aberta no mês.
  Novatos = em experiência (até 90 dias de casa); ficam à parte. Quem foi admitido hoje não entra na comparação.</div>
</div></body></html>"""


def nomes(df):
    return ', '.join(f"{primeiro(r.Consultor)} ({curto(r.Supervisor).split()[0]})" for r in df.itertuples()) or '-'


def resumo(coord, g):
    vet, nov = g[~g['exp'] & ~g['novo']], g[g['exp']]
    L = [f'# {coord}']
    for rot, campo in (('INDICAÇÃO', 'Indicacoes'), ('CONTA ABERTA', 'Contas abertas')):
        saiu = vet[(vet[campo + '_s'] == 0) & (vet[campo] > 0)]
        cont = vet[(vet[campo + '_s'] == 0) & (vet[campo] == 0)]
        L += [f'{rot}: {len(saiu) + len(cont)} -> {len(cont)}', f'  saíram: {nomes(saiu)}',
              f'  continuam: {nomes(cont)}']
        L.append('  continuam por supervisor: ' + '; '.join(
            f'{curto(s)} {len(x)}/{len(vet[vet["Supervisor"] == s])}' for s, x in cont.groupby('Supervisor')))
    ind_sem = vet[(vet['Indicacoes'] > 0) & (vet['Contas abertas'] == 0)]
    L.append(f'INDICA E NÃO CONVERTE (veteranos, sem conta hoje): {len(ind_sem)}: ' + ', '.join(
        f"{primeiro(r.Consultor)} {r.Indicacoes} ind ({curto(r.Supervisor).split()[0]})" for r in
        ind_sem.sort_values('Indicacoes', ascending=False).itertuples()))
    n_ant = nov[~nov['novo']]
    L.append(f'NOVATOS: {len(nov)} | zerados sexta {int((n_ant["Indicacoes_s"] == 0).sum())} -> hoje (sem admitidos) '
             f'{int((n_ant["Indicacoes"] == 0).sum())} | admitidos hoje {int(nov["novo"].sum())}: {nomes(nov[nov["novo"]])}')
    L.append('  novatos que saíram: ' + nomes(n_ant[(n_ant['Indicacoes_s'] == 0) & (n_ant['Indicacoes'] > 0)]))
    L.append('  novatos 21+ dias ainda zerados: ' + ', '.join(
        f"{primeiro(r.Consultor)} {r._6} ({curto(r.Supervisor).split()[0]})" for r in
        n_ant[(n_ant['Indicacoes'] == 0) & ~n_ant['Tempo de casa'].astype(str).str.contains('dias$|admitido', regex=True)
              | ((n_ant['Indicacoes'] == 0) & n_ant['Tempo de casa'].astype(str).str.match(r'^(2\d|[3-9]\d) dias'))].itertuples()))
    L.append('  novatos 6 dias zerados por supervisor: ' + '; '.join(
        f'{curto(s)} {len(x)}' for s, x in n_ant[(n_ant['Indicacoes'] == 0) &
                                                  n_ant['Tempo de casa'].astype(str).str.match(r'^\d dias')].groupby('Supervisor')))
    return '\n'.join(L) + '\n'


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for coord, g in t.groupby('Coordenador'):
            base = SAIDA / curto(coord).replace(' ', '_')
            G.salva_png(card(coord, g), str(base) + '.png', browser)
            (SAIDA / f'resumo_{curto(coord).replace(" ", "_")}.txt').write_text(resumo(coord, g), encoding='utf-8')
            print('OK', coord)
        browser.close()
    print(SAIDA)


if __name__ == '__main__':
    main()
