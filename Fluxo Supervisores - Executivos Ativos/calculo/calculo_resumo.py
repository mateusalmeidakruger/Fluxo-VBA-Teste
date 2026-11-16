"""Cálculo de KPIs para o modelo Resumo (sem pontuação).

Reaproveita as funções de calculo.py (montagem de equipe, FVE, produção
validada) sem alterá-lo — este módulo só soma o que falta pra esse
layout: % por status FVE e a contagem de credenciamentos por
DataCredenciamento (Digitado = mês vigente, Repescagem = mês anterior).
"""
import calendar
from datetime import date, timedelta

import pandas as pd

from .calculo import (
    kpis_time, monta_equipe_supervisor, SUBST_CRED_TODOS, status_pessoa, _iniciais, corrige_fve,
    determina_projeto, conta_dias_uteis_ate, enesimo_dia_util, executivos_ativos,
)

ORDEM_FVE = ('aberta', 'banco', 'ak', 'web', 'negada')


def _pct_fve(totais, total):
    if not total:
        return {k: 0 for k in ORDEM_FVE}
    return {k: round(totais.get(k, 0) / total * 100, 1) for k in ORDEM_FVE}


def _credenciamento_stats(p_val, ano, mes):
    """Total (Digitado+Repescagem) e a quebra por dia — só Digitado, pela
    DataCredenciamento do mês vigente (Repescagem sempre credencia no mês
    anterior, então nunca cai nesse recorte)."""
    cred = p_val[(p_val['Produto'] == 'CREDENCIAMENTO') & (p_val['Substatus'].isin(SUBST_CRED_TODOS))]

    total = cred['Cnpj'].nunique()
    digitado = cred[cred['Status'] == 'DIGITADO']['Cnpj'].nunique()
    repescagem = cred[cred['Status'] == 'REPESCAGEM']['Cnpj'].nunique()

    por_dia = {}
    if len(cred) > 0:
        dt_cred = pd.to_datetime(cred['DataCredenciamento'], errors='coerce')
        cred_mes = cred[(cred['Status'] == 'DIGITADO') & (dt_cred.dt.year == ano) & (dt_cred.dt.month == mes)]
        if len(cred_mes) > 0:
            dt_mes = pd.to_datetime(cred_mes['DataCredenciamento'], errors='coerce')
            grupo = cred_mes.assign(_dia=dt_mes.dt.day).groupby('_dia')['Cnpj'].nunique()
            por_dia = {f"{int(d):02d}": int(v) for d, v in grupo.items()}

    return {'total': int(total), 'digitado': int(digitado), 'repescagem': int(repescagem), 'por_dia': por_dia}


def _merge_chart(fve_chart, cred_por_dia):
    """Une os dias do gráfico FVE com os dias de credenciamento — um dia
    pode ter um dos dois, os dois, ou nenhum indício de indicação mas ainda
    assim credenciamento (por isso a união, não a interseção)."""
    dias = sorted(set(d['dia'] for d in fve_chart) | set(cred_por_dia.keys()))
    por_dia_fve = {d['dia']: d for d in fve_chart}
    merged = []
    for dia in dias:
        base = por_dia_fve.get(dia, {})
        merged.append({
            'dia': dia,
            **{k: base.get(k, 0) for k in ORDEM_FVE},
            'cred': cred_por_dia.get(dia, 0),
        })
    return merged


# ─── Tabela comparativa "este mês x mesmo período do mês passado" ────
# Contas abertas vêm do FVE (bucket CONTA_ABERTA, pela DATA ULTIMA
# ATUALIZACAO) — tempo real, mesma janela das indicações (até ontem).

# Regra de "credenciamento" pro Portal AK, na mesma tabela comparativa —
# mesma ideia da conta aberta (Status/DataX decidem o mês, não é a mesma
# regra do card de Credenciamento do boletim Completo), mas sem filtro de
# Substatus: qualquer CREDENCIAMENTO nesses 3 status conta, pela
# DataCredenciamento.
STATUS_CRED_PORTAL = ('DIGITADO', 'REPESCAGEM', 'VALIDADO')


def _periodo_equivalente(ano, mes):
    """Mesmo recorte de DIAS ÚTEIS (dia 1 até o corte) no mês analisado e no
    mês anterior — nunca inclui o dia de hoje, porque de manhã (quando o
    boletim é gerado) ele ainda não tem indicação lançada, e isso sempre
    puxaria a comparação pra baixo. Se o mês analisado já tiver terminado, o
    corte é o último dia dele; se ainda não começou, não há período válido
    (None).

    O corte do mês anterior é a data do N-ésimo dia útil dele, sendo N a
    quantidade de dias úteis decorridos no mês atual até o corte — os dois
    lados sempre comparam a MESMA quantidade de dias úteis, mesmo quando os
    meses começam em dias da semana diferentes (ex.: setembro/2026 começa
    numa segunda e agosto/2026 começa num sábado — casar pelo número do dia
    do calendário, como antes, comparava quantidades de dias úteis
    diferentes e distorcia a variação). O intervalo devolvido continua
    sendo o range de calendário completo (dia 1 até o corte) — um dia não
    útil dentro do range (fim de semana/feriado) ainda conta, se algum
    registro cair nele; só o CORTE em si é escolhido por dia útil."""
    hoje = date.today()
    ontem = hoje - timedelta(days=1)
    if ontem.year == ano and ontem.month == mes:
        fim_atual = ontem
    elif (ontem.year, ontem.month) > (ano, mes):
        fim_atual = date(ano, mes, calendar.monthrange(ano, mes)[1])
    else:
        return None  # mês ainda não começou

    ano_ant, mes_ant = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    n = max(conta_dias_uteis_ate(ano, mes, fim_atual), 1)
    fim_anterior = enesimo_dia_util(ano_ant, mes_ant, n)

    return {
        'atual': (date(ano, mes, 1), fim_atual),
        'anterior': (date(ano_ant, mes_ant, 1), fim_anterior),
    }


def _janela_portal_equivalente(ano, mes, data_max):
    """Mesma ideia de `_periodo_equivalente`, mas com corte próprio pra
    credenciamento (Portal AK, com atraso). `data_max` vem detectada da
    Produção (`_data_max_credenciamento_portal_global`).

    Ancora em `data_max` (até onde a fonte já está atualizada) e usa DIAS
    ÚTEIS decorridos pra achar o corte equivalente no mês anterior. None
    se `data_max` for None ou cair antes do início do mês analisado."""
    if data_max is None:
        return None
    inicio_atual = date(ano, mes, 1)
    if data_max < inicio_atual:
        return None
    ultimo_dia_atual = calendar.monthrange(ano, mes)[1]
    fim_atual = min(data_max, date(ano, mes, ultimo_dia_atual))

    ano_ant, mes_ant = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    n = max(conta_dias_uteis_ate(ano, mes, fim_atual), 1)
    fim_anterior = enesimo_dia_util(ano_ant, mes_ant, n)

    return {
        'atual': (inicio_atual, fim_atual),
        'anterior': (date(ano_ant, mes_ant, 1), fim_anterior),
    }


def credenciamento_indisponivel(ano, mes, data_max):
    """True quando o Portal AK ainda não tem NENHUM dia útil do mês analisado
    (decisão do usuário, 2026-10-30): `data_max` None, anterior ao dia 1 do
    mês, ou só com dias não úteis (ex.: novembro/2026 com data_max 02/11,
    Finados). Antes disso o credenciamento caía na janela das indicações e
    comparava o mês atual vazio contra dias cheios do mês anterior (≈ −100%,
    enganoso) — agora o Comparativo esconde o credenciamento e mostra um
    aviso no lugar, até entrar o 1º dia útil do mês no Portal."""
    if data_max is None or data_max < date(ano, mes, 1):
        return True
    return conta_dias_uteis_ate(ano, mes, data_max) == 0


def _marca_cred_indisponivel(ano, mes, data_max):
    """Chaves que vão no kpi, em cada linha e no total da tabela quando o
    credenciamento está indisponível — o render decide por elas (ver
    render_resumo.aviso_cred_indisponivel_html) e monta o aviso com o mês e
    a data até onde o Portal está atualizado. No caso normal nada disso é
    acrescentado às linhas/totais (saída idêntica à de antes)."""
    return {'cred_indisponivel': True, 'cred_mes_ref': (ano, mes), 'cred_data_max': data_max}


def _fve_bruto(fve_ak, fve_jgk):
    """FVE combinado (AK + JGK), sem o filtro de mês vigente que `kpis_time`
    aplica — aqui precisamos enxergar o mês anterior também. Busca o CPF do
    promotor nos dois arquivos juntos, igual a `calculo.kpis_time` — não dá
    pra escolher um só dos dois pela classificação da equipe (ver README)."""
    fve = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    return fve[fve['bucket'] != 'DESCONSIDERAR']


def _no_intervalo(datas, inicio, fim):
    """Máscara inicio <= data <= fim (dias inclusive). Compara como Timestamp
    em vez de `.dt.date`: no pandas 3, uma série só com NaT continua datetime64
    depois do `.dt.date` e a comparação com `date` quebra ("Invalid comparison").
    Aconteceu em 09/11/2026, quando o Portal apagou o DataCredenciamento de
    equipes inteiras. NaT simplesmente fica fora."""
    datas = pd.to_datetime(datas, errors='coerce').dt.normalize()
    return (datas >= pd.Timestamp(inicio)) & (datas <= pd.Timestamp(fim))


def _conta_no_periodo(fve, cpfs, intervalo):
    if not cpfs:
        return 0
    inicio, fim = intervalo
    d = fve[fve['CPF_str'].isin(cpfs)]
    return int(_no_intervalo(d['DATA INDICACAO'], inicio, fim).sum())


def _filtro_atribuicao(prod, nome_atribuicao, campo_atribuicao):
    """Máscara extra pra restringir Produção a quem REALMENTE estava sob
    este supervisor/coordenador NA ÉPOCA da transação (campo NomeSupervisor/
    NomeCoordenador da própria Produção, histórico por linha), em vez de só
    quem está na equipe dele HOJE. Sem isso, um consultor transferido entre
    times carrega a produção inteira do time antigo pro "mês passado" do
    time novo (e some do "mês passado" do time antigo) — decisão do usuário,
    2026-09-14, depois de confirmar que um supervisor específico tinha o mês
    passado inflado por herança de outro time (contas/credenciamento
    'emprestados'). Testado contra a base real: pro mês vigente a diferença
    é zero (ninguém troca de time no meio do próprio mês em produção real);
    pro mês anterior, a diferença é a contaminação de verdade."""
    if not campo_atribuicao or not nome_atribuicao:
        return pd.Series(True, index=prod.index)
    return prod[campo_atribuicao].fillna('').str.upper().str.strip() == str(nome_atribuicao).upper().strip()


def _contas_no_periodo_fve(fve, cpfs, intervalo):
    """Conta Aberta pelo FVE (Parceiro Santander) — bucket CONTA_ABERTA,
    pela DATA ULTIMA ATUALIZACAO. Substitui o Portal AK (que tinha 2-3
    dias de atraso) como fonte de contas abertas na tabela comparativa."""
    if not cpfs:
        return 0
    inicio, fim = intervalo
    d = fve[(fve['CPF_str'].isin(cpfs)) & (fve['bucket'] == 'CONTA_ABERTA')]
    if len(d) == 0:
        return 0
    return int(d[_no_intervalo(d['DATA ULTIMA ATUALIZACAO'], inicio, fim)]['CNPJ EMPRESA'].nunique())


def _data_max_contas_fve(fve, cpfs):
    """DATA ULTIMA ATUALIZACAO mais recente entre as contas abertas do FVE
    pro grupo inteiro (sem filtro de período) — define o corte da janela
    própria de contas abertas (quase tempo real, mas o corte garante que
    se o FVE parar de atualizar por 1-2 dias a janela se ajusta)."""
    d = fve[(fve['CPF_str'].isin(cpfs)) & (fve['bucket'] == 'CONTA_ABERTA')]
    datas = d['DATA ULTIMA ATUALIZACAO'].dropna()
    if len(datas) == 0:
        return None
    return datas.max().date()


def _resolve_cpfs_reais(cpfs, matriculas, usr_anterior):
    """Troca o CPF sintético de matrícula órfã (`__orfao__<matricula>`,
    criado por `calculo.monta_equipe_supervisor`/Lista B quando a Produção
    do mês vigente não entrega CPF) pelo CPF real da pessoa no snapshot
    anterior de Usuários — mesma lógica do dashboard Comparativo
    (Trabalho/Comparativo/comparativo_core.py): lá nunca se inventa CPF,
    sempre se resolve a pessoa a partir do CPF real já presente no FVE.

    Sem isso, indicações/contas abertas do FVE (casadas por CPF) de quem já
    saiu da empresa mas ainda apareceu na Produção deste mês ficam
    invisíveis pro mês anterior: o CPF fictício nunca bate com nenhuma
    linha real do FVE, e a Lista D (cascata, que resolveria certo) nunca
    chega a rodar porque a matrícula já foi 'reivindicada' pela Lista B
    (investigação Marcio Sckio, 2026-09-21: 8 contas de agosto sumiam por
    esse caminho). Só usada no boletim Comparativo — os outros boletins
    (Completo/Gatilho/Zerados/Pontos) não olham pro mês anterior e não
    precisam disso."""
    if usr_anterior is None or not cpfs:
        return cpfs
    mapa = usr_anterior.drop_duplicates('Matricula').set_index('Matricula')['CPF_str']
    return [
        mapa[mat] if isinstance(cpf, str) and cpf.startswith('__orfao__') and mat in mapa.index else cpf
        for cpf, mat in zip(cpfs, matriculas)
    ]


def _credenciamentos_portal(prod, matriculas, nome_atribuicao=None, campo_atribuicao=None):
    """Linhas de Produção que contam como 'credenciamento' pro Portal AK,
    já restritas às matrículas do grupo — reaproveitado tanto pra contar
    num período quanto pra achar a data de credenciamento mais recente."""
    if not matriculas:
        return prod.iloc[0:0]
    return prod[
        prod['Matricula'].isin(matriculas) &
        (prod['Produto'] == 'CREDENCIAMENTO') &
        prod['Status'].isin(STATUS_CRED_PORTAL) &
        _filtro_atribuicao(prod, nome_atribuicao, campo_atribuicao)
    ]


def _credenciamentos_no_periodo(prod, matriculas, intervalo, nome_atribuicao=None, campo_atribuicao=None):
    d = _credenciamentos_portal(prod, matriculas, nome_atribuicao, campo_atribuicao)
    if len(d) == 0:
        return 0
    inicio, fim = intervalo
    return int(d[_no_intervalo(d['DataCredenciamento'], inicio, fim)]['Cnpj'].nunique())


def _data_max_credenciamento_portal_global(prod):
    """Mesma ideia de `_data_max_credenciamento_portal`, mas SEMPRE sobre a
    Produção inteira (todas as matrículas da empresa), não só o grupo da
    tabela sendo montada — o corte da janela de credenciamento (dias úteis
    decorridos, ver `_janela_portal_equivalente`) precisa ser o MESMO em
    todo boletim, senão um time cujo último dia de credenciamento é mais
    antigo que o da empresa (ex.: ninguém daquele time credenciou no último
    dia disponível) acaba com um intervalo de dias úteis menor que o resto
    da empresa, mesmo sendo o mesmo mês/período (decisão do usuário,
    2026-09-23 — caso da supervisora Carla Cristina e Silva Camargo: o maior
    dia de credenciamento da equipe dela era dia 18, um dia útil antes do
    dia 19, que era o maior da empresa inteira, dando 13 dias úteis pra
    todo mundo MENOS a equipe dela)."""
    d = prod[(prod['Produto'] == 'CREDENCIAMENTO') & prod['Status'].isin(STATUS_CRED_PORTAL)]
    datas = pd.to_datetime(d['DataCredenciamento'], errors='coerce').dropna()
    if len(datas) == 0:
        return None
    return datas.max().date()


def _linha_visivel(status, subequipe):
    """Decide se uma linha (grupo) aparece na tabela comparativa — os
    valores de quem some daqui continuam entrando nos cards/totais do
    boletim (esses vêm de `core`, calculado sobre a equipe inteira sem
    filtro nenhum, ver `_kpis_resumo_core`), então tabela e cards podem
    fechar em números diferentes; é intencional (decisão do usuário,
    2026-09-15).

    Consultor (nível supervisor) desligado nunca aparece: `subequipe` é
    None nesse caso. Supervisor/coordenador (nível coordenador/empresa)
    desligado só some se TODA a equipe dele também já foi embora — se
    ainda sobrar gente ativa por baixo, a linha continua representando a
    produção desse time."""
    if status != 'DESLIGADO':
        return True
    if subequipe is None or len(subequipe) == 0:
        return False
    return bool((subequipe.apply(status_pessoa, axis=1) != 'DESLIGADO').any())


def _variacao(atual, anterior):
    if anterior > 0:
        return round((atual - anterior) / anterior * 100, 1)
    if atual > 0:
        return 100.0  # sem base no mês passado (veio de 0) — trata como +100%
    return 0.0


# ─── Projeção do mês (decisão de 2026-10-29) ────────────────────────────
# A Variação compara os MESMOS N dias úteis (ritmo). Ela sozinha engana
# quando os meses têm quantidades diferentes de dias úteis (ex.: novembro
# /2026 com 19 contra 21 de outubro: ritmo +5% fecha o mês em -5%). A
# projeção responde "vamos fechar acima ou abaixo do mês passado?":
#   projeção = (acumulado ÷ dias úteis decorridos) × dias úteis do mês
#   comparada com o mês anterior FECHADO (dia 1 ao último dia).
# Mesma regra do dashboard Comparativo (Relatório Diária).
def base_projecao(periodo):
    """(n_du_decorridos, du_mes_atual, du_mes_anterior, intervalo_mes_anterior_cheio)
    a partir de uma janela {'atual': (ini, fim), 'anterior': (ini, fim)}."""
    ini, fim = periodo['atual']
    ultimo = date(ini.year, ini.month, calendar.monthrange(ini.year, ini.month)[1])
    ini_ant = periodo['anterior'][0]
    ultimo_ant = date(ini_ant.year, ini_ant.month, calendar.monthrange(ini_ant.year, ini_ant.month)[1])
    return (conta_dias_uteis_ate(ini.year, ini.month, fim),
            conta_dias_uteis_ate(ini.year, ini.month, ultimo),
            conta_dias_uteis_ate(ini_ant.year, ini_ant.month, ultimo_ant),
            (ini_ant, ultimo_ant))


def _projeta(atual, base):
    n, du_mes = base[0], base[1]
    return atual / n * du_mes if n else 0.0


def margem_empate(base):
    """Quanto o ritmo diário do mês atual precisa ficar acima da média por dia
    útil do mês anterior para empatar (19 x 21 DUs -> +10,5%)."""
    _, du_mes, du_ant, _ = base
    return round((du_ant / du_mes - 1) * 100, 1) if du_mes else 0.0


def _linha_comparativa(nome, status, cpfs, matriculas, fve, prod,
                        periodo_indic, periodo_contas, periodo_cred,
                        nome_atribuicao=None, campo_atribuicao=None):
    """Uma linha única com indicações (FVE/CPF), contas abertas (FVE/CPF)
    e credenciamentos (Produção/Matrícula) lado a lado pra mesma
    pessoa/grupo.

    Cada métrica tem sua PRÓPRIA janela (`periodo_indic`/`periodo_contas`/
    `periodo_cred`) — indicações e contas abertas vêm do FVE (tempo real),
    mas contas abertas ainda usa janela separada (corte pela última DATA
    ULTIMA ATUALIZACAO com CONTA_ABERTA, garantindo resiliência se o FVE
    parar de atualizar por 1-2 dias). Credenciamento vem do Portal AK,
    que atualiza com atraso, com seu próprio corte alinhado por DIAS ÚTEIS.

    `nome_atribuicao`/`campo_atribuicao`: filtra a Produção pelo nome
    histórico (ver `_filtro_atribuicao`) — só se aplica ao credenciamento
    agora (contas abertas vêm do FVE, que não tem esse campo).

    `periodo_cred` None = credenciamento indisponível (Portal sem nenhum dia
    útil do mês, ver `credenciamento_indisponivel`): os campos cred_* ficam
    zerados só pra manter o formato da linha — o render não os mostra."""
    indic_atual = _conta_no_periodo(fve, cpfs, periodo_indic['atual'])
    indic_anterior = _conta_no_periodo(fve, cpfs, periodo_indic['anterior'])
    contas_atual = _contas_no_periodo_fve(fve, cpfs, periodo_contas['atual'])
    contas_anterior = _contas_no_periodo_fve(fve, cpfs, periodo_contas['anterior'])
    # projeção do mês contra o mês anterior fechado (ver base_projecao)
    b_i, b_c = base_projecao(periodo_indic), base_projecao(periodo_contas)
    indic_cheio = _conta_no_periodo(fve, cpfs, b_i[3])
    contas_cheio = _contas_no_periodo_fve(fve, cpfs, b_c[3])
    indic_proj, contas_proj = _projeta(indic_atual, b_i), _projeta(contas_atual, b_c)
    if periodo_cred is None:
        cred_atual = cred_anterior = cred_cheio = 0
        cred_proj = 0.0
    else:
        cred_atual = _credenciamentos_no_periodo(prod, matriculas, periodo_cred['atual'], nome_atribuicao, campo_atribuicao)
        cred_anterior = _credenciamentos_no_periodo(prod, matriculas, periodo_cred['anterior'], nome_atribuicao, campo_atribuicao)
        b_r = base_projecao(periodo_cred)
        cred_cheio = _credenciamentos_no_periodo(prod, matriculas, b_r[3], nome_atribuicao, campo_atribuicao)
        cred_proj = _projeta(cred_atual, b_r)
    projecao = {
        'indic_cheio': indic_cheio, 'indic_proj': indic_proj,
        'indic_proj_variacao': _variacao(indic_proj, indic_cheio),
        'contas_cheio': contas_cheio, 'contas_proj': contas_proj,
        'contas_proj_variacao': _variacao(contas_proj, contas_cheio),
        'cred_cheio': cred_cheio, 'cred_proj': cred_proj,
        'cred_proj_variacao': _variacao(cred_proj, cred_cheio),
    }
    return {
        **projecao,
        'nome': nome, 'ini': _iniciais(nome), 'status': status,
        'indic_atual': indic_atual, 'indic_anterior': indic_anterior,
        'indic_variacao': _variacao(indic_atual, indic_anterior),
        'indic_diff': indic_atual - indic_anterior,
        'contas_atual': contas_atual, 'contas_anterior': contas_anterior,
        'contas_variacao': _variacao(contas_atual, contas_anterior),
        'contas_diff': contas_atual - contas_anterior,
        'cred_atual': cred_atual, 'cred_anterior': cred_anterior,
        'cred_variacao': _variacao(cred_atual, cred_anterior),
        'cred_diff': cred_atual - cred_anterior,
    }


def totais_comparativa(linhas):
    """Soma das 3 colunas de cada grupo — a variação do total NÃO é a soma
    nem a média das variações de cada linha, é recalculada a partir dos
    totais somados (senão o percentual não bate com nada real). Pública
    (sem `_`) porque também é reaproveitada de fora do módulo, pra montar o
    total combinado das abas "Por Supervisor"/"Por Consultor" do dashboard
    da Empresa (ver interface.py) a partir de linhas de vários
    coordenadores/supervisores juntas."""
    def soma(campo):
        return sum(r[campo] for r in linhas)

    indic_atual, indic_anterior = soma('indic_atual'), soma('indic_anterior')
    contas_atual, contas_anterior = soma('contas_atual'), soma('contas_anterior')
    cred_atual, cred_anterior = soma('cred_atual'), soma('cred_anterior')
    # projeção: a soma das projeções das linhas = projeção da soma (mesma
    # janela e mesmos dias úteis em todas as linhas); a variação é
    # recalculada sobre os totais, igual às colunas de ritmo.
    projecao = {}
    if linhas and 'indic_proj' in linhas[0]:
        for m in ('indic', 'contas', 'cred'):
            cheio, proj = soma(f'{m}_cheio'), soma(f'{m}_proj')
            projecao.update({f'{m}_cheio': cheio, f'{m}_proj': proj,
                             f'{m}_proj_variacao': _variacao(proj, cheio)})
    # credenciamento indisponível (ver credenciamento_indisponivel) passa
    # das linhas pro total — é a mesma decisão pra empresa inteira, então
    # basta a 1ª linha marcada.
    marca = next(({k: r[k] for k in ('cred_indisponivel', 'cred_mes_ref', 'cred_data_max')}
                  for r in linhas if r.get('cred_indisponivel')), {})
    # executivos ativos (ver _anota_ativos): só nas tabelas agregadas, em
    # que cada linha é um time — em tabela de consultor a chave não existe.
    ativos = {'ativos': soma('ativos')} if linhas and all('ativos' in r for r in linhas) else {}
    return {
        **marca,
        **projecao,
        **ativos,
        'indic_atual': indic_atual, 'indic_anterior': indic_anterior,
        'indic_variacao': _variacao(indic_atual, indic_anterior),
        'indic_diff': indic_atual - indic_anterior,
        'contas_atual': contas_atual, 'contas_anterior': contas_anterior,
        'contas_variacao': _variacao(contas_atual, contas_anterior),
        'contas_diff': contas_atual - contas_anterior,
        'cred_atual': cred_atual, 'cred_anterior': cred_anterior,
        'cred_variacao': _variacao(cred_atual, cred_anterior),
        'cred_diff': cred_atual - cred_anterior,
    }


def monta_tabela_comparativa(grupos, fve_ak, fve_jgk, prod, ano, mes, periodo_indic, campo_atribuicao=None,
                              usr_anterior=None):
    """grupos: lista de (nome, status, cpfs, matriculas, nome_atribuicao).
    Retorna (linhas, totais, data_max_abertura, data_max_credenciamento,
    periodo_contas, periodo_cred) — uma linha por grupo, com indicações,
    contas abertas e credenciamentos juntos, mais a linha de totais da
    tabela inteira.

    Contas abertas vêm do FVE (tempo real) — mesma janela das indicações.
    Credenciamento vem do Portal AK (com atraso) — janela própria alinhada
    por dias úteis via `_janela_portal_equivalente`.

    `nome_atribuicao` (por grupo) + `campo_atribuicao` (comum à tabela toda,
    'NomeSupervisor' ou 'NomeCoordenador'): ver `_linha_comparativa`.

    `usr_anterior`: passado adiante pra `_resolve_cpfs_reais` — resolve CPF
    sintético de matrícula órfã antes de casar com o FVE (ver lá)."""
    fve = _fve_bruto(fve_ak, fve_jgk)
    # data_max_credenciamento é sempre GLOBAL (empresa inteira), não do
    # grupo desta tabela — ver `_data_max_credenciamento_portal_global`.
    data_max_credenciamento = _data_max_credenciamento_portal_global(prod)
    periodo_contas = periodo_indic
    # Portal sem nenhum dia útil do mês: periodo_cred None, sem cair na
    # janela das indicações (que comparava o mês vazio contra dias cheios do
    # mês anterior) — ver credenciamento_indisponivel.
    indisponivel = credenciamento_indisponivel(ano, mes, data_max_credenciamento)
    periodo_cred = None if indisponivel else _janela_portal_equivalente(ano, mes, data_max_credenciamento)

    linhas = [
        _linha_comparativa(nome, status, _resolve_cpfs_reais(cpfs, matrs, usr_anterior), matrs, fve, prod,
                            periodo_indic, periodo_contas, periodo_cred, nome_atrib, campo_atribuicao)
        for nome, status, cpfs, matrs, nome_atrib in grupos
    ]
    if indisponivel:
        marca = _marca_cred_indisponivel(ano, mes, data_max_credenciamento)
        for r in linhas:
            r.update(marca)
    linhas.sort(key=lambda r: -r['indic_atual'])
    totais = totais_comparativa(linhas)
    if indisponivel:
        # mesmo com a tabela vazia o total precisa saber (senão desenharia
        # as colunas de credenciamento sem cabeçalho em cima)
        totais.update(marca)
    return linhas, totais, None, data_max_credenciamento, periodo_contas, periodo_cred


def _kpis_resumo_core(equipe_total, prod, usr, fve_ak, fve_jgk, ano, mes, projeto_forcado=None):
    core = kpis_time(equipe_total, prod, usr, fve_ak, fve_jgk, projeto_forcado=projeto_forcado)
    cred = _credenciamento_stats(core['p_val'], ano, mes)
    chart = _merge_chart(core['fve']['chart'], cred['por_dia'])
    pct = _pct_fve(core['fve']['totais'], core['fve']['total'])
    return core, cred, chart, pct


def _monta_resultado_resumo(titular, core, cred, chart, pct, equipe_df=None):
    dias_uteis = core['equipe']['dias_uteis']
    return {
        'titular': titular,
        'equipe': core['equipe'],
        # card do topo: mesma régua da tabela (calculo.executivos_ativos) —
        # `equipe.ativos` de kpis_time contava também o próprio supervisor
        # (decisão do usuário, 2026-11-16)
        'executivos_ativos': executivos_ativos(equipe_df) if equipe_df is not None else core['equipe']['ativos'],
        'fve': {
            'total': core['fve']['total'],
            'media_dia': core['fve']['media_dia'],
            'dias_com_ind': core['fve']['dias_com_ind'],
            'media_dia_util': round(core['fve']['total'] / max(dias_uteis, 1), 1),
            'totais': core['fve']['totais'],
            'pct': pct,
            'chart': chart,
        },
        'cred': cred,
    }


def _dias_pessoa(row):
    dias_trab = int(row['DiasTrabalhados']) if pd.notna(row.get('DiasTrabalhados')) else None
    dias_proj = int(row['ProjecaoDiasTrabalhados']) if pd.notna(row.get('ProjecaoDiasTrabalhados')) else None
    return dias_trab, dias_proj


def _com_tabela_comparativa(resultado, grupos, fve_ak, fve_jgk, prod, ano, mes, linha_label,
                             campo_atribuicao=None, usr_anterior=None):
    """grupos: lista de (nome, status, cpfs, matriculas, nome_atribuicao).
    Monta a tabela comparativa (indicações + contas abertas + credenciamento
    lado a lado), cada coluna com seu próprio período equivalente (ver
    `monta_tabela_comparativa`)."""
    periodo = _periodo_equivalente(ano, mes)
    resultado['linha_label'] = linha_label
    resultado['periodo'] = periodo
    resultado['cred_indisponivel'] = False
    if periodo is None:
        resultado['tabela_comparativa'] = []
        resultado['tabela_totais'] = None
        resultado['data_max_abertura'] = None
        resultado['data_max_credenciamento'] = None
        resultado['periodo_contas'] = None
        resultado['periodo_cred'] = None
        return resultado

    tabela, totais, data_max_abertura, data_max_credenciamento, periodo_contas, periodo_cred = \
        monta_tabela_comparativa(grupos, fve_ak, fve_jgk, prod, ano, mes, periodo, campo_atribuicao,
                                  usr_anterior=usr_anterior)
    resultado['tabela_comparativa'] = tabela
    resultado['tabela_totais'] = totais
    resultado['data_max_abertura'] = data_max_abertura
    resultado['data_max_credenciamento'] = data_max_credenciamento
    resultado['periodo_contas'] = periodo_contas
    resultado['periodo_cred'] = periodo_cred
    if credenciamento_indisponivel(ano, mes, data_max_credenciamento):
        # sem 1 dia útil do mês no Portal: o render troca toda parte de
        # credenciamento do Comparativo por um aviso (ver
        # render_resumo.aviso_cred_indisponivel_html). As barras de
        # credenciamento do gráfico também saem ('cred' None) — senão
        # apareceriam zeradas, como se ninguém tivesse credenciado.
        resultado.update(_marca_cred_indisponivel(ano, mes, data_max_credenciamento))
        for d in resultado['fve']['chart']:
            d['cred'] = None
    return resultado


def _anota_ativos(resultado, ativos_por_nome):
    """Grava em cada linha da tabela agregada (1 linha = 1 supervisor ou
    coordenador) quantos executivos ativos o time tem (ver
    calculo.executivos_ativos) e soma no Total. Feito depois de montar a
    tabela, pelo nome da linha, pra não mexer na tupla de `grupos` que
    `monta_tabela_comparativa` também recebe de interface.py."""
    tabela = resultado.get('tabela_comparativa') or []
    for r in tabela:
        r['ativos'] = ativos_por_nome.get(r['nome'], 0)
    if resultado.get('tabela_totais') is not None:
        resultado['tabela_totais']['ativos'] = sum(r['ativos'] for r in tabela)
    return resultado


# ─── Nível 1: supervisor — mesma equipe do modelo Completo ─────────────
def kpis_resumo_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=None):
    fve_ak, fve_jgk = corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    equipe = monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr, usr_anterior)
    projeto = determina_projeto(sup_row.get('Nome_Coordenador'))
    core, cred, chart, pct = _kpis_resumo_core(equipe, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                projeto_forcado=projeto)
    dias_trab, dias_proj = _dias_pessoa(sup_row)

    titular = {
        'nivel': 'supervisor',
        'nome': sup_row['NomeUsuario'],
        'coordenador': sup_row.get('Nome_Coordenador', '—'),
        'projeto': core['projeto'],
        'dias_trab': dias_trab,
        'dias_proj': dias_proj,
    }
    resultado = _monta_resultado_resumo(titular, core, cred, chart, pct, equipe)

    # nome_atribuicao é sempre o próprio supervisor (titular do boletim) em
    # toda linha — filtra a Produção de cada consultor pelo NomeSupervisor
    # de quando a transação aconteceu, não pela equipe atual (ver
    # _filtro_atribuicao): sem isso, um consultor transferido carrega a
    # produção do supervisor antigo pro "mês passado" deste aqui.
    # consultor desligado não aparece na tabela (ver _linha_visivel) — os
    # valores dele continuam nos cards, que somam a equipe inteira.
    # a própria Lista C (`origem == 'auto_producao'`, ver
    # calculo.monta_equipe_supervisor) também não vira linha aqui: é o
    # próprio supervisor, incluído na equipe só pra não perder a produção
    # pessoal dele (indicação/conta aberta pelo CPF dele) dos CARDS/totais —
    # numa tabela intitulada "Consultor" ele não é um consultor da equipe, e
    # aparecer lá como se fosse um confundia a conferência manual (decisão
    # do usuário, 2026-09-23, caso da supervisora Carla Cristina e Silva
    # Camargo). Os valores dele continuam entrando em `core`/cards, que
    # somam `equipe` inteira sem esse filtro.
    grupos = [(c['NomeUsuario'], status_pessoa(c), [c['CPF_str']], [c['Matricula']], sup_row['NomeUsuario'])
              for _, c in equipe.iterrows()
              if c.get('origem') != 'auto_producao' and _linha_visivel(status_pessoa(c), None)]
    return _com_tabela_comparativa(resultado, grupos, fve_ak, fve_jgk, prod, ano, mes,
                                    ('Consultor', 'Consultores'), campo_atribuicao='NomeSupervisor',
                                    usr_anterior=usr_anterior)


def kpis_resumo_avulso(eq, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=None):
    """Tabela comparativa pessoa-a-pessoa pra um grupo SEM supervisor (vaga
    aberta, ex. "TBA TAUBATE" — ver `calculo.monta_equipe_coordenador`,
    `grupos_sem_supervisor`) — mesma ideia de
    `calculo_zerados.kpis_zerados_avulso`/`calculo_pontos.kpis_pontos_avulso`:
    completa a aba "Por Consultor" do dashboard da Empresa/Presencial com
    quem já entra nos agregados (Coordenador/Empresa) mas não tem um
    supervisor real pra funcionar como titular de `kpis_resumo_supervisor`.

    Sem `nome_atribuicao`/`campo_atribuicao` (ver `_filtro_atribuicao`) —
    não há um supervisor único e estável pra filtrar a Produção por
    atribuição histórica aqui, diferente de `kpis_resumo_supervisor`."""
    fve_ak, fve_jgk = corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    periodo = _periodo_equivalente(ano, mes)
    if periodo is None:
        return []
    grupos = [(c['NomeUsuario'], status_pessoa(c), [c['CPF_str']], [c['Matricula']], None)
              for _, c in eq.iterrows() if _linha_visivel(status_pessoa(c), None)]
    if not grupos:
        return []
    tabela, _totais, _dma, _dmc, _pc, _pcr = monta_tabela_comparativa(
        grupos, fve_ak, fve_jgk, prod, ano, mes, periodo, usr_anterior=usr_anterior)
    return tabela


# ─── Nível 2: coordenador — 1 linha por supervisor (equipes_por_sup vem de
# calculo.monta_equipe_coordenador, igual ao modelo Completo) ───────────
def kpis_resumo_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr, fve_ak, fve_jgk, ano, mes,
                             grupos_sem_supervisor=None, usr_anterior=None):
    fve_ak, fve_jgk = corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    # coordenador só existe no Presencial (Remoto não tem essa camada).
    core, cred, chart, pct = _kpis_resumo_core(equipe_total, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                projeto_forcado='Presencial')
    dias_trab, dias_proj = _dias_pessoa(coord_row)

    titular = {
        'nivel': 'coordenador',
        'nome': coord_row['NomeUsuario'],
        'coordenador': None,
        'projeto': core['projeto'],
        'dias_trab': dias_trab,
        'dias_proj': dias_proj,
    }
    resultado = _monta_resultado_resumo(titular, core, cred, chart, pct, equipe_total)

    # nome_atribuicao é o próprio nome de cada linha aqui (cada linha JÁ É
    # um supervisor) — filtra a Produção pelo NomeSupervisor de quando a
    # transação aconteceu (ver _filtro_atribuicao).
    # supervisor desligado só some da tabela se a equipe dele também estiver
    # 100% desligada (ver _linha_visivel) — com gente ativa embaixo, a linha
    # continua representando a produção do time.
    grupos = [(sup_row['NomeUsuario'], status_pessoa(sup_row), eq['CPF_str'].tolist(), eq['Matricula'].tolist(),
               sup_row['NomeUsuario'])
              for sup_row, eq in equipes_por_sup if _linha_visivel(status_pessoa(sup_row), eq)]
    for nome_sup_orfao, eq in (grupos_sem_supervisor or []):
        grupos.append((nome_sup_orfao, '—', eq['CPF_str'].tolist(), eq['Matricula'].tolist(), nome_sup_orfao))
    ativos_por_nome = {sup_row['NomeUsuario']: executivos_ativos(eq) for sup_row, eq in equipes_por_sup}
    for nome_sup_orfao, eq in (grupos_sem_supervisor or []):
        ativos_por_nome[nome_sup_orfao] = executivos_ativos(eq)

    resultado = _com_tabela_comparativa(resultado, grupos, fve_ak, fve_jgk, prod, ano, mes,
                                         ('Supervisor', 'Supervisores'), campo_atribuicao='NomeSupervisor',
                                         usr_anterior=usr_anterior)
    return _anota_ativos(resultado, ativos_por_nome)


# ─── Nível 3: empresa — 1 bloco por projeto (Presencial/Remoto); `grupos` é
# (nome, status, equipe_df) por coordenador (Presencial) ou supervisor
# (Remoto) — igual ao que calculo.kpis_empresa já recebe no modelo Completo ─
def kpis_resumo_empresa(nome_bloco, projeto, grupos, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=None):
    fve_ak, fve_jgk = corrige_fve(fve_ak, fve_jgk, prod, usr, ano, mes)
    equipe_total = pd.concat([eq for _, _, eq in grupos], ignore_index=True)
    core, cred, chart, pct = _kpis_resumo_core(equipe_total, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                projeto_forcado=projeto)
    titular = {
        'nivel': 'empresa',
        'nome': f'Almeida Kruger · {nome_bloco}',
        'coordenador': None,
        'projeto': projeto,
        'dias_trab': None,
        'dias_proj': None,
    }
    resultado = _monta_resultado_resumo(titular, core, cred, chart, pct, equipe_total)

    # nome_atribuicao/campo_atribuicao (ver _filtro_atribuicao) só entram no
    # Remoto (linha = supervisor, campo NomeSupervisor — testado contra a
    # base real, diferença zero no mês vigente). No Presencial (linha =
    # coordenador) NÃO aplicamos: o campo NomeCoordenador da Produção fica
    # defasado em relação a Nome_Coordenador do cadastro (ex.: um supervisor
    # reatribuído a um coordenador novo continua com NomeCoordenador antigo
    # em toda a produção do mês vigente até a Produção reprocessar) — testado
    # e confirmado que causaria subcontagem grande até no mês certo, pior que
    # o problema que resolve. Fica pendente até esse campo ficar confiável.
    # coordenador/supervisor desligado só some da tabela se a equipe dele
    # também estiver 100% desligada (ver _linha_visivel).
    grupos_visiveis = [(nome, status, eq) for nome, status, eq in grupos if _linha_visivel(status, eq)]
    linha_label = ('Coordenador', 'Coordenadores') if nome_bloco == 'Presencial' else ('Supervisor', 'Supervisores')
    if nome_bloco == 'Presencial':
        grupos_montados = [(nome, status, eq['CPF_str'].tolist(), eq['Matricula'].tolist(), None)
                            for nome, status, eq in grupos_visiveis]
        campo_atribuicao = None
    else:
        grupos_montados = [(nome, status, eq['CPF_str'].tolist(), eq['Matricula'].tolist(), nome)
                            for nome, status, eq in grupos_visiveis]
        campo_atribuicao = 'NomeSupervisor'
    resultado = _com_tabela_comparativa(resultado, grupos_montados, fve_ak, fve_jgk, prod, ano, mes, linha_label,
                                         campo_atribuicao=campo_atribuicao, usr_anterior=usr_anterior)
    return _anota_ativos(resultado, {nome: executivos_ativos(eq) for nome, _status, eq in grupos_visiveis})
