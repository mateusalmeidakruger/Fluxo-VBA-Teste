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


# ─── Credenciamento indisponível (decisão de 2026-10-30) ────────────────
# Quando o Portal AK ainda não tem nenhum dia útil do mês analisado (ver
# calculo_resumo.credenciamento_indisponivel), o kpi, cada linha e o total
# chegam com `cred_indisponivel` + `cred_mes_ref` + `cred_data_max`. Aí toda
# parte de credenciamento do Comparativo some (grupo de colunas, células,
# item do card de saldo, barras do gráfico, "atualizado até") e no lugar
# entra este aviso. Sem a marca, nada muda na saída.
def cred_indisponivel(d):
    return bool(d and d.get('cred_indisponivel'))


def aviso_cred_indisponivel_txt(d):
    _ano, mes = d['cred_mes_ref']
    data_max = d.get('cred_data_max')
    ate = f" (atualizado até {data_max.day:02d}/{data_max.month:02d})" if data_max else ''
    return (f"o Portal ainda não tem dados de {MESES[mes].lower()}{ate}. A comparação volta assim que "
            f"houver pelo menos 1 dia útil do mês.")


def aviso_cred_indisponivel_html(d, classe='cred-aviso'):
    """Aviso curto no lugar do credenciamento. Estilo inline (não vai pro
    CSS do boletim) pra o HTML do caso normal continuar byte a byte igual.
    No card de saldo (`saldo-aviso`) ele ocupa uma célula do grid, sem margem."""
    margem = '0' if classe == 'saldo-aviso' else '0 0 12px'
    return (f'<div class="{classe}" role="note" style="background:var(--c-cred-soft,#FCE7F3);'
            f'border-left:3px solid var(--c-cred,#DB2777);border-radius:0 8px 8px 0;padding:8px 12px;'
            f'margin:{margem};font-size:11.5px;line-height:1.5;color:var(--ink-2,#334155)">'
            f'<b style="color:var(--ink,#0F172A)">Credenciamento · Portal AK:</b> '
            f'{aviso_cred_indisponivel_txt(d)}</div>')


# ─── Tabela comparativa por pessoa — indicações (FVE) e contas abertas
# (Produção/Portal AK) lado a lado na mesma linha ───────────────────────
def _attrs_totais(r):
    """data-* com os totais "de/pra" da linha — o dashboard (Coordenador/
    Empresa) soma esses atributos de toda linha VISÍVEL pra recalcular a
    linha de Total ao vivo conforme o filtro de Coordenador/Supervisor (ver
    build_row_totais_html e templates/dashboard_shell.html,
    recalcularTotalComparativa). `-proj`/`-cheio` alimentam a coluna
    "Previsão de fechamento" do Total (projeção x mês anterior fechado)."""
    if cred_indisponivel(r):
        # sem credenciamento (ver aviso_cred_indisponivel_html): sem célula
        # de cred na linha de Total, então nada de data-cred-* pra somar
        return (
            f'data-indic-ant="{r["indic_anterior"]}" data-indic-atual="{r["indic_atual"]}" '
            f'data-contas-ant="{r["contas_anterior"]}" data-contas-atual="{r["contas_atual"]}" '
            f'data-indic-proj="{r.get("indic_proj", 0):.4f}" data-indic-cheio="{r.get("indic_cheio", 0)}" '
            f'data-contas-proj="{r.get("contas_proj", 0):.4f}" data-contas-cheio="{r.get("contas_cheio", 0)}"'
        )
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


def _cells_cred_html(r):
    """4 células do grupo Credenciamento de uma linha — vazio quando o
    credenciamento está indisponível (o <thead> também tira o grupo, ver
    templates/boletim_resumo_template.html e render_interativo._thead_resumo_html)."""
    if cred_indisponivel(r):
        return ''
    return f'''
              <td class="grp-start"><span class="mid num dim">{fmt_int(r['cred_anterior'])}</span></td>
              <td><span class="mid num">{fmt_int(r['cred_atual'])}</span></td>
              <td>{_variacao_html(r['cred_variacao'], r.get('cred_diff'))}</td>
              {_proj_html(r, 'cred')}'''


def _ativos_html(n):
    """Subtítulo "N executivos ativos" da linha agregada (supervisor/
    coordenador) — ver calculo.executivos_ativos."""
    return f'<span class="st exec-ativos">{fmt_int(n)} executivo{"" if n == 1 else "s"} ativo{"" if n == 1 else "s"}</span>'


def build_rows_comparativa_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls = status_class(r['status'])
        # data-ativos entra na soma do Total do dashboard (dashboard_shell.html,
        # somarAtributosDeLinhas) junto com os outros data-*
        attr_ativos = f' data-ativos="{r["ativos"]}"' if 'ativos' in r else ''
        sub_ativos = _ativos_html(r['ativos']) if 'ativos' in r else ''
        partes.append(f'''
            <tr {_attrs_totais(r)}{attr_ativos}>
              <td class="l">
                <div class="nm">
                  <div class="av {cls}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome']}</span>
                    <span class="st {cls}">{r['status']}</span>{sub_ativos}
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
              {_proj_html(r, 'contas')}{_cells_cred_html(r)}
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


def _cells_cred_total_html(totais):
    """Mesmo `_cells_cred_html`, pra linha de Total (com os data-card que o
    JS recalcula) — vazio quando o credenciamento está indisponível."""
    if cred_indisponivel(totais):
        return ''
    return f'''
              <td class="grp-start"><span class="mid num dim" data-card="cred-ant">{fmt_int(totais['cred_anterior'])}</span></td>
              <td><span class="mid num" data-card="cred-atual">{fmt_int(totais['cred_atual'])}</span></td>
              <td>{_variacao_html_card(totais['cred_variacao'], 'cred', totais.get('cred_diff'))}</td>
              {_proj_html(totais, 'cred', card=True)}'''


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
    # executivos ativos: [data-card="ativos"] é recalculado pelo filtro do
    # dashboard a partir do data-ativos das linhas visíveis
    sub_ativos = (f'<span class="exec-ativos-total"><span data-card="ativos">{fmt_int(totais["ativos"])}</span>'
                  f' executivos ativos</span>') if 'ativos' in totais else ''
    return f'''
            <tr class="tr-total linha-total-dash">
              <td class="l"><span class="total-lbl">Total</span>{sub_ativos}</td>
              <td><span class="mid num dim" data-card="indic-ant">{fmt_int(totais['indic_anterior'])}</span></td>
              <td><span class="mid num" data-card="indic-atual">{fmt_int(totais['indic_atual'])}</span></td>
              <td>{_variacao_html_card(totais['indic_variacao'], 'indic', totais.get('indic_diff'))}</td>
              {_proj_html(totais, 'indic', card=True)}
              <td class="grp-start"><span class="mid num dim" data-card="contas-ant">{fmt_int(totais['contas_anterior'])}</span></td>
              <td><span class="mid num" data-card="contas-atual">{fmt_int(totais['contas_atual'])}</span></td>
              <td>{_variacao_html_card(totais['contas_variacao'], 'contas', totais.get('contas_diff'))}</td>
              {_proj_html(totais, 'contas', card=True)}{_cells_cred_total_html(totais)}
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
        # credenciamento indisponível: o aviso ocupa o lugar do 3º item. Não
        # leva a classe .saldo-item, então o JS do dashboard (que acha os
        # itens por posição: indic, contas, cred) só recalcula os 2 primeiros.
        aviso_cred_indisponivel_html(totais, 'saldo-aviso') if cred_indisponivel(totais) else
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


def _nomes_meses(periodo):
    """(mês atual, mês anterior) por extenso, a partir da janela do Comparativo."""
    return MESES[periodo['atual'][0].month], MESES[periodo['anterior'][0].month]


def _frase_empate(periodo):
    """Margem de empate do mês (dias úteis do mês atual contra os do
    anterior) — a única explicação que fica SEMPRE visível acima da tabela;
    o resto foi pro glossário (botão "?"), ver glossario_comparativo_html."""
    if not periodo:
        return ''
    from calculo.calculo_resumo import base_projecao, margem_empate
    base = base_projecao(periodo)
    _, du_mes, du_ant, _ = base
    m = margem_empate(base)
    mes_atual_nome, mes_anterior_nome = _nomes_meses(periodo)
    atual, ant = mes_atual_nome.lower(), mes_anterior_nome.lower()
    if du_mes < du_ant:
        return (f"{mes_atual_nome} tem {du_mes} dias úteis e {ant} teve {du_ant}: para fechar igual, "
                f"{atual} precisa produzir <b>{fmt_br(m, 1)}% a mais por dia</b>.")
    if du_mes > du_ant:
        return (f"{mes_atual_nome} tem {du_mes} dias úteis e {ant} teve {du_ant}: fecha igual mesmo "
                f"produzindo até <b>{fmt_br(abs(m), 1)}% a menos por dia</b>.")
    return f"{mes_atual_nome} e {ant} têm os mesmos {du_mes} dias úteis."


def cabecalho_tabela_comparativa_html(kpi, rotulo_singular, rotulo_plural=None, total_linhas=None):
    """Título da tabela comparativa (mês x mês anterior, por quem), subtítulo
    com o dia útil, frase de empate e o botão "?" que abre o glossário.
    Usado no boletim (aba Geral) e nas abas extras do dashboard da Empresa
    (ver interface._gerar_nivel_empresa), pra todas lerem igual."""
    periodo = kpi.get('periodo')
    por = rotulo_singular.lower()
    if periodo:
        from calculo.calculo_resumo import base_projecao
        n, du_mes, _, _ = base_projecao(periodo)
        mes_atual_nome, mes_anterior_nome = _nomes_meses(periodo)
        titulo = f"{mes_atual_nome} x {mes_anterior_nome}, por {por}"
        sub = (f"Mês completo ({du_mes} dias úteis)" if n >= du_mes
               else f"Até o {n}º dia útil e previsão de fechamento")
    else:
        titulo, sub = f"Comparativo por {por}", ''
    if total_linhas is not None and rotulo_plural:
        sub = f"{sub} · <span class=\"cnt\">{total_linhas} {rotulo_plural.lower()}</span>" if sub \
            else f"<span class=\"cnt\">{total_linhas} {rotulo_plural.lower()}</span>"
    empate = _frase_empate(periodo)
    return (
        '<div class="cmp-head">'
        '<div class="cmp-head-txt">'
        f'<div class="cmp-tt">{titulo}</div>'
        f'<div class="cmp-sub">{sub}</div>'
        '</div>'
        '<button type="button" class="cmp-ajuda" onclick="abrirGlossarioComparativo()" '
        'aria-label="O que significa cada coluna" title="O que significa cada coluna">?</button>'
        '</div>'
        + (f'<div class="tbl-note proj-note">{empate}</div>' if empate else '')
        + (aviso_cred_indisponivel_html(kpi) if cred_indisponivel(kpi) else '')
    )


def _legendas_periodo(kpi):
    """Recortes de data usados em cada métrica (indicações / contas /
    credenciamento) — antes ficavam acima da tabela, agora vão pro glossário.
    Contas/credenciamento usam corte próprio alinhado por DIAS ÚTEIS (ver
    calculo_resumo._janela_portal_equivalente) — senão o mês corrente
    pareceria em queda só por a fonte ainda não ter processado os últimos dias."""
    periodo = kpi.get('periodo')
    indic = (f"{_fmt_periodo(periodo['atual'])} este mês, contra {_fmt_periodo(periodo['anterior'])} "
             f"no mês passado") if periodo else ''

    def _p(periodo_p):
        if not periodo_p:
            return ''
        return (f"{_fmt_periodo(periodo_p['atual'])} este mês, contra {_fmt_periodo(periodo_p['anterior'])} "
                f"no mês passado (mesma quantidade de dias úteis)")

    return indic, _p(kpi.get('periodo_contas')), _p(kpi.get('periodo_cred'))


def glossario_comparativo_html(kpi):
    """Painel do botão "?" — um <dialog> no próprio arquivo (o boletim é um
    HTML solto que vai por e-mail; link pra outra página quebraria). O JS
    move o <dialog> pro <body> antes de abrir, porque no dashboard ele mora
    dentro do painel da aba Geral, que fica `hidden` quando outra aba está
    ativa. Fica 1x por arquivo (vem junto do miolo da aba Geral)."""
    periodo = kpi.get('periodo')
    totais = kpi.get('tabela_totais') or {}
    leg_indic, leg_contas, leg_cred = _legendas_periodo(kpi)
    data_cred = _fmt_data(kpi.get('data_max_credenciamento'))

    if periodo:
        from calculo.calculo_resumo import base_projecao
        n, du_mes, du_ant, _ = base_projecao(periodo)
        atual_nome, ant_nome = _nomes_meses(periodo)
        atual, ant = atual_nome.lower(), ant_nome.lower()
    else:
        n = du_mes = du_ant = 0
        atual = ant = ''

    ex_mesmo = ex_prev = ''
    if periodo and totais.get('contas_anterior') is not None:
        ca, cn = totais.get('contas_atual', 0), totais.get('contas_anterior', 0)
        proj, cheio = totais.get('contas_proj', 0), totais.get('contas_cheio', 0)
        ex_mesmo = (f'<div class="gl-ex">Neste boletim, contas abertas: <b>{fmt_int(ca)}</b> até o {n}º dia útil '
                    f'de {atual}, contra <b>{fmt_int(cn)}</b> no mesmo ponto de {ant} '
                    f'({_texto_variacao(totais.get("contas_variacao", 0))}).</div>')
        if n:
            ex_prev = (f'<div class="gl-ex">Neste boletim, contas abertas: {fmt_int(ca)} ÷ {n} dias úteis '
                       f'× {du_mes} dias úteis de {atual} = <b>{fmt_int(round(proj))}</b>, contra '
                       f'<b>{fmt_int(cheio)}</b> de {ant} fechado '
                       f'({_texto_variacao(totais.get("contas_proj_variacao", 0))}).</div>')

    def item(titulo, corpo):
        return f'<div class="gl-item"><h3>{titulo}</h3>{corpo}</div>'

    itens = [
        item('Mesmo dia útil',
             '<p>O que <b>já aconteceu</b>, comparado no mesmo ponto do mês: do dia 1 até o mesmo dia útil '
             'nos dois meses. Responde: <i>até aqui, estamos produzindo mais ou menos que no mês passado?</i></p>'
             '<p>A etiqueta embaixo do percentual mostra quanto falta para igualar o mês passado nesse mesmo '
             'ponto (<i>falta 12</i>) ou quanto já passou (<i>+12 além</i>).</p>' + ex_mesmo),
        item('Previsão de fechamento',
             '<p>Como o mês <b>termina</b> se mantiver a média por dia útil até agora, comparado com o mês '
             'passado <b>completo</b>. Embaixo do percentual: <i>previsão x mês passado fechado</i>.</p>'
             '<p class="gl-conta">acumulado ÷ dias úteis já passados × dias úteis do mês</p>'
             '<p>É uma estimativa: nos primeiros dias do mês ela oscila bastante; na segunda quinzena tende a '
             'ficar alguns por cento acima do real, porque o fim do mês costuma render menos por dia.</p>'
             + ex_prev),
        item('Por que as duas colunas podem discordar',
             f'<p>Quando os meses têm quantidades diferentes de dias úteis, dá para estar à frente no mesmo '
             f'dia útil e ainda assim fechar abaixo. {_frase_empate(periodo)}</p>' if periodo else
             '<p>Quando os meses têm quantidades diferentes de dias úteis, dá para estar à frente no mesmo '
             'dia útil e ainda assim fechar abaixo.</p>'),
        item('Indicações · Parceiro Santander',
             '<p>Indicações lançadas no Parceiro Santander (FVE), pela <b>data da indicação</b>. '
             'Nunca conta o dia de hoje: de manhã, quando o boletim é gerado, ele ainda não tem nada lançado.</p>'
             + (f'<p class="gl-per">Período: {leg_indic}.</p>' if leg_indic else '')),
        item('Contas abertas',
             '<p>Empresas com conta aberta no Parceiro Santander (FVE), pela <b>data da última atualização</b> '
             'do status. Cada CNPJ conta uma vez.</p>'
             + (f'<p class="gl-per">Período: {leg_contas}.</p>' if leg_contas else '')),
        item('Credenciamento · Portal AK',
             f'<p>O{aviso_cred_indisponivel_txt(kpi)[1:]}</p>' if cred_indisponivel(kpi) else
             '<p>Credenciamentos (GetNet) no Portal AK com status Digitado, Repescagem ou Validado, pela '
             '<b>data de credenciamento</b>. O Portal atualiza com alguns dias de atraso, então o corte é a '
             'última data já atualizada, e o mês passado é cortado no mesmo dia útil.</p>'
             + (f'<p class="gl-per">Atualizado até {data_cred}. Período: {leg_cred}.</p>' if leg_cred else '')),
        item('Dias úteis',
             f'<p>Segunda a sexta, sem feriados nacionais oficiais. Feriados municipais e estaduais não são '
             f'descontados.'
             + (f' {atual.capitalize()} tem {du_mes} dias úteis; {ant} teve {du_ant}.' if periodo else '')
             + '</p>'),
        item('Setas, cores e linha Total',
             '<p><span class="gl-up">Verde</span> subiu, <span class="gl-down">vermelho</span> caiu. '
             'A linha <b>Total</b> soma as linhas visíveis — com filtro, ela se recalcula — e o percentual '
             'do total é refeito a partir das somas, não é a média dos percentuais.</p>'),
        item('Por que os totais podem não bater com os cards',
             '<p>Quando quem lidera a equipe também indica ou abre contas pessoalmente, essa produção entra '
             'nos cards mas não vira linha na tabela, que mostra só a equipe. E quem foi desligado mas teve '
             'produção no período soma nos cards sem aparecer na lista.</p>'),
    ]
    return (
        '<dialog id="glossario-comparativo" class="glossario" aria-labelledby="gl-titulo">'
        '<div class="gl-top"><h2 id="gl-titulo">Como ler o Comparativo</h2>'
        '<form method="dialog"><button class="gl-fechar" aria-label="Fechar glossário">Fechar</button></form>'
        '</div>'
        f'<div class="gl-corpo">{"".join(itens)}</div>'
        '</dialog>'
        '<script>'
        'function abrirGlossarioComparativo(){'
        'var d=document.getElementById("glossario-comparativo");if(!d)return;'
        'if(d.parentNode!==document.body)document.body.appendChild(d);'
        'if(!d.dataset.pronto){d.dataset.pronto="1";'
        'd.addEventListener("click",function(e){if(e.target===d)d.close();});}'
        'if(d.showModal){d.showModal();}else{d.setAttribute("open","");}'
        '}'
        '</script>'
    )


def _texto_variacao(v):
    if v > 0:
        return f"+{fmt_br(v, 1)}%"
    if v < 0:
        return f"−{fmt_br(abs(v), 1)}%"
    return "0,0%"


def _barra_cred_html(d, altura_cred):
    if 'cred' in d and d['cred'] is None:
        return ''
    return f'''
          <div class="bar-col cred">
            <span class="top-n num">{d.get('cred', 0)}</span>
            <div class="bar-cred" style="height:{altura_cred:.1f}%"></div>
          </div>'''


def build_chart_resumo_html(chart_data):
    """Duas barras por dia: a de indicações (empilhada por status, com
    rótulo em cada segmento visível) e, ao lado, a de credenciamentos."""
    if not chart_data:
        return ''
    max_total = 1
    for d in chart_data:
        total_fve = sum(d.get(k, 0) for k, _ in ORDEM_FVE)
        # 'cred' None = credenciamento indisponível (ver
        # calculo_resumo._com_tabela_comparativa): sem a barra rosa
        max_total = max(max_total, total_fve, d.get('cred') or 0)

    partes = []
    for d in chart_data:
        total_fve = sum(d.get(k, 0) for k, _ in ORDEM_FVE)
        altura_fve = (total_fve / max_total * 100) if max_total else 0
        altura_cred = ((d.get('cred') or 0) / max_total * 100) if max_total else 0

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
          </div>{_barra_cred_html(d, altura_cred)}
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
        mes_atual_nome, mes_anterior_nome = _nomes_meses(periodo)
    else:
        mes_atual_nome = mes_anterior_nome = ''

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
        'cabecalho_tabela_html': cabecalho_tabela_comparativa_html(
            kpi, linha_singular, linha_plural, len(tabela)),
        'glossario_html': glossario_comparativo_html(kpi),
        'mes_atual_nome': mes_atual_nome,
        'mes_anterior_nome': mes_anterior_nome,
        'linha_total': len(tabela),
        'mostrar_tabela': bool(tabela),
        'saldo_card_html': build_saldo_card_html(totais),
        'rows_comparativa_html': build_rows_comparativa_html(tabela) + build_row_totais_html(totais),
        'data_max_abertura_label': _fmt_data(data_max_abertura),
        'data_max_credenciamento_label': (None if cred_indisponivel(kpi)
                                          else _fmt_data(data_max_credenciamento)),
        'fmt_br': fmt_br,
        'fmt_int': fmt_int,
    })
    return template.render(**ctx)
