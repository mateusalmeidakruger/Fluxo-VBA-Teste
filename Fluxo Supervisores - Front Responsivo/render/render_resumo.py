"""Renderiza o boletim Resumo (sem pontuação) — reaproveita fontes/formatação
genéricas de render.py sem alterá-lo."""
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

from .render import MESES, _FONT_FACES_CSS, fmt_br, fmt_int, status_class

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

ORDEM_FVE = [('aberta', '--c-aberta'), ('banco', '--c-banco'), ('ak', '--c-ak'),
             ('web', '--c-web'), ('negada', '--c-negada')]

PAPEL_POR_NIVEL = {'supervisor': 'Supervisão', 'coordenador': 'Coordenação', 'empresa': 'Visão'}

# ─── Setas de variação (SVG inline — nunca emoji) ──────────────────────
_SVG_UP = '<svg viewBox="0 0 10 10" width="9" height="9"><path d="M5 1.2 9 7.6H1Z" fill="currentColor"/></svg>'
_SVG_DOWN = '<svg viewBox="0 0 10 10" width="9" height="9"><path d="M5 8.8 1 2.4h8Z" fill="currentColor"/></svg>'
_SVG_FLAT = '<svg viewBox="0 0 10 10" width="9" height="9"><rect x="1" y="4.3" width="8" height="1.4" rx="0.7" fill="currentColor"/></svg>'


def _variacao_html(v, diff=None):
    if diff is None:
        diff_html = ''
    elif diff < 0:
        diff_html = f'<span class="diff-tag diff-falta">falta {abs(diff)}</span>'
    elif diff > 0:
        diff_html = f'<span class="diff-tag diff-super">+{diff} além</span>'
    else:
        diff_html = f'<span class="diff-tag diff-igual">igualou</span>'

    if v > 0:
        return f'<span class="var up">{_SVG_UP}<span>{fmt_br(v, 1)}%</span></span>{diff_html}'
    if v < 0:
        return f'<span class="var down">{_SVG_DOWN}<span>{fmt_br(abs(v), 1)}%</span></span>{diff_html}'
    return f'<span class="var flat">{_SVG_FLAT}<span>0,0%</span></span>{diff_html}'


def _fmt_periodo(intervalo):
    ini, fim = intervalo
    return f"{ini.day:02d}/{ini.month:02d} a {fim.day:02d}/{fim.month:02d}"


def _fmt_data(d):
    return f"{d.day:02d}/{d.month:02d}/{d.year}" if d else None


# ─── Tabela comparativa por pessoa — indicações (FVE) e contas abertas
# (Produção/Portal AK) lado a lado na mesma linha ───────────────────────
def _attrs_totais(r):
    """data-* com os totais "de/pra" da linha — o dashboard (Coordenador/
    Empresa) soma esses atributos de toda linha VISÍVEL pra recalcular a
    linha de Total ao vivo conforme o filtro de Coordenador/Supervisor (ver
    build_row_totais_html e templates/dashboard_shell.html,
    recalcularTotalComparativa). `-proj`/`-cheio` alimentam a coluna
    "Previsão de fechamento" do Total (projeção x mês anterior fechado)."""
    return (
        f'data-indic-ant="{r["indic_anterior"]}" data-indic-atual="{r["indic_atual"]}" '
        f'data-contas-ant="{r["contas_anterior"]}" data-contas-atual="{r["contas_atual"]}" '
        f'data-cred-ant="{r["cred_anterior"]}" data-cred-atual="{r["cred_atual"]}" '
        f'data-indic-proj="{r.get("indic_proj", 0):.4f}" data-indic-cheio="{r.get("indic_cheio", 0)}" '
        f'data-contas-proj="{r.get("contas_proj", 0):.4f}" data-contas-cheio="{r.get("contas_cheio", 0)}" '
        f'data-cred-proj="{r.get("cred_proj", 0):.4f}" data-cred-cheio="{r.get("cred_cheio", 0)}"'
    )


def _proj_html(r, m, card=False):
    """Célula "Previsão de fechamento": variação da projeção contra o mês anterior fechado
    (mesma seta/cor da Variação) + "projeção x fechado" embaixo. Com
    `card=True` leva data-card-proj/data-card pra o Total ser recalculado
    ao vivo pelo filtro (dashboard_shell.html)."""
    proj, cheio = r.get(f'{m}_proj', 0), r.get(f'{m}_cheio', 0)
    var = _variacao_html(r.get(f'{m}_proj_variacao', 0))
    if card:
        var = var.replace('<span class="var ', f'<span data-card-proj="{m}" class="var ', 1)
        nums = (f'<span class="proj-n"><span data-card="{m}-proj">{fmt_int(round(proj))}</span>'
                f' x <span data-card="{m}-cheio">{fmt_int(cheio)}</span></span>')
    else:
        nums = f'<span class="proj-n">{fmt_int(round(proj))} x {fmt_int(cheio)}</span>'
    return f'<td class="proj-cell">{var}{nums}</td>'


def build_rows_comparativa_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls = status_class(r['status'])
        partes.append(f'''
            <tr {_attrs_totais(r)}>
              <td class="l">
                <div class="nm">
                  <div class="av {cls}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome']}</span>
                    <span class="st {cls}">{r['status']}</span>
                  </div>
                </div>
              </td>
              <td><span class="mid num dim">{fmt_int(r['indic_anterior'])}</span></td>
              <td><span class="mid num">{fmt_int(r['indic_atual'])}</span></td>
              <td>{_variacao_html(r['indic_variacao'], r.get('indic_diff'))}</td>
              {_proj_html(r, 'indic')}
              <td class="grp-start"><span class="mid num dim">{fmt_int(r['contas_anterior'])}</span></td>
              <td><span class="mid num">{fmt_int(r['contas_atual'])}</span></td>
              <td>{_variacao_html(r['contas_variacao'], r.get('contas_diff'))}</td>
              {_proj_html(r, 'contas')}
              <td class="grp-start"><span class="mid num dim">{fmt_int(r['cred_anterior'])}</span></td>
              <td><span class="mid num">{fmt_int(r['cred_atual'])}</span></td>
              <td>{_variacao_html(r['cred_variacao'], r.get('cred_diff'))}</td>
              {_proj_html(r, 'cred')}
            </tr>''')
    return ''.join(partes)


def _variacao_html_card(v, chave, diff=None):
    """Mesmo `_variacao_html`, mas com `data-card-var` no <span> raiz — pra
    a linha de Total (ver build_row_totais_html) poder ser recalculada ao
    vivo pelo JS (templates/dashboard_shell.html, recalcularTotalComparativa)
    a partir das linhas visíveis, sem perder o estilo (ícone SVG) das linhas
    normais. O valor renderizado aqui no Python é só o estado inicial (sem
    filtro) — o JS substitui no load (ver `aplicarFiltroTabela`)."""
    html = _variacao_html(v, diff)
    return html.replace('<span class="var ', f'<span data-card-var="{chave}" class="var ', 1)


def build_row_totais_html(totais):
    """Linha de totais no fim da tabela comparativa — soma de cada coluna;
    a variação é recalculada a partir dos totais, não é soma/média das
    variações individuais.

    `linha-total-dash` (além de `tr-total`, que só dá o estilo) é a mesma
    classe que o JS genérico do dashboard (templates/dashboard_shell.html)
    usa pra manter uma linha sempre visível e fixada no fim da tabela — mas
    os NÚMEROS agora vêm de [data-card]/[data-card-var] (ver
    recalcularTotalComparativa), recalculados a partir das linhas visíveis a
    cada filtro de Coordenador/Supervisor. `totais` aqui é só o estado
    inicial (sem filtro, a empresa/bloco inteiro) — o mesmo valor que o JS
    recalcula no load da página, então a 1ª renderização já bate."""
    if not totais:
        return ''
    return f'''
            <tr class="tr-total linha-total-dash">
              <td class="l"><span class="total-lbl">Total</span></td>
              <td><span class="mid num dim" data-card="indic-ant">{fmt_int(totais['indic_anterior'])}</span></td>
              <td><span class="mid num" data-card="indic-atual">{fmt_int(totais['indic_atual'])}</span></td>
              <td>{_variacao_html_card(totais['indic_variacao'], 'indic', totais.get('indic_diff'))}</td>
              {_proj_html(totais, 'indic', card=True)}
              <td class="grp-start"><span class="mid num dim" data-card="contas-ant">{fmt_int(totais['contas_anterior'])}</span></td>
              <td><span class="mid num" data-card="contas-atual">{fmt_int(totais['contas_atual'])}</span></td>
              <td>{_variacao_html_card(totais['contas_variacao'], 'contas', totais.get('contas_diff'))}</td>
              {_proj_html(totais, 'contas', card=True)}
              <td class="grp-start"><span class="mid num dim" data-card="cred-ant">{fmt_int(totais['cred_anterior'])}</span></td>
              <td><span class="mid num" data-card="cred-atual">{fmt_int(totais['cred_atual'])}</span></td>
              <td>{_variacao_html_card(totais['cred_variacao'], 'cred', totais.get('cred_diff'))}</td>
              {_proj_html(totais, 'cred', card=True)}
            </tr>'''


def _saldo_card_item(label, diff, ant, atual):
    if diff < 0:
        cls = 'saldo-neg'
        txt = f'faltam {abs(diff)}' if abs(diff) != 1 else 'falta 1'
        ico = _SVG_DOWN
    elif diff > 0:
        cls = 'saldo-pos'
        txt = f'+{diff} além'
        ico = _SVG_UP
    else:
        cls = 'saldo-zero'
        txt = 'igualou'
        ico = _SVG_FLAT
    return (
        f'<div class="saldo-item {cls}">'
        f'<div class="saldo-lbl">{label}</div>'
        f'<div class="saldo-num"><span class="saldo-ico">{ico}</span>'
        f'<span class="saldo-val">{txt}</span></div>'
        f'<div class="saldo-detalhe">'
        f'<span class="saldo-ant">{fmt_int(ant)}</span>'
        f' <span class="saldo-seta">→</span> '
        f'<span class="saldo-atual">{fmt_int(atual)}</span></div>'
        f'</div>'
    )


def build_saldo_card_html(totais):
    if not totais:
        return ''
    items = [
        _saldo_card_item('Indicações', totais.get('indic_diff', 0),
                         totais.get('indic_anterior', 0), totais.get('indic_atual', 0)),
        _saldo_card_item('Contas Abertas', totais.get('contas_diff', 0),
                         totais.get('contas_anterior', 0), totais.get('contas_atual', 0)),
        _saldo_card_item('Credenciamento', totais.get('cred_diff', 0),
                         totais.get('cred_anterior', 0), totais.get('cred_atual', 0)),
    ]
    return (
        '<div class="saldo-section">'
        '<div class="saldo-header">'
        '<div class="saldo-titulo">Quanto falta para igualar o mês anterior</div>'
        '<div class="saldo-sub">Diferença entre o acumulado deste mês e o mesmo período do mês passado</div>'
        '</div>'
        f'<div class="saldo-card">{"".join(items)}</div>'
        '</div>'
    )


def _legenda_projecao(periodo, mes_atual_nome, mes_anterior_nome):
    """Explica Mesmo dia útil x Previsão de fechamento, abrindo pela margem
    de empate do mês (dias úteis do mês atual contra os do anterior) — é a
    frase que o supervisor precisa ler primeiro."""
    if not periodo:
        return ''
    from calculo.calculo_resumo import base_projecao, margem_empate
    base = base_projecao(periodo)
    _, du_mes, du_ant, _ = base
    m = margem_empate(base)
    atual, ant = mes_atual_nome.lower(), mes_anterior_nome.lower()
    if du_mes < du_ant:
        empate = (f"{mes_atual_nome} tem {du_mes} dias úteis e {ant} teve {du_ant}: para fechar igual, "
                  f"{atual} precisa produzir <b>{fmt_br(m, 1)}% a mais por dia</b>.")
    elif du_mes > du_ant:
        empate = (f"{mes_atual_nome} tem {du_mes} dias úteis e {ant} teve {du_ant}: fecha igual mesmo "
                  f"produzindo até <b>{fmt_br(abs(m), 1)}% a menos por dia</b>.")
    else:
        empate = f"{mes_atual_nome} e {ant} têm os mesmos {du_mes} dias úteis."
    return (f"{empate} <b>Mesmo dia útil</b>: o que já aconteceu, até o mesmo dia útil nos dois meses. "
            f"<b>Previsão de fechamento</b>: como {atual} termina se mantiver a média por dia, "
            f"contra {ant} fechado.")


def build_chart_resumo_html(chart_data):
    """Duas barras por dia: a de indicações (empilhada por status, com
    rótulo em cada segmento visível) e, ao lado, a de credenciamentos."""
    if not chart_data:
        return ''
    max_total = 1
    for d in chart_data:
        total_fve = sum(d.get(k, 0) for k, _ in ORDEM_FVE)
        max_total = max(max_total, total_fve, d.get('cred', 0))

    partes = []
    for d in chart_data:
        total_fve = sum(d.get(k, 0) for k, _ in ORDEM_FVE)
        altura_fve = (total_fve / max_total * 100) if max_total else 0
        altura_cred = (d.get('cred', 0) / max_total * 100) if max_total else 0

        segs = []
        for chave, var in ORDEM_FVE:
            qtd = d.get(chave, 0)
            if qtd > 0 and total_fve > 0:
                altura_seg = qtd / total_fve * 100
                # em pedaços muito pequenos o número não cabe dentro do
                # segmento (e vaza pro vizinho) — melhor omitir do que
                # sobrepor um segmento colorido no outro
                rotulo = f'<span class="seg-n">{qtd}</span>' if altura_seg >= 14 else ''
                segs.append(
                    f'<div class="bar-seg" style="background:var({var});height:{altura_seg:.1f}%">{rotulo}</div>'
                )
        segs_html = ''.join(segs)

        partes.append(f'''
      <div class="bar-pair-col">
        <div class="bar-pair">
          <div class="bar-col">
            <span class="top-n num">{total_fve}</span>
            <div class="bar-stack" style="height:{altura_fve:.1f}%">{segs_html}</div>
          </div>
          <div class="bar-col cred">
            <span class="top-n num">{d.get('cred', 0)}</span>
            <div class="bar-cred" style="height:{altura_cred:.1f}%"></div>
          </div>
        </div>
        <span class="day num">{d['dia']}</span>
      </div>''')
    return ''.join(partes)


def render_html_resumo(kpi, ano, mes):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_resumo_template.html')

    titular = kpi['titular']
    nivel = titular['nivel']

    if nivel == 'empresa':
        # não é uma pessoa — usa um título de seção em vez de nome próprio
        titular_primeiro_nome = 'Visão'
        titular_resto_nome = f"{titular['projeto']} · Empresa"
    else:
        nome_titular = str(titular['nome']).title()
        partes_nome = nome_titular.split()
        titular_primeiro_nome = partes_nome[0] if partes_nome else nome_titular
        titular_resto_nome = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

    linha_singular, linha_plural = kpi.get('linha_label', ('Consultor', 'Consultores'))
    tabela = kpi.get('tabela_comparativa') or []
    totais = kpi.get('tabela_totais')
    periodo = kpi.get('periodo')
    periodo_contas = kpi.get('periodo_contas')
    periodo_cred = kpi.get('periodo_cred')
    data_max_abertura = kpi.get('data_max_abertura')
    data_max_credenciamento = kpi.get('data_max_credenciamento')

    if periodo:
        mes_atual_nome = MESES[periodo['atual'][0].month]
        mes_anterior_nome = MESES[periodo['anterior'][0].month]
        periodo_legenda = (
            f"Indicações — mesmo recorte de dias nos dois meses: {_fmt_periodo(periodo['atual'])} este mês, "
            f"{_fmt_periodo(periodo['anterior'])} no mês passado. Nunca conta o dia de hoje, "
            f"porque de manhã (quando o boletim é gerado) ele ainda não tem nada lançado."
        )
    else:
        mes_atual_nome = mes_anterior_nome = ''
        periodo_legenda = ''

    # Contas/credenciamento vêm do Portal AK, que atualiza com atraso — cada
    # um usa seu próprio corte (a data até onde aquele dado já está
    # atualizado, ver data_max_abertura/data_max_credenciamento) alinhado
    # por DIAS ÚTEIS decorridos, não o mesmo recorte de "ontem" das
    # indicações — senão o mês corrente pareceria em queda só por o Portal
    # ainda não ter processado os últimos dias.
    def _legenda_portal(periodo_p, rotulo):
        if not periodo_p:
            return ''
        return (
            f"{rotulo} — por dias úteis: {_fmt_periodo(periodo_p['atual'])} este mês equivale a "
            f"{_fmt_periodo(periodo_p['anterior'])} no mês passado (mesma quantidade de dias úteis)."
        )

    periodo_legenda_contas = _legenda_portal(periodo_contas, 'Contas abertas')
    periodo_legenda_cred = _legenda_portal(periodo_cred, 'Credenciamento')
    proj_legenda = _legenda_projecao(periodo, mes_atual_nome, mes_anterior_nome)

    ctx = dict(kpi)
    ctx.update({
        'font_faces_css': _FONT_FACES_CSS,
        'ano': ano,
        'mes_nome': MESES[mes],
        'titular_primeiro_nome': titular_primeiro_nome,
        'titular_resto_nome': titular_resto_nome,
        'coordenador': str(titular.get('coordenador') or '').title(),
        'projeto': titular['projeto'],
        'papel_label': PAPEL_POR_NIVEL[nivel],
        'mostrar_upline': bool(titular.get('coordenador')),
        'mostrar_dias': titular.get('dias_trab') is not None,
        'dias_trab': titular.get('dias_trab'),
        'dias_proj': titular.get('dias_proj'),
        'data_geracao': f"{datetime.now().day:02d} de {MESES[datetime.now().month].lower()} de {datetime.now().year}",
        'chart_html': build_chart_resumo_html(kpi['fve']['chart']),
        'linha_singular': linha_singular,
        'linha_plural': linha_plural,
        'periodo_legenda': periodo_legenda,
        'periodo_legenda_contas': periodo_legenda_contas,
        'periodo_legenda_cred': periodo_legenda_cred,
        'proj_legenda': proj_legenda,
        'mes_atual_nome': mes_atual_nome,
        'mes_anterior_nome': mes_anterior_nome,
        'linha_total': len(tabela),
        'mostrar_tabela': bool(tabela),
        'saldo_card_html': build_saldo_card_html(totais),
        'rows_comparativa_html': build_rows_comparativa_html(tabela) + build_row_totais_html(totais),
        'data_max_abertura_label': _fmt_data(data_max_abertura),
        'data_max_credenciamento_label': _fmt_data(data_max_credenciamento),
        'fmt_br': fmt_br,
        'fmt_int': fmt_int,
    })
    return template.render(**ctx)
