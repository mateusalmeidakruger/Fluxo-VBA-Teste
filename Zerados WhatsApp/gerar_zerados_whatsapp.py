"""Zerados para WhatsApp — uma imagem (PNG) + um texto por coordenador.

Lê a base do Fluxo Supervisores e usa o próprio cálculo dele
(calculo_zerados) só para leitura: nada é gravado lá, nada é enviado.
Saída: saida\\AAAA-MM-DD\\<Coordenador>.png e .txt

Uso:  python gerar_zerados_whatsapp.py            (todos os coordenadores)
      python gerar_zerados_whatsapp.py ARAGON     (filtra pelo nome)
"""
import os
import sys
import html
from datetime import date, timedelta

sys.dont_write_bytecode = True
FLUXO = r"C:\Users\mateus.ferreira\Documents\Fluxo Supervisores"
sys.path.insert(0, FLUXO)

import interface as I                      # noqa: E402  (só helpers e PASTA_DADOS)
from calculo import calculo                # noqa: E402
from calculo import calculo_zerados as Z   # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
MESES = ['', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho',
         'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

# Ordem fixa das situações das indicações (cor segue a situação, não o ranking).
# (chave, rótulo da imagem, cor, como aparece no texto)
SITUACOES = [
    ('aberta', 'Conta aberta', '#2a78d6'),
    ('web', 'Abertura web', '#eb6834'),
    ('ak', 'Pendência AK', '#1baf7a'),
    ('banco', 'Banco', '#eda100'),
    ('negada', 'Negada', '#e87ba4'),
]


TEXTO_SITUACAO = {'aberta': 'abertas', 'web': 'em abertura web', 'ak': 'com pendência AK',
                  'banco': 'aguardando o banco', 'negada': 'negadas'}


def plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def pct(a, b):
    return round(a / b * 100) if b else 0


def nome_curto(nome):
    partes = str(nome).title().split()
    if len(partes) <= 2:
        return ' '.join(partes)
    return f'{partes[0]} {partes[-1]}' if len(partes[0]) > 3 else ' '.join(partes[:2])


def primeiro_nome(nome):
    return str(nome).title().split()[0]


def dias_uteis_entre(inicio, fim):
    """Dias úteis em (inicio, fim] — mesma régua de feriados do Fluxo."""
    n, d = 0, inicio + timedelta(days=1)
    while d <= fim:
        if d.weekday() < 5 and d not in calculo.feriados_nacionais(d.year):
            n += 1
        d += timedelta(days=1)
    return n


# ───────────────────────── dados ─────────────────────────

def carrega_base():
    prod, usr, fa, fj = calculo.carrega(I.PASTA_DADOS)
    ano, mes = Z.detecta_mes_ano_fve(fa, fj)
    data_base = max(fa['DATA ULTIMA ATUALIZACAO'].max(), fj['DATA ULTIMA ATUALIZACAO'].max()).date()
    return prod, usr, fa, fj, ano, mes, data_base


def monta_coordenacoes(prod, usr, fa, fj, ano, mes):
    """[(nome_coord, projeto, [(sup_row, eq), ...]), ...] — mesma separação
    Presencial/Remoto do interface.py (projeto vem do kpis_time)."""
    sups = I._supervisores_para_hierarquia(usr)
    por_coord = {}
    for _, s in sups.iterrows():
        eq = calculo.monta_equipe_supervisor(s['Matricula'], s['NomeUsuario'], prod, usr)
        projeto = calculo.kpis_time(eq, prod, usr, fa, fj,
                                    projeto_forcado=calculo.determina_projeto(s.get('Nome_Coordenador')))['projeto']
        coord = s.get('Nome_Coordenador') or '(sem coordenador)'
        por_coord.setdefault((coord, projeto), []).append((s, eq))
    return [(c, p, eqs) for (c, p), eqs in sorted(por_coord.items())]


def analisa_coordenacao(coord, projeto, equipes, prod, usr, fa, fj, ano, mes):
    sups, vazios = [], []
    perfil = {'ativo': 0, 'experiencia': 0, 'ferias': 0, 'bateu_out': 0,
              'semab_web': 0, 'semab_ak': 0, 'semab_banco': 0}
    for sup_row, _eq in equipes:
        k = Z.kpis_zerados_supervisor(sup_row, prod, usr, fa, fj, ano, mes)
        r, selo = k['resumo'], k['selo_conta_aberta']
        if r['total'] == 0:
            vazios.append(nome_curto(sup_row['NomeUsuario']))
            continue
        for t in k['tabela']:
            if t['indicacoes'] == 0:
                chave = {'FÉRIAS': 'ferias', 'EM EXPERIÊNCIA': 'experiencia'}.get(t['status'], 'ativo')
                perfil[chave] += 1
                if t['gatilho_ant']:
                    perfil['bateu_out'] += 1
            if t['aberta'] == 0:
                perfil['semab_web'] += t['web'] > 0
                perfil['semab_ak'] += t['ak'] > 0
                perfil['semab_banco'] += t['banco'] > 0
        sups.append({
            'nome': nome_curto(sup_row['NomeUsuario']),
            'consultores': r['total'], 'zerados': r['zerados'], 'sem_conta': r['zerados_aberta'],
            'aberta': r['total_aberta'], 'web': r['total_web'], 'ak': r['total_ak'],
            'banco': r['total_banco'], 'negada': r['total_negada'], 'indicacoes': r['total_indicacoes'],
            'selo_falta': selo['zerados_total'], 'selo_base': selo['total'], 'selo_ok': selo['conquistado'],
            'mes_gat': k['mes_gatilho_ant'],
        })
    sups.sort(key=lambda s: (-s['aberta'], s['zerados'], s['nome']))
    tot = {c: sum(s[c] for s in sups) for c in
           ('consultores', 'zerados', 'sem_conta', 'aberta', 'web', 'ak', 'banco', 'negada', 'indicacoes')}
    tot['indicaram'] = tot['consultores'] - tot['zerados']
    return {'coord': coord, 'projeto': projeto, 'sups': sups, 'vazios': vazios,
            'tot': tot, 'perfil': perfil}


def media_projeto(analises, projeto):
    cons = sum(a['tot']['consultores'] for a in analises if a['projeto'] == projeto)
    zer = sum(a['tot']['zerados'] for a in analises if a['projeto'] == projeto)
    return pct(zer, cons)


# ───────────────────────── texto ─────────────────────────

def pontos_de_atencao(a):
    sups, p, tot = a['sups'], a['perfil'], a['tot']
    itens = []
    for s in sups:
        partes = []
        if pct(s['zerados'], s['consultores']) >= 50:
            partes.append(f"{s['zerados']} de {s['consultores']} consultores zerados "
                          f"({pct(s['zerados'], s['consultores'])}%) e "
                          f"{plural(s['aberta'], 'conta aberta', 'contas abertas')}")
        if s['indicacoes'] >= 5 and pct(s['negada'], s['indicacoes']) >= 30:
            partes.append(f"{s['negada']} de {s['indicacoes']} indicações negadas "
                          f"({pct(s['negada'], s['indicacoes'])}%), revisar a qualidade das indicações")
        if partes:
            itens.append(f"{s['nome']}: " + '; '.join(partes) + '.')
    if p['semab_web'] or p['semab_ak']:
        itens.append(f"{p['semab_web']} consultores sem conta aberta têm cliente em abertura web e "
                     f"{p['semab_ak']} têm pendência AK. Destravar esses casos tira gente da lista "
                     f"sem precisar de indicação nova.")
    if p['bateu_out']:
        itens.append(f"{p['bateu_out']} dos {tot['zerados']} zerados bateram o gatilho em "
                     f"{MESES[sups[0]['mes_gat']].lower()}: são os primeiros a acionar.")
    return itens


def texto_whatsapp(a, ctx):
    t, p, sups = a['tot'], a['perfil'], a['sups']
    titulo = 'Coordenação ' + primeiro_nome(a['coord']) if a['projeto'] == 'Presencial' else 'Remoto'
    L = [f"*Zerados – {titulo}*",
         f"Base de {ctx['data']:%d/%m} · {ctx['du']}º dia útil de {ctx['du_mes']}",
         "",
         "*Visão geral*",
         f"- {t['consultores']} consultores: {t['indicaram']} indicaram ({pct(t['indicaram'], t['consultores'])}%) "
         f"e {t['zerados']} estão zerados ({pct(t['zerados'], t['consultores'])}%)."
         + (f" Média do {a['projeto']}: {ctx['media'][a['projeto']]}%." if ctx['n_coord'][a['projeto']] > 1 else ''),
         f"- {t['sem_conta']} consultores ({pct(t['sem_conta'], t['consultores'])}%) ainda sem conta aberta no mês.",
         f"- {t['indicacoes']} indicações: " + ', '.join(
             f"{t[c]} {TEXTO_SITUACAO[c]} ({pct(t[c], t['indicacoes'])}%)" for c, _r, _c in SITUACOES) + '.',
         "",
         "*Perfil dos zerados*",
         f"- {p['ativo']} ativos, {p['experiencia']} em experiência e {p['ferias']} de férias.",
         "",
         "*Por supervisor* (contas abertas · zerados · faltam p/ selo)"]
    for s in sups:
        selo = 'selo conquistado' if s['selo_ok'] else f"faltam {s['selo_falta']} de {s['selo_base']}"
        L.append(f"- {s['nome']}: {plural(s['aberta'], 'aberta', 'abertas')} · {s['zerados']} de {s['consultores']} zerados · {selo}")
    atencao = pontos_de_atencao(a)
    if atencao:
        L += ["", "*Pontos de atenção*"] + [f"- {x}" for x in atencao]
    com_selo = sum(s['selo_ok'] for s in sups)
    pendentes = [s for s in sups if not s['selo_ok'] and s['selo_base'] > 0]
    L += ["", f"*Selo Conta Aberta* – prazo {ctx['cutoff']:%d/%m}"
              + (f" (faltam {ctx['du_ate_cutoff']} dias úteis)" if ctx['du_ate_cutoff'] > 0 else " (prazo encerrado)"),
          f"- {com_selo} de {plural(len(sups), 'supervisor', 'supervisores')} com o selo até agora."]
    if len(pendentes) > 1 and ctx['du_ate_cutoff'] > 0:
        mais_perto = min(pendentes, key=lambda s: s['selo_falta'])
        L.append(f"- Mais perto: {mais_perto['nome']}, faltam {mais_perto['selo_falta']} consultores "
                 f"com 1 conta aberta.")
    return '\n'.join(L)


# ───────────────────────── imagem ─────────────────────────

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;padding:32px;background:#f3f2ef;font-family:'Segoe UI',Arial,sans-serif;color:#0b0b0b}
.card{background:#fcfcfb;border:1px solid #e1dfd8;border-radius:20px;padding:44px 48px 36px}
.eyebrow{font-size:22px;letter-spacing:.08em;text-transform:uppercase;color:#52514e;font-weight:600}
h1{font-size:46px;line-height:1.15;margin:6px 0 4px;font-weight:700}
.sub{font-size:23px;color:#52514e}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:16px;margin:34px 0 30px}
.kpi{border:1px solid #e1dfd8;border-radius:14px;padding:18px 20px}
.kpi .rot{font-size:19px;color:#52514e}
.kpi .val{font-size:48px;font-weight:700;line-height:1.1;margin-top:6px}
.kpi .det{font-size:19px;color:#52514e;margin-top:2px}
.kpi.alerta{border-color:#e34948;box-shadow:inset 4px 0 0 #e34948}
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
td .tag{font-size:17px;padding:3px 10px;border-radius:20px;background:#fde8e8;color:#a32020;font-weight:600}
td .ok{font-size:17px;padding:3px 10px;border-radius:20px;background:#e3f2e3;color:#1e6b1e;font-weight:600}
tr.tot td{font-weight:700;border-bottom:none;border-top:2px solid #d6d4cc}
.rodape{margin-top:26px;font-size:17px;color:#6b6a65;line-height:1.5}
"""


def html_card(a, ctx):
    t, sups = a['tot'], a['sups']
    titulo = 'Coordenação ' + nome_curto(a['coord']) if a['projeto'] == 'Presencial' else 'Remoto'
    media = ctx['media'][a['projeto']]
    zer_pct = pct(t['zerados'], t['consultores'])
    e = html.escape

    kpis = [
        ('Consultores', t['consultores'], 'na base ativa', False),
        ('Indicaram', t['indicaram'], f"{pct(t['indicaram'], t['consultores'])}% da equipe", False),
        ('Zerados', t['zerados'], f"{zer_pct}% · média {media}%" if ctx['n_coord'][a['projeto']] > 1
         else f"{zer_pct}% da equipe", zer_pct > media),
        ('Sem conta aberta', t['sem_conta'], f"{pct(t['sem_conta'], t['consultores'])}% da equipe", False),
    ]
    kpi_html = ''.join(
        f"<div class='kpi{' alerta' if al else ''}'><div class='rot'>{r}</div>"
        f"<div class='val'>{v}</div><div class='det'>{d}</div></div>" for r, v, d, al in kpis)

    tot_ind = max(t['indicacoes'], 1)
    barra = ''.join(f"<div style='flex:{t[c]};background:{cor}'></div>" for c, _r, cor in SITUACOES if t[c])
    legenda = ''.join(
        f"<span><i style='background:{cor}'></i>{r} <b>{t[c]}</b> ({pct(t[c], tot_ind)}%)</span>"
        for c, r, cor in SITUACOES)

    linhas = ''
    for s in sups:
        zp = pct(s['zerados'], s['consultores'])
        zer = f"{s['zerados']}" + (f" <span class='tag'>{zp}%</span>" if zp >= 50 else '')
        selo = "<span class='ok'>conquistado</span>" if s['selo_ok'] else f"{s['selo_falta']} de {s['selo_base']}"
        linhas += (f"<tr><td class='n'>{e(s['nome'])}</td><td>{s['consultores']}</td><td>{zer}</td>"
                   f"<td>{s['sem_conta']}</td><td>{s['aberta']}</td><td>{selo}</td></tr>")
    linhas += (f"<tr class='tot'><td>Total</td><td>{t['consultores']}</td><td>{t['zerados']}</td>"
               f"<td>{t['sem_conta']}</td><td>{t['aberta']}</td><td></td></tr>")

    prazo = (f"prazo do selo {ctx['cutoff']:%d/%m}, faltam {ctx['du_ate_cutoff']} dias úteis"
             if ctx['du_ate_cutoff'] > 0 else f"prazo do selo encerrado em {ctx['cutoff']:%d/%m}")
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>
<div class='card'>
  <div class='eyebrow'>Zerados · {MESES[ctx['mes']]} {ctx['ano']}</div>
  <h1>{e(titulo)}</h1>
  <div class='sub'>Base de {ctx['data']:%d/%m} · {ctx['du']}º dia útil de {ctx['du_mes']} · {prazo}</div>
  <div class='kpis'>{kpi_html}</div>
  <h2>{t['indicacoes']} indicações no mês</h2>
  <div class='bar'>{barra}</div>
  <div class='leg'>{legenda}</div>
  <h2>Por supervisor</h2>
  <table><thead><tr><th>Supervisor</th><th>Equipe</th><th>Zerados</th><th>Sem conta</th>
  <th>Contas abertas</th><th>Faltam p/ selo</th></tr></thead><tbody>{linhas}</tbody></table>
  <div class='rodape'>Zerados: nenhuma indicação no mês. Sem conta: nenhuma conta aberta no mês.
  Selo Conta Aberta: todo consultor ativo (fora experiência e férias) com ao menos 1 conta aberta
  até o 5º dia útil.</div>
</div></body></html>"""


def salva_png(html_str, caminho, browser):
    page = browser.new_page(viewport={'width': 1080, 'height': 800}, device_scale_factor=1)
    page.set_content(html_str, wait_until='load')
    page.locator('body').screenshot(path=caminho)
    page.close()


# ───────────────────────── main ─────────────────────────

def main():
    filtro = ' '.join(sys.argv[1:]).upper().strip()
    prod, usr, fa, fj, ano, mes, data_base = carrega_base()
    import calendar
    fim_mes = date(ano, mes, calendar.monthrange(ano, mes)[1])
    cutoff = Z.cutoff_selo(ano, mes)
    ctx = {
        'ano': ano, 'mes': mes, 'data': data_base, 'cutoff': cutoff,
        'du': calculo.conta_dias_uteis_ate(ano, mes, data_base),
        'du_mes': calculo.conta_dias_uteis_ate(ano, mes, fim_mes),
        'du_ate_cutoff': dias_uteis_entre(data_base, cutoff),
    }
    analises = [analisa_coordenacao(c, p, eqs, prod, usr, fa, fj, ano, mes)
                for c, p, eqs in monta_coordenacoes(prod, usr, fa, fj, ano, mes)]
    analises = [a for a in analises if a['sups']]
    ctx['media'] = {p: media_projeto(analises, p) for p in ('Presencial', 'Remoto')}
    ctx['n_coord'] = {p: sum(a['projeto'] == p for a in analises) for p in ('Presencial', 'Remoto')}

    pasta = os.path.join(AQUI, 'saida', data_base.isoformat())
    os.makedirs(pasta, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for a in analises:
            if filtro and filtro not in a['coord'].upper():
                continue
            base = os.path.join(pasta, nome_curto(a['coord']).replace(' ', '_'))
            salva_png(html_card(a, ctx), base + '.png', browser)
            with open(base + '.txt', 'w', encoding='utf-8') as f:
                f.write(texto_whatsapp(a, ctx))
            aviso = f"  (supervisor sem equipe: {', '.join(a['vazios'])})" if a['vazios'] else ''
            print(f"OK  {a['projeto']:<10} {a['coord']}{aviso}")
        browser.close()
    print(f"\nArquivos em: {pasta}")


if __name__ == '__main__':
    main()
