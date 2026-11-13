"""Render do boletim interativo (HTML autocontido, com abas) — nível
Coordenador e Empresa dos 4 boletins. Reaproveita os `render_html_X` e
`build_rows_*_html` já existentes de cada boletim; não duplica lógica de
agregação nem de formatação de linha (ver DOCUMENTACAO.md e o plano da
sessão em que isso foi decidido — abas Geral / Por Supervisor / Por
Consultor, filtro de supervisor [+ coordenador na Empresa/Presencial]).

Nível Supervisor não passa por aqui — continua PDF, sem mudança nenhuma.
"""
import os
import re
from jinja2 import Environment, FileSystemLoader

from .render import MESES

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

_RE_BODY = re.compile(r'<body[^>]*>(.*)</body>', re.DOTALL)
_RE_STYLE = re.compile(r'<style>(.*)</style>', re.DOTALL)
_RE_TR = re.compile(r'<tr')


def _miolo_body(html_completo):
    """Extrai o conteúdo entre <body> e </body> de um HTML já renderizado
    por um dos render_html_X — os 4 templates de boletim seguem o mesmo
    esqueleto (<body><div class="page">...</div></body>). Se esse esqueleto
    mudar um dia, este slicer para de casar (falha alto e claro via
    ValueError, não silenciosamente)."""
    m = _RE_BODY.search(html_completo)
    if not m:
        raise ValueError("Não encontrei <body>...</body> no HTML renderizado — o esqueleto do template mudou?")
    return m.group(1)


def _extrai_css(html_completo):
    """Extrai o <style>...</style> (já com fontes em base64 e variáveis de
    cor daquele boletim) de um HTML já renderizado — reaproveitado 1x só no
    shell, pra não duplicar as fontes por painel de supervisor."""
    m = _RE_STYLE.search(html_completo)
    if not m:
        raise ValueError("Não encontrei <style>...</style> no HTML renderizado.")
    return m.group(1)


def _esc_attr(valor):
    """Escapa um valor pra uso seguro dentro de um atributo HTML
    (data-sup="...", value="...")."""
    return (str(valor or '')).replace('&', '&amp;').replace('"', '&quot;')


def _monta_select_options(nomes_com_coord, com_optgroup):
    """Monta <option>/<optgroup> pro dropdown de supervisor — 1 entrada por
    nome único, ordenado. `nomes_com_coord` é uma lista de (coord_nome_ou_None,
    sup_nome). Com `com_optgroup=True`, agrupa por coordenador (Empresa/
    Presencial); senão, lista plana (Coordenador, ou Empresa/Remoto)."""
    vistos = set()
    if com_optgroup:
        por_coord = {}
        for coord_nome, sup_nome in nomes_com_coord:
            if sup_nome in vistos:
                continue
            vistos.add(sup_nome)
            por_coord.setdefault(coord_nome or '(sem coordenador)', []).append(sup_nome)
        partes = []
        for coord_nome in sorted(por_coord):
            opts = ''.join(
                f'<option value="{_esc_attr(s)}">{_esc_attr(s.title())}</option>'
                for s in sorted(por_coord[coord_nome])
            )
            # data-coord no próprio <optgroup> (não só na label em texto) —
            # é o que o JS usa pra mostrar só os supervisores daquele
            # coordenador quando ele é filtrado (ver dashboard_shell.html).
            partes.append(
                f'<optgroup label="{_esc_attr(coord_nome.title())}" data-coord="{_esc_attr(coord_nome)}">{opts}</optgroup>')
        return ''.join(partes)

    unicos = []
    for _coord_nome, sup_nome in nomes_com_coord:
        if sup_nome not in vistos:
            vistos.add(sup_nome)
            unicos.append(sup_nome)
    return ''.join(
        f'<option value="{_esc_attr(s)}">{_esc_attr(s.title())}</option>'
        for s in sorted(unicos)
    )


def _monta_select_coordenadores(nomes_com_coord):
    vistos = sorted({coord_nome for coord_nome, _sup_nome in nomes_com_coord if coord_nome})
    opts = ''.join(f'<option value="{_esc_attr(c)}">{_esc_attr(c.title())}</option>' for c in vistos)
    return f'<option value="Todos" selected>Todos</option>{opts}'


def render_html_interativo(nome_boletim, render_fn, kpis_sup_fn, kpi_agregado, sup_rows,
                            ano, mes, tabelas_consultor, thead_consultor_fn, filtro_coordenador=False,
                            mostrar_aba_consultor=True, filtro_classificacao=False):
    """
    nome_boletim: rótulo pro <title> (ex.: 'Zerados').
    render_fn: render_html_X do boletim (ex.: render_html_zerados) — mesma
        assinatura (kpi, ano, mes) -> str, usada tanto pra aba Geral quanto
        pra cada painel de supervisor.
    kpis_sup_fn: callable(sup_row) -> kpi do supervisor (ex.: um lambda que
        já fecha prod/usr/fve_ak/fve_jgk/ano/mes daquele boletim).
    kpi_agregado: dict já calculado pra Coordenador/Empresa (aba Geral, sem
        mudança nenhuma — é o mesmo kpi que hoje vai pro PDF agregado).
    sup_rows: lista de (coord_nome_ou_None, sup_row) sob esse coordenador/
        empresa — vem de `equipes_por_sup` (Coordenador) ou da lista
        empresa-wide montada em interface.py (Empresa).
    tabelas_consultor: lista de (chave_no_kpi_sup, build_rows_fn) — 1 por
        tabela que aparece na aba Por Consultor (Completo tem 2: pts e qtd;
        os outros 3 boletins têm 1 só).
    thead_consultor_fn: callable(kpi_agregado) -> lista de strings <thead>,
        na mesma ordem de `tabelas_consultor` (cabeçalho fixo, copiado do
        que já existe no template daquele boletim pro nível supervisor).
    filtro_coordenador: mostra o 2º dropdown (Coordenador) na aba Por
        Consultor — só faz sentido no bloco Presencial da Empresa.
    filtro_classificacao: mostra o dropdown "Classificação" na aba Por
        Supervisor, filtrando as linhas de executivo do painel visível pelo
        atributo `data-classificacao` (ver build_rows_gatilho_html) — só o
        Gatilho usa isso; não faz sentido na aba Geral (que é resumo
        agregado, sem 1 linha por pessoa) nem nos outros boletins.
    """
    html_geral_completo = render_fn(kpi_agregado, ano, mes)
    css_boletim = _extrai_css(html_geral_completo)
    geral_html = _miolo_body(html_geral_completo)

    paineis_sup = []
    linhas_por_tabela = [[] for _ in tabelas_consultor]
    nomes_com_coord = []
    for i, (coord_nome, sup_row) in enumerate(sup_rows):
        kpi_sup = kpis_sup_fn(sup_row)
        sup_nome = sup_row['NomeUsuario']
        nomes_com_coord.append((coord_nome, sup_nome))

        miolo = _miolo_body(render_fn(kpi_sup, ano, mes))
        hidden_attr = '' if i == 0 else ' hidden'
        paineis_sup.append(
            f'<div class="sup-panel" data-sup="{_esc_attr(sup_nome)}"{hidden_attr}>{miolo}</div>'
        )

        for idx, item in enumerate(tabelas_consultor):
            chave, build_fn = item[0], item[1]
            corpo = build_fn(kpi_sup.get(chave, []))
            # a marcação vai em cada <tr> (não num <tbody> por supervisor)
            # pra permitir reordenar as linhas globalmente por Conta Aberta
            # na tela (ver JS do shell) mesmo misturando gente de
            # supervisores diferentes — o filtro também passa a esconder
            # <tr> a <tr>, não blocos inteiros.
            corpo_marcado = _RE_TR.sub(
                f'<tr data-sup="{_esc_attr(sup_nome)}" data-coord="{_esc_attr(coord_nome or "")}"', corpo)
            linhas_por_tabela[idx].append(corpo_marcado)

    theads = thead_consultor_fn(kpi_agregado)
    titulos = [item[2] if len(item) > 2 else None for item in tabelas_consultor]
    tabelas_consultor_html = ''.join(
        f'<div class="tabela-consultor-wrap">'
        + (f'<h3 class="tabela-consultor-titulo">{titulo}</h3>' if titulo else '')
        # .tbl-wrap é a mesma classe que já dá a moldura (borda/cantos
        # arredondados) nas tabelas das outras abas — reaproveitada aqui de
        # propósito, pra ficar visualmente igual, sem CSS novo.
        + f'<div class="tbl-wrap"><table class="tbl tabela-consultor"><thead>{thead}</thead><tbody>'
        + f'{"".join(linhas)}</tbody></table></div></div>'
        for thead, linhas, titulo in zip(theads, linhas_por_tabela, titulos)
    )

    select_supervisor_html = _monta_select_options(nomes_com_coord, com_optgroup=filtro_coordenador)
    select_sup_consultor_html = (
        f'<option value="Todos" selected>Todos</option>' + _monta_select_options(nomes_com_coord, com_optgroup=False)
    )
    select_coord_consultor_html = _monta_select_coordenadores(nomes_com_coord) if filtro_coordenador else ''
    select_classificacao_html = _monta_select_classificacao() if filtro_classificacao else ''

    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('interativo_shell.html')
    titular_nome = kpi_agregado['titular']['nome']
    ctx = {
        'titulo': f'{nome_boletim} · {titular_nome}',
        'css_boletim': css_boletim,
        'geral_html': geral_html,
        'paineis_supervisor_html': ''.join(paineis_sup),
        'tabelas_consultor_html': tabelas_consultor_html,
        'select_supervisor_html': select_supervisor_html,
        'select_sup_consultor_html': select_sup_consultor_html,
        'select_coord_consultor_html': select_coord_consultor_html,
        'filtro_coordenador': filtro_coordenador,
        'mostrar_aba_consultor': mostrar_aba_consultor,
        'filtro_classificacao': filtro_classificacao,
        'select_classificacao_html': select_classificacao_html,
    }
    return template.render(**ctx)


def _tag_linhas(html_rows, coord_nome, sup_nome):
    """Acrescenta data-sup/data-coord em todo <tr> de um bloco já
    renderizado — usado pra poder filtrar/ordenar linha a linha depois,
    mesmo misturando gente de vários supervisores/coordenadores numa
    tabela só (ver render_html_dashboard)."""
    return _RE_TR.sub(f'<tr data-sup="{_esc_attr(sup_nome)}" data-coord="{_esc_attr(coord_nome or "")}"', html_rows)


def render_html_dashboard(nome_boletim, kpi_geral, geral_render_fn, ano, mes, abas,
                           sincroniza_supervisor=False):
    """Motor pra quando a aba Geral JÁ mostra 1 linha por supervisor (ou por
    coordenador, na Empresa) — nesse caso não faz sentido repetir isso numa
    aba "Por Supervisor" com o board de 1 pessoa por vez (ver
    render_html_interativo, ainda usado por Gatilho/Comparativo/Completo);
    em vez disso, as abas extra aqui são tabelas filtráveis com banner/cards
    que se recalculam no navegador conforme o filtro (ver
    templates/dashboard_shell.html) — sem isso, o card "Equipe Ativa" e
    companhia ficariam parados no total geral mesmo filtrando 1 supervisor.

    abas: lista de dicts, cada um:
      id, titulo: identificam a aba (id vira o data-tab/data-aba no HTML).
      thead_html: cabeçalho fixo da tabela (ver thead_zerados/_agregado).
      linhas_html: <tr>s já concatenados e marcados com data-sup/data-coord
          (ver _tag_linhas) de todos os grupos dessa aba.
      filtro_coordenador, filtro_supervisor: bool — quais dropdowns mostrar.
      select_coord_html, select_sup_html: HTML dos <option> desses dropdowns
          (ver _monta_select_coordenadores/_monta_select_options; só precisa
          preencher o que for usado por essa aba).
      banner_html: HTML do banner+cards dinâmicos (ver banner_zerados_html)
          ou None pra não mostrar banner nessa aba.

    sincroniza_supervisor: quando True, o filtro de Supervisor passa a valer
    pra TODAS as abas ao mesmo tempo (igual o de Coordenador já faz há mais
    tempo) — decisão do usuário, 2026-08-17, só pro dashboard de Pontos por
    enquanto; os outros (Zerados) continuam com o filtro
    de Supervisor independente por aba.
    """
    html_geral_completo = geral_render_fn(kpi_geral, ano, mes)
    css_boletim = _extrai_css(html_geral_completo)
    geral_html = _miolo_body(html_geral_completo)

    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('dashboard_shell.html')
    titular_nome = kpi_geral['titular']['nome']
    return template.render(
        titulo=f'{nome_boletim} · {titular_nome}',
        css_boletim=css_boletim,
        geral_html=geral_html,
        abas=abas,
        sincroniza_supervisor=sincroniza_supervisor,
    )


def monta_chart_switch(id_aba, chart_total_html, charts_por_coord=None, charts_por_sup=None):
    """Monta o gráfico (Indicações + Credenciamento por dia, ver
    render_resumo.build_chart_resumo_html) de uma aba do dashboard, com 1
    painel por coordenador/supervisor — o JS genérico (ver
    templates/dashboard_shell.html, dentro de `aplicarFiltroTabela`) troca
    qual painel fica visível conforme o filtro de Coordenador/Supervisor da
    própria aba: supervisor filtrado > coordenador filtrado > 'total' (bloco
    inteiro, sem filtro) — só o Comparativo usa isso hoje; os outros
    boletins (Zerados/Pontos) usam `banner_html` com cards simples
    recalculados por soma, que não tem a granularidade de dia-a-dia de um
    gráfico.

    `chart_total_html`/`charts_por_coord`/`charts_por_sup` já vêm prontos de
    `render_resumo.build_chart_resumo_html` (HTML só das barras, sem o
    `<div class="chart">` em volta — adicionado aqui). Um coordenador/
    supervisor sem gráfico próprio (ex.: grupo órfão sem supervisor real,
    ver calculo_resumo.kpis_resumo_avulso) simplesmente não tem painel — o
    JS cai de volta pro painel 'total' quando a chave filtrada não existe."""
    partes = [f'<div class="chart-switch" data-aba="{_esc_attr(id_aba)}">']
    partes.append(f'<div class="chart-panel" data-chart-key="total"><div class="chart">{chart_total_html}</div></div>')
    for nome, chart_html in (charts_por_coord or {}).items():
        partes.append(
            f'<div class="chart-panel" data-chart-key="coord:{_esc_attr(nome)}" hidden>'
            f'<div class="chart">{chart_html}</div></div>')
    for nome, chart_html in (charts_por_sup or {}).items():
        partes.append(
            f'<div class="chart-panel" data-chart-key="sup:{_esc_attr(nome)}" hidden>'
            f'<div class="chart">{chart_html}</div></div>')
    partes.append('</div>')
    return ''.join(partes)


# Opções do filtro "Dias sem Indicar" — mesmas faixas de
# calculo_pontos._faixa_dias, na ordem em que aparecem no seletor.
_OPCOES_FAIXA = [('ok', '0-3 dias'), ('leve', '4-7 dias'), ('medio', '8-14 dias'), ('forte', '15+ dias')]


def _monta_select_faixa():
    opts = ''.join(f'<option value="{chave}">{label}</option>' for chave, label in _OPCOES_FAIXA)
    return f'<option value="Todos" selected>Todos</option>{opts}'


def monta_aba_consultores(id_aba, titulo, sup_rows_com_linhas, build_fn, thead_html,
                           filtro_coordenador, banner_html=None, linha_total_html=None, filtro_faixa=False,
                           chave_ordenacao=None):
    """Monta a aba (dict pro `abas` de render_html_dashboard) que lista todo
    mundo por consultor, filtrável por supervisor [+ coordenador].
    `sup_rows_com_linhas`: lista de (coord_nome_ou_None, sup_nome, linhas) —
    1 item por supervisor, `linhas` é a tabela por-consultor dele
    (ex.: kpi_sup['tabela']).
    `linha_total_html`: opcional — 1 `<tr class="linha-total-dash">` extra,
    fixada ao final da tabela e recalculada no navegador a partir das linhas
    visíveis (respeita o filtro de supervisor/coordenador aplicado; ver
    templates/dashboard_shell.html e render_pontos.build_linha_total_dash_*).
    `filtro_faixa`: mostra o dropdown "Dias sem Indicar" (0-3/4-7/8-14/15+
    dias) — só o dashboard de Pontos usa isso por enquanto (decisão do
    usuário, 2026-08-17); as linhas precisam trazer `data-faixa` (ver
    render_pontos.build_rows_pontos_fve_html/_linha_pontos_html).
    `chave_ordenacao`: nome do atributo data-* (ex.: 'data-pontos-total') que
    o JS usa pra reordenar "maior → menor" (ver aplicarFiltroTabela em
    dashboard_shell.html). Opcional — sem isso, o JS tenta adivinhar pelo
    primeiro data-* de ordenação que achar na linha; só precisa ser
    explícito quando uma aba tem mais de um candidato (ex.: Pontos, cujas
    linhas carregam tanto data-dias-sem-indicar quanto data-pontos-total,
    pro filtro "Dias sem Indicar" funcionar nas duas tabelas)."""
    linhas_html = []
    nomes_com_coord = []
    for coord_nome, sup_nome, linhas in sup_rows_com_linhas:
        linhas_html.append(_tag_linhas(build_fn(linhas), coord_nome, sup_nome))
        nomes_com_coord.append((coord_nome, sup_nome))
    if linha_total_html:
        linhas_html.append(linha_total_html)
    return {
        'id': id_aba, 'titulo': titulo, 'thead_html': thead_html,
        'linhas_html': ''.join(linhas_html),
        'filtro_coordenador': filtro_coordenador, 'filtro_supervisor': True,
        'select_coord_html': _monta_select_coordenadores(nomes_com_coord) if filtro_coordenador else '',
        'select_sup_html': ('<option value="Todos" selected>Todos</option>'
                             + _monta_select_options(nomes_com_coord, com_optgroup=filtro_coordenador)),
        'banner_html': banner_html,
        'filtro_faixa': filtro_faixa,
        'chave_ordenacao': chave_ordenacao,
        'select_faixa_html': _monta_select_faixa() if filtro_faixa else '',
    }


def monta_aba_supervisores(id_aba, titulo, coord_rows_com_linhas, build_fn, thead_html, banner_html=None,
                            linha_total_html=None):
    """Monta a aba que lista todo mundo por supervisor (1 linha agregada
    cada), filtrável só por coordenador — usada na Empresa/Presencial, onde
    a aba Geral só desce até coordenador; não existe filtro de supervisor
    aqui porque a lista JÁ é a de supervisores.
    `coord_rows_com_linhas`: lista de (coord_nome, linhas) — 1 item por
    coordenador, `linhas` é a tabela por-supervisor dele
    (ex.: kpi_coordenador['tabela']).
    `linha_total_html`: opcional — mesma ideia de `monta_aba_consultores`
    (1 `<tr class="linha-total-dash">` extra, fixada ao final e ignorada
    pelo filtro de Coordenador — ver templates/dashboard_shell.html)."""
    linhas_html = [_tag_linhas(build_fn(linhas), coord_nome, None) for coord_nome, linhas in coord_rows_com_linhas]
    if linha_total_html:
        linhas_html.append(linha_total_html)
    coords_como_pares = [(coord_nome, coord_nome) for coord_nome, _linhas in coord_rows_com_linhas]
    return {
        'id': id_aba, 'titulo': titulo, 'thead_html': thead_html,
        'linhas_html': ''.join(linhas_html),
        'filtro_coordenador': True, 'filtro_supervisor': False,
        'select_coord_html': _monta_select_coordenadores(coords_como_pares),
        'select_sup_html': '',
        'banner_html': banner_html,
    }


# ─── Adapters por boletim ───────────────────────────────────
# Cada `thead_*` reproduz o <thead> que o template daquele boletim já usa
# pro nível supervisor (cabeçalho fixo — não é gerado a partir do kpi, só
# copiado de lá) — usado na aba "Por Consultor". `render_html_interativo`
# é boletim-agnóstico; quem sabe qual `render_fn`/`kpis_sup_fn`/tabela usar
# é `interface.py`, que já importa os 4 módulos de calculo/render.

def thead_zerados(kpi_agregado):
    """<thead> da aba Por Consultor do Zerados — mesmas colunas do nível
    supervisor (ver templates/boletim_zerados_template.html, ramo
    `{% if nivel == 'supervisor' %}`)."""
    return ['''<tr>
              <th class="l">Consultor</th>
              <th>Indicações</th>
              <th>Conta Aberta</th>
              <th>Responsabilidade Banco</th>
              <th>Responsabilidade AK</th>
              <th>Abertura Web</th>
              <th>Derivada / Negada</th>
            </tr>''']


def thead_zerados_agregado(kpi_geral):
    """<thead> da aba Por Supervisor (dashboard da Empresa/Presencial) do
    Zerados — mesmas colunas do nível agregado (ver
    templates/boletim_zerados_template.html, ramo `{% else %}`), 1 linha por
    supervisor."""
    return '''<tr>
              <th class="l">Supervisor</th>
              <th>Indicaram</th>
              <th>Zerados</th>
              <th>% Zerados</th>
              <th>Indicações</th>
              <th>Conta Aberta</th>
              <th>Responsabilidade Banco</th>
              <th>Responsabilidade AK</th>
              <th>Abertura Web</th>
              <th>Derivada / Negada</th>
            </tr>'''


def banner_zerados_html(titulo, tag):
    """Banner + cards das abas dinâmicas (Por Supervisor/Por Consultor) do
    dashboard do Zerados — os valores (`[data-card]`/`[data-card-pct]`/
    `[data-card-pct-ind]`) começam zerados e são recalculados no navegador a
    partir das linhas visíveis (soma os `data-*` de cada `<tr>` — ver
    templates/dashboard_shell.html), então funcionam com qualquer filtro,
    sem precisar prever cada combinação aqui no Python. Reaproveita as
    classes .banner/.totem/.s-card já existentes — mesma cara do banner
    estático da aba Geral."""
    return f'''
    <header class="banner banner-dinamico">
      <div class="banner-grid">
        <div class="top"><span class="tag">{tag}</span></div>
        <div>
          <h1>{titulo}</h1>
          <p class="epigraph">Da equipe, <b><span data-card="indicaram">0</span> de <span data-card="total">0</span> consultores ativos</b> tiveram pelo menos 1 resultado (indicação nova ou conta aberta).</p>
        </div>
        <div class="totem-row">
          <div class="totem equipe">
            <div class="lbl">Equipe Ativa</div><div class="v num" data-card="total">0</div><div class="sub">consultores</div>
          </div>
          <div class="totem indicaram">
            <div class="lbl">Executivos com Indicações</div><div class="v num" data-card="indicaram">0</div>
            <div class="sub"><span data-card-pct="indicaram">0</span>% da equipe</div>
          </div>
          <div class="totem zerados">
            <div class="lbl">Zerados de Indicação</div><div class="v num" data-card="zerados">0</div>
            <div class="sub"><span data-card-pct="zerados">0</span>% da equipe</div>
          </div>
          <div class="totem zerados-ab">
            <div class="lbl">Sem Conta Aberta</div><div class="v num" data-card="zerados-aberta">0</div>
            <div class="sub"><span class="pct-destaque" data-card-pct="zerados-aberta">0</span>% da equipe · nenhuma conta aberta no mês</div>
          </div>
        </div>
      </div>
    </header>
    <div class="status-cards">
      <div class="s-card card-total"><div class="s-lbl">Total do Mês</div><div class="s-val num" data-card="indicacoes">0</div><div class="s-pct num">100%</div></div>
      <div class="s-card card-aberta"><div class="s-lbl">Conta Aberta</div><div class="s-val num" data-card="aberta">0</div><div class="s-pct num"><span data-card-pct-ind="aberta">0</span>%</div></div>
      <div class="s-card card-banco"><div class="s-lbl">Responsabilidade Banco</div><div class="s-val num" data-card="banco">0</div><div class="s-pct num"><span data-card-pct-ind="banco">0</span>%</div></div>
      <div class="s-card card-ak"><div class="s-lbl">Responsabilidade AK</div><div class="s-val num" data-card="ak">0</div><div class="s-pct num"><span data-card-pct-ind="ak">0</span>%</div></div>
      <div class="s-card card-web"><div class="s-lbl">Abertura Web</div><div class="s-val num" data-card="web">0</div><div class="s-pct num"><span data-card-pct-ind="web">0</span>%</div></div>
      <div class="s-card card-negada"><div class="s-lbl">Derivada / Negada</div><div class="s-val num" data-card="negada">0</div><div class="s-pct num"><span data-card-pct-ind="negada">0</span>%</div></div>
    </div>
    '''


def thead_completo(_kpi_agregado):
    """<thead> das 2 tabelas da aba Por Consultor do Completo (Pontuação e
    Quantidade) — mesmas colunas do template pro nível supervisor (ver
    templates/boletim_template.html; aqui não varia por nível)."""
    return [
        '''<tr>
              <th class="l">Consultor</th>
              <th>Pontuação Total</th>
              <th>Pontos M0/M1</th>
              <th>Oportunidade Conta</th>
              <th>Oportunidade Credenciamento</th>
            </tr>''',
        '''<tr>
              <th class="l">Consultor</th>
              <th>Indicações</th>
              <th>Contas Abertas</th>
              <th>Pendente de Ativação</th>
              <th>Contas Ativas</th>
              <th>Credenciamentos</th>
              <th>Credenciamentos Ativos</th>
            </tr>''',
    ]


def _thead_resumo_html(kpi_agregado, rotulo_coluna):
    periodo = kpi_agregado.get('periodo')
    if periodo:
        mes_atual_nome = MESES[periodo['atual'][0].month]
        mes_anterior_nome = MESES[periodo['anterior'][0].month]
    else:
        mes_atual_nome = mes_anterior_nome = ''
    # credenciamento indisponível (Portal sem 1 dia útil do mês, ver
    # calculo_resumo.credenciamento_indisponivel): o grupo inteiro sai do
    # cabeçalho, igual às células (render_resumo._cells_cred_html)
    if kpi_agregado.get('cred_indisponivel'):
        cred_grp = cred_cols = ''
    else:
        cred_grp = '              <th colspan="4" class="grp cred">Credenciamento · Portal AK</th>'
        cred_cols = f'''
              <th class="grp-start">{mes_anterior_nome}</th>
              <th>{mes_atual_nome}</th>
              <th>Mesmo dia útil</th>
              <th class="projh">Previsão de fechamento</th>'''
    return f'''<tr>
              <th class="l" rowspan="2">{rotulo_coluna}</th>
              <th colspan="4" class="grp">Indicações · Parceiro Santander</th>
              <th colspan="4" class="grp portal">Contas Abertas · Portal AK</th>
{cred_grp}
            </tr>
            <tr>
              <th>{mes_anterior_nome}</th>
              <th>{mes_atual_nome}</th>
              <th>Mesmo dia útil</th>
              <th class="projh">Previsão de fechamento</th>
              <th class="grp-start">{mes_anterior_nome}</th>
              <th>{mes_atual_nome}</th>
              <th>Mesmo dia útil</th>
              <th class="projh">Previsão de fechamento</th>{cred_cols}
            </tr>'''


def thead_resumo(kpi_agregado):
    """<thead> da aba Por Consultor do Comparativo — mesmas colunas do
    template (ver templates/boletim_resumo_template.html), que não varia
    por nível, só os meses do cabeçalho mudam conforme o período."""
    return [_thead_resumo_html(kpi_agregado, 'Consultor')]


def thead_resumo_agregado(kpi_agregado):
    """<thead> da aba Por Supervisor (dashboard da Empresa/Presencial) do
    Comparativo — mesmas colunas de `thead_resumo`, só troca o rótulo da 1ª
    coluna (aqui cada linha é 1 supervisor, não 1 consultor)."""
    return _thead_resumo_html(kpi_agregado, 'Supervisor')


# mesma ordem/rótulos de render_gatilho.CLASSIFICACAO_ORDEM — duplicada
# aqui de propósito, no mesmo espírito dos thead_* desta seção (adapter
# copiado, não importado, pra este módulo continuar boletim-agnóstico).
_OPCOES_CLASSIFICACAO = ['Verde', 'Amarelo', 'Vermelho', 'Plano de Ação', 'Em Experiência']


def _monta_select_classificacao():
    opts = ''.join(f'<option value="{c}">{c}</option>' for c in _OPCOES_CLASSIFICACAO)
    return f'<option value="Todos" selected>Todos</option>{opts}'


def thead_gatilho(_kpi_agregado):
    """<thead> da aba Por Consultor do Gatilho — mesmas colunas do nível
    supervisor (ver templates/boletim_gatilho_template.html, ramo
    `{% if nivel == 'supervisor' %}`)."""
    return ['''<tr>
              <th class="l">Consultor</th>
              <th>Admissão / Tempo de Casa</th>
              <th>Classificação</th>
              <th>Progresso M0/M1</th>
              <th>Pontos Conta</th>
              <th>Pontos GET</th>
              <th>Status</th>
              <th>Evolução</th>
            </tr>''']


def thead_pontos_fve(_kpi):
    """<thead> da aba Por Consultor (tabela Indicações FVE) do Pontos —
    mesmas colunas do nível supervisor (ver
    templates/boletim_pontos_template.html, ramo `{% if nivel == 'supervisor' %}`
    da seção 1)."""
    return '''<tr>
              <th class="l">Consultor</th>
              <th>Última Indicação</th>
              <th>Dias sem Indicar</th>
              <th>Indicações do Mês</th>
            </tr>'''


def thead_pontos_fve_agregado(_kpi):
    """<thead> da aba Por Supervisor (tabela Indicações FVE) do Pontos —
    mesmas colunas do nível agregado (ver
    templates/boletim_pontos_template.html, ramo `{% else %}` da seção 1),
    1 linha por supervisor."""
    return '''<tr>
              <th class="l">Supervisor</th>
              <th>0-3 dias</th>
              <th>4-7 dias</th>
              <th>8-14 dias</th>
              <th>15+ dias</th>
              <th>% Atenção</th>
              <th>Indicações do Mês</th>
            </tr>'''


def thead_pontos_pts(_kpi):
    """<thead> da aba Por Consultor (tabela Pontos M0/M1) do Pontos — mesmas
    colunas em qualquer nível (ver templates/boletim_pontos_template.html,
    seção 2, que não varia por nível). Pontos E Oportunidade são sempre
    M0/M1 — nunca M2 — daí o sufixo em toda coluna."""
    return '''<tr>
              <th class="l">Consultor</th>
              <th>Pontos Conta M0/M1</th>
              <th>Pontos Credenciamento M0/M1</th>
              <th>Pontos Total M0/M1</th>
              <th>Oportunidade Conta M0/M1</th>
              <th>Oportunidade Credenciamento M0/M1</th>
              <th>Oportunidade Total M0/M1</th>
            </tr>'''


def thead_pontos_pts_agregado(_kpi):
    """<thead> da aba Por Supervisor (tabela Pontos M0/M1) do Pontos — mesmas
    colunas de `thead_pontos_pts`, só troca o rótulo da 1ª coluna."""
    return '''<tr>
              <th class="l">Supervisor</th>
              <th>Pontos Conta M0/M1</th>
              <th>Pontos Credenciamento M0/M1</th>
              <th>Pontos Total M0/M1</th>
              <th>Oportunidade Conta M0/M1</th>
              <th>Oportunidade Credenciamento M0/M1</th>
              <th>Oportunidade Total M0/M1</th>
            </tr>'''


def banner_pontos_fve_html(titulo, tag):
    """Banner + cards das abas dinâmicas (Por Supervisor/Por Consultor) da
    tabela Indicações FVE do Pontos — mesma ideia de `banner_zerados_html`:
    os valores começam zerados e são recalculados no navegador a partir dos
    `data-*` de cada `<tr>` visível (ver
    render_pontos.build_rows_pontos_fve_html/_agregado_html e o JS genérico
    em templates/dashboard_shell.html)."""
    return f'''
    <header class="banner banner-dinamico">
      <div class="banner-grid">
        <div class="top"><span class="tag">{tag}</span></div>
        <div>
          <h1>{titulo}</h1>
          <p class="epigraph">Da equipe, <b><span data-card="forte">0</span> de <span data-card="total">0</span></b> estão há <b>15 dias ou mais</b> sem indicar.</p>
        </div>
        <div class="totem-row">
          <div class="totem equipe">
            <div class="lbl">Equipe Ativa</div><div class="v num" data-card="total">0</div><div class="sub">ativos</div>
          </div>
          <div class="totem atencao">
            <div class="lbl">Atenção · 15+ dias</div><div class="v num" data-card="forte">0</div>
            <div class="sub"><span data-card-pct="forte">0</span>% da equipe</div>
          </div>
          <div class="totem pontos">
            <div class="lbl">Indicações do Mês</div><div class="v num" data-card="indicacoes">0</div><div class="sub">data de indicação neste mês</div>
          </div>
        </div>
      </div>
    </header>
    <div class="status-cards">
      <div class="s-card card-total"><div class="s-lbl">0-3 dias</div><div class="s-val num" data-card="ok">0</div></div>
      <div class="s-card card-conta"><div class="s-lbl">4-7 dias</div><div class="s-val num" data-card="leve">0</div></div>
      <div class="s-card card-cred"><div class="s-lbl">8-14 dias</div><div class="s-val num" data-card="medio">0</div></div>
      <div class="s-card card-total"><div class="s-lbl">15+ dias</div><div class="s-val num" data-card="forte">0</div></div>
    </div>
    '''


def banner_pontos_pts_html(titulo, tag):
    """Banner + cards das abas dinâmicas (Por Supervisor/Por Consultor) da
    tabela Pontos M0/M1 do Pontos — mesma ideia de `banner_pontos_fve_html`,
    recalculado a partir dos `data-pontos-*`/`data-opp-*` de cada `<tr>`."""
    return f'''
    <header class="banner banner-dinamico">
      <div class="banner-grid">
        <div class="top"><span class="tag">{tag}</span></div>
        <div><h1>{titulo}</h1></div>
        <div class="totem-row">
          <div class="totem pontos">
            <div class="lbl">Pontos M0/M1</div><div class="v num" data-card="pontos-total">0</div><div class="sub">Conta + Credenciamento</div>
          </div>
          <div class="totem oportunidade">
            <div class="lbl">Oportunidade M0/M1</div><div class="v num" data-card="opp-total">0</div><div class="sub">de pontos</div>
          </div>
        </div>
      </div>
    </header>
    <div class="status-cards">
      <div class="s-card card-conta"><div class="s-lbl">Pontos Conta M0/M1</div><div class="s-val num" data-card="pontos-conta">0</div></div>
      <div class="s-card card-cred"><div class="s-lbl">Pontos Cred. M0/M1</div><div class="s-val num" data-card="pontos-cred">0</div></div>
      <div class="s-card card-conta"><div class="s-lbl">Oportunidade Conta M0/M1</div><div class="s-val num" data-card="opp-conta">0</div></div>
      <div class="s-card card-cred"><div class="s-lbl">Oportunidade Cred. M0/M1</div><div class="s-val num" data-card="opp-cred">0</div></div>
    </div>
    '''
