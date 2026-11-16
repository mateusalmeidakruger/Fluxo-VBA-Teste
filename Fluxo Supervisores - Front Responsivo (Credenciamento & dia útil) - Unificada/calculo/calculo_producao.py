"""Módulo de cálculo — boletim Produção Parceiro Santander (a planilha do FVE
em si, uma linha por indicação/CNPJ, filtrável por executivo e por status).
Diferente dos outros boletins, que sempre agregam por pessoa/mês, este mostra
as indicações dos últimos 30 dias da equipe — esse é o tempo de vida de um
link de indicação, então uma indicação mais antiga que isso já não é mais
acionável."""
import pandas as pd

from . import calculo

# ─── Estágios do funil FVE, na ordem em que uma indicação avança até
# Conta Aberta — usado só pra ordenação da coluna Status (ver
# render_producao). O ícone (check/info/x) segue o mesmo padrão visual do
# próprio app do Santander (referência do usuário, 2026-09-03): verde-check
# pra quem já tá bem encaminhado (inclusive Aguardando Liberação, que no
# Santander já aparece verde), azul-info pra quem ainda tá em andamento, e
# vermelho-x só pros becos sem saída (Negada/Direcionada/Rejeitada), que não
# avançam pra Conta Aberta — por isso ficam por último na ordenação (índice
# mais alto), não misturados com o funil normal.
_STAGES_ORDEM = [
    ('EM ABERTURA - WEB', 0, 'Em abertura - Web', 'info'),
    ('ETAPA CLIENTE', 1, 'Etapa Cliente', 'info'),
    ('DEVOLUCAO', 2, 'Devolução', 'info'),
    ('EM ANALISE', 3, 'Em Análise', 'info'),
    ('AGUARDANDO LIBERACAO', 4, 'Aguardando Liberação', 'check'),
    ('APROVADA', 5, 'Aprovada', 'check'),
    ('CONTA ABERTA', 6, 'Conta Aberta', 'check'),
]
_DEAD_ENDS = {'NEGADA', 'DIRECIONADA PARA A AGENCIA', 'REJEITADA NAO ABRIR - WEB'}
_INDICE_DEAD_END = len(_STAGES_ORDEM)

STAGE_META = {status: {'indice': idx, 'label': label, 'icone': icone}
              for status, idx, label, icone in _STAGES_ORDEM}
STAGE_META.update({status: {'indice': _INDICE_DEAD_END, 'label': status.title(), 'icone': 'x'}
                    for status in _DEAD_ENDS})

_STAGE_META_PADRAO = {'indice': 0, 'label': '', 'icone': 'info'}


def _normaliza_cnpj(valor):
    if valor in (None, '') or (isinstance(valor, float) and pd.isna(valor)):
        return ''
    return str(int(valor)).zfill(14)


def _detectar_mudanca(cnpj_norm, status_atual_upper, stage_indice_atual, historico_anterior):
    if historico_anterior is None:
        return None, None
    if cnpj_norm not in historico_anterior.index:
        return 'novo', None

    row_ant = historico_anterior.loc[cnpj_norm]
    status_ant = str(row_ant.get('status', '')).strip().upper()

    if status_ant == status_atual_upper:
        return None, None

    indice_ant = int(row_ant.get('stage_indice', 0))
    label_ant = str(row_ant.get('status', '')).strip()

    if indice_ant == _INDICE_DEAD_END and stage_indice_atual == _INDICE_DEAD_END:
        return None, None
    if stage_indice_atual == _INDICE_DEAD_END:
        return 'perdido', label_ant
    if indice_ant == _INDICE_DEAD_END:
        return 'progresso', label_ant
    if stage_indice_atual > indice_ant:
        return 'progresso', label_ant
    if stage_indice_atual < indice_ant:
        return 'regressao', label_ant

    return None, None


def _meta_status(status_texto):
    chave = str(status_texto or '').strip().upper()
    meta = STAGE_META.get(chave)
    if meta:
        return {**meta, 'label': meta['label'] or str(status_texto).strip().title()}
    return {**_STAGE_META_PADRAO, 'label': str(status_texto or '—').strip().title()}


def _fmt_nome(valor):
    if valor in (None, '') or (isinstance(valor, float) and pd.isna(valor)):
        return ''
    return str(valor).strip().title()


def _equipe_ativa_producao(equipe):
    """Mesmo critério de 'ativo' usado no Zerados (ver
    calculo_zerados._equipe_ativa_zerados): inclui ativo/férias/experiência,
    exclui afastamento/gestante/desligado."""
    mask = equipe['DataDesligamento'].isna()
    sit = equipe['Situacao'].fillna('').astype(str).str.strip().str.upper()
    mask &= ~sit.isin(['AFASTAMENTO', 'GESTANTE'])
    if 'Cargo' in equipe.columns:
        mask &= equipe['Cargo'].astype(str).str.upper() == 'CONSULTOR'
    return equipe[mask].copy()


def kpis_producao_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, historico_anterior=None):
    sup_matr = sup_row['Matricula']
    sup_nome = sup_row['NomeUsuario']
    sup_nome_titulo = _fmt_nome(sup_nome)
    coord_nome_titulo = _fmt_nome(sup_row.get('Nome_Coordenador'))

    equipe = calculo.monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)
    equipe_ativa = _equipe_ativa_producao(equipe)

    # mesma correção de CPF usada no Zerados/Comparativo (calculo.corrige_fve)
    # — sem ela, indicação lançada pelo supervisor em nome próprio ficaria de
    # fora da equipe (CPF do supervisor não está em equipe_ativa.CPF_str).
    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    cpf_para_nome = dict(zip(equipe_ativa['CPF_str'], equipe_ativa['NomeUsuario'].str.title()))
    fve_equipe = fve_todos[fve_todos['CPF_str'].isin(cpf_para_nome.keys())].copy()

    # Só os últimos 30 dias — tempo de vida de um link de indicação; passado
    # isso, a indicação não é mais acionável, então não faz sentido mostrar.
    limite_30_dias = pd.Timestamp.now().normalize() - pd.Timedelta(days=30)
    fve_equipe = fve_equipe[fve_equipe['DATA INDICACAO'] >= limite_30_dias]

    fve_equipe = fve_equipe.sort_values('DATA INDICACAO', ascending=False)

    linhas = []
    for _, r in fve_equipe.iterrows():
        meta = _meta_status(r['STATUS'])
        cnpj_norm = _normaliza_cnpj(r['CNPJ EMPRESA'])
        status_upper = str(r['STATUS'] or '').strip().upper()
        mudanca, status_anterior = _detectar_mudanca(cnpj_norm, status_upper, meta['indice'], historico_anterior)
        linhas.append({
            'executivo_cpf': r['CPF_str'],
            'executivo_nome': cpf_para_nome[r['CPF_str']],
            'cnpj': r['CNPJ EMPRESA'],
            'cnpj_norm': cnpj_norm,
            'data_indicacao': r['DATA INDICACAO'],
            'data_atualizacao': r['DATA ULTIMA ATUALIZACAO'],
            'status_texto': str(r['STATUS'] or '').strip(),
            'bucket': r['bucket'],
            'stage': meta,
            'mudanca': mudanca,
            'status_anterior': status_anterior,
            'representante_nome': r.get('NOME REPRESENTANTE'),
            'representante_ddd': r.get('DDD'),
            'representante_telefone': r.get('TELEFONE'),
            'representante_email': r.get('EMAIL'),
            'supervisor_nome': sup_nome_titulo,
            'coordenador_nome': coord_nome_titulo,
        })

    snapshot_hoje = []
    cnpjs_vistos = set()
    for l in linhas:
        if l['cnpj_norm'] and l['cnpj_norm'] not in cnpjs_vistos:
            cnpjs_vistos.add(l['cnpj_norm'])
            snapshot_hoje.append({
                'cnpj': l['cnpj_norm'],
                'executivo_cpf': l['executivo_cpf'],
                'executivo_nome': l['executivo_nome'],
                'supervisor': sup_nome,
                'status': l['status_texto'],
                'stage_indice': l['stage']['indice'],
            })

    executivos = sorted(cpf_para_nome.items(), key=lambda item: item[1])

    bucket_counts = fve_equipe['bucket'].value_counts()
    resumo = {
        'total': len(fve_equipe),
        'aberta': int(bucket_counts.get('CONTA_ABERTA', 0)),
        'banco': int(bucket_counts.get('RESP_BANCO', 0)),
        'ak': int(bucket_counts.get('RESP_AK', 0)),
        'web': int(bucket_counts.get('EM_ABERTURA_WEB', 0)),
        'negada': int(bucket_counts.get('DERIVADA_NEGADA', 0)),
    }

    status_presentes = sorted({l['status_texto'] for l in linhas})

    return {
        'titular': {'nivel': 'supervisor', 'nome': sup_nome, 'matricula': sup_matr},
        'executivos': [{'cpf': cpf, 'nome': nome} for cpf, nome in executivos],
        'status_presentes': status_presentes,
        'linhas': linhas,
        'resumo': resumo,
        'snapshot_hoje': snapshot_hoje,
        # executivos ativos no cadastro (ver calculo.executivos_ativos) —
        # régua diferente de `executivos` acima, que inclui férias
        'ativos': calculo.executivos_ativos(equipe),
    }


def _merge_kpis_producao(kpis_por_sup, titular):
    todas_linhas = []
    todos_exec = {}
    snapshot_hoje = []
    supervisores = []

    for sup_nome, kpi_sup in kpis_por_sup:
        for l in kpi_sup['linhas']:
            l['supervisor_nome'] = sup_nome
        todas_linhas.extend(kpi_sup['linhas'])
        for e in kpi_sup['executivos']:
            todos_exec.setdefault(e['cpf'], e)
        snapshot_hoje.extend(kpi_sup.get('snapshot_hoje', []))
        supervisores.append(sup_nome)

    todas_linhas.sort(
        key=lambda l: l['data_indicacao'] if not pd.isna(l['data_indicacao']) else pd.Timestamp.min,
        reverse=True)

    buckets = {}
    for l in todas_linhas:
        b = l['bucket']
        buckets[b] = buckets.get(b, 0) + 1

    resumo = {
        'total': len(todas_linhas),
        'aberta': buckets.get('CONTA_ABERTA', 0),
        'banco': buckets.get('RESP_BANCO', 0),
        'ak': buckets.get('RESP_AK', 0),
        'web': buckets.get('EM_ABERTURA_WEB', 0),
        'negada': buckets.get('DERIVADA_NEGADA', 0),
    }

    executivos = sorted(todos_exec.values(), key=lambda e: e['nome'])
    status_presentes = sorted({l['status_texto'] for l in todas_linhas})
    ativos_por_grupo = sorted(((nome, k.get('ativos', 0)) for nome, k in kpis_por_sup),
                              key=lambda t: (-t[1], t[0]))

    return {
        'ativos': sum(n for _, n in ativos_por_grupo),
        'ativos_por_grupo': ativos_por_grupo,
        'ativos_grupo_label': 'Supervisor',
        'titular': titular,
        'supervisores': sorted(set(supervisores)),
        'executivos': executivos,
        'status_presentes': status_presentes,
        'linhas': todas_linhas,
        'resumo': resumo,
        'snapshot_hoje': snapshot_hoje,
    }


def kpis_producao_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor=None,
                                historico_anterior=None):
    kpis = []
    for sup_row, _eq in equipes_por_sup:
        sup_nome = sup_row['NomeUsuario'].title()
        kpi_sup = kpis_producao_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes,
                                            historico_anterior=historico_anterior)
        kpis.append((sup_nome, kpi_sup))

    titular = {'nivel': 'coordenador', 'nome': coord_row['NomeUsuario'],
               'matricula': coord_row.get('Matricula', '')}
    resultado = _merge_kpis_producao(kpis, titular)
    coord_nome_titulo = _fmt_nome(coord_row['NomeUsuario'])
    for l in resultado['linhas']:
        l['coordenador_nome'] = coord_nome_titulo
    return resultado


def kpis_producao_empresa(nome_bloco, sup_rows_com_coord, prod, usr, fve_ak, fve_jgk,
                           ano, mes, historico_anterior=None):
    kpis = []
    coordenadores = set()
    for coord_nome, sup_row in sup_rows_com_coord:
        sup_nome = sup_row['NomeUsuario'].title()
        kpi_sup = kpis_producao_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes,
                                            historico_anterior=historico_anterior)
        coord_nome_title = coord_nome.title() if coord_nome else None
        for l in kpi_sup['linhas']:
            l['coordenador_nome'] = coord_nome_title or ''
        kpis.append((sup_nome, kpi_sup))
        if coord_nome_title:
            coordenadores.add(coord_nome_title)

    titular = {'nivel': 'empresa', 'nome': nome_bloco}
    resultado = _merge_kpis_producao(kpis, titular)
    resultado['coordenadores'] = sorted(coordenadores)
    if coordenadores:
        # Presencial: executivos ativos somados por coordenador (a lista vem
        # 1 linha por supervisor, com o coordenador de cada um)
        por_coord = {}
        # `kpis` tem 1 item por item de sup_rows_com_coord, na mesma ordem
        for (coord_nome, _sup_row), (_nome, kp) in zip(sup_rows_com_coord, kpis):
            chave = coord_nome.title() if coord_nome else 'Sem coordenador'
            por_coord[chave] = por_coord.get(chave, 0) + kp.get('ativos', 0)
        resultado['ativos_por_grupo'] = sorted(por_coord.items(), key=lambda t: (-t[1], t[0]))
        resultado['ativos_grupo_label'] = 'Coordenador'
    return resultado
