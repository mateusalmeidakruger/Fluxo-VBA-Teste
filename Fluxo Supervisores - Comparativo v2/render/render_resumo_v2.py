"""Componentes puros (funcoes -> str de HTML) do Comparativo v2.
Sem Jinja, sem CSS: so classes semanticas `v2-*`. Reaproveita helpers do v1."""
from html import escape

from calculo.calculo_resumo import margem_empate
from .render import fmt_br, fmt_int, status_class
from .render_resumo import _attrs_totais, _fmt_periodo, build_chart_resumo_html

_SVG_UP = '<svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M5 1.2 9 7.6H1Z" fill="currentColor"/></svg>'
_SVG_DOWN = '<svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M5 8.8 1 2.4h8Z" fill="currentColor"/></svg>'
_SVG_FLAT = '<svg viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><rect x="1" y="4.3" width="8" height="1.4" rx="0.7" fill="currentColor"/></svg>'

# ordem de exibicao: chave interna, rotulo
METRICAS = [('contas', 'Contas abertas'), ('cred', 'Credenciamento'), ('indic', 'Indicações')]
SEM_BASE = -9999  # data-*-pv de linha sem mes anterior (vai pro fim da ordenacao)


def seta_variacao(v, novo=False, attr=''):
    """Seta + sinal + texto. `attr` entra no <span> raiz (ex.: data-v2-var)."""
    extra = f' {attr}' if attr else ''
    if novo:
        return f'<span class="v2-var up"{extra}>{_SVG_UP}<span>novo</span></span>'
    v = v or 0
    if round(v, 1) > 0:
        return f'<span class="v2-var up"{extra}>{_SVG_UP}<span>+{fmt_br(v, 1)}%</span></span>'
    if round(v, 1) < 0:
        return f'<span class="v2-var down"{extra}>{_SVG_DOWN}<span>−{fmt_br(abs(v), 1)}%</span></span>'
    return f'<span class="v2-var flat"{extra}>{_SVG_FLAT}<span>0,0%</span></span>'


def frase_empate(base, mes_atual, mes_ant):
    _, du_mes, du_ant, _ = base
    m = margem_empate(base)
    cab = f'{mes_atual} tem {du_mes} dias úteis contra {du_ant} de {mes_ant}'
    if m > 0:
        corpo = (f'para empatar, o ritmo diário precisa ficar +{fmt_br(m, 1)}% '
                 f'acima da média de {mes_ant}.')
    elif m < 0:
        corpo = (f'empata mesmo com ritmo até {fmt_br(abs(m), 1)}% abaixo '
                 f'da média de {mes_ant}.')
    else:
        corpo = 'ritmo igual fecha igual.'
    return f'<p class="v2-empate">{cab}: {corpo}</p>'


def _proj_var(r, m):
    """Variacao da projecao contra o mes anterior fechado; None se nao ha base."""
    if not r.get(f'{m}_cheio', 0):
        return None
    return r.get(f'{m}_proj_variacao', 0)


def _seta_proj(r, m, attr=''):
    pv = _proj_var(r, m)
    return seta_variacao(pv, novo=pv is None and r.get(f'{m}_proj', 0) > 0, attr=attr)


_TERMO_CARD = {'contas': 'contas', 'cred': 'cred', 'indic': 'indicacoes'}


def hero_html(totais, base_contas, mes_atual, mes_ant, botao=lambda chave: ''):
    cards = []
    for m, rotulo in METRICAS:
        proj = totais.get(f'{m}_proj', 0)
        cheio = totais.get(f'{m}_cheio', 0)
        seta = _seta_proj(totais, m, f'data-v2-var="{m}-proj"')
        ritmo = seta_variacao(totais.get(f'{m}_variacao', 0), attr=f'data-v2-var="{m}-ritmo"')
        cls = 'v2-card v2-card--principal' if m == 'contas' else 'v2-card'
        cards.append(
            f'<article class="{cls}" data-v2-card="{m}">'
            f'<header class="v2-card-topo"><h3 class="v2-card-titulo">{rotulo}</h3>{botao(_TERMO_CARD[m])}</header>'
            f'<div class="v2-card-proj"><span class="v2-card-rotulo">Projeção do mês {botao("proj")}</span>'
            f'<strong class="v2-card-num" data-v2="{m}-proj">{fmt_int(round(proj))}</strong>{seta}</div>'
            f'<p class="v2-card-vs">vs <span data-v2="{m}-cheio">{fmt_int(cheio)}</span> em {escape(mes_ant)} fechado</p>'
            f'<p class="v2-card-ritmo"><span>Ritmo nos mesmos dias úteis</span>{ritmo}</p>'
            f'</article>')
    return f'<section class="v2-hero">{"".join(cards)}</section>'


def _diff_texto(diff):
    """Forma unica da diferenca (tabela e bloco de ritmo): ('classe', 'texto')."""
    diff = diff or 0
    if diff < 0:
        return 'falta', f'−{fmt_int(abs(diff))} · falta'
    if diff > 0:
        return 'alem', f'+{fmt_int(diff)} · além'
    return 'igual', '0 · igualou'


def _diff_tag(diff):
    """Célula da tabela: texto neutro (a seta fica na Var. ritmo ao lado)."""
    if diff is None:
        return ''
    cls, txt = _diff_texto(diff)
    return f'<span class="v2-diff {cls}">{txt}</span>'


def _diff_seta(diff):
    """Bloco de ritmo: seta + sinal + texto, como toda cor de direção."""
    cls, txt = _diff_texto(diff)
    seta = {'falta': _SVG_DOWN, 'alem': _SVG_UP, 'igual': _SVG_FLAT}[cls]
    return f'<span class="v2-diff {cls}">{seta}<span>{txt}</span></span>'


def ritmo_html(totais, periodos):
    """`periodos` = {'indic': kpi['periodo'], 'contas': kpi['periodo_contas'],
    'cred': kpi['periodo_cred']}; mostra a janela 'atual' de cada metrica."""
    linhas = []
    for m, rotulo in METRICAS:
        per = periodos[m]['atual']
        linhas.append(
            f'<li class="v2-ritmo-linha"><span class="v2-ritmo-nome">{rotulo}</span>'
            f'<span class="v2-ritmo-nums">{fmt_int(totais.get(f"{m}_anterior", 0))} → '
            f'<strong>{fmt_int(totais.get(f"{m}_atual", 0))}</strong></span>'
            f'{_diff_seta(totais.get(f"{m}_diff"))}'
            f'<span class="v2-ritmo-periodo">{_fmt_periodo(per)}</span></li>')
    return f'<ul class="v2-ritmo">{"".join(linhas)}</ul>'


_FVE_ROTULOS = [('aberta', 'Conta aberta'), ('banco', 'Em análise no banco'),
                ('ak', 'Pendente na AK'), ('web', 'Abertura web'), ('negada', 'Negada')]


def barra_fve_html(totais_fve, pct):
    segs, leg = [], []
    for k, rotulo in _FVE_ROTULOS:
        p = pct.get(k, 0) or 0
        n = totais_fve.get(k, 0) or 0
        segs.append(f'<span class="v2-seg v2-seg--{k}" style="width:{p:.2f}%"></span>')
        leg.append(f'<li class="v2-leg v2-leg--{k}"><span class="v2-leg-cor"></span>{rotulo} '
                   f'<strong>{fmt_int(n)}</strong> <span class="v2-leg-pct">{fmt_br(p, 1)}%</span></li>')
    return (f'<div class="v2-fve"><div class="v2-barra" role="img" aria-label="Distribuição das indicações">'
            f'{"".join(segs)}</div><ul class="v2-legenda">{"".join(leg)}</ul></div>')


def grafico_html(chart):
    dica = '<p class="v2-grafico-dica" hidden>◂ deslize para ver dias anteriores</p>'
    return (f'<div class="v2-grafico-wrap"><div class="v2-grafico" tabindex="0">'
            f'{build_chart_resumo_html(chart)}</div>{dica}</div>')


def _tds_metricas(r, mes_ant, mes_atual, card=False):
    out = []
    for m, rotulo in METRICAS:
        def td(rot, conteudo, extra=''):
            return (f'<td class="v2-td{extra}" data-grupo="{rotulo}" '
                    f'data-rotulo="{escape(rot)}">{conteudo}</td>')
        proj, cheio = r.get(f'{m}_proj', 0), r.get(f'{m}_cheio', 0)
        if card:
            a_ant, a_atual = f' data-card="{m}-ant"', f' data-card="{m}-atual"'
            a_var, a_proj = f'data-card-var="{m}"', f'data-card-proj="{m}"'
            n_proj = f'<span data-card="{m}-proj">{fmt_int(round(proj))}</span>'
            n_cheio = f'<span data-card="{m}-cheio">{fmt_int(cheio)}</span>'
        else:
            a_ant = a_atual = a_var = a_proj = ''
            n_proj, n_cheio = fmt_int(round(proj)), fmt_int(cheio)
        var = seta_variacao(r.get(f'{m}_variacao', 0), attr=a_var)
        var += _diff_tag(r.get(f'{m}_diff'))
        out.append(td(mes_ant, f'<span class="v2-num dim"{a_ant}>{fmt_int(r[f"{m}_anterior"])}</span>'))
        out.append(td(mes_atual, f'<span class="v2-num"{a_atual}>{fmt_int(r[f"{m}_atual"])}</span>'))
        out.append(td('Var. ritmo', var))
        out.append(td('Proj. mês', f'{_seta_proj(r, m, a_proj)}'
                      f'<span class="v2-proj-n">{n_proj} x {n_cheio}</span>', ' v2-td-proj'))
    return ''.join(out)


def _pv(r, m):
    if not r.get(f'{m}_cheio', 0):
        return SEM_BASE
    return r.get(f'{m}_proj_variacao', 0)


def linhas_html(linhas, mes_ant='Anterior', mes_atual='Atual'):
    """`mes_ant`/`mes_atual`: nomes de exibicao para o data-rotulo do layout de cartao."""
    partes = []
    for r in linhas:
        cls = status_class(r['status'])
        pvs = ' '.join(f'data-{m}-pv="{_pv(r, m):.4f}"' if _pv(r, m) != SEM_BASE
                       else f'data-{m}-pv="{SEM_BASE}"' for m in ('contas', 'cred', 'indic'))
        partes.append(
            f'<tr {_attrs_totais(r)} {pvs} data-nome="{escape(r["nome"], quote=True)}">'
            f'<td class="v2-td-nome"><span class="v2-av {cls}">{escape(r["ini"])}</span>'
            f'<span class="v2-nome"><span class="v2-n">{escape(r["nome"])}</span>'
            f'<span class="v2-st {cls}">{escape(r["status"] or "")}</span></span></td>'
            f'{_tds_metricas(r, mes_ant, mes_atual)}</tr>')
    return ''.join(partes)


def total_html(totais, mes_ant='Anterior', mes_atual='Atual'):
    return ('<tr class="v2-total linha-total-dash"><td class="v2-td-nome"><span class="v2-n">Total</span></td>'
            f'{_tds_metricas(totais, mes_ant, mes_atual, card=True)}</tr>')


def ordena_linhas(linhas):
    """proj_variacao crescente; sem base (cheio == 0) no fim; desempate por nome."""
    return sorted(linhas, key=lambda r: (r.get('contas_cheio', 0) == 0,
                                         r.get('contas_proj_variacao', 0), r['nome']))


def thead_v2(kpi, rotulo):
    """<tr>s do <thead> (1 + 12 colunas): nome + Contas/Credenciamento/Indicações x
    anterior/atual/Var. ritmo/Proj. mês. Os botões `data-ordena` (cabeçalho clicável,
    só aparece >= 900px) usam as mesmas chaves do "Ordenar por" (ver _interacao.html)."""
    from .render import MESES
    per = kpi.get('periodo')
    mes_atual = MESES[per['atual'][0].month] if per else 'Atual'
    mes_ant = MESES[per['anterior'][0].month] if per else 'Anterior'

    def btn(chave, texto):
        return f'<button type="button" class="v2-th-btn" data-ordena="{chave}">{texto}</button>'

    grupos = ''.join(f'<th class="v2-th-grupo" colspan="4" scope="colgroup">{rot}</th>' for _m, rot in METRICAS)
    folhas = []
    for m, _rot in METRICAS:
        ritmo = btn('contas-ritmo', 'Var. ritmo') if m == 'contas' else 'Var. ritmo'
        folhas.append(
            f'<th class="v2-th-ini" scope="col"><abbr title="{escape(mes_ant)}">{escape(mes_ant[:3])}</abbr></th>'
            f'<th scope="col"><abbr title="{escape(mes_atual)}">{escape(mes_atual[:3])}</abbr></th>'
            f'<th scope="col">{ritmo}</th>'
            f'<th class="v2-th-proj" scope="col">{btn(f"{m}-pv", "Proj. mês")}</th>')
    return (f'<tr><th class="v2-th-nome" rowspan="2" scope="col">{btn("nome", escape(rotulo))}</th>{grupos}</tr>'
            f'<tr>{"".join(folhas)}</tr>')


def hero_aba_html(totais, base_contas, mes_atual, mes_ant):
    """Hero das abas filtráveis (Coordenador/Empresa): mesma marcação do hero_html,
    dentro de um bloco `data-v2-recalc` que o shell recalcula a partir das linhas
    visíveis a cada filtro (soma de data-<m>-proj/-cheio/-ant/-atual)."""
    from .glossario_v2 import glossario_botao
    return (f'<section class="v2-bloco v2-hero-aba" data-v2-recalc>'
            f'<h2 class="v2-titulo">Fechamento projetado</h2>'
            f'<p class="v2-sub">Soma das linhas da lista abaixo; acompanha os filtros.</p>'
            f'{hero_html(totais, base_contas, mes_atual, mes_ant, botao=glossario_botao)}'
            f'<div class="v2-empate-linha">{frase_empate(base_contas, mes_atual, mes_ant)}'
            f'{glossario_botao("empate")}</div></section>')


# ─── Página completa ───────────────────────────────────────────────────
def _nome_titulo(s):
    return ' '.join(p if p.lower() in ('de', 'da', 'do', 'das', 'dos', 'e') else p.capitalize()
                    for p in str(s or '').lower().split())


def render_html_resumo_v2(kpi, ano, mes):
    """Mesma assinatura de render_resumo.render_html_resumo. HTML completo
    com um único <style> e um único <body> (render_interativo extrai os dois)."""
    import os
    from datetime import datetime
    from jinja2 import Environment, FileSystemLoader
    from calculo.calculo_resumo import base_projecao
    from .render import MESES
    from .render_resumo import PAPEL_POR_NIVEL, _fmt_data
    from .glossario_v2 import glossario_botao, secao_glossario_html

    titular = kpi['titular']
    nivel = titular['nivel']
    if nivel == 'empresa':
        nome_cab = 'Visão'
        nome_resto = f"{titular['projeto']} · Empresa"
        papel = ''
    else:
        nome_cab = _nome_titulo(titular['nome'])
        nome_resto = ''
        papel = f"{PAPEL_POR_NIVEL[nivel]} {titular['projeto']}"

    periodo, p_contas, p_cred = kpi['periodo'], kpi['periodo_contas'], kpi['periodo_cred']
    mes_atual = MESES[periodo['atual'][0].month]
    mes_ant = MESES[periodo['anterior'][0].month]
    mes_ant_min = mes_ant.lower()
    base = base_projecao(p_contas)
    n_du, du_mes, du_ant, _ = base
    totais = kpi.get('tabela_totais') or {}
    tabela = ordena_linhas(kpi.get('tabela_comparativa') or [])
    singular, plural = kpi.get('linha_label', ('Consultor', 'Consultores'))

    dias_trab = titular.get('dias_trab')
    dias_proj = titular.get('dias_proj')
    if dias_trab is None:
        dias_trab, dias_proj = n_du, du_mes
    fim = periodo['atual'][1]

    def _per(p):
        return f"{_fmt_periodo(p['atual'])} × {_fmt_periodo(p['anterior'])}"

    periodos_nota = [('Indicações', _per(periodo)), ('Contas abertas', _per(p_contas)),
                     ('Credenciamento', _per(p_cred))]
    portal = []
    if kpi.get('data_max_abertura'):
        portal.append(f"contas abertas até {_fmt_data(kpi['data_max_abertura'])}")
    if kpi.get('data_max_credenciamento'):
        portal.append(f"credenciamento até {_fmt_data(kpi['data_max_credenciamento'])}")

    exemplo = {'mes_atual': mes_atual.lower(), 'mes_ant': mes_ant_min, 'du_mes': du_mes,
               'du_ant': du_ant, 'atual': totais.get('contas_atual', 0), 'n': n_du,
               'proj': round(totais.get('contas_proj', 0)), 'cheio': totais.get('contas_cheio', 0)}

    fve = kpi['fve']
    agora = datetime.now()
    env = Environment(loader=FileSystemLoader(os.path.join(
        os.path.dirname(os.path.dirname(__file__)), 'templates')), autoescape=True)
    return env.get_template('comparativo_v2/pagina.html').render(
        ano=ano, mes_nome=MESES[mes], nome_cab=nome_cab, nome_resto=nome_resto, papel=papel,
        coordenador=_nome_titulo(titular.get('coordenador')) if titular.get('coordenador') else '',
        atualizado=f'{fim.day:02d}/{fim.month:02d}', dias_trab=dias_trab, dias_proj=dias_proj,
        ativos=fmt_int(kpi['equipe'].get('ativos', 0)),
        mes_atual=mes_atual, mes_ant=mes_ant, mes_ant_min=mes_ant_min,
        hero=hero_html(totais, base, mes_atual, mes_ant_min, botao=glossario_botao),
        empate=frase_empate(base, mes_atual, mes_ant_min),
        ritmo=ritmo_html(totais, {'indic': periodo, 'contas': p_contas, 'cred': p_cred}),
        fve_total=fmt_int(fve.get('total', 0)), fve_media=fmt_br(fve.get('media_dia_util', 0), 1),
        dias_uteis=kpi['equipe'].get('dias_uteis', n_du),
        barra=barra_fve_html(fve.get('totais', {}), fve.get('pct', {})),
        grafico=grafico_html(fve.get('chart')) if fve.get('chart') else '',
        thead=thead_v2(kpi, singular),
        linhas=linhas_html(tabela, mes_ant, mes_atual),
        total=total_html(totais, mes_ant, mes_atual) if totais else '',
        n_linhas=len(tabela), singular=singular.lower(),
        plural=(plural if len(tabela) != 1 else singular).lower(),
        metricas=METRICAS, glossario=secao_glossario_html(exemplo),
        periodos_nota=periodos_nota, portal=' e '.join(portal),
        botao=glossario_botao,
        data_geracao=f'{agora.day:02d} de {MESES[agora.month].lower()} de {agora.year}')
