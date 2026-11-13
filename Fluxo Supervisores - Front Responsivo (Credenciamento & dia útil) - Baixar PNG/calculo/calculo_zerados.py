"""Módulo de cálculo — boletim Zerados (acompanhamento de indicações FVE)."""
from datetime import date

import pandas as pd
from . import calculo
from . import calculo_gatilho

# ─── Selo "Conta Aberta" — meta: 0 consultores ativos zerados de Conta
# Aberta (por DATA ULTIMA ATUALIZACAO, ver _status_mes_pessoa) até
# o N-ésimo dia útil do mês, considerando feriados. Decisão do usuário
# (2026-09-04): o selo é ancorado na DATA DA CONTA (DATA ULTIMA
# ATUALIZACAO <= cutoff), não na data em que o boletim é gerado — o banco
# pode processar uma conta de madrugada, no fim do próprio dia do cutoff,
# e isso só aparece na base quando ela é baixada de novo no dia seguinte.
# Ver docstring de selo_conta_aberta_equipe.
N_DIAS_UTEIS_SELO_CONTA_ABERTA = 5

# ─── Para testes: usa o mês anterior ao detectado na Producao.
# Quando os testes acabarem, trocar para False e o relatório
# seguirá o mês corrente automaticamente.
_USAR_MES_ANTERIOR = False

# Status válidos pra recalcular um mês PASSADO/FECHADO da Producao (só usado
# em `_prod_val_mes_ref`, pro recálculo retroativo do gatilho do mês
# anterior) — diferente de `calculo.STATUS_VALIDOS` (DIGITADO/REPESCAGEM),
# que vale pro mês vigente. Quando o mês fecha, a Producao migra os
# registros de DIGITADO pra VALIDADO (ver DOCUMENTACAO.md); sem VALIDADO
# aqui, o mês anterior fica com pontos artificialmente zerados e todo mundo
# aparece como "não bateu o gatilho".
_STATUS_VALIDOS_MES_FECHADO = calculo.STATUS_VALIDOS + ['VALIDADO']


def detecta_mes_ano_fve(fve_ak, fve_jgk):
    """Detecta (ano, mes) mais recente a partir da coluna DATA INDICACAO
    dos FVEs — usado pelo Zerados em vez de depender da Producao."""
    datas = pd.concat([
        fve_ak['DATA INDICACAO'].dropna(),
        fve_jgk['DATA INDICACAO'].dropna(),
    ])
    if len(datas) == 0:
        raise ValueError("Não foi possível detectar mês/ano na coluna DATA INDICACAO do FVE.")
    periodo = datas.dt.to_period('M').max()
    return periodo.year, periodo.month


def _mes_referencia(ano, mes):
    if _USAR_MES_ANTERIOR:
        if mes == 1:
            return ano - 1, 12
        return ano, mes - 1
    return ano, mes


def _mes_anterior_ref(ano_ref, mes_ref):
    if mes_ref == 1:
        return ano_ref - 1, 12
    return ano_ref, mes_ref - 1


def _prod_val_mes_ref(prod, ano, mes):
    """Producao filtrada a um mês específico (não necessariamente o
    vigente) e só status válidos — a mesma planilha traz o mês vigente e o
    anterior juntos, então dá pra recalcular o gatilho do mês de referência
    direto dela, sem depender de snapshot. None se a Producao não tiver
    nenhuma linha daquele mês (dado indisponível, ex.: mês fora da janela
    que a planilha carrega)."""
    p_mes = prod[prod['DataBase'].dt.to_period('M') == pd.Period(year=ano, month=mes, freq='M')]
    if len(p_mes) == 0:
        return None
    return p_mes[p_mes['Status'].isin(_STATUS_VALIDOS_MES_FECHADO)]


def _bateu_gatilho_mes(matricula, data_admissao, projeto_default, p_val_mes, ano_ref, mes_ref):
    """Recalcula se a pessoa bateu o gatilho (Conta E GET) em (ano_ref,
    mes_ref) direto da Producao daquele mês — mesma régua por tempo de casa
    do boletim Gatilho (calculo_gatilho._meta_por_tenure): a faixa madura
    dessa régua (16/12 Presencial, 20/8 Remoto) já é a mesma meta usada lá
    pra quem tem 3+ meses de casa, então não precisa da Quadrante (que é um
    retrato do presente, não serviria pra reconstituir um mês passado).
    None se a pessoa ainda não tinha sido admitida no mês de referência (sem
    como ter resultado) ou se `p_val_mes` é None (mês indisponível na
    Producao)."""
    if p_val_mes is None or pd.isna(data_admissao):
        return None
    ref_end = pd.Timestamp(year=ano_ref, month=mes_ref, day=1) + pd.offsets.MonthEnd(0)
    if pd.Timestamp(data_admissao) > ref_end:
        return None
    p_pessoa = p_val_mes[p_val_mes['Matricula'] == matricula]
    tempo_casa = calculo_gatilho._tempo_de_casa(data_admissao, ref_end)
    meta_conta, meta_cred = calculo_gatilho._meta_por_tenure(tempo_casa, projeto_default)
    pontos_conta = p_pessoa[p_pessoa['Produto'] == 'CONTA_CORRENTE_PJ']['Pontos'].sum()
    pontos_cred = p_pessoa[p_pessoa['Produto'] == 'CREDENCIAMENTO']['Pontos'].sum()
    return bool(pontos_conta >= meta_conta and pontos_cred >= meta_cred)


def _gatilho_pessoa(c, projeto_default, p_val_ant, ano_ant, mes_ant):
    """True/False/None (sem dado, ex.: admitido depois do mês anterior) — se
    a pessoa bateu o gatilho no mês anterior, recalculado direto da
    Producao daquele mês (ver _bateu_gatilho_mes)."""
    return _bateu_gatilho_mes(c['Matricula'], c.get('DataAdmissao'), projeto_default, p_val_ant, ano_ant, mes_ant)


def _gatilho_equipe(equipe, projeto_default, p_val_ant, ano_ant, mes_ant):
    """(bateram, total) de quantos em `equipe` bateram o gatilho do mês
    anterior — total é só quem já estava admitido naquele mês (quem entrou
    depois não tem como ter um resultado de mês passado). (None, None) se a
    Producao não tiver dado desse mês."""
    resultados = [
        _bateu_gatilho_mes(row['Matricula'], row.get('DataAdmissao'), projeto_default, p_val_ant, ano_ant, mes_ant)
        for _, row in equipe.iterrows()
    ]
    encontrados = [r for r in resultados if r is not None]
    if not encontrados:
        return None, None
    return sum(encontrados), len(encontrados)


def _equipe_ativa_zerados(equipe):
    """Inclui ativo, férias e em experiência.
    Exclui afastamento, gestante e desligado."""
    mask = equipe['DataDesligamento'].isna()
    sit = equipe['Situacao'].fillna('').astype(str).str.strip().str.upper()
    mask &= ~sit.isin(['AFASTAMENTO', 'GESTANTE'])
    if 'Cargo' in equipe.columns:
        mask &= equipe['Cargo'].astype(str).str.upper() == 'CONSULTOR'
    return equipe[mask].copy()


def _status_display(row, ano_ref, mes_ref):
    sit = str(row.get('Situacao', '') or '').strip().upper()
    if 'RIAS' in sit:
        return 'FÉRIAS'
    dt_adm = row.get('DataAdmissao')
    if pd.notna(dt_adm):
        ref_end = pd.Timestamp(year=ano_ref, month=mes_ref, day=1) + pd.offsets.MonthEnd(0)
        if (ref_end - pd.Timestamp(dt_adm)).days <= 90:
            return 'EM EXPERIÊNCIA'
    return 'ATIVO'


def _tempo_casa(dt_adm, ano_ref, mes_ref):
    """Tempo de casa até HOJE — antes contava até o último dia do mês de
    referência, então quem entrou dia 05/10 aparecia com 26 dias já no dia
    08/10 (decisão do usuário, 2026-10-08). Se o mês de referência já
    fechou, conta até o fim dele."""
    if pd.isna(dt_adm):
        return ''
    adm = pd.Timestamp(dt_adm)
    ref_end = min(pd.Timestamp(year=ano_ref, month=mes_ref, day=1) + pd.offsets.MonthEnd(0),
                  pd.Timestamp(date.today()))
    dias = (ref_end - adm).days
    if dias <= 0:
        return 'recém-admitido'
    if dias < 31:
        return f'{dias} {"dia" if dias == 1 else "dias"}'
    meses_total = (ref_end.year - adm.year) * 12 + (ref_end.month - adm.month)
    if adm.day > ref_end.day:
        meses_total -= 1
    anos = meses_total // 12
    meses = meses_total % 12
    if anos == 0:
        return f'{meses} {"mês" if meses == 1 else "meses"}'
    if meses == 0:
        return f'{anos} {"ano" if anos == 1 else "anos"}'
    m_txt = f'{meses} {"mês" if meses == 1 else "meses"}'
    return f'{anos} {"ano" if anos == 1 else "anos"} e {m_txt}'


# ─── Regra mista de status (decisão do usuário, 2026-09-01): Conta Aberta
# conta por DATA ULTIMA ATUALIZACAO — reflete quando a conta abriu de fato,
# não importa se a indicação é de um mês anterior. Os demais status
# (Banco/AK/Web/Negada) continuam contando por DATA INDICACAO do mês de
# referência, como sempre. O "total" de cada pessoa é a SOMA desses dois
# grupos — por isso pode ser diferente do número de indicações feitas no
# mês (uma indicação de agosto que só abriu em setembro conta em
# setembro), mas em compensação a soma das colunas de status sempre bate
# com o total e os percentuais sempre fecham em 100%. Isso vale pra toda
# a planilha do Zerados (tabela pessoa-a-pessoa e as linhas agregadas de
# Coordenador/Empresa) — não existe mais uma aba separada de "Contas
# Abertas do Mês" pra essa conta, porque agora a tabela principal já bate.
def _status_mes_pessoa(cpf, fve_todos, ano_ref, mes_ref, aberta_ate=None):
    """`aberta_ate` (opcional, `date`) restringe CONTA_ABERTA a quem teve
    DATA ULTIMA ATUALIZACAO até aquele dia (inclusive) — só usado pelo selo
    (ver selo_conta_aberta_equipe); a tabela principal chama sem esse
    parâmetro e continua com a regra mensal cheia."""
    fve_cpf = fve_todos[fve_todos['CPF_str'] == cpf]
    aberta_mask = (
        (fve_cpf['bucket'] == 'CONTA_ABERTA') &
        (fve_cpf['DATA ULTIMA ATUALIZACAO'].dt.year == ano_ref) &
        (fve_cpf['DATA ULTIMA ATUALIZACAO'].dt.month == mes_ref)
    )
    if aberta_ate is not None:
        aberta_mask &= fve_cpf['DATA ULTIMA ATUALIZACAO'].dt.date <= aberta_ate
    aberta = int(aberta_mask.sum())
    indicadas_mes = fve_cpf[
        (fve_cpf['DATA INDICACAO'].dt.year == ano_ref) &
        (fve_cpf['DATA INDICACAO'].dt.month == mes_ref)
    ]
    vc = indicadas_mes['bucket'].value_counts() if len(indicadas_mes) > 0 else pd.Series(dtype=int)
    banco = int(vc.get('RESP_BANCO', 0))
    ak = int(vc.get('RESP_AK', 0))
    web = int(vc.get('EM_ABERTURA_WEB', 0))
    negada = int(vc.get('DERIVADA_NEGADA', 0))
    return {
        'aberta': aberta, 'banco': banco, 'ak': ak, 'web': web, 'negada': negada,
        'total': aberta + banco + ak + web + negada,
    }


def _agrega_grupo_zerados(eq_f, fve_todos, ano_ref, mes_ref):
    """Estatísticas de status (regra mista — ver _status_mes_pessoa)
    agregadas pra um grupo inteiro (equipe de 1 supervisor, ou 1
    coordenação inteira na Empresa/Presencial) — usado nas linhas
    agregadas de kpis_zerados_coordenador/kpis_zerados_empresa."""
    n_total = len(eq_f)
    n_indicaram = 0
    n_zerados_aberta = 0
    soma = {'aberta': 0, 'banco': 0, 'ak': 0, 'web': 0, 'negada': 0, 'total': 0}
    for _, c in eq_f.iterrows():
        st = _status_mes_pessoa(c['CPF_str'], fve_todos, ano_ref, mes_ref)
        for k in soma:
            soma[k] += st[k]
        if st['total'] > 0:
            n_indicaram += 1
        if st['aberta'] == 0:
            n_zerados_aberta += 1
    n_zerados = n_total - n_indicaram
    return {
        'total': n_total,
        'indicaram': n_indicaram,
        'zerados': n_zerados,
        'zerados_aberta': n_zerados_aberta,
        'total_indicacoes': soma['total'],
        'aberta': soma['aberta'], 'banco': soma['banco'], 'ak': soma['ak'],
        'web': soma['web'], 'negada': soma['negada'],
        'pct_zerados': round(n_zerados / max(n_total, 1) * 100),
    }


def _monta_resumo(total, indicaram, zerados, zerados_ab, total_ind,
                   t_ab, t_bc, t_ak, t_wb, t_ng, gat_bateram, gat_total):
    """Percentuais/somas comuns a `_resumo_equipe` (a partir da tabela
    pessoa-a-pessoa) e `_resumo_equipe_agregada` (a partir de linhas já
    agregadas por supervisor/coordenador) — ambas só somam os campos em
    formatos de entrada diferentes e delegam a montagem do dict pra cá."""
    d = max(total_ind, 1)
    return {
        'total': total,
        'indicaram': indicaram,
        'zerados': zerados,
        'zerados_aberta': zerados_ab,
        'total_indicacoes': total_ind,
        'pct_indicaram': round(indicaram / max(total, 1) * 100),
        'pct_zerados': round(zerados / max(total, 1) * 100),
        'pct_zerados_aberta': round(zerados_ab / max(total, 1) * 100),
        'total_aberta': t_ab, 'total_banco': t_bc, 'total_ak': t_ak,
        'total_web': t_wb, 'total_negada': t_ng,
        'pct_aberta': round(t_ab / d * 100), 'pct_banco': round(t_bc / d * 100),
        'pct_ak': round(t_ak / d * 100), 'pct_web': round(t_wb / d * 100),
        'pct_negada': round(t_ng / d * 100),
        'gatilho_ant_bateram': gat_bateram,
        'gatilho_ant_total': gat_total,
    }


def _resumo_equipe(tabela):
    total = len(tabela)
    zerados = sum(1 for r in tabela if r['indicacoes'] == 0)
    indicaram = total - zerados
    zerados_ab = sum(1 for r in tabela if r['aberta'] == 0)
    total_ind = sum(r['indicacoes'] for r in tabela)
    t_ab = sum(r['aberta'] for r in tabela)
    t_bc = sum(r['banco'] for r in tabela)
    t_ak = sum(r['ak'] for r in tabela)
    t_wb = sum(r['web'] for r in tabela)
    t_ng = sum(r['negada'] for r in tabela)
    gat_vals = [r['gatilho_ant'] for r in tabela if r.get('gatilho_ant') is not None]
    gat_bateram = sum(gat_vals) if gat_vals else None
    gat_total = len(gat_vals) if gat_vals else None
    return _monta_resumo(total, indicaram, zerados, zerados_ab, total_ind,
                          t_ab, t_bc, t_ak, t_wb, t_ng, gat_bateram, gat_total)


def _atribui_rank(tabela, campo='aberta'):
    """Atribui um rank (1º, 2º, ...) a cada linha da tabela já ordenada por
    `campo` (desc) — empates repetem o rank (ranking padrão tipo esportivo:
    1, 1, 3, 4...)."""
    rank_atual = 0
    valor_anterior = None
    for i, r in enumerate(tabela, start=1):
        valor = r[campo]
        if valor != valor_anterior:
            rank_atual = i
            valor_anterior = valor
        r['rank'] = rank_atual
    return tabela


def _resumo_equipe_agregada(tabela):
    total = sum(r['total'] for r in tabela)
    indicaram = sum(r['indicaram'] for r in tabela)
    zerados = sum(r['zerados'] for r in tabela)
    zerados_ab = sum(r['zerados_aberta'] for r in tabela)
    total_ind = sum(r['total_indicacoes'] for r in tabela)
    t_ab = sum(r['aberta'] for r in tabela)
    t_bc = sum(r['banco'] for r in tabela)
    t_ak = sum(r['ak'] for r in tabela)
    t_wb = sum(r['web'] for r in tabela)
    t_ng = sum(r['negada'] for r in tabela)
    bateram_vals = [r['gatilho_ant_bateram'] for r in tabela if r.get('gatilho_ant_bateram') is not None]
    total_vals = [r['gatilho_ant_total'] for r in tabela if r.get('gatilho_ant_total') is not None]
    gat_bateram = sum(bateram_vals) if bateram_vals else None
    gat_total = sum(total_vals) if total_vals else None
    return _monta_resumo(total, indicaram, zerados, zerados_ab, total_ind,
                          t_ab, t_bc, t_ak, t_wb, t_ng, gat_bateram, gat_total)


def _tabela_pessoa_zerados(equipe_f, projeto, prod, usr, fve_ak, fve_jgk, ano_ref, mes_ref):
    """Tabela pessoa-a-pessoa (Indicações FVE + previsão de Gatilho do mês
    anterior) — núcleo comum de `kpis_zerados_supervisor` e
    `kpis_zerados_avulso` (grupo sem supervisor)."""
    fve_ak, fve_jgk = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref)
    fve_todos = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    ano_gat_ant, mes_gat_ant = _mes_anterior_ref(ano_ref, mes_ref)
    p_val_ant = _prod_val_mes_ref(prod, ano_gat_ant, mes_gat_ant)

    tabela = []
    for _, c in equipe_f.iterrows():
        status = _status_display(c, ano_ref, mes_ref)
        st = _status_mes_pessoa(c['CPF_str'], fve_todos, ano_ref, mes_ref)
        tabela.append({
            'matricula': c['Matricula'],
            'nome': c['NomeUsuario'],
            'ini': calculo._iniciais(c['NomeUsuario']),
            'status': status,
            'tempo_casa': _tempo_casa(c.get('DataAdmissao'), ano_ref, mes_ref),
            'indicacoes': st['total'],
            'aberta': st['aberta'],
            'banco': st['banco'],
            'ak': st['ak'],
            'web': st['web'],
            'negada': st['negada'],
            'gatilho_ant': _gatilho_pessoa(c, projeto, p_val_ant, ano_gat_ant, mes_gat_ant),
        })

    tabela.sort(key=lambda r: (-r['aberta'], -r['indicacoes'], r['nome']))
    _atribui_rank(tabela, 'aberta')
    return tabela, ano_gat_ant, mes_gat_ant, (p_val_ant is not None)


def kpis_zerados_avulso(eq, prod, usr, fve_ak, fve_jgk, ano, mes):
    """Tabela pessoa-a-pessoa pra um grupo SEM supervisor (vaga aberta, ex.
    "TBA TAUBATE" — ver `calculo.monta_equipe_coordenador`,
    `grupos_sem_supervisor`). Esses consultores já entram nos agregados de
    `kpis_zerados_coordenador`/`kpis_zerados_empresa` (por isso o banner da
    aba Geral já os conta); esta função é só pra completar a aba "Por
    Consultor" com eles também — sem ela, o total recalculado ao vivo nessa
    aba (que soma só as linhas visíveis) sempre ficava atrás do total da
    Geral por exatamente o tanto desse grupo (decisão do usuário,
    2026-08-13)."""
    ano_ref, mes_ref = _mes_referencia(ano, mes)
    equipe_f = _equipe_ativa_zerados(eq)
    # grupo sem supervisor só existe vinculado a um coordenador Presencial
    # (ver calculo.monta_equipe_coordenador, que é presencial-only).
    projeto = 'Presencial'
    tabela, _ano_gat_ant, _mes_gat_ant, _disp = _tabela_pessoa_zerados(
        equipe_f, projeto, prod, usr, fve_ak, fve_jgk, ano_ref, mes_ref)
    return tabela


def selo_conta_aberta_equipe(eq, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=None, com_prazo=False):
    """Selo "Conta Aberta" de UMA equipe (nível supervisor) — reaproveita
    `_status_mes_pessoa` (mesma regra mista da tabela principal: Conta
    Aberta por DATA ULTIMA ATUALIZACAO). `hoje` é parametrizável só pra dar
    pra testar os estados sem esperar a data virar; em produção fica None
    (usa o dia real).

    `conquistado` é ancorado no CUTOFF (5º dia útil), não em `hoje` — vale
    sempre que a equipe (não-vazia) está com 0 zerados usando só contas com
    DATA ULTIMA ATUALIZACAO até o cutoff (ver `_status_mes_pessoa`,
    `aberta_ate`). Decisão do usuário (2026-09-04): o banco pode processar
    uma conta durante a noite do próprio dia do cutoff, depois do
    expediente — ninguém vê isso ao vivo, e só aparece na base quando ela é
    baixada de novo no dia seguinte. Gerar o boletim nesse dia seguinte (ou
    em qualquer dia depois do cutoff) precisa reconhecer esse selo, porque a
    conta abriu DENTRO do prazo, só ficou visível depois. Já uma conta com
    DATA ULTIMA ATUALIZACAO depois do cutoff (aberta de fato após o prazo)
    não entra — por isso o corte é pela data do registro, não pela data de
    geração do boletim. `dentro_do_prazo` (hoje <= cutoff) continua existindo
    só pra decidir a aparência do card (medalha em andamento vs. encerrada),
    não trava mais o selo.

    Decisão do usuário (2026-09-01, revista em 2026-09-09): quem está EM
    EXPERIÊNCIA (< 90 dias de casa, mesma régua de `_status_display`) ou DE
    FÉRIAS/licença não conta pra essa meta — só entra no total quem está
    100% ativo. Antes só se excluía quem foi admitido no mês vigente (um
    subconjunto de "em experiência": alguém no 2º/3º mês de casa, ou de
    férias, continuava sendo contado no total e arrastava o selo pra baixo
    mesmo sem ter como abrir conta). Essa gente continua aparecendo
    normalmente na tabela principal do boletim — a exclusão vale só pro
    cálculo do selo.

    Decisão do usuário (2026-11-10): o boletim deixou de ter prazo — o card
    "Conta Aberta Equipe" conta a conta aberta no mês até hoje. Por isso
    `com_prazo` é False por padrão; só o snapshot de auditoria
    (`selo_detalhe_todos_supervisores` → `historico_selo`) passa True e
    mantém o corte no 5º dia útil."""
    ano_ref, mes_ref = _mes_referencia(ano, mes)
    equipe_f = _equipe_ativa_zerados(eq)

    if len(equipe_f) == 0:
        ferias_total = experiencia_total = 0
        equipe_selo = equipe_f
    else:
        status_selo = equipe_f.apply(lambda r: _status_display(r, ano_ref, mes_ref), axis=1)
        ferias_mask = status_selo == 'FÉRIAS'
        experiencia_mask = status_selo == 'EM EXPERIÊNCIA'
        ferias_total = int(ferias_mask.sum())
        experiencia_total = int(experiencia_mask.sum())
        equipe_selo = equipe_f[~(ferias_mask | experiencia_mask)]

    fve_ak, fve_jgk = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref)
    fve_todos = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    cutoff = calculo.enesimo_dia_util(ano_ref, mes_ref, N_DIAS_UTEIS_SELO_CONTA_ABERTA)
    zerados_nomes = [
        c['NomeUsuario'].title() for _, c in equipe_selo.iterrows()
        if _status_mes_pessoa(c['CPF_str'], fve_todos, ano_ref, mes_ref,
                              aberta_ate=cutoff if com_prazo else None)['aberta'] == 0
    ]

    hoje = hoje or date.today()
    dentro_do_prazo = hoje <= cutoff
    total = len(equipe_selo)
    return {
        'total': total,
        'zerados_total': len(zerados_nomes),
        'zerados_nomes': zerados_nomes,
        'experiencia_excluidos': experiencia_total,
        'ferias_excluidos': ferias_total,
        'cutoff': cutoff,
        'hoje': hoje,
        'dentro_do_prazo': dentro_do_prazo,
        'conquistado': total > 0 and len(zerados_nomes) == 0,
    }


def selo_resumo_equipes(equipes_por_sup, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=None):
    """Agrega selo_conta_aberta_equipe por supervisor — `equipes_por_sup` é
    uma lista de (sup_row, eq), mesma forma usada em
    calculo.monta_equipe_coordenador. Usado pelo dashboard de
    Coordenador/Empresa, onde a tabela principal pode agrupar por
    coordenador (Empresa/Presencial) em vez de por supervisor — o selo
    continua sendo calculado na granularidade de supervisor,
    independentemente de como a tabela principal agrupa as linhas."""
    selos = [
        selo_conta_aberta_equipe(eq, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=hoje)
        for _sup_row, eq in equipes_por_sup
    ]
    selos_com_equipe = [s for s in selos if s['total'] > 0]
    cutoff = selos[0]['cutoff'] if selos else None
    hoje_calc = selos[0]['hoje'] if selos else (hoje or date.today())
    dentro_do_prazo = selos[0]['dentro_do_prazo'] if selos else False
    return {
        'supervisores_total': len(selos_com_equipe),
        'supervisores_com_selo': sum(1 for s in selos_com_equipe if s['conquistado']),
        'experiencia_excluidos': sum(s['experiencia_excluidos'] for s in selos),
        'ferias_excluidos': sum(s['ferias_excluidos'] for s in selos),
        'dentro_do_prazo': dentro_do_prazo,
        'cutoff': cutoff,
        'hoje': hoje_calc,
    }


def cutoff_selo(ano, mes):
    """Data do cutoff do selo (5º dia útil) pro mês de referência de
    (ano, mes) — usado por `historico_selo` pra decidir se já é dia de
    salvar o snapshot de auditoria, sem duplicar a lógica de mês de
    referência (`_mes_referencia`) fora deste módulo."""
    ano_ref, mes_ref = _mes_referencia(ano, mes)
    return calculo.enesimo_dia_util(ano_ref, mes_ref, N_DIAS_UTEIS_SELO_CONTA_ABERTA)


def selo_detalhe_todos_supervisores(sups, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=None):
    """Detalhe do selo Conta Aberta pra TODOS os supervisores de `sups`
    (uma linha de resumo por supervisor + uma linha por consultor da
    equipe, com o status individual usado no cálculo) — usado só pelo
    snapshot de auditoria em `historico_selo`, não pelo boletim em si
    (esse continua chamando `selo_conta_aberta_equipe`/`selo_resumo_equipes`
    direto)."""
    ano_ref, mes_ref = _mes_referencia(ano, mes)
    cutoff = calculo.enesimo_dia_util(ano_ref, mes_ref, N_DIAS_UTEIS_SELO_CONTA_ABERTA)
    fve_ak_c, fve_jgk_c = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref)
    fve_todos = pd.concat([fve_ak_c, fve_jgk_c], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    resumo_linhas = []
    detalhe_linhas = []
    for _, sup_row in sups.iterrows():
        eq = calculo.monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr)
        selo = selo_conta_aberta_equipe(eq, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=hoje, com_prazo=True)
        resumo_linhas.append({
            'supervisor': sup_row['NomeUsuario'],
            'coordenador': sup_row.get('Nome_Coordenador'),
            'equipe_total_na_meta': selo['total'],
            'excluidos_experiencia': selo['experiencia_excluidos'],
            'excluidos_ferias': selo['ferias_excluidos'],
            'zerados_conta_aberta': selo['zerados_total'],
            'nomes_zerados': ', '.join(selo['zerados_nomes']),
            'conquistou_selo': selo['conquistado'],
            'cutoff_5o_dia_util': selo['cutoff'],
        })
        for _, c in _equipe_ativa_zerados(eq).iterrows():
            status = _status_display(c, ano_ref, mes_ref)
            st = _status_mes_pessoa(c['CPF_str'], fve_todos, ano_ref, mes_ref, aberta_ate=cutoff)
            detalhe_linhas.append({
                'supervisor': sup_row['NomeUsuario'],
                'consultor': c['NomeUsuario'],
                'cpf': c['CPF_str'],
                'status': status,
                'contava_pra_meta': status not in ('FÉRIAS', 'EM EXPERIÊNCIA'),
                'contas_abertas_ate_cutoff': st['aberta'],
                'zerado_conta_aberta': st['aberta'] == 0,
            })
    return resumo_linhas, detalhe_linhas


def kpis_zerados_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes):
    sup_matr = sup_row['Matricula']
    sup_nome = sup_row['NomeUsuario']
    ano_ref, mes_ref = _mes_referencia(ano, mes)

    equipe = calculo.monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)
    equipe_f = _equipe_ativa_zerados(equipe)
    projeto = calculo.determina_projeto(sup_row.get('Nome_Coordenador'))

    tabela, ano_gat_ant, mes_gat_ant, gatilho_ant_disponivel = _tabela_pessoa_zerados(
        equipe_f, projeto, prod, usr, fve_ak, fve_jgk, ano_ref, mes_ref)

    return {
        'titular': {
            'nivel': 'supervisor',
            'nome': sup_nome,
            'coordenador': sup_row.get('Nome_Coordenador', '—'),
            'projeto': projeto,
        },
        'ano_ref': ano_ref,
        'mes_ref': mes_ref,
        'ano_gatilho_ant': ano_gat_ant,
        'mes_gatilho_ant': mes_gat_ant,
        'gatilho_ant_disponivel': gatilho_ant_disponivel,
        'resumo': _resumo_equipe(tabela),
        'tabela': tabela,
        'selo_conta_aberta': selo_conta_aberta_equipe(equipe, prod, usr, fve_ak, fve_jgk, ano, mes),
        'linha_label': ('Consultor', 'Consultores'),
    }


def kpis_zerados_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                              fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor=None):
    ano_ref, mes_ref = _mes_referencia(ano, mes)

    fve_ak, fve_jgk = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref)
    fve_todos = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    ano_gat_ant, mes_gat_ant = _mes_anterior_ref(ano_ref, mes_ref)
    p_val_ant = _prod_val_mes_ref(prod, ano_gat_ant, mes_gat_ant)

    tabela = []
    for sup_row, eq in equipes_por_sup:
        eq_f = _equipe_ativa_zerados(eq)
        g = _agrega_grupo_zerados(eq_f, fve_todos, ano_ref, mes_ref)
        gat_bateram, gat_total = _gatilho_equipe(eq_f, 'Presencial', p_val_ant, ano_gat_ant, mes_gat_ant)

        tabela.append({
            'nome': sup_row['NomeUsuario'],
            'ini': calculo._iniciais(sup_row['NomeUsuario']),
            'status': calculo.status_pessoa(sup_row),
            **g,
            'gatilho_ant_bateram': gat_bateram,
            'gatilho_ant_total': gat_total,
        })

    for nome_sup, eq in (grupos_sem_supervisor or []):
        eq_f = _equipe_ativa_zerados(eq)
        g = _agrega_grupo_zerados(eq_f, fve_todos, ano_ref, mes_ref)
        gat_bateram, gat_total = _gatilho_equipe(eq_f, 'Presencial', p_val_ant, ano_gat_ant, mes_gat_ant)

        tabela.append({
            'nome': nome_sup,
            'ini': calculo._iniciais(nome_sup),
            'status': '—',
            **g,
            'gatilho_ant_bateram': gat_bateram,
            'gatilho_ant_total': gat_total,
        })

    tabela.sort(key=lambda r: (-r['aberta'], -r['indicaram'], r['nome']))
    _atribui_rank(tabela, 'aberta')

    return {
        'titular': {
            'nivel': 'coordenador',
            'nome': coord_row['NomeUsuario'],
            'coordenador': None,
            'projeto': 'Presencial',
        },
        'ano_ref': ano_ref,
        'mes_ref': mes_ref,
        'ano_gatilho_ant': ano_gat_ant,
        'mes_gatilho_ant': mes_gat_ant,
        'gatilho_ant_disponivel': p_val_ant is not None,
        'resumo': _resumo_equipe_agregada(tabela),
        'tabela': tabela,
        'linha_label': ('Supervisor', 'Supervisores'),
    }


def kpis_zerados_empresa(nome_bloco, projeto, grupos, prod, usr, fve_ak, fve_jgk, ano, mes):
    ano_ref, mes_ref = _mes_referencia(ano, mes)

    fve_ak, fve_jgk = calculo.corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref)
    fve_todos = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    fve_todos = fve_todos[fve_todos['bucket'] != 'DESCONSIDERAR']

    ano_gat_ant, mes_gat_ant = _mes_anterior_ref(ano_ref, mes_ref)
    p_val_ant = _prod_val_mes_ref(prod, ano_gat_ant, mes_gat_ant)

    tabela = []
    for nome, status, eq in grupos:
        eq_f = _equipe_ativa_zerados(eq)
        g = _agrega_grupo_zerados(eq_f, fve_todos, ano_ref, mes_ref)
        gat_bateram, gat_total = _gatilho_equipe(eq_f, projeto, p_val_ant, ano_gat_ant, mes_gat_ant)

        tabela.append({
            'nome': nome,
            'ini': calculo._iniciais(nome),
            'status': status,
            **g,
            'gatilho_ant_bateram': gat_bateram,
            'gatilho_ant_total': gat_total,
        })

    tabela.sort(key=lambda r: (-r['aberta'], -r['indicaram'], r['nome']))
    _atribui_rank(tabela, 'aberta')

    linha_label = ('Coordenador', 'Coordenadores') if nome_bloco == 'Presencial' else ('Supervisor', 'Supervisores')

    return {
        'titular': {
            'nivel': 'empresa',
            'nome': f'Almeida Kruger · {nome_bloco}',
            'coordenador': None,
            'projeto': projeto,
        },
        'ano_ref': ano_ref,
        'mes_ref': mes_ref,
        'ano_gatilho_ant': ano_gat_ant,
        'mes_gatilho_ant': mes_gat_ant,
        'gatilho_ant_disponivel': p_val_ant is not None,
        'resumo': _resumo_equipe_agregada(tabela),
        'tabela': tabela,
        'linha_label': linha_label,
    }
