"""Renderiza o boletim Produção Parceiro Santander — a planilha do FVE em si
(1 linha por indicação/CNPJ da equipe, últimos 30 dias), com filtro de
executivo, CNPJ, status, supervisor e coordenador. O nome do representante é
coluna própria (depois de CNPJ); telefone e e-mail ficam num detalhamento
expansível pra não poluir a tabela. Sempre HTML, nunca PDF."""
import os
from datetime import datetime
from html import escape
from jinja2 import Environment, FileSystemLoader

import pandas as pd

from .render import MESES, _FONT_FACES_CSS, fmt_int

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

BUCKET_LABEL = {
    'CONTA_ABERTA': 'Conta Aberta',
    'RESP_BANCO': 'Responsabilidade Banco',
    'RESP_AK': 'Responsabilidade AK',
    'EM_ABERTURA_WEB': 'Abertura Web',
    'DERIVADA_NEGADA': 'Derivada / Negada',
}
BUCKET_ORDEM = ['CONTA_ABERTA', 'RESP_BANCO', 'RESP_AK', 'EM_ABERTURA_WEB', 'DERIVADA_NEGADA']
BUCKET_CHAVE_RESUMO = {'CONTA_ABERTA': 'aberta', 'RESP_BANCO': 'banco', 'RESP_AK': 'ak',
                        'EM_ABERTURA_WEB': 'web', 'DERIVADA_NEGADA': 'negada'}

# Ícone da coluna Status — mesmo padrão visual do app do Santander
# (referência do usuário): círculo colorido com check/i/x, sem texto extra.
_ICONE_SVG = {
    'check': ('<svg viewBox="0 0 20 20" width="14" height="14" class="ic-check">'
              '<circle cx="10" cy="10" r="10"/>'
              '<path d="M5.5 10.3l3 3 6-6.6" fill="none" stroke="#fff" stroke-width="2" '
              'stroke-linecap="round" stroke-linejoin="round"/></svg>'),
    'info': ('<svg viewBox="0 0 20 20" width="14" height="14" class="ic-info">'
             '<circle cx="10" cy="10" r="10"/>'
             '<circle cx="10" cy="6.2" r="1.3" fill="#fff"/>'
             '<rect x="8.8" y="9" width="2.4" height="6" rx="1.2" fill="#fff"/></svg>'),
    'x': ('<svg viewBox="0 0 20 20" width="14" height="14" class="ic-x">'
          '<circle cx="10" cy="10" r="10"/>'
          '<path d="M6.5 6.5l7 7M13.5 6.5l-7 7" stroke="#fff" stroke-width="2" '
          'stroke-linecap="round"/></svg>'),
}


_BADGE_MUDANCA = {
    'progresso': ('↑', 'progresso', 'Progresso'),
    'regressao': ('↓', 'regressao', 'Regressão'),
    'perdido':   ('✕', 'perdido', 'Perdido'),
    'novo':      ('★', 'novo', 'Novo'),
}


def _badge_mudanca_html(mudanca, status_anterior=None):
    if not mudanca or mudanca not in _BADGE_MUDANCA:
        return ''
    char, cls, label = _BADGE_MUDANCA[mudanca]
    title = label
    if status_anterior:
        title = f'{label}: era {status_anterior}'
    return f'<span class="badge-mudanca badge-{cls}" title="{title}">{char}</span>'


_TIPO_LABEL = {'progresso': 'Progresso', 'regressao': 'Regressão', 'perdido': 'Perdido', 'novo': 'Novo'}


def _build_detalhe_mudanca(r):
    mudanca = r.get('mudanca')
    if not mudanca:
        return ''
    badge = _badge_mudanca_html(mudanca)
    label = _TIPO_LABEL.get(mudanca, mudanca)
    anterior = r.get('status_anterior') or '—'
    atual = r.get('status_texto', '—')
    if mudanca == 'novo':
        fluxo = f'<span class="card-mud-atual">{atual}</span>'
    else:
        fluxo = (f'<span class="card-mud-anterior">{anterior}</span>'
                 f'<span class="card-mud-seta">→</span>'
                 f'<span class="card-mud-atual">{atual}</span>')
    return (f'<div class="card-mudanca card-mud-{mudanca}">'
            f'<div class="card-mud-badge">{badge}</div>'
            f'<div class="card-mud-body">'
            f'<span class="card-mud-tipo">{label}</span>'
            f'<div class="card-mud-flow">{fluxo}</div>'
            f'</div></div>')


def _cnpj_digitos(valor):
    if valor in (None, '') or (isinstance(valor, float) and pd.isna(valor)):
        return ''
    return str(int(valor)).zfill(14)


def _fmt_cnpj(valor):
    digitos = _cnpj_digitos(valor)
    if len(digitos) != 14:
        return str(valor) if valor not in (None, '') else '—'
    return f'{digitos[0:2]}.{digitos[2:5]}.{digitos[5:8]}/{digitos[8:12]}-{digitos[12:14]}'


def _fmt_data(dt):
    if pd.isna(dt):
        return '—'
    return dt.strftime('%d/%m/%Y')


def _data_sort_key(dt):
    if pd.isna(dt):
        return 0
    return int(dt.strftime('%Y%m%d'))


def _status_cell_html(status_texto, stage):
    icone = _ICONE_SVG.get(stage['icone'], _ICONE_SVG['info'])
    return f'<span class="status-cell">{icone}{status_texto}</span>'


def _fmt_telefone(ddd, telefone):
    """Junta DDD + TELEFONE (colunas separadas na planilha) num só número
    formatado, ex.: (11) 96296-4472."""
    if ddd in (None, '') or (isinstance(ddd, float) and pd.isna(ddd)):
        return '—'
    if telefone in (None, '') or (isinstance(telefone, float) and pd.isna(telefone)):
        return '—'
    ddd_str = str(int(ddd))
    tel_str = str(int(telefone))
    if len(tel_str) == 9:
        tel_fmt = f'{tel_str[0:5]}-{tel_str[5:]}'
    elif len(tel_str) == 8:
        tel_fmt = f'{tel_str[0:4]}-{tel_str[4:]}'
    else:
        tel_fmt = tel_str
    return f'({ddd_str}) {tel_fmt}'


def _fmt_texto(valor):
    if valor in (None, '') or (isinstance(valor, float) and pd.isna(valor)):
        return '—'
    return str(valor).strip().title() if str(valor).isupper() else str(valor).strip()


def _fmt_email(valor):
    if valor in (None, '') or (isinstance(valor, float) and pd.isna(valor)):
        return '—'
    return str(valor).strip().lower()


def build_rows_producao_html(linhas):
    if not linhas:
        return ''
    bucket_flags = {b: ('data-' + BUCKET_CHAVE_RESUMO[b]) for b in BUCKET_ORDEM}
    partes = []
    for idx, r in enumerate(linhas):
        nome_representante = _fmt_texto(r['representante_nome'])
        mudanca = r.get('mudanca') or ''
        sup_nome = r.get('supervisor_nome', '')
        coord_nome = r.get('coordenador_nome', '')
        attrs_dash = (
            f'data-row-id="{idx}" '
            f'data-executivo="{r["executivo_cpf"]}" data-status="{r["status_texto"].strip().upper()}" '
            f'data-bucket="{r["bucket"]}" data-cnpj="{_cnpj_digitos(r["cnpj"])}" data-total="1" '
            f'data-mudanca="{mudanca}" '
            f'data-supervisor="{sup_nome}" data-coordenador="{coord_nome}" '
            f'data-sort-executivo="{r["executivo_nome"].upper()}" '
            f'data-sort-representante="{nome_representante.upper()}" '
            f'data-sort-cnpj="{_cnpj_digitos(r["cnpj"])}" '
            f'data-sort-di="{_data_sort_key(r["data_indicacao"])}" '
            f'data-sort-du="{_data_sort_key(r["data_atualizacao"])}" '
            f'data-sort-status="{r["stage"]["indice"]}"'
        )
        for bucket, attr in bucket_flags.items():
            attrs_dash += f' {attr}="{1 if r["bucket"] == bucket else 0}"'
        partes.append(f'''
            <tr class="row-main" {attrs_dash}>
              <td class="l">{r['executivo_nome']}</td>
              <td class="num">{_fmt_cnpj(r['cnpj'])}</td>
              <td class="l representante">{nome_representante}</td>
              <td class="num">{_fmt_data(r['data_indicacao'])}</td>
              <td class="num">{_fmt_data(r['data_atualizacao'])}</td>
              <td class="l">{_status_cell_html(r['status_texto'], r['stage'])}</td>
              <td class="toggle-col"><button type="button" class="btn-toggle-detalhe" aria-label="Ver detalhes"><svg viewBox="0 0 20 20" width="12" height="12"><path d="M5 7.5l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button></td>
            </tr>
            <tr class="row-detail" data-row-id="{idx}" hidden>
              <td colspan="7">
                <div class="detalhe-rep">
                  <div class="detalhe-item"><span class="detalhe-lbl">Telefone</span><span class="detalhe-val num">{_fmt_telefone(r['representante_ddd'], r['representante_telefone'])}</span></div>
                  <div class="detalhe-item"><span class="detalhe-lbl">E-mail</span><span class="detalhe-val">{_fmt_email(r['representante_email'])}</span></div>
                  {_build_detalhe_mudanca(r)}
                </div>
              </td>
            </tr>''')
    return ''.join(partes)


def build_painel_mudancas_html(linhas, data_snapshot_str):
    """Constrói o HTML do painel colapsável de alterações de status."""
    mudancas = [l for l in linhas if l.get('mudanca')]
    if not mudancas:
        return '', 0

    partes = []
    for r in mudancas:
        tipo = r['mudanca']
        badge = _badge_mudanca_html(tipo)
        label_tipo = _TIPO_LABEL.get(tipo, tipo)
        anterior = r.get('status_anterior') or '—'
        atual = r.get('status_texto', '—')
        partes.append(
            f'<tr class="mud-row mud-{tipo}">'
            f'<td class="mud-tipo">{badge}{label_tipo}</td>'
            f'<td class="num">{_fmt_cnpj(r["cnpj"])}</td>'
            f'<td class="l">{r["executivo_nome"]}</td>'
            f'<td class="l">{anterior}</td>'
            f'<td class="mud-seta">→</td>'
            f'<td class="l">{atual}</td>'
            f'</tr>'
        )

    corpo = ''.join(partes)
    return corpo, len(mudancas)


def _monta_select_executivo_html(executivos):
    opcoes = ''.join(f'<option value="{e["cpf"]}">{e["nome"]}</option>' for e in executivos)
    return f'<option value="Todos" selected>Todos</option>{opcoes}'


def _monta_select_status_real_html(status_presentes):
    opcoes = ''.join(f'<option value="{s.strip().upper()}">{s}</option>' for s in status_presentes)
    return f'<option value="Todos" selected>Todos</option>{opcoes}'


def _monta_select_supervisor_html(supervisores):
    opcoes = ''.join(f'<option value="{s}">{s}</option>' for s in supervisores)
    return f'<option value="Todos" selected>Todos</option>{opcoes}'


def _monta_select_coordenador_html(coordenadores):
    opcoes = ''.join(f'<option value="{c}">{c}</option>' for c in coordenadores)
    return f'<option value="Todos" selected>Todos</option>{opcoes}'


def build_ativos_html(kpi):
    """Faixa "Executivos ativos" logo abaixo do banner: total do titular e,
    no Coordenador/Empresa, 1 chip por supervisor (ou por coordenador, na
    Empresa Presencial). Régua do cadastro (calculo.executivos_ativos): sem
    desligamento e sem férias/afastamento/gestante — por isso pode ser menor
    que o "executivo(s)" do texto do banner, que conta quem está de férias."""
    if 'ativos' not in kpi:
        return ''
    grupos = kpi.get('ativos_por_grupo') or []
    chips = ''.join(
        f'<span class="chip"><span class="nm">{escape(str(nome))}</span><b>{fmt_int(n)}</b></span>'
        for nome, n in grupos)
    chips_html = f'<div class="ativos-chips" aria-label="Por {kpi.get("ativos_grupo_label", "Supervisor").lower()}">{chips}</div>' if chips else ''
    return (f'<section class="ativos-strip">'
            f'<div class="ativos-tot"><span class="lbl">Executivos ativos</span><b>{fmt_int(kpi["ativos"])}</b></div>'
            f'{chips_html}'
            f'<div class="ativos-nota">Cadastro de hoje: não conta desligados nem quem está de férias, afastado ou de licença.</div>'
            f'</section>')


def render_html_producao(kpi, ano, mes, data_ultimo_snapshot=None):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_producao_template.html')

    titular = kpi['titular']
    nivel = titular.get('nivel', 'supervisor')
    nome_titular = titular['nome'].title()
    nome_arquivo_base = 'Producao_Santander_' + '_'.join(nome_titular.split())
    partes_nome = nome_titular.split()
    titular_primeiro_nome = partes_nome[0] if partes_nome else nome_titular
    titular_resto_nome = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

    supervisores = kpi.get('supervisores', [])
    coordenadores = kpi.get('coordenadores', [])

    n_exec = len(kpi['executivos'])
    n_sups = len(supervisores)
    if nivel == 'coordenador':
        epigraph = (f'Indicações FVE das equipes sob coordenação '
                    f'(<b>{n_sups} supervisor(es)</b>, <b>{n_exec} executivo(s)</b>) dos '
                    f'últimos 30 dias — esse é o tempo de vida de um link de indicação.')
    elif nivel == 'empresa':
        epigraph = (f'Indicações FVE do bloco <b>{nome_titular}</b> '
                    f'(<b>{n_sups} supervisor(es)</b>, <b>{n_exec} executivo(s)</b>) dos '
                    f'últimos 30 dias — esse é o tempo de vida de um link de indicação.')
    else:
        epigraph = (f'Indicações FVE da equipe (<b>{n_exec} executivo(s)</b>) dos '
                    f'últimos 30 dias — esse é o tempo de vida de um link de indicação. '
                    f'Use os filtros abaixo pra ver só um executivo, um CNPJ ou um status específico.')

    resumo = kpi['resumo']
    agora = datetime.now()

    data_snapshot_str = ''
    if data_ultimo_snapshot:
        data_snapshot_str = f'{data_ultimo_snapshot.day:02d}/{data_ultimo_snapshot.month:02d}/{data_ultimo_snapshot.year}'
    mudancas_rows_html, total_mudancas = build_painel_mudancas_html(kpi['linhas'], data_snapshot_str)

    datas_indicacao = [l['data_indicacao'] for l in kpi['linhas'] if not pd.isna(l['data_indicacao'])]
    data_min_iso = min(datas_indicacao).strftime('%Y-%m-%d') if datas_indicacao else ''
    data_max_iso = max(datas_indicacao).strftime('%Y-%m-%d') if datas_indicacao else ''

    ctx = {
        'font_faces_css': _FONT_FACES_CSS,
        'ano': ano,
        'mes_nome': MESES.get(mes, '?'),
        'titular_primeiro_nome': titular_primeiro_nome,
        'titular_resto_nome': titular_resto_nome,
        'nome_arquivo_base': nome_arquivo_base,
        'epigraph': epigraph,
        'ativos_html': build_ativos_html(kpi),
        'resumo': resumo,
        'select_executivo_html': _monta_select_executivo_html(kpi['executivos']),
        'select_status_real_html': _monta_select_status_real_html(kpi['status_presentes']),
        'supervisores': supervisores,
        'select_supervisor_html': _monta_select_supervisor_html(supervisores) if supervisores else '',
        'coordenadores': coordenadores,
        'select_coordenador_html': _monta_select_coordenador_html(coordenadores) if coordenadores else '',
        'rows_html': build_rows_producao_html(kpi['linhas']),
        'data_min_iso': data_min_iso,
        'data_max_iso': data_max_iso,
        'mudancas_rows_html': mudancas_rows_html,
        'total_mudancas': total_mudancas,
        'data_ultimo_snapshot': data_snapshot_str,
        'data_geracao': f"{agora.day:02d} de {MESES[agora.month].lower()} de {agora.year}",
        'mes_geracao_nome': MESES[agora.month],
        'ano_geracao': agora.year,
        'fmt_int': fmt_int,
    }
    return template.render(**ctx)
