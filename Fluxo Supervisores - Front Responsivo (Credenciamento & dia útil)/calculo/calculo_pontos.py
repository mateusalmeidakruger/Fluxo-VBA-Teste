"""Módulo de cálculo — boletim Pontos (recência de indicação FVE + Pontos M0/M1).

⚠️ Regra própria deste boletim (decisão do usuário, 2026-08-13): Pontos e
Oportunidade de Pontos filtram a Produção só por `Produto` (CONTA_CORRENTE_PJ
/ CREDENCIAMENTO) — SEM aplicar `calculo.STATUS_VALIDOS` (DIGITADO/
REPESCAGEM), diferente de todo os outros boletins. Ver seção 3.6/9.4 do
DOCUMENTACAO.md sobre regras de conta/pontuação que já divergem entre
boletins — esta é mais uma.
"""
import pandas as pd
from datetime import date
from . import calculo

PRODUTOS_M01 = ['CONTA_CORRENTE_PJ', 'CREDENCIAMENTO']


def _equipe_ativa_pontos(equipe):
    """Inclui ativo, férias e em experiência.
    Exclui afastamento, gestante e desligado (mesma régua do Zerados —
    ver calculo_zerados._equipe_ativa_zerados)."""
    mask = equipe['DataDesligamento'].isna()
    sit = equipe['Situacao'].fillna('').astype(str).str.strip().str.upper()
    mask &= ~sit.isin(['AFASTAMENTO', 'GESTANTE'])
    if 'Cargo' in equipe.columns:
        mask &= equipe['Cargo'].astype(str).str.upper() == 'CONSULTOR'
    return equipe[mask].copy()


def _faixa_dias(dias):
    """Régua gradual de 3 faixas pro fundo vermelho da célula 'Dias sem
    Indicar' — quem nunca indicou (dias=None) cai na faixa mais forte."""
    if dias is None:
        return 'forte'
    if dias <= 3:
        return 'ok'
    if dias <= 7:
        return 'leve'
    if dias <= 14:
        return 'medio'
    return 'forte'


def _pontos_grupo(matriculas, p_mes):
    """Soma Pontos/OportunidadesDePontos de um grupo de matrículas (1 pessoa
    ou um time inteiro) — só filtra por Produto, sem filtro de Status (ver
    docstring do módulo)."""
    pg = p_mes[p_mes['Matricula'].isin(matriculas)]
    pontos_conta = int(pg[pg['Produto'] == 'CONTA_CORRENTE_PJ']['Pontos'].sum())
    pontos_cred = int(pg[pg['Produto'] == 'CREDENCIAMENTO']['Pontos'].sum())
    opp_conta = int(pg[pg['Produto'] == 'CONTA_CORRENTE_PJ']['OportunidadesDePontos'].sum())
    opp_cred = int(pg[pg['Produto'] == 'CREDENCIAMENTO']['OportunidadesDePontos'].sum())
    return {
        'pontos_conta': pontos_conta, 'pontos_cred': pontos_cred,
        'pontos_total': pontos_conta + pontos_cred,
        'opp_conta': opp_conta, 'opp_cred': opp_cred,
        'opp_total': opp_conta + opp_cred,
    }


def _linha_pessoa_fve(c, fve_todos, ano_ref, mes_ref):
    """Última indicação/dias sem indicar olham TODO o FVE carregado (recência
    não pode ficar restrita ao mês, senão quem indicou no mês passado e
    parou pareceria "em dia"). Total de indicações, por outro lado, é só do
    mês vigente (`ano_ref`/`mes_ref`) — decisão do usuário, 2026-08-13:
    contar indicação de qualquer mês inflava o número e não respondia "e
    esse mês?"."""
    fve_c = fve_todos[fve_todos['CPF_str'] == c['CPF_str']]
    ultima = fve_c['DATA INDICACAO'].max() if len(fve_c) > 0 else None
    dias = (pd.Timestamp(date.today()) - ultima).days if ultima is not None and pd.notna(ultima) else None
    fve_mes = fve_c[(fve_c['DATA INDICACAO'].dt.year == ano_ref) & (fve_c['DATA INDICACAO'].dt.month == mes_ref)]
    total_mes = len(fve_mes)
    return {
        'matricula': c['Matricula'],
        'nome': c['NomeUsuario'],
        'ini': calculo._iniciais(c['NomeUsuario']),
        'status': calculo.status_pessoa(c),
        'ultima_indicacao': ultima,
        'dias_sem_indicar': dias,
        'faixa': _faixa_dias(dias),
        'total_indicacoes': total_mes,
        'zerada_mes': total_mes == 0,
    }


def _linha_pessoa_pontos(c, p_mes):
    linha = {
        'matricula': c['Matricula'],
        'nome': c['NomeUsuario'],
        'ini': calculo._iniciais(c['NomeUsuario']),
        'status': calculo.status_pessoa(c),
    }
    linha.update(_pontos_grupo([c['Matricula']], p_mes))
    return linha


def _linha_time_fve(nome, status, equipe_f, fve_todos, ano_ref, mes_ref):
    linhas_pessoa = [_linha_pessoa_fve(c, fve_todos, ano_ref, mes_ref) for _, c in equipe_f.iterrows()]
    contagem = {'ok': 0, 'leve': 0, 'medio': 0, 'forte': 0}
    for lp in linhas_pessoa:
        contagem[lp['faixa']] += 1
    total_indicacoes = sum(lp['total_indicacoes'] for lp in linhas_pessoa)
    total = len(equipe_f)
    return {
        'nome': nome,
        'ini': calculo._iniciais(nome),
        'status': status,
        'total': total,
        **contagem,
        'pct_forte': round(contagem['forte'] / max(total, 1) * 100),
        'total_indicacoes': total_indicacoes,
    }


def _anota_ativos(linha_fve, linha_pts, eq):
    """Executivos ativos do time (régua do cadastro, ver
    calculo.executivos_ativos) + quantos estão de férias — as faixas e o
    `total` da linha continuam contando ativos + férias (_equipe_ativa_pontos),
    então o render mostra os dois números pra a conta fechar."""
    extra = {'ativos': calculo.executivos_ativos(eq), 'ferias': calculo.executivos_em_ferias(eq)}
    linha_fve.update(extra)
    linha_pts.update(extra)


def _linha_time_pontos(nome, status, matriculas, p_mes, total_ativos=None):
    linha = {'nome': nome, 'ini': calculo._iniciais(nome), 'status': status, 'total': total_ativos}
    linha.update(_pontos_grupo(matriculas, p_mes))
    return linha


def _resumo_fve_pessoa(tabela):
    contagem = {'ok': 0, 'leve': 0, 'medio': 0, 'forte': 0}
    for r in tabela:
        contagem[r['faixa']] += 1
    total_ativos = len(tabela)
    return {
        'total': total_ativos,
        **contagem,
        'pct_forte': round(contagem['forte'] / max(total_ativos, 1) * 100),
        'total_indicacoes': sum(r['total_indicacoes'] for r in tabela),
    }


def _resumo_fve_agregado(tabela):
    total = sum(r['total'] for r in tabela)
    contagem = {k: sum(r[k] for r in tabela) for k in ('ok', 'leve', 'medio', 'forte')}
    return {
        'ativos': sum(r.get('ativos', 0) for r in tabela),
        'ferias': sum(r.get('ferias', 0) for r in tabela),
        'total': total,
        **contagem,
        'pct_forte': round(contagem['forte'] / max(total, 1) * 100),
        'total_indicacoes': sum(r['total_indicacoes'] for r in tabela),
    }


def _resumo_pontos(tabela):
    campos = ('pontos_conta', 'pontos_cred', 'pontos_total', 'opp_conta', 'opp_cred', 'opp_total')
    return {c: sum(r[c] for r in tabela) for c in campos}


def _atribui_rank(tabela, campo='pontos_total'):
    """Ranking padrão tipo esportivo (1, 1, 3, 4...) — mesma lógica de
    calculo_zerados._atribui_rank, aplicada aqui à tabela de Pontos."""
    rank_atual = 0
    valor_anterior = None
    for i, r in enumerate(tabela, start=1):
        valor = r[campo]
        if valor != valor_anterior:
            rank_atual = i
            valor_anterior = valor
        r['rank'] = rank_atual
    return tabela


def _tabelas_pessoa(equipe_f, fve_todos, p_mes, ano, mes):
    """Tabela_fve + tabela_pontos pessoa-a-pessoa (1 linha por consultor de
    `equipe_f`, já filtrada pra ativos) — núcleo comum de
    `kpis_pontos_supervisor` e `kpis_pontos_avulso` (grupo sem supervisor)."""
    tabela_fve = [_linha_pessoa_fve(c, fve_todos, ano, mes) for _, c in equipe_f.iterrows()]
    tabela_pontos = [_linha_pessoa_pontos(c, p_mes) for _, c in equipe_f.iterrows()]

    # copia dias_sem_indicar/faixa pra cada linha de pontos (mesma pessoa, na
    # mesma ordem de equipe_f) — usado só pelo filtro "Dias sem Indicar" do
    # dashboard interativo, que precisa filtrar as duas tabelas (Indicações
    # e Pontos) pelo mesmo critério.
    for pr, fr in zip(tabela_pontos, tabela_fve):
        pr['dias_sem_indicar'] = fr['dias_sem_indicar']
        pr['faixa'] = fr['faixa']

    tabela_fve.sort(key=lambda r: (-1 if r['dias_sem_indicar'] is None else -r['dias_sem_indicar'], r['nome']))
    tabela_pontos.sort(key=lambda r: (-r['pontos_total'], r['nome']))
    _atribui_rank(tabela_pontos, 'pontos_total')
    return tabela_fve, tabela_pontos


def kpis_pontos_avulso(eq, prod, usr, fve_ak, fve_jgk, ano, mes):
    """Tabela_fve + tabela_pontos pessoa-a-pessoa pra um grupo SEM supervisor
    (vaga aberta, ex. "TBA TAUBATE" — ver `calculo.monta_equipe_coordenador`,
    `grupos_sem_supervisor`). Esses consultores já entram nos agregados de
    `kpis_pontos_coordenador`/`kpis_pontos_empresa`; esta função é só pra
    completar a aba "Por Consultor" com eles também (decisão do usuário,
    2026-08-13 — o Zerados não faz isso, o Pontos faz de propósito)."""
    equipe_f = _equipe_ativa_pontos(eq)

    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    p_mes = calculo._prod_mes_vigente(prod)
    p_mes = p_mes[p_mes['Matricula'].isin(equipe_f['Matricula'].tolist())]

    return _tabelas_pessoa(equipe_f, fve_todos, p_mes, ano, mes)


def kpis_pontos_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes):
    sup_matr = sup_row['Matricula']
    sup_nome = sup_row['NomeUsuario']

    equipe = calculo.monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)
    equipe_f = _equipe_ativa_pontos(equipe)
    projeto = calculo.determina_projeto(sup_row.get('Nome_Coordenador'))

    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    p_mes_vigente = calculo._prod_mes_vigente(prod)
    # ─── Pontos do BANNER (resumo): soma bruta da equipe TODA, inclusive
    # desligado/afastamento/gestante/licença — decisão do usuário, 2026-08-17:
    # o supervisor precisa saber o total real de pontos produzidos pela
    # equipe, mesmo por quem já não está mais ativo. A TABELA (tabela_pontos,
    # abaixo) continua só ativos/férias — ali o objetivo é acompanhar quem
    # ainda está na equipe, não faz sentido listar quem já saiu.
    pontos_bruto = _pontos_grupo(equipe['Matricula'].tolist(), p_mes_vigente)
    p_mes = p_mes_vigente[p_mes_vigente['Matricula'].isin(equipe_f['Matricula'].tolist())]

    tabela_fve, tabela_pontos = _tabelas_pessoa(equipe_f, fve_todos, p_mes, ano, mes)

    return {
        'titular': {
            'nivel': 'supervisor',
            'nome': sup_nome,
            'coordenador': sup_row.get('Nome_Coordenador', '—'),
            'projeto': projeto,
        },
        'ano_ref': ano,
        'mes_ref': mes,
        'resumo': {**_resumo_fve_pessoa(tabela_fve), **pontos_bruto,
                   'ativos': calculo.executivos_ativos(equipe),
                   'ferias': calculo.executivos_em_ferias(equipe)},
        # soma só de quem está na tabela (ativos/férias) — usada na linha de
        # Total DENTRO da tabela, pra ela bater com as linhas visíveis (o
        # resumo acima, bruto, é só pro banner/cards do topo).
        'tabela_totais': _resumo_pontos(tabela_pontos),
        'tabela_fve': tabela_fve,
        'tabela_pontos': tabela_pontos,
        'linha_label': ('Consultor', 'Consultores'),
    }


def kpis_pontos_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                             fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor=None):
    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    p_mes = calculo._prod_mes_vigente(prod)
    # ver comentário equivalente em kpis_pontos_supervisor — o banner soma a
    # equipe TODA (equipe_total já vem com os grupos_sem_supervisor
    # consolidados, ver calculo.monta_equipe_coordenador), a tabela abaixo
    # continua só ativos/férias por supervisor.
    pontos_bruto = _pontos_grupo(equipe_total['Matricula'].tolist(), p_mes)

    tabela_fve = []
    tabela_pontos = []
    for sup_row, eq in equipes_por_sup:
        eq_f = _equipe_ativa_pontos(eq)
        nome_sup = sup_row['NomeUsuario']
        status_sup = calculo.status_pessoa(sup_row)
        tabela_fve.append(_linha_time_fve(nome_sup, status_sup, eq_f, fve_todos, ano, mes))
        tabela_pontos.append(_linha_time_pontos(nome_sup, status_sup, eq_f['Matricula'].tolist(), p_mes, len(eq_f)))
        _anota_ativos(tabela_fve[-1], tabela_pontos[-1], eq)

    for nome_sup, eq in (grupos_sem_supervisor or []):
        eq_f = _equipe_ativa_pontos(eq)
        tabela_fve.append(_linha_time_fve(nome_sup, '—', eq_f, fve_todos, ano, mes))
        tabela_pontos.append(_linha_time_pontos(nome_sup, '—', eq_f['Matricula'].tolist(), p_mes, len(eq_f)))
        _anota_ativos(tabela_fve[-1], tabela_pontos[-1], eq)

    tabela_fve.sort(key=lambda r: (-r['forte'], -r['total_indicacoes'], r['nome']))
    tabela_pontos.sort(key=lambda r: (-r['pontos_total'], r['nome']))
    _atribui_rank(tabela_pontos, 'pontos_total')

    return {
        'titular': {
            'nivel': 'coordenador',
            'nome': coord_row['NomeUsuario'],
            'coordenador': None,
            'projeto': 'Presencial',
        },
        'ano_ref': ano,
        'mes_ref': mes,
        'resumo': {**_resumo_fve_agregado(tabela_fve), **pontos_bruto},
        'tabela_totais': _resumo_pontos(tabela_pontos),
        'tabela_fve': tabela_fve,
        'tabela_pontos': tabela_pontos,
        'linha_label': ('Supervisor', 'Supervisores'),
    }


def kpis_pontos_empresa(nome_bloco, projeto, grupos, prod, usr, fve_ak, fve_jgk, ano, mes):
    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    p_mes = calculo._prod_mes_vigente(prod)
    # ver comentário equivalente em kpis_pontos_supervisor — o banner soma
    # todo mundo de todos os grupos (bruto), a tabela abaixo continua só
    # ativos/férias por grupo.
    equipe_total_bruto = pd.concat([eq for _, _, eq in grupos], ignore_index=True)
    pontos_bruto = _pontos_grupo(equipe_total_bruto['Matricula'].tolist(), p_mes)

    tabela_fve = []
    tabela_pontos = []
    for nome, status, eq in grupos:
        eq_f = _equipe_ativa_pontos(eq)
        tabela_fve.append(_linha_time_fve(nome, status, eq_f, fve_todos, ano, mes))
        tabela_pontos.append(_linha_time_pontos(nome, status, eq_f['Matricula'].tolist(), p_mes, len(eq_f)))
        _anota_ativos(tabela_fve[-1], tabela_pontos[-1], eq)

    tabela_fve.sort(key=lambda r: (-r['forte'], -r['total_indicacoes'], r['nome']))
    tabela_pontos.sort(key=lambda r: (-r['pontos_total'], r['nome']))
    _atribui_rank(tabela_pontos, 'pontos_total')

    linha_label = ('Coordenador', 'Coordenadores') if nome_bloco == 'Presencial' else ('Supervisor', 'Supervisores')

    return {
        'titular': {
            'nivel': 'empresa',
            'nome': f'Almeida Kruger · {nome_bloco}',
            'coordenador': None,
            'projeto': projeto,
        },
        'ano_ref': ano,
        'mes_ref': mes,
        'resumo': {**_resumo_fve_agregado(tabela_fve), **pontos_bruto},
        'tabela_totais': _resumo_pontos(tabela_pontos),
        'tabela_fve': tabela_fve,
        'tabela_pontos': tabela_pontos,
        'linha_label': linha_label,
    }
