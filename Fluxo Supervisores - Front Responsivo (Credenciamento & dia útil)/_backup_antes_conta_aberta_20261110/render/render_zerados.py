"""Renderiza o boletim Zerados — acompanhamento de indicações FVE."""
import math
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

import pandas as pd

from .render import MESES, _FONT_FACES_CSS, fmt_br, fmt_int, status_class, APPLAUSE_LOGO_SVG as _APPLAUSE_LOGO_SVG

ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
TEMPLATES_DIR = os.path.join(ROOT_DIR, 'templates')

STATUS_AV_CLASSE = {'ATIVO': '', 'FÉRIAS': 'ferias', 'EM EXPERIÊNCIA': 'experiencia'}
STATUS_ST_CLASSE = {'ATIVO': 'ativos', 'FÉRIAS': 'ferias', 'EM EXPERIÊNCIA': 'experiencia'}

MEDALHAS_RANK = {1: '🥇', 2: '🥈', 3: '🥉'}


def _rank_badge_html(rank):
    medalha = MEDALHAS_RANK.get(rank)
    if medalha:
        return f'<span class="rank rank-medalha">{medalha}</span>'
    return f'<span class="rank">{rank}º</span>'


def _fmt_data(dt):
    if pd.isna(dt) or dt is None:
        return '—'
    return pd.Timestamp(dt).strftime('%d/%m')


def build_rows_zerados_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_av = STATUS_AV_CLASSE.get(r['status'], '')
        cls_st = STATUS_ST_CLASSE.get(r['status'], '')
        is_zero = r['indicacoes'] == 0
        # supervisor só vem preenchido nas abas "Por Consultor" do
        # Coordenador/Empresa (ver interface._com_supervisor) — no PDF do
        # supervisor a equipe é toda dele, não precisa repetir.
        sup_html = (f' <span class="tc sup-nm">· Sup. {r["supervisor"]}</span>'
                    if r.get('supervisor') else '')
        tr_cls = ' class="zerado-row"' if is_zero else ''

        ind_html = ('<span class="big num">0</span>' if is_zero
                    else f'<span class="big num">{fmt_int(r["indicacoes"])}</span>')

        total = r['indicacoes']

        def campo(val, cls, fill_cls, _total=total):
            pct = round(val / _total * 100) if _total > 0 else 0
            return (f'<div class="fve-cell">'
                    f'<span class="{cls} num">{fmt_int(val)}</span>'
                    f'<div class="fve-bar"><div class="fve-fill {fill_cls}" style="width:{min(pct, 100)}%"></div></div>'
                    f'<span class="fve-pct num">{pct}%</span>'
                    f'</div>'
                    )

        # data-* aqui embaixo alimentam o dashboard interativo (banner
        # dinâmico + ordenação/rank ao vivo nas abas Por Supervisor/Por
        # Consultor da Empresa/Coordenador — ver render_interativo.py):
        # cada consultor representa 1 pessoa (data-total=1), então o banner
        # dessas abas soma essas mesmas colunas que já aparecem na tela pra
        # chegar nos totais da equipe, sem duplicar a conta em Python.
        indicaram_flag = 0 if is_zero else 1
        zerados_aberta_flag = 1 if r['aberta'] == 0 else 0
        attrs_dash = (
            f'data-aberta="{r["aberta"]}" data-total="1" data-indicaram="{indicaram_flag}" '
            f'data-zerados="{1 - indicaram_flag}" data-zerados-aberta="{zerados_aberta_flag}" '
            f'data-indicacoes="{total}" data-banco="{r["banco"]}" data-ak="{r["ak"]}" '
            f'data-web="{r["web"]}" data-negada="{r["negada"]}"'
        )

        partes.append(f'''
            <tr{tr_cls} {attrs_dash}>
              <td class="l">
                <div class="nm">
                  {_rank_badge_html(r['rank'])}
                  <div class="av {cls_av}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st {cls_st}">{r['status']} <span class="tc">· {r['tempo_casa']}</span>{sup_html}</span>
                  </div>
                </div>
              </td>
              <td>{ind_html}</td>
              <td>{campo(r['aberta'], 'fve-aberta', 'fill-aberta')}</td>
              <td>{campo(r['banco'], 'fve-banco', 'fill-banco')}</td>
              <td>{campo(r['ak'], 'fve-ak', 'fill-ak')}</td>
              <td>{campo(r['web'], 'fve-web', 'fill-web')}</td>
              <td>{campo(r['negada'], 'fve-negada', 'fill-negada')}</td>
            </tr>''')
    return ''.join(partes)


def _build_linha_total_supervisor_html(resumo):
    return f'''
            <tr class="linha-total">
              <td class="l">Total — {fmt_int(resumo['total'])} ativos</td>
              <td>{fmt_int(resumo['total_indicacoes'])}</td>
              <td>{fmt_int(resumo['total_aberta'])}</td>
              <td>{fmt_int(resumo['total_banco'])}</td>
              <td>{fmt_int(resumo['total_ak'])}</td>
              <td>{fmt_int(resumo['total_web'])}</td>
              <td>{fmt_int(resumo['total_negada'])}</td>
            </tr>'''


def build_rows_zerados_agregado_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_av = status_class(r['status']) if r['status'] != '—' else ''
        pct_cls = 'pct-alto' if r['pct_zerados'] > 50 else ('pct-medio' if r['pct_zerados'] > 25 else '')
        total_ind = r['total_indicacoes']

        def campo(val, cls, fill_cls, _total=total_ind):
            pct = round(val / _total * 100) if _total > 0 else 0
            return (f'<div class="fve-cell">'
                    f'<span class="{cls} num">{fmt_int(val)}</span>'
                    f'<div class="fve-bar"><div class="fve-fill {fill_cls}" style="width:{min(pct, 100)}%"></div></div>'
                    f'<span class="fve-pct num">{pct}%</span>'
                    f'</div>')

        # ver comentário equivalente em build_rows_zerados_html — aqui cada
        # linha já É uma equipe inteira, então os data-* vêm direto dos
        # totais já calculados pra essa equipe (não é 1 pessoa = 1).
        attrs_dash = (
            f'data-aberta="{r["aberta"]}" data-total="{r["total"]}" data-indicaram="{r["indicaram"]}" '
            f'data-zerados="{r["zerados"]}" data-zerados-aberta="{r["zerados_aberta"]}" '
            f'data-indicacoes="{r["total_indicacoes"]}" data-banco="{r["banco"]}" data-ak="{r["ak"]}" '
            f'data-web="{r["web"]}" data-negada="{r["negada"]}"'
        )

        partes.append(f'''
            <tr {attrs_dash}>
              <td class="l">
                <div class="nm">
                  {_rank_badge_html(r['rank'])}
                  <div class="av {cls_av}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st ativos">{fmt_int(r['total'])} consultores ativos</span>
                  </div>
                </div>
              </td>
              <td><span class="big num ok-c">{fmt_int(r['indicaram'])}</span></td>
              <td><span class="big num zero-ind">{fmt_int(r['zerados'])}</span></td>
              <td><span class="mid num {pct_cls}">{r['pct_zerados']}%</span></td>
              <td><span class="mid num">{fmt_int(r['total_indicacoes'])}</span></td>
              <td>{campo(r['aberta'], 'fve-aberta', 'fill-aberta')}</td>
              <td>{campo(r['banco'], 'fve-banco', 'fill-banco')}</td>
              <td>{campo(r['ak'], 'fve-ak', 'fill-ak')}</td>
              <td>{campo(r['web'], 'fve-web', 'fill-web')}</td>
              <td>{campo(r['negada'], 'fve-negada', 'fill-negada')}</td>
            </tr>''')
    return ''.join(partes)


def _build_linha_total_agregado_html(resumo, rotulo):
    return f'''
            <tr class="linha-total">
              <td class="l">{rotulo}</td>
              <td class="ok-c">{fmt_int(resumo['indicaram'])}</td>
              <td class="zero-ind">{fmt_int(resumo['zerados'])}</td>
              <td>{resumo['pct_zerados']}%</td>
              <td>{fmt_int(resumo['total_indicacoes'])}</td>
              <td>{fmt_int(resumo['total_aberta'])}</td>
              <td>{fmt_int(resumo['total_banco'])}</td>
              <td>{fmt_int(resumo['total_ak'])}</td>
              <td>{fmt_int(resumo['total_web'])}</td>
              <td>{fmt_int(resumo['total_negada'])}</td>
            </tr>'''


def _frase_pessoas(nomes):
    """'Fulano' / 'Fulano e Ciclano' / 'Fulano, Ciclano e Beltrano'."""
    if not nomes:
        return ''
    if len(nomes) == 1:
        return nomes[0]
    return ', '.join(nomes[:-1]) + f' e {nomes[-1]}'


# ─── Selo "Conta Aberta" — normaliza o formato de
# calculo_zerados.selo_conta_aberta_equipe (nível supervisor, 1 pessoa por
# unidade) e selo_resumo_equipes (coordenador/empresa, 1 supervisor por
# unidade) num único formato pro template, já que a régua de "conquistado"
# é a mesma dos dois (ver calculo_zerados.py), só muda a unidade contada.
# Também monta as frases prontas (em vez de deixar o Jinja decidir singular/
# plural e concatenar nomes) pra manter o template só com exibição.
def _monta_ctx_selo(kpi, nivel):
    if nivel == 'supervisor':
        bruto = kpi.get('selo_conta_aberta')
        if not bruto:
            return None
        total = bruto['total']
        ok = total - bruto['zerados_total']
        conquistado = bruto['conquistado']
        faltam_nomes = bruto['zerados_nomes']
        unidade_plural = 'consultores'
    else:
        bruto = kpi.get('selo_resumo')
        if not bruto:
            return None
        total = bruto['supervisores_total']
        ok = bruto['supervisores_com_selo']
        # conquistado é ancorado no cutoff (ver calculo_zerados.selo_conta_aberta_equipe),
        # não em dentro_do_prazo — cada supervisor já carrega essa régua no
        # próprio 'conquistado' somado em supervisores_com_selo.
        conquistado = total > 0 and ok == total
        faltam_nomes = []
        unidade_plural = 'supervisores'

    pct = round(ok / total * 100) if total else 0
    cutoff_fmt = bruto['cutoff'].strftime('%d/%m') if bruto.get('cutoff') else '—'
    hoje_fmt = bruto['hoje'].strftime('%d/%m') if bruto.get('hoje') else '—'

    # anel de progresso da medalha "em andamento" (r=72, ver .selo-medalha
    # no template) — dashoffset 0 = anel cheio, circunferência = vazio.
    aro_r = 72
    aro_circunferencia = 2 * math.pi * aro_r
    # ponta luminosa no fim do arco preenchido — o anel começa às 12h e
    # enche no sentido horário (calibrado visualmente, ver notas de design).
    theta = math.radians(pct * 3.6)
    dot_x = round(100 + aro_r * math.sin(theta), 1)
    dot_y = round(100 - aro_r * math.cos(theta), 1)

    if faltam_nomes:
        verbo = 'Falta' if len(faltam_nomes) == 1 else 'Faltam'
        sub_andamento = (f'{ok} de {total} {unidade_plural} já estão com conta aberta este mês. '
                          f'{verbo} {_frase_pessoas(faltam_nomes)} pra fechar a equipe inteira e conquistar o selo.')
    else:
        sub_andamento = (f'{ok} de {total} {unidade_plural} já conquistaram o selo. '
                          f'Faltam {total - ok} pra fechar 100% e liberar o selo da equipe toda.')

    if bruto.get('cutoff'):
        mes_cutoff = bruto['cutoff'].month
        ano_cutoff = bruto['cutoff'].year
        prox_mes, prox_ano = (1, ano_cutoff + 1) if mes_cutoff == 12 else (mes_cutoff + 1, ano_cutoff)
        mes_encerrado_lower = MESES[mes_cutoff].lower()
        proximo_mes_lower = MESES[prox_mes].lower()
    else:
        mes_encerrado_lower = proximo_mes_lower = ''

    # Só conta pro selo quem está 100% ativo — em experiência (<90 dias de
    # casa) e férias/licença ficam de fora do total (ver
    # calculo_zerados.selo_conta_aberta_equipe). Monta a frase já pronta com
    # a contagem de quem está sendo excluído agora, pra deixar a regra
    # visível em vez de só um número menor sem explicação.
    experiencia_excluidos = bruto.get('experiencia_excluidos', 0)
    ferias_excluidos = bruto.get('ferias_excluidos', 0)
    total_excluidos = experiencia_excluidos + ferias_excluidos
    partes_exclusao = []
    if experiencia_excluidos > 0:
        partes_exclusao.append(f"{experiencia_excluidos} "
                                f"{'consultor' if experiencia_excluidos == 1 else 'consultores'} em experiência")
    if ferias_excluidos > 0:
        partes_exclusao.append(f"{ferias_excluidos} "
                                f"{'consultor' if ferias_excluidos == 1 else 'consultores'} de férias/licença")
    if partes_exclusao:
        verbo = 'não conta' if total_excluidos == 1 else 'não contam'
        continua = 'continua' if total_excluidos == 1 else 'continuam'
        nota_elegibilidade = (f"<b>Só entra na conta quem está ativo:</b> {' e '.join(partes_exclusao)} {verbo} "
                               f"pra esse selo agora — {continua} aparecendo normalmente na tabela abaixo.")
    else:
        nota_elegibilidade = ('<b>Só entra na conta quem está ativo:</b> quem está em experiência '
                               '(menos de 90 dias de casa) ou de férias/licença não conta pra esse selo — '
                               'continuam aparecendo normalmente na tabela abaixo.')

    return {
        'agregado': nivel != 'supervisor',
        'unidade_plural': unidade_plural,
        'total': total,
        'ok': ok,
        'faltam': total - ok,
        'faltam_nomes': faltam_nomes,
        'experiencia_excluidos': experiencia_excluidos,
        'ferias_excluidos': ferias_excluidos,
        'nota_elegibilidade': nota_elegibilidade,
        'conquistado': conquistado,
        'dentro_do_prazo': bruto['dentro_do_prazo'],
        'pct': pct,
        'aro_dashoffset': round(aro_circunferencia * (1 - pct / 100), 1),
        'aro_circunferencia': round(aro_circunferencia, 1),
        'dot_x': dot_x,
        'dot_y': dot_y,
        'cutoff_fmt': cutoff_fmt,
        'hoje_fmt': hoje_fmt,
        'sub_conquistado': (f'Toda a equipe — {ok} de {total} {unidade_plural} — está com conta aberta até '
                             f'<b>{cutoff_fmt}</b> (5º dia útil). Selo conquistado! Confirmado em {hoje_fmt}.'),
        'titulo_andamento': f'Selo Conta Aberta — {pct}% do caminho',
        'sub_andamento': sub_andamento,
        'chip_andamento': f'⏳ Prazo: até {cutoff_fmt} (5º dia útil)',
        'titulo_encerrado': f'Missão de {mes_encerrado_lower} encerrada — Selo Conta Aberta não conquistado',
        'sub_encerrado': (f'{ok} de {total} {unidade_plural} ficaram com conta aberta dentro do prazo '
                           f'(até {cutoff_fmt}). O resultado depois do prazo não conta mais pra essa missão — '
                           f'aguarde o 1º dia útil de {proximo_mes_lower} pra tentar de novo.'),
        'chip_encerrado': f'🔒 Nova missão a partir de 1º dia útil de {proximo_mes_lower}',
    }


def render_html_zerados(kpi, ano, mes):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_zerados_template.html')

    titular = kpi['titular']
    nivel = titular['nivel']
    projeto = titular['projeto']
    ano_ref = kpi['ano_ref']
    mes_ref = kpi['mes_ref']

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

    if nivel == 'supervisor':
        rows_html = (build_rows_zerados_html(kpi['tabela'])
                     + _build_linha_total_supervisor_html(kpi['resumo']))
    else:
        if nivel == 'coordenador':
            rotulo = 'Total dos Supervisores'
        elif projeto == 'Presencial':
            rotulo = 'Total dos Coordenadores'
        else:
            rotulo = 'Total dos Supervisores'
        rows_html = (build_rows_zerados_agregado_html(kpi['tabela'])
                     + _build_linha_total_agregado_html(kpi['resumo'], rotulo))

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
        'resumo': kpi['resumo'],
        'linha_total': len(kpi['tabela']),
        'data_geracao': f"{datetime.now().day:02d} de {MESES[datetime.now().month].lower()} de {datetime.now().year}",
        'rows_html': rows_html,
        'selo': _monta_ctx_selo(kpi, nivel),
        'applause_logo_svg': _APPLAUSE_LOGO_SVG,
        'fmt_br': fmt_br,
        'fmt_int': fmt_int,
    }
    return template.render(**ctx)
