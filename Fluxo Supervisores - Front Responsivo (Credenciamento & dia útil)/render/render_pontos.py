"""Renderiza o boletim Pontos — recência de indicação FVE + Pontos M0/M1."""
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

import pandas as pd

from .render import MESES, _FONT_FACES_CSS, fmt_br, fmt_int, status_class

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

STATUS_AV_CLASSE = {'FERIAS': 'ferias'}
STATUS_ST_CLASSE = {'ATIVO': 'ativos', 'FERIAS': 'ferias'}

MEDALHAS_RANK = {1: '🥇', 2: '🥈', 3: '🥉'}


def _rank_badge_html(rank):
    medalha = MEDALHAS_RANK.get(rank)
    if medalha:
        return f'<span class="rank rank-medalha">{medalha}</span>'
    return f'<span class="rank">{rank}º</span>'


def _fmt_data(dt):
    if dt is None or pd.isna(dt):
        return '—'
    return pd.Timestamp(dt).strftime('%d/%m/%y')


def _dias_html(dias, faixa):
    texto = 'Nunca indicou' if dias is None else f'{dias} dia{"s" if dias != 1 else ""}'
    return f'<span class="fx fx-{faixa}">{texto}</span>'


def _indicacoes_mes_html(total, zerada):
    if zerada:
        return '<span class="fx fx-forte">Zerada esse mês</span>'
    return f'<span class="mid num">{total}</span>'


# ─── Tabela 1: Indicações FVE (recência) ───────────────────
def build_rows_pontos_fve_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_av = STATUS_AV_CLASSE.get(r['status'], '')
        cls_st = STATUS_ST_CLASSE.get(r['status'], '')
        # data-* alimentam o banner dinâmico do dashboard (Coordenador/
        # Empresa) — ver templates/dashboard_shell.html. data-faixa e
        # data-dias-sem-indicar alimentam, respectivamente, o filtro "Dias
        # sem Indicar" e a ordenação "maior → menor" dessa mesma coluna no
        # dashboard interativo (sentinela -1 pra "nunca indicou", mesma
        # convenção do sort em Python — ver _tabelas_pessoa).
        dias_ord = -1 if r['dias_sem_indicar'] is None else r['dias_sem_indicar']
        attrs_dash = (
            f'data-total="1" data-ok="{1 if r["faixa"] == "ok" else 0}" '
            f'data-leve="{1 if r["faixa"] == "leve" else 0}" data-medio="{1 if r["faixa"] == "medio" else 0}" '
            f'data-forte="{1 if r["faixa"] == "forte" else 0}" data-indicacoes="{r["total_indicacoes"]}" '
            f'data-faixa="{r["faixa"]}" data-dias-sem-indicar="{dias_ord}"'
        )
        partes.append(f'''
            <tr {attrs_dash}>
              <td class="l">
                <div class="nm">
                  <div class="av {cls_av}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st {cls_st}">{r['status']}</span>
                  </div>
                </div>
              </td>
              <td>{_fmt_data(r['ultima_indicacao'])}</td>
              <td>{_dias_html(r['dias_sem_indicar'], r['faixa'])}</td>
              <td>{_indicacoes_mes_html(r['total_indicacoes'], r['zerada_mes'])}</td>
            </tr>''')
    return ''.join(partes)


def _sub_ativos(r):
    """Subtítulo da linha de time: executivos ativos no cadastro (ver
    calculo.executivos_ativos) + quem está de férias, que também entra nas
    faixas da linha. Sem a chave `ativos` (linha montada fora de
    kpis_pontos_*), cai no texto antigo."""
    if 'ativos' not in r:
        return f"{r['total']} consultores ativos"
    n = r['ativos']
    txt = f"{fmt_int(n)} executivo{'' if n == 1 else 's'} ativo{'' if n == 1 else 's'}"
    if r.get('ferias'):
        txt += f" · {fmt_int(r['ferias'])} em férias"
    return txt


def build_rows_pontos_fve_agregado_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_av = status_class(r['status']) if r['status'] != '—' else ''
        pct_cls = 'pct-alto' if r['pct_forte'] > 50 else ('pct-medio' if r['pct_forte'] > 25 else '')
        attrs_dash = (
            f'data-total="{r["total"]}" data-ok="{r["ok"]}" data-leve="{r["leve"]}" '
            f'data-medio="{r["medio"]}" data-forte="{r["forte"]}" data-indicacoes="{r["total_indicacoes"]}"'
        )
        partes.append(f'''
            <tr {attrs_dash}>
              <td class="l">
                <div class="nm">
                  <div class="av {cls_av}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st ativos">{_sub_ativos(r)}</span>
                  </div>
                </div>
              </td>
              <td><span class="mid num">{r['ok']}</span></td>
              <td><span class="mid num">{r['leve']}</span></td>
              <td><span class="mid num">{r['medio']}</span></td>
              <td><span class="big num fx-forte-txt">{r['forte']}</span></td>
              <td><span class="mid num {pct_cls}">{r['pct_forte']}%</span></td>
              <td><span class="mid num">{r['total_indicacoes']}</span></td>
            </tr>''')
    return ''.join(partes)


def _build_linha_total_fve_html(resumo, rotulo):
    return f'''
            <tr class="linha-total">
              <td class="l">{rotulo}</td>
              <td>—</td>
              <td>—</td>
              <td>{resumo['total_indicacoes']}</td>
            </tr>'''


def build_linha_total_dash_fve_html():
    """Linha de total da aba "Por Consultor · Indicações" do dashboard
    (Coordenador/Empresa) — os valores começam zerados e são recalculados no
    navegador a partir dos `data-*` das linhas VISÍVEIS no momento (respeita
    o filtro de supervisor/coordenador aplicado), igual ao banner dinâmico —
    ver templates/dashboard_shell.html (classe `linha-total-dash`, que o JS
    mantém sempre visível e fora da ordenação)."""
    return '''
            <tr class="linha-total-dash linha-total">
              <td class="l">Total — <span class="num" data-card="total">0</span> ativo(s) no filtro atual</td>
              <td>—</td>
              <td>—</td>
              <td><span class="mid num" data-card="indicacoes">0</span></td>
            </tr>'''


def _build_linha_total_fve_agregado_html(resumo, rotulo):
    return f'''
            <tr class="linha-total">
              <td class="l">{rotulo}</td>
              <td>{resumo['ok']}</td>
              <td>{resumo['leve']}</td>
              <td>{resumo['medio']}</td>
              <td>{resumo['forte']}</td>
              <td>{resumo['pct_forte']}%</td>
              <td>{resumo['total_indicacoes']}</td>
            </tr>'''


# ─── Tabela 2: Pontos M0/M1 ─────────────────────────────────
def _linha_pontos_html(r, nm_extra_html):
    # faixa/dias_sem_indicar só existem na tabela por-pessoa (ver
    # _tabelas_pessoa) — nas linhas agregadas por supervisor/time (aba
    # Geral) essas chaves não existem, então o filtro "Dias sem Indicar" do
    # dashboard interativo simplesmente não encontra o atributo e não
    # esconde nada (ver aplicarFiltroTabela em dashboard_shell.html).
    extra_faixa = ''
    if 'faixa' in r:
        dias_ord = -1 if r.get('dias_sem_indicar') is None else r['dias_sem_indicar']
        extra_faixa = f' data-faixa="{r["faixa"]}" data-dias-sem-indicar="{dias_ord}"'
    attrs_dash = (
        f'data-pontos-conta="{r["pontos_conta"]}" data-pontos-cred="{r["pontos_cred"]}" '
        f'data-pontos-total="{r["pontos_total"]}" data-opp-conta="{r["opp_conta"]}" '
        f'data-opp-cred="{r["opp_cred"]}" data-opp-total="{r["opp_total"]}"{extra_faixa}'
    )
    return f'''
            <tr {attrs_dash}>
              <td class="l">
                <div class="nm">
                  {_rank_badge_html(r['rank'])}
                  <div class="av {nm_extra_html['cls_av']}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st {nm_extra_html['cls_st']}">{nm_extra_html['sub']}</span>
                  </div>
                </div>
              </td>
              <td><span class="pts-conta num">{fmt_int(r['pontos_conta'])}</span></td>
              <td><span class="pts-cred num">{fmt_int(r['pontos_cred'])}</span></td>
              <td><span class="big num">{fmt_int(r['pontos_total'])}</span></td>
              <td><span class="pts-conta num">{fmt_int(r['opp_conta'])}</span></td>
              <td><span class="pts-cred num">{fmt_int(r['opp_cred'])}</span></td>
              <td><span class="mid num">{fmt_int(r['opp_total'])}</span></td>
            </tr>'''


def build_rows_pontos_pts_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_st = STATUS_ST_CLASSE.get(r['status'], '')
        extra = {'cls_av': STATUS_AV_CLASSE.get(r['status'], ''), 'cls_st': cls_st, 'sub': r['status']}
        partes.append(_linha_pontos_html(r, extra))
    return ''.join(partes)


def build_rows_pontos_pts_agregado_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_av = status_class(r['status']) if r['status'] != '—' else ''
        extra = {'cls_av': cls_av, 'cls_st': 'ativos', 'sub': _sub_ativos(r)}
        partes.append(_linha_pontos_html(r, extra))
    return ''.join(partes)


def _build_linha_total_pontos_html(resumo, rotulo):
    return f'''
            <tr class="linha-total">
              <td class="l">{rotulo}</td>
              <td>{fmt_int(resumo['pontos_conta'])}</td>
              <td>{fmt_int(resumo['pontos_cred'])}</td>
              <td>{fmt_int(resumo['pontos_total'])}</td>
              <td>{fmt_int(resumo['opp_conta'])}</td>
              <td>{fmt_int(resumo['opp_cred'])}</td>
              <td>{fmt_int(resumo['opp_total'])}</td>
            </tr>'''


def build_linha_total_dash_pts_html():
    """Linha de total da aba "Por Consultor · Pontos" do dashboard — mesma
    ideia de `build_linha_total_dash_fve_html`, recalculada a partir dos
    `data-pontos-*`/`data-opp-*` das linhas visíveis."""
    return '''
            <tr class="linha-total-dash linha-total">
              <td class="l">Total no filtro atual</td>
              <td><span class="pts-conta num" data-card="pontos-conta">0</span></td>
              <td><span class="pts-cred num" data-card="pontos-cred">0</span></td>
              <td><span class="big num" data-card="pontos-total">0</span></td>
              <td><span class="pts-conta num" data-card="opp-conta">0</span></td>
              <td><span class="pts-cred num" data-card="opp-cred">0</span></td>
              <td><span class="mid num" data-card="opp-total">0</span></td>
            </tr>'''


def render_html_pontos(kpi, ano, mes):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_pontos_template.html')

    titular = kpi['titular']
    nivel = titular['nivel']
    projeto = titular['projeto']
    ano_ref = kpi['ano_ref']
    mes_ref = kpi['mes_ref']
    resumo = kpi['resumo']

    if nivel == 'empresa':
        titular_primeiro_nome = 'Visão'
        titular_resto_nome = f"{projeto} · Empresa"
    else:
        nome_titular = titular['nome'].title()
        partes_nome = nome_titular.split()
        titular_primeiro_nome = partes_nome[0] if partes_nome else nome_titular
        titular_resto_nome = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

    papel_por_nivel = {'supervisor': 'Supervisão', 'coordenador': 'Coordenação', 'empresa': 'Visão'}
    linha_singular, _linha_plural = kpi['linha_label']

    # tabela_totais soma só quem está na tabela (ativos/férias) — a linha de
    # Total DENTRO da tabela usa isso, não o resumo (que agora é bruto,
    # inclusive desligado/afastamento/licença, só pro banner/cards do topo).
    tabela_totais = kpi['tabela_totais']

    if nivel == 'supervisor':
        rotulo_total = f"Total — {resumo['total']} ativos"
        if 'ativos' in resumo:
            rotulo_total = f"Total — {_sub_ativos(resumo)}"
        rows_fve_html = build_rows_pontos_fve_html(kpi['tabela_fve']) + _build_linha_total_fve_html(resumo, rotulo_total)
        rows_pontos_html = (build_rows_pontos_pts_html(kpi['tabela_pontos'])
                             + _build_linha_total_pontos_html(tabela_totais, rotulo_total))
    else:
        if nivel == 'coordenador':
            rotulo_total = 'Total dos Supervisores'
        elif projeto == 'Presencial':
            rotulo_total = 'Total dos Coordenadores'
        else:
            rotulo_total = 'Total dos Supervisores'
        if 'ativos' in resumo:
            rotulo_total += f" — {fmt_int(resumo['ativos'])} executivos ativos"
        rows_fve_html = (build_rows_pontos_fve_agregado_html(kpi['tabela_fve'])
                          + _build_linha_total_fve_agregado_html(resumo, rotulo_total))
        rows_pontos_html = (build_rows_pontos_pts_agregado_html(kpi['tabela_pontos'])
                             + _build_linha_total_pontos_html(tabela_totais, rotulo_total))

    ctx = {
        'font_faces_css': _FONT_FACES_CSS,
        'ano': ano,
        'ano_ref': ano_ref,
        'mes_ref': mes_ref,
        'mes_ref_nome': MESES[mes_ref],
        'mes_ref_nome_lower': MESES[mes_ref].lower(),
        'nivel': nivel,
        'titular_primeiro_nome': titular_primeiro_nome,
        'titular_resto_nome': titular_resto_nome,
        'coordenador': str(titular.get('coordenador') or '').title(),
        'projeto': projeto,
        'papel_label': papel_por_nivel[nivel],
        'linha_label': linha_singular,
        'linha_label_lower': linha_singular.lower(),
        'mostrar_upline': bool(titular.get('coordenador')),
        'resumo': resumo,
        'linha_total': len(kpi['tabela_fve']),
        'data_geracao': f"{datetime.now().day:02d} de {MESES[datetime.now().month].lower()} de {datetime.now().year}",
        'rows_fve_html': rows_fve_html,
        'rows_pontos_html': rows_pontos_html,
        'fmt_br': fmt_br,
        'fmt_int': fmt_int,
    }
    return template.render(**ctx)
