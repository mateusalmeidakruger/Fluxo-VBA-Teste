"""Cartão de corte por coordenação: indicações x contas abertas do mês, a partir do Dashboard AK.
Mesma regra do funil do dashboard (lib/funil.ts): só a estrutura ativa de hoje. Nunca mostra contas negadas.
Visual copiado do cartão dos Zerados (Zerados WhatsApp\\gerar_zerados_whatsapp.py), sem importar nada de lá.

Saída: saida\\<data>\\Indicacoes_<Coordenador>.png

Uso: python -B gerar_cartoes.py [mes AAAA-MM]
"""
import html
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
DASH = Path.home() / 'Documents' / 'Dashboard AK' / 'data' / 'dashboard.json'
PARTICULAS = {'de', 'da', 'do', 'dos', 'das', 'e'}

CAT = {'Conta Aberta': 'aberta', 'Em abertura - Web': 'web', 'Etapa Cliente': 'andam', 'Devolucao': 'andam',
       'Em Analise': 'andam', 'Aguardando Liberacao': 'andam', 'Aprovada': 'andam', 'Negada': 'outros',
       'Rejeitada Nao Abrir - Web': 'outros', 'Direcionada para a agencia': 'outros'}
MESES = ['', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro', 'Outubro',
         'Novembro', 'Dezembro']

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;padding:32px;background:#f3f2ef;font-family:'Segoe UI',Arial,sans-serif;color:#0b0b0b}
.card{background:#fcfcfb;border:1px solid #e1dfd8;border-radius:20px;padding:44px 48px 36px}
.eyebrow{font-size:28px;letter-spacing:.05em;text-transform:uppercase;color:#1c5cab;font-weight:700}
h1{font-size:46px;line-height:1.15;margin:6px 0 4px;font-weight:700}
.sub{font-size:23px;color:#52514e}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:34px 0 30px}
.kpi{border:1px solid #e1dfd8;border-radius:14px;padding:18px 20px}
.kpi .rot{font-size:19px;color:#52514e}
.kpi .val{font-size:48px;font-weight:700;line-height:1.1;margin-top:6px}
.kpi .det{font-size:19px;color:#52514e;margin-top:2px}
.kpi .det.bom{color:#1e6b1e;font-weight:600}.kpi .det.ruim{color:#a32020;font-weight:600}
.kpi.bom{border-color:#0ca30c;box-shadow:inset 4px 0 0 #0ca30c}
.kpi.alerta{border-color:#e34948;box-shadow:inset 4px 0 0 #e34948}
.kpi.atencao{border-color:#e8a33d;box-shadow:inset 4px 0 0 #e8a33d}
.kpi .det.atencao{color:#9a6100;font-weight:600}
.regua i{display:inline-block;width:12px;height:12px;border-radius:3px;margin:0 6px 0 14px;vertical-align:0}
h2{font-size:25px;font-weight:700;margin:6px 0 14px}
.bar{display:flex;gap:2px;height:30px;margin-bottom:14px}
.bar div{height:100%}
.bar div:first-child{border-radius:4px 0 0 4px}.bar div:last-child{border-radius:0 4px 4px 0}
.leg{display:flex;flex-wrap:wrap;gap:8px 26px;font-size:20px;color:#3a3936;margin-bottom:34px}
.leg span i{display:inline-block;width:14px;height:14px;border-radius:3px;margin-right:8px;vertical-align:-1px}
.leg b{color:#0b0b0b}
table{width:100%;border-collapse:collapse;font-size:22px}
th{font-size:18px;font-weight:600;color:#52514e;text-align:right;padding:0 8px 10px;border-bottom:1px solid #d6d4cc}
th:first-child,td:first-child{text-align:left;padding-left:0}
td{padding:13px 8px;text-align:right;border-bottom:1px solid #ecebe6;font-variant-numeric:tabular-nums}
td.n{font-weight:600}
td .tag{font-size:19px;padding:3px 10px;border-radius:20px;background:#fde8e8;color:#a32020;font-weight:600}
td .med{font-size:19px;padding:3px 10px;border-radius:20px;background:#fdf1dc;color:#9a6100;font-weight:600}
td .ok{font-size:19px;padding:3px 10px;border-radius:20px;background:#e3f2e3;color:#1e6b1e;font-weight:600}
td .mut{color:#898781}
tr.tot td{font-weight:700;border-bottom:none;border-top:2px solid #d6d4cc}
.nota{font-size:19px;color:#52514e;margin:-20px 0 34px;padding:12px 16px;background:#f3f2ef;border-radius:10px}
.nota b{color:#1c5cab}
.rodape{margin-top:26px;font-size:17px;color:#6b6a65;line-height:1.5}
"""


META, PISO = 60.0, 50.0  # régua fixa de conversão (aprovada em 16/11): verde ≥60, amarelo 50–59, vermelho <50


def faixa(conv):
    return 'ok' if conv >= META else ('med' if conv >= PISO else 'tag')


def curto(nome):
    p = [x for x in str(nome).title().split() if x.lower() not in PARTICULAS]
    return f'{p[0]} {p[-1]}' if len(p) > 1 else p[0]


def pct(a, b):
    return a / b * 100 if b else 0.0


def fmt(v):
    return f'{v:.1f}'.replace('.', ',') + '%'


def br(d):
    return f'{d[8:10]}/{d[5:7]}'


def carrega(mes):
    d = json.loads(DASH.read_text(encoding='utf-8'))
    st = d['fveStatus']
    P = pd.DataFrame(d['pessoas']).drop_duplicates('m')
    at = P[P.status != 'DESLIGADO']
    vivos = set(at[(at.cargo == 'CONSULTOR') & at.sup.notna()].sup) | set(at[at.cargo == 'SUPERVISOR'].nome)
    P['supE'] = P.nome.where(P.cargo == 'SUPERVISOR', P.sup)
    P['ok'] = ((P.cargo == 'SUPERVISOR') & P.nome.isin(vivos)) | ((P.cargo == 'CONSULTOR') & P.sup.isin(vivos))
    P = P[P.ok]
    pm = P.set_index('m')
    f = pd.DataFrame(d['fve'], columns=['m', 'mes', 's', 'fx', 'q'])
    f = f[f.m.isin(pm.index)].copy()
    f['c'] = f.s.map(lambda i: CAT[st[i]])
    f['st'] = f.s.map(lambda i: st[i])
    for c in ('coord', 'supE', 'proj'):
        f[c] = f.m.map(pm[c])
    a, m = int(mes[:4]), int(mes[5:])
    ant = f'{a - 1}-12' if m == 1 else f'{a}-{m - 1:02d}'
    cons = P[(P.cargo == 'CONSULTOR') & (P.status != 'DESLIGADO')]
    sem = cons[~cons.m.isin(f[f.mes == mes].m)]
    return d, f, ant, cons, sem


def resumo(x):
    t = x.groupby('c').q.sum()
    ind = int(t.sum())
    ab, web, andam = (int(t.get(k, 0)) for k in ('aberta', 'web', 'andam'))
    return {'ind': ind, 'ab': ab, 'web': web, 'andam': andam, 'conv': pct(ab, ind)}


def card(coord, f, mes, ant, cons, sem, corte):
    fc = f[f.coord == coord]
    t, to = resumo(fc[fc.mes == mes]), resumo(fc[fc.mes == ant])
    remoto = (fc.proj != 'Presencial').all()
    titulo = 'Remoto' if remoto else 'Coordenação ' + curto(coord)
    dif = t['conv'] - to['conv']
    n_cons = int((cons.coord == coord).sum())
    aberto = t['web'] + t['andam']
    kp = [
        ('Indicações', t['ind'], f"{t['ind'] / n_cons:.1f} por consultor".replace('.', ',') if n_cons else '', ''),
        ('Contas abertas', t['ab'], f"conversão {fmt(t['conv'])}",
         {'ok': 'bom', 'med': 'atencao', 'tag': 'alerta'}[faixa(t['conv'])]),
        ('Conversão x ' + MESES[int(ant[5:])].lower(), fmt(to['conv']),
         f"{'+' if dif >= 0 else ''}{dif:.1f}".replace('.', ',') + ' p.p. no mês', ''),
        ('Em aberto', aberto, f"{t['web']} em abertura web", 'alerta' if aberto else ''),
    ]
    k_html = ''
    for rot, val, det, cls in kp:
        dcls = {'bom': ' bom', 'atencao': ' atencao', 'alerta': ' ruim'}.get(cls, '') if rot != 'Em aberto' else ''
        if rot.startswith('Conversão x'):
            dcls = ' bom' if dif >= 0 else ' ruim'
        k_html += (f"<div class='kpi {cls}'><div class='rot'>{rot}</div><div class='val'>{val}</div>"
                   f"<div class='det{dcls}'>{det}</div></div>")

    # só conta aberta, web e andamento; as encerradas sem conta (negada/agência) ficam fora do cartão
    base = t['ab'] + t['web'] + t['andam']
    w = {k: pct(t[k], base) for k in ('ab', 'web', 'andam')}
    cores = [('ab', '#0ca30c', 'Conta aberta', t['ab']), ('web', '#e8a33d', 'Em abertura web', t['web']),
             ('andam', '#1c5cab', 'Em andamento', t['andam'])]
    barra = ''.join(f"<div style='width:{w[k]:.2f}%;background:{c}'></div>" for k, c, _, _ in cores if w[k] > 0)
    leg = ''.join(f"<span><i style='background:{c}'></i>{r} <b>{v}</b></span>" for _, c, r, v in cores)

    am = fc[(fc.mes == mes) & (fc.c == 'andam')].groupby('st').q.sum()
    partes = [('Etapa cliente', am.get('Etapa Cliente', 0)), ('Devolução', am.get('Devolucao', 0)),
              ('Em análise', am.get('Em Analise', 0)), ('Aguardando liberação', am.get('Aguardando Liberacao', 0)),
              ('Aprovada', am.get('Aprovada', 0))]
    nota = (f"<b>Em andamento ({t['andam']})</b> é a soma dos outros status em que o processo ainda segue: "
            + ' + '.join(f'{n} {int(v)}' for n, v in partes if v))
    linhas = ''
    sups = []
    for sup, g in fc.groupby('supE'):
        r, ro = resumo(g[g.mes == mes]), resumo(g[g.mes == ant])
        if r['ind'] == 0 and ro['ind'] == 0:
            continue
        sups.append((sup, r, ro))
    for sup, r, ro in sorted(sups, key=lambda x: -x[1]['ind']):
        cls = faixa(r['conv'])
        conv_ant = fmt(ro['conv']) if ro['ind'] else '–'
        linhas += (f"<tr><td class='n'>{html.escape(curto(sup))}</td><td>{r['ind']}</td><td>{r['ab']}</td>"
                   f"<td><span class='{cls}'>{fmt(r['conv'])}</span></td><td class='mut'>{conv_ant}</td>"
                   f"<td>{r['web']}</td><td>{r['andam']}</td></tr>")
    linhas += (f"<tr class='tot'><td>Total</td><td>{t['ind']}</td><td>{t['ab']}</td><td>{fmt(t['conv'])}</td>"
               f"<td class='mut'>{fmt(to['conv'])}</td><td>{t['web']}</td><td>{t['andam']}</td></tr>")
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>
<div class='card'>
  <div class='eyebrow'>Indicações x contas abertas · {MESES[int(mes[5:])]} {mes[:4]}</div>
  <h1>{html.escape(titulo)}</h1>
  <div class='sub'>Parcial do mês · FVE de {corte} · <span class='regua'>régua:<i style='background:#0ca30c'></i>60%+<i style='background:#e8a33d'></i>50–59%<i style='background:#e34948'></i>abaixo de 50%</span></div>
  <div class='kpis'>{k_html}</div>
  <h2>Para onde foram as indicações do mês</h2>
  <div class='bar'>{barra}</div>
  <div class='leg'>{leg}</div>
  <div class='nota'>{nota}</div>
  <h2>Por supervisor</h2>
  <table><thead><tr><th>Supervisor</th><th>Indicações</th><th>Contas</th><th>Conversão</th>
  <th>{MESES[int(ant[5:])][:3]}</th><th>Em abertura<br>web</th><th>Em<br>andamento</th></tr></thead>
  <tbody>{linhas}</tbody></table>
  <div class='rodape'>Conversão: contas abertas ÷ indicações do mês (régua: verde a partir de 60%, amarelo de 50% a 59%, vermelho abaixo de 50%). Em abertura web:
  link enviado e cliente ainda não concluiu. Em andamento: soma dos outros status em que o processo segue aberto (etapa cliente,
  devolução, em análise, aguardando liberação e aprovada). Só a estrutura ativa de hoje (mesma regra do Dashboard AK).</div>
</div></body></html>"""


def main():
    mes = sys.argv[1] if len(sys.argv) > 1 else json.loads(DASH.read_text(encoding='utf-8'))['mesAtual']
    d, f, ant, cons, sem = carrega(mes)
    fm = f[f.mes == mes]
    corte_p, corte_r = d['corte']['fvePresencial'], d['corte']['fveRemoto']
    pasta = AQUI / 'saida' / (corte_p or date.today().isoformat())
    pasta.mkdir(parents=True, exist_ok=True)
    coords = fm.groupby('coord').q.sum().sort_values(ascending=False).index
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for co in coords:
            remoto = (fm[fm.coord == co].proj != 'Presencial').all()
            h = card(co, f, mes, ant, cons, sem, br(corte_r if remoto else corte_p))
            arq = pasta / f"Indicacoes_{curto(co).replace(' ', '_')}.png"
            page = browser.new_page(viewport={'width': 1080, 'height': 800}, device_scale_factor=1)
            page.set_content(h, wait_until='load')
            page.locator('body').screenshot(path=str(arq))
            page.close()
            print('OK', arq)
        browser.close()


if __name__ == '__main__':
    main()
