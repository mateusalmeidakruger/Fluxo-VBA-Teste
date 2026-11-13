"""Cálculo do boletim Gatilho — independente do Completo/Comparativo, mas
reaproveita helpers de carregamento/equipe do calculo.py.

A classificação (Verde/Amarelo/Vermelho/Plano de Ação) é calculada direto da
Producao, usando a janela dos 3 meses anteriores ao mês vigente. Duas épocas
de regra coexistem na janela:
  - Regra 1 (mar–mai/2026): basta atingir 50 pts total OU 30 M0/M1
    (Presencial) / 60 total OU 40 M0/M1 (Remoto). Conta M2.
  - Regra 2 (jun/2026+): precisa bater Conta E GET separadamente, só M0/M1,
    com metas progressivas por mês de casa (régua igual à de calculo.py).
Cada mês da janela usa a regra que vigorava naquele mês; o mês de casa usado
é o que o consultor tinha naquele mês, não o atual. Consultor entra na
classificação a partir de 90 dias de casa.
"""
import glob
import os

import pandas as pd

from . import calculo

META_MADURA = {'Presencial': (16, 12), 'Remoto': (20, 8)}

REGRA1_FIM = (2026, 5)

REGRA1_META = {
    'Presencial': {'total': 50, 'm01': 30},
    'Remoto':     {'total': 60, 'm01': 40},
}

REGUA_R2 = {
    'Presencial': [(1, 12, 4), (3, 14, 8), (999, 16, 12)],
    'Remoto':     [(1, 12, 4), (3, 16, 6), (999, 20, 8)],
}

EXPERIENCIA_DIAS = 90

# Supervisor: soma ABSOLUTA de toda a equipe de executivos (não por func_equiv),
# só M0/M1, precisa bater Conta E GET no mesmo mês.
GATILHO_SUPERVISOR = {'Presencial': (160, 120), 'Remoto': (300, 120)}

# Coordenador: PRODUTIVIDADE (pontos ÷ funcionário equivalente), M0/M1+M2 — o
# único nível/projeto que soma M2 nessa conta. Só existe pro Presencial: o
# Remoto não tem camada de coordenador (calculo.monta_equipe_coordenador já é
# Presencial-only) — onde uma meta "acima do supervisor" for necessária pro
# Remoto (bloco Remoto do boletim de Empresa), reaproveita GATILHO_SUPERVISOR
# ['Remoto'] em vez de uma tier própria.
GATILHO_COORDENADOR_PRESENCIAL = (22, 15)


def localiza_quadrante(pasta):
    candidatos = sorted(set(glob.glob(os.path.join(pasta, '*uadrante*.xlsx'))))
    # ignora o arquivo de lock temporário do Excel (~$...xlsx), criado enquanto
    # a planilha está aberta em outra janela
    candidatos = [c for c in candidatos if not os.path.basename(c).startswith('~$')]
    if len(candidatos) != 1:
        raise FileNotFoundError(
            f"Esperava exatamente 1 arquivo Quadrante (padrão *uadrante*.xlsx) em {pasta}, "
            f"encontrei {len(candidatos)}: {candidatos}"
        )
    return candidatos[0]


def carrega_quadrante(pasta):
    """Carrega a Quadrante e descarta as linhas de rodapé (Total / linha em
    branco / nota de filtros aplicados que o Power BI exporta no fim)."""
    df = pd.read_excel(localiza_quadrante(pasta))
    df = df[df['Consultor'].notna() & (df['Consultor'] != 'Total') & df['Classificação'].notna()].copy()
    df['NomeU'] = df['Consultor'].astype(str).str.strip().str.upper()
    return df.set_index('NomeU')


def _mes_de_casa(data_admissao, ano, mes):
    ref = pd.Timestamp(year=ano, month=mes, day=1)
    m = (ref.year - data_admissao.year) * 12 + (ref.month - data_admissao.month) + 1
    return max(m, 1)


def _meta_regra2(mes_casa, tipo):
    regua = REGUA_R2.get(tipo, REGUA_R2['Presencial'])
    for limite, mc, mg in regua:
        if mes_casa <= limite:
            return mc, mg
    return regua[-1][1], regua[-1][2]


def _bateu_mes(agg, agg_total, matricula, ano, mes, tipo, data_admissao):
    periodo = pd.Period(year=ano, month=mes, freq='M')

    def pts(produto):
        try:
            return agg.loc[(matricula, periodo, produto)]
        except KeyError:
            return 0.0

    if (ano, mes) <= REGRA1_FIM:
        pts_m01 = pts('CONTA_CORRENTE_PJ') + pts('CREDENCIAMENTO')
        try:
            pts_tot = agg_total.loc[(matricula, periodo)]
        except KeyError:
            pts_tot = 0.0
        meta = REGRA1_META.get(tipo, REGRA1_META['Presencial'])
        return pts_tot >= meta['total'] or pts_m01 >= meta['m01']

    mc = _mes_de_casa(data_admissao, ano, mes)
    meta_c, meta_g = _meta_regra2(mc, tipo)
    return pts('CONTA_CORRENTE_PJ') >= meta_c and pts('CREDENCIAMENTO') >= meta_g


def calcula_classificacao(prod, usr, hoje=None):
    hoje = hoje or pd.Timestamp.now().normalize()
    ano_vig, mes_vig = calculo.detecta_mes_ano(prod)

    janela = []
    for i in range(3, 0, -1):
        a, m = ano_vig, mes_vig - i
        while m <= 0:
            m += 12
            a -= 1
        janela.append((a, m))

    prod_c = prod.copy()
    prod_c['_periodo'] = prod_c['DataBase'].dt.to_period('M')
    agg = prod_c.groupby(['Matricula', '_periodo', 'Produto'])['Pontos'].sum()
    agg_total = prod_c.groupby(['Matricula', '_periodo'])['Pontos'].sum()

    resultados = {}
    for _, row in usr.iterrows():
        data_adm = row.get('DataAdmissao')
        if pd.isna(data_adm):
            continue
        data_adm = pd.Timestamp(data_adm)
        if (hoje - data_adm).days < EXPERIENCIA_DIAS:
            continue

        mat = row['Matricula']
        nome_u = str(row['NomeUsuario']).strip().upper()
        tipo = calculo.determina_projeto(row.get('Nome_Coordenador'))

        meses_bateu = sum(
            1 for a, m in janela
            if _bateu_mes(agg, agg_total, mat, a, m, tipo, data_adm)
        )

        if meses_bateu >= 3:
            cls = 'Verde'
        elif meses_bateu >= 2:
            cls = 'Amarelo'
        elif meses_bateu >= 1:
            cls = 'Vermelho'
        else:
            cls = 'Plano de Ação'

        resultados[nome_u] = cls

    df = pd.DataFrame({'Classificação': pd.Series(resultados)})
    df.index.name = 'NomeU'
    return df


def _oportunidade_pessoa(matricula, p_val):
    pc = p_val[p_val['Matricula'] == matricula]
    opp_conta = pc[pc['Produto'] == 'CONTA_CORRENTE_PJ']['OportunidadesDePontos'].sum()
    opp_cred = pc[pc['Produto'] == 'CREDENCIAMENTO']['OportunidadesDePontos'].sum()
    return int(opp_conta), int(opp_cred)


# (conta, get) — como a PontuacaoDigitada se divide quando o produto ofertado
# é CONTA_INTEGRADA (conta + credenciamento no mesmo pacote). Quando o
# ofertado é CONTA_PJ (só conta), o valor inteiro vai todo pra conta — não
# passa por esse mapa. Confirmado nos dados reais: CONTA_INTEGRADA nunca tem
# PontuacaoDigitada 2 e CONTA_PJ nunca tem 6/10, então não há ambiguidade.
MAPA_DIGITADA_INTEGRADA = {10.0: (4.0, 6.0), 6.0: (2.0, 4.0), 4.0: (2.0, 2.0), 1.0: (0.0, 1.0), 0.5: (0.0, 0.5)}


def _incremento_previsto_conta(prod_vigente, ano, mes):
    """Prevê pontuação de Conta/GET que ainda não apareceu em
    OportunidadesDePontos por atraso do sistema: CNPJ de CONTA_CORRENTE_PJ,
    DIGITADO, com Pontos e OportunidadesDePontos ainda zerados, mas cujo link
    já processou 'Conta Aberta' no mês vigente — a PontuacaoDigitada desses
    casos já pode ser considerada como oportunidade prevista, separada em
    Conta/GET conforme o produto ofertado. Retorna um DataFrame indexado por
    Matricula com as colunas inc_conta/inc_get somadas por pessoa."""
    vazio = pd.DataFrame(columns=['inc_conta', 'inc_get'])

    d = prod_vigente[
        (prod_vigente['Produto'] == 'CONTA_CORRENTE_PJ') &
        (prod_vigente['Status'] == 'DIGITADO') &
        (prod_vigente['Pontos'] == 0) &
        (prod_vigente['OportunidadesDePontos'] == 0) &
        (prod_vigente['StatusLink'] == 'Conta Aberta')
    ].copy()
    if len(d) == 0:
        return vazio

    dpl = pd.to_datetime(d['Data_Processamento_Link'], errors='coerce')
    d = d[(dpl.dt.year == ano) & (dpl.dt.month == mes)]
    if len(d) == 0:
        return vazio

    e_pj = d['ProdutoOfertado'] == 'CONTA_PJ'
    mapa_conta = d['PontuacaoDigitada'].map(lambda v: MAPA_DIGITADA_INTEGRADA.get(v, (0.0, 0.0))[0])
    mapa_get = d['PontuacaoDigitada'].map(lambda v: MAPA_DIGITADA_INTEGRADA.get(v, (0.0, 0.0))[1])
    d['inc_conta'] = d['PontuacaoDigitada'].where(e_pj, mapa_conta)
    d['inc_get'] = pd.Series(0.0, index=d.index).where(e_pj, mapa_get)

    return d.groupby('Matricula')[['inc_conta', 'inc_get']].sum()


def _pontos_producao_pessoa(matricula, p_val):
    """Pontos Conta/GET M0/M1 direto da Producao — fonte única de pontuação
    pra todo mundo (maduro ou em experiência); a Quadrante fornece só a
    Classificação, nunca pontos (essa é estática, atualizada 1x/mês)."""
    pc = p_val[p_val['Matricula'] == matricula]
    pontos_conta = pc[pc['Produto'] == 'CONTA_CORRENTE_PJ']['Pontos'].sum()
    pontos_cred = pc[pc['Produto'] == 'CREDENCIAMENTO']['Pontos'].sum()
    return float(pontos_conta), float(pontos_cred)


def _meta_por_tenure(tempo_casa, projeto):
    """Meta (conta, cred) da régua de calculo.py conforme o tempo de casa —
    usado só pra quem ainda não apareceu na Quadrante (faixas 1º/2º/3º mês);
    quem já está lá sempre usa META_MADURA (ver docstring do módulo)."""
    regua = calculo.REGUA_PRESENCIAL if projeto == 'Presencial' else calculo.REGUA_REMOTO
    meses = tempo_casa['anos'] * 12 + tempo_casa['meses'] if tempo_casa else None
    if meses is None or meses >= 3:
        idx = 2
    elif meses >= 1:
        idx = 1
    else:
        idx = 0
    _, _, meta_conta, meta_cred = regua[idx]
    return meta_conta, meta_cred


def _tempo_de_casa(data_admissao, hoje):
    if pd.isna(data_admissao):
        return None
    meses_totais = (hoje.year - data_admissao.year) * 12 + (hoje.month - data_admissao.month)
    if hoje.day < data_admissao.day:
        meses_totais -= 1
    meses_totais = max(meses_totais, 0)
    anos, meses = divmod(meses_totais, 12)
    return {'anos': anos, 'meses': meses}


def classifica_status_mes(bateu_conta, bateu_cred, possivel_conta, possivel_cred):
    if bateu_conta and bateu_cred:
        return 'Atingiu'
    if bateu_conta and not bateu_cred:
        return 'Foco em GET'
    if bateu_cred and not bateu_conta:
        return 'Foco em Conta'
    if possivel_conta and possivel_cred:
        return 'Alcançável'
    return 'Crítico'


# ordem de exibição padrão da tabela — quem já bateu primeiro, quem não tem
# nenhum ponto ainda (recém-admitido ou realmente sem produção) por último.
# NÃO é uma escala de "melhor pra pior" (ver EVOLUCAO_ORDER abaixo pra isso):
# aqui Alcançável vem antes de Foco em Conta/GET só pra destacar quem ainda
# tem as duas metas em jogo, mesmo que Foco em Conta/GET já represente uma
# meta batida de verdade (Alcançável é só projeção, nenhuma meta bateu ainda).
STATUS_ORDER = {
    'Atingiu': 0, 'Alcançável': 1, 'Foco em Conta': 2, 'Foco em GET': 3,
    'Crítico': 4, 'Zerado de Pontos': 5,
}

# escala de "melhor pra pior" de verdade, só pra julgar Evolução — Foco em
# Conta/GET (uma meta batida de verdade) é melhor que Alcançável (nenhuma
# meta batida, só possível somando oportunidade), mesmo vindo depois na
# ordem de exibição da tabela (STATUS_ORDER). As duas variantes de Foco
# empatam entre si (nenhuma é "melhor" que a outra).
EVOLUCAO_ORDER = {
    'Atingiu': 0, 'Foco em Conta': 1, 'Foco em GET': 1,
    'Alcançável': 2, 'Crítico': 3, 'Zerado de Pontos': 4,
}


def _evolucao(status_novo, status_anterior):
    """Compara o status de hoje com o do último snapshot salvo (ver
    historico_gatilho.py) usando EVOLUCAO_ORDER — Atingiu é o melhor lugar,
    Zerado de Pontos o pior. 'Novo' cobre tanto quem não tinha snapshot
    anterior (entrou na equipe, ou é a primeira geração do gatilho) quanto
    qualquer status desconhecido/corrompido no histórico."""
    if status_anterior not in EVOLUCAO_ORDER or status_novo not in EVOLUCAO_ORDER:
        return 'Novo'
    if EVOLUCAO_ORDER[status_novo] < EVOLUCAO_ORDER[status_anterior]:
        return 'Subiu'
    if EVOLUCAO_ORDER[status_novo] > EVOLUCAO_ORDER[status_anterior]:
        return 'Caiu'
    return 'Manteve'


def _equipe_ativa(equipe):
    """Escopo do Gatilho (tabela, resumos e card 'bateram o gatilho'): só quem
    está Ativo, de Férias ou em Experiência — desligado, licença, afastamento,
    gestante etc. não interessam pra essa análise, mesmo tendo
    classificação/pontuação. Só a planilha de Usuários (não a Quadrante, que é
    estática/atualizada 1x/mês) decide quem está elegível aqui. Reaproveitado
    por Supervisor/Coordenador/Empresa — mesmo filtro nos 3 níveis."""
    situacao_upper = equipe['Situacao'].astype(str).str.strip().str.upper()
    return equipe[equipe['DataDesligamento'].isna() & (equipe['Situacao'].isna() | (situacao_upper == 'FERIAS'))]


def _avalia_executivos(equipe_ativa, p_val, quadrante, incremento_previsto,
                        projeto_equipe, hoje, historico_anterior=None):
    """Avalia cada executivo (consultor) da equipe recebida — devolve a lista
    de linhas (matricula/status/classificacao/pontos/evolução), já ordenada.
    Reaproveitado tanto pelo boletim de Supervisor (1 linha por executivo)
    quanto pelos de Coordenador/Empresa, que chamam isto por supervisor/
    coordenador pra agregar num resumo (ver _resume_linhas)."""
    linhas = []
    for _, c in equipe_ativa.iterrows():
        nome = c['NomeUsuario']
        nome_u = str(nome).strip().upper()
        matricula = c['Matricula']
        tem_class = nome_u in quadrante.index
        tempo_casa = _tempo_de_casa(c.get('DataAdmissao'), hoje)
        projeto_pessoa = projeto_equipe
        opp_conta, opp_cred = _oportunidade_pessoa(matricula, p_val)
        if matricula in incremento_previsto.index:
            opp_conta += incremento_previsto.loc[matricula, 'inc_conta']
            opp_cred += incremento_previsto.loc[matricula, 'inc_get']

        if tem_class:
            classificacao = quadrante.loc[nome_u, 'Classificação']
            meta_conta, meta_cred = META_MADURA.get(projeto_pessoa, META_MADURA['Presencial'])
        else:
            classificacao = 'Em Experiência'
            meta_conta, meta_cred = _meta_por_tenure(tempo_casa, projeto_pessoa)
        pontos_conta, pontos_cred = _pontos_producao_pessoa(matricula, p_val)

        bateu_conta = pontos_conta >= meta_conta
        bateu_cred = pontos_cred >= meta_cred
        possivel_conta = (pontos_conta + opp_conta) >= meta_conta
        possivel_cred = (pontos_cred + opp_cred) >= meta_cred
        status = classifica_status_mes(bateu_conta, bateu_cred, possivel_conta, possivel_cred)
        # "Crítico" cobre tanto quem já produziu e não vai bater quanto quem
        # ainda não pontuou nada — o segundo caso (comum em quem acabou de
        # entrar) é uma situação diferente, não necessariamente ruim, então
        # ganha status próprio em vez de entrar junto com o Crítico.
        if status == 'Crítico' and not pontos_conta and not pontos_cred:
            status = 'Zerado de Pontos'

        matricula_str = str(matricula)
        if historico_anterior is not None and matricula_str in historico_anterior.index:
            status_anterior = historico_anterior.loc[matricula_str, 'status']
            evolucao = _evolucao(status, status_anterior)
        else:
            evolucao = 'Novo'

        linhas.append({
            'matricula': matricula_str, 'nome': nome, 'ini': calculo._iniciais(nome),
            'data_admissao': c.get('DataAdmissao'), 'tempo_casa': tempo_casa,
            'classificacao': classificacao,
            'status': status, 'evolucao': evolucao,
            'pontos_conta': pontos_conta, 'meta_conta': meta_conta, 'opp_conta': opp_conta,
            'pontos_cred': pontos_cred, 'meta_cred': meta_cred, 'opp_cred': opp_cred,
        })

    linhas.sort(key=lambda r: STATUS_ORDER.get(r['status'], 99))
    return linhas


def _conta_evolucao(linhas):
    """Contagem de Subiu/Manteve/Caiu/Novo de uma lista de linhas de
    executivo — alimenta a coluna 'Evolução da Equipe' do Coordenador/Empresa
    (1 linha agregada por supervisor ou coordenador, não por pessoa; a
    evolução individual de cada executivo já apareceu no boletim dele, então
    aqui o que interessa é a tendência da equipe como um todo)."""
    contagem = {'Subiu': 0, 'Manteve': 0, 'Caiu': 0, 'Novo': 0}
    for r in linhas:
        chave = r.get('evolucao', 'Novo')
        contagem[chave] = contagem.get(chave, 0) + 1
    return contagem


def _resume_linhas(linhas):
    """Contagem por status e por classificação de uma lista de linhas de
    executivo (_avalia_executivos) — reaproveitado pra resumir tanto a equipe
    de 1 supervisor quanto a agregação de vários supervisores/coordenadores."""
    resumo_status = {chave: 0 for chave in STATUS_ORDER}
    resumo_classificacao = {'Verde': 0, 'Amarelo': 0, 'Vermelho': 0, 'Plano de Ação': 0, 'Em Experiência': 0}
    for r in linhas:
        resumo_status[r['status']] = resumo_status.get(r['status'], 0) + 1
        resumo_classificacao[r['classificacao']] = resumo_classificacao.get(r['classificacao'], 0) + 1
    return resumo_status, resumo_classificacao


# ─── Selo "Gatilho em Experiência" — mesma ideia do selo "Conta Aberta" do
# Zerados (ver calculo_zerados.py), mas SEM cutoff: decisão do usuário
# (2026-09-15), o mês inteiro vale — bater o gatilho no dia 1 ou no último
# dia do mês conta igual, sem prazo. Reseta do zero todo mês (nenhum
# histórico de meses anteriores pesa na conta), igual ao Conta Aberta.
#
# Diferente do Conta Aberta (que precisa recalcular do zero com seu próprio
# cutoff/exclusões), o critério daqui é EXATAMENTE o que `_avalia_executivos`
# já calcula pra tabela principal — `classificacao == 'Em Experiência'` e
# `status == 'Atingiu'` — então não tem regra nova pra extrair, só agregação.
def _selo_gatilho_de_linhas(linhas):
    """Diferente do Conta Aberta (tudo ou nada — a equipe INTEIRA precisa
    bater), aqui é por NÍVEL: o selo já é conquistado quando o 1º executivo
    'Em Experiência' bate o próprio gatilho, e cada executivo A MAIS que
    bater sobe mais um nível (o nível É `bateram` — não tem um contador
    separado, é o mesmo número). Decisão do usuário (2026-09-15): premiar
    quem já conseguiu, em vez de esconder o progresso até a equipe inteira
    fechar — motiva a comemorar cada conquista individual, não só a meta
    100%. Equipe sem ninguém em experiência nunca conquista (nada pra
    bater)."""
    em_experiencia = [r for r in linhas if r['classificacao'] == 'Em Experiência']
    total = len(em_experiencia)
    bateram = sum(1 for r in em_experiencia if r['status'] == 'Atingiu')
    faltam_nomes = [r['nome'] for r in em_experiencia if r['status'] != 'Atingiu']
    return {
        'total': total, 'bateram': bateram, 'faltam_nomes': faltam_nomes,
        'nivel': bateram,
        'conquistado': bateram >= 1,
        'completo': total > 0 and bateram == total,
    }


def selo_resumo_gatilho_equipes(equipes_por_sup, prod, usr, quadrante, hoje=None):
    """Agrega `_selo_gatilho_de_linhas` por supervisor — `equipes_por_sup` é
    uma lista de (sup_row, eq), mesma forma usada em
    calculo.monta_equipe_coordenador. Usado pelo boletim de Coordenador/
    Empresa, onde a tabela principal pode agrupar por coordenador (Empresa/
    Presencial) em vez de por supervisor — o selo continua calculado na
    granularidade de supervisor, independentemente de como a tabela
    principal agrupa as linhas (mesma ideia de
    calculo_zerados.selo_resumo_equipes). Recalcula `_avalia_executivos` por
    supervisor (redundante com o que kpis_gatilho_coordenador/_empresa já
    calculou pra tabela deles, mas simples e consistente com o mesmo
    trade-off já aceito pelo Conta Aberta)."""
    hoje = hoje or pd.Timestamp.now().normalize()
    prod_vigente = calculo._prod_mes_vigente(prod)
    p_val = prod_vigente[prod_vigente['Status'].isin(calculo.STATUS_VALIDOS)]
    ano_vigente, mes_vigente = calculo.detecta_mes_ano(prod)
    incremento_previsto = _incremento_previsto_conta(prod_vigente, ano_vigente, mes_vigente)

    selos = []
    for sup_row, equipe_sup in equipes_por_sup:
        if 'origem' in equipe_sup.columns:
            equipe_sup = equipe_sup[equipe_sup['origem'] != 'auto_producao']
        projeto_sup = calculo.determina_projeto(sup_row.get('Nome_Coordenador'))
        linhas_sup = _avalia_executivos(_equipe_ativa(equipe_sup), p_val, quadrante,
                                         incremento_previsto, projeto_sup, hoje)
        selos.append(_selo_gatilho_de_linhas(linhas_sup))

    com_experiencia = [s for s in selos if s['total'] > 0]
    return {
        'supervisores_total': len(com_experiencia),
        'supervisores_com_selo': sum(1 for s in com_experiencia if s['conquistado']),
        # soma de todo mundo que já bateu (não só quantos supervisores têm
        # PELO MENOS 1) — dá pra mostrar o nível agregado de verdade, não só
        # "quantos times já destravaram o selo".
        'total_bateram': sum(s['bateram'] for s in com_experiencia),
    }


def kpis_gatilho_supervisor(sup_row, prod, usr, quadrante, hoje=None, historico_anterior=None):
    hoje = hoje or pd.Timestamp.now().normalize()
    sup_matr = sup_row['Matricula']
    sup_nome = sup_row['NomeUsuario']
    equipe = calculo.monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)
    # a produção pessoal do supervisor (quando ele vende) entra na equipe sem
    # DataAdmissao e cairia como "Em Experiência" — ele já é o titular do
    # boletim, não faz sentido como linha de consultor na tabela do gatilho.
    if 'origem' in equipe.columns:
        equipe = equipe[equipe['origem'] != 'auto_producao']

    prod_vigente = calculo._prod_mes_vigente(prod)
    p_val = prod_vigente[prod_vigente['Status'].isin(calculo.STATUS_VALIDOS)]

    ano_vigente, mes_vigente = calculo.detecta_mes_ano(prod)
    incremento_previsto = _incremento_previsto_conta(prod_vigente, ano_vigente, mes_vigente)

    # ─── Total do banner: soma bruta da Produção do mês pra equipe inteira,
    # sem excluir ninguém — é o total real produzido (inclui quem já saiu),
    # não o total avaliável linha a linha (esse é o total da tabela abaixo).
    matr_equipe_total = equipe['Matricula'].tolist()
    p_val_equipe_total = p_val[p_val['Matricula'].isin(matr_equipe_total)]
    total_pontos_conta = float(p_val_equipe_total[p_val_equipe_total['Produto'] == 'CONTA_CORRENTE_PJ']['Pontos'].sum())
    total_pontos_cred = float(p_val_equipe_total[p_val_equipe_total['Produto'] == 'CREDENCIAMENTO']['Pontos'].sum())

    equipe_ativa = _equipe_ativa(equipe)
    projeto_equipe = calculo.determina_projeto(sup_row.get('Nome_Coordenador'))

    linhas = _avalia_executivos(equipe_ativa, p_val, quadrante, incremento_previsto,
                                 projeto_equipe, hoje, historico_anterior)

    # ─── Card "Bateram o Gatilho": denominador = todo mundo no escopo (ativo/
    # férias/experiência), não só quem tem classificação na Quadrante — se o
    # supervisor tem 10 pessoas nesse escopo, o banner mostra "X de 10".
    total_equipe = len(linhas)
    bateram = sum(1 for r in linhas if r['status'] == 'Atingiu')
    pct = round(bateram / total_equipe * 100) if total_equipe else 0

    resumo_status, resumo_classificacao = _resume_linhas(linhas)

    tabela_pontos_conta = sum(r['pontos_conta'] for r in linhas)
    tabela_pontos_cred = sum(r['pontos_cred'] for r in linhas)

    tabela_opp_conta = sum(r['opp_conta'] for r in linhas)
    tabela_opp_cred = sum(r['opp_cred'] for r in linhas)

    # ─── Gatilho do próprio Supervisor: soma da equipe TODA (inclusive quem já
    # saiu, mas produziu este mês) — usa total_pontos_conta/cred (bruto, o
    # mesmo número do totem "Pontuação M0/M1"), não tabela_pontos_conta/cred
    # (que é só quem está na tabela/ativo). Alguém desligado no meio do mês
    # não tem por que aparecer na tabela de executivos, mas os pontos que
    # produziu antes de saír ainda contam pro gatilho geral do supervisor.
    meta_conta_sup, meta_cred_sup = GATILHO_SUPERVISOR.get(projeto_equipe, GATILHO_SUPERVISOR['Presencial'])
    gatilho_proprio = {
        'papel': 'Supervisor',
        'pontos_conta': total_pontos_conta, 'meta_conta': meta_conta_sup, 'opp_conta': tabela_opp_conta,
        'pontos_cred': total_pontos_cred, 'meta_cred': meta_cred_sup, 'opp_cred': tabela_opp_cred,
        'bateu': total_pontos_conta >= meta_conta_sup and total_pontos_cred >= meta_cred_sup,
    }

    return {
        'titular': {
            'nivel': 'supervisor', 'nome': sup_nome, 'projeto': projeto_equipe,
            'coordenador': sup_row.get('Nome_Coordenador'),
        },
        'gatilho': {'bateram': bateram, 'total': total_equipe, 'pct': pct},
        'gatilho_proprio': gatilho_proprio,
        'regua': calculo.REGUA_PRESENCIAL if projeto_equipe == 'Presencial' else calculo.REGUA_REMOTO,
        'pontuacao': {
            'conta': total_pontos_conta,
            'cred': total_pontos_cred,
            'total': total_pontos_conta + total_pontos_cred,
        },
        'tabela_totais': {
            'conta': tabela_pontos_conta,
            'cred': tabela_pontos_cred,
            'total': tabela_pontos_conta + tabela_pontos_cred,
        },
        'resumo_classificacao': resumo_classificacao,
        'resumo_status': resumo_status,
        'tabela': linhas,
        'selo_gatilho': _selo_gatilho_de_linhas(linhas),
    }


def _bruto_equipe(equipe, p_val):
    """Soma bruta de Pontos (M0/M1) de TODA a equipe recebida, sem filtrar por
    elegibilidade — usada nas metas de soma absoluta (Supervisor, e o bloco
    Remoto da Empresa, que reaproveita a mesma meta). Alguém desligado no meio
    do mês não aparece na tabela de executivos, mas os pontos que produziu
    antes de saír ainda contam pro gatilho geral da equipe."""
    p_eq = p_val[p_val['Matricula'].isin(equipe['Matricula'])]
    pontos_conta = float(p_eq[p_eq['Produto'] == 'CONTA_CORRENTE_PJ']['Pontos'].sum())
    pontos_cred = float(p_eq[p_eq['Produto'] == 'CREDENCIAMENTO']['Pontos'].sum())
    return pontos_conta, pontos_cred


def _produtividade_equipe(equipe_total, p_val, ano, mes):
    """Produtividade (pontos ÷ funcionário equivalente) de uma equipe inteira,
    somando M0/M1+M2 — usada só pelo gatilho do Coordenador Presencial, o
    único nível/projeto que soma M2 nessa conta. Devolve (produtividade_conta,
    produtividade_cred, func_equiv) — o func_equiv é devolvido pra quem
    precisar converter oportunidade (em pontos absolutos) pra essa mesma
    unidade de taxa."""
    soma_dias = equipe_total['DiasTrabalhados'].fillna(0).sum()
    du = max(calculo.dias_uteis_ate_ontem(ano, mes), 1)
    func_equiv = soma_dias / du
    if func_equiv == 0:
        func_equiv = 1
    p_equipe = p_val[p_val['Matricula'].isin(equipe_total['Matricula'])]
    pts_conta = float(p_equipe[p_equipe['Produto'].isin(['CONTA_CORRENTE_PJ', 'CONTA_CORRENTE_PJ_M2'])]['Pontos'].sum())
    pts_cred = float(p_equipe[p_equipe['Produto'].isin(['CREDENCIAMENTO', 'CREDENCIAMENTO_M2'])]['Pontos'].sum())
    return pts_conta / func_equiv, pts_cred / func_equiv, func_equiv


def kpis_gatilho_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr, quadrante, hoje=None,
                              historico_anterior=None):
    """Boletim de Coordenador: 1 linha agregada por supervisor (resumo da
    equipe de executivos dele + se ele bateu o próprio gatilho), mais o
    gatilho do próprio coordenador (produtividade M0/M1+M2, só existe no
    Presencial — calculo.monta_equipe_coordenador já garante isso)."""
    hoje = hoje or pd.Timestamp.now().normalize()
    coord_nome = coord_row['NomeUsuario']
    projeto_equipe = 'Presencial'

    prod_vigente = calculo._prod_mes_vigente(prod)
    p_val = prod_vigente[prod_vigente['Status'].isin(calculo.STATUS_VALIDOS)]
    ano_vigente, mes_vigente = calculo.detecta_mes_ano(prod)
    incremento_previsto = _incremento_previsto_conta(prod_vigente, ano_vigente, mes_vigente)

    meta_conta_sup, meta_cred_sup = GATILHO_SUPERVISOR['Presencial']

    linhas_agregadas = []
    linhas_todas = []
    for sup_row, equipe_sup in equipes_por_sup:
        # mesma regra do Supervisor: produção pessoal do supervisor (se ele
        # vende) não conta como linha de executivo.
        if 'origem' in equipe_sup.columns:
            equipe_sup = equipe_sup[equipe_sup['origem'] != 'auto_producao']
        linhas_sup = _avalia_executivos(_equipe_ativa(equipe_sup), p_val, quadrante,
                                         incremento_previsto, projeto_equipe, hoje, historico_anterior)
        # nome do supervisor anexado em cada linha — só usado pro snapshot do
        # histórico (ver interface.py), que precisa saber de quem é cada
        # executivo pra montar a coluna 'supervisor' do CSV.
        for r in linhas_sup:
            r['supervisor'] = sup_row['NomeUsuario']
        linhas_todas.extend(linhas_sup)

        resumo_status_sup, resumo_classificacao_sup = _resume_linhas(linhas_sup)
        evolucao_equipe_sup = _conta_evolucao(linhas_sup)
        # o gatilho do PRÓPRIO supervisor é a soma bruta da equipe toda (ver
        # _bruto_equipe) — não a soma de linhas_sup, que já é só quem está
        # ativo/férias/experiência (a tabela de executivos, de propósito, não
        # lista quem já saiu).
        pontos_conta_sup, pontos_cred_sup = _bruto_equipe(equipe_sup, p_val)
        opp_conta_sup = sum(r['opp_conta'] for r in linhas_sup)
        opp_cred_sup = sum(r['opp_cred'] for r in linhas_sup)

        linhas_agregadas.append({
            'nome': sup_row['NomeUsuario'], 'ini': calculo._iniciais(sup_row['NomeUsuario']),
            'ativos': len(linhas_sup),
            'resumo_status': resumo_status_sup, 'resumo_classificacao': resumo_classificacao_sup,
            'evolucao_equipe': evolucao_equipe_sup,
            'pontos_conta': pontos_conta_sup, 'meta_conta': meta_conta_sup, 'opp_conta': opp_conta_sup,
            'pontos_cred': pontos_cred_sup, 'meta_cred': meta_cred_sup, 'opp_cred': opp_cred_sup,
            'bateu_proprio': pontos_conta_sup >= meta_conta_sup and pontos_cred_sup >= meta_cred_sup,
        })

    linhas_agregadas.sort(key=lambda r: (not r['bateu_proprio'], -r['pontos_conta']))

    total_executivos = len(linhas_todas)
    bateram_executivos = sum(1 for r in linhas_todas if r['status'] == 'Atingiu')
    pct_executivos = round(bateram_executivos / total_executivos * 100) if total_executivos else 0

    total_supervisores = len(linhas_agregadas)
    bateram_supervisores = sum(1 for r in linhas_agregadas if r['bateu_proprio'])
    pct_supervisores = round(bateram_supervisores / total_supervisores * 100) if total_supervisores else 0

    resumo_status, resumo_classificacao = _resume_linhas(linhas_todas)
    # a linha "Total dos Supervisores" da tabela tem que bater com a soma das
    # linhas mostradas — que agora são brutas por supervisor (ver acima), não
    # a soma de linhas_todas (só executivos ativos, que ficaria menor e
    # destoando das linhas).
    tabela_pontos_conta = sum(r['pontos_conta'] for r in linhas_agregadas)
    tabela_pontos_cred = sum(r['pontos_cred'] for r in linhas_agregadas)
    tabela_opp_conta = sum(r['opp_conta'] for r in linhas_todas)
    tabela_opp_cred = sum(r['opp_cred'] for r in linhas_todas)

    # já o card "Pontuação M0/M1" do banner tem que ser o total real: soma
    # bruta de equipe_total, que inclui os grupos_sem_supervisor (produção sob
    # este coordenador sem supervisor identificável) — esses não aparecem em
    # nenhuma linha da tabela (não há supervisor pra somar neles), mas ainda
    # são pontos de verdade produzidos sob o coordenador e têm que contar no
    # total. Por isso pontuacao != tabela_pontos aqui (mesmo motivo do banner
    # ser diferente da tabela no nível Supervisor).
    total_pontos_conta, total_pontos_cred = _bruto_equipe(equipe_total, p_val)

    # gatilho do próprio coordenador — produtividade M0/M1+M2, a oportunidade
    # (em pontos absolutos) é convertida pra essa mesma unidade de taxa
    # dividindo pelo func_equiv, senão as duas grandezas não seriam somáveis.
    produtividade_conta, produtividade_cred, func_equiv = _produtividade_equipe(
        equipe_total, p_val, ano_vigente, mes_vigente)
    meta_conta_coord, meta_cred_coord = GATILHO_COORDENADOR_PRESENCIAL
    gatilho_proprio = {
        'papel': 'Coordenador',
        'pontos_conta': produtividade_conta, 'meta_conta': meta_conta_coord,
        'opp_conta': tabela_opp_conta / func_equiv,
        'pontos_cred': produtividade_cred, 'meta_cred': meta_cred_coord,
        'opp_cred': tabela_opp_cred / func_equiv,
        'bateu': produtividade_conta >= meta_conta_coord and produtividade_cred >= meta_cred_coord,
    }

    return {
        'titular': {
            'nivel': 'coordenador', 'nome': coord_nome, 'projeto': projeto_equipe,
            'coordenador': None,
        },
        'gatilho': {'bateram': bateram_executivos, 'total': total_executivos, 'pct': pct_executivos},
        'gatilho_supervisores': {'bateram': bateram_supervisores, 'total': total_supervisores, 'pct': pct_supervisores},
        'gatilho_proprio': gatilho_proprio,
        'regua': calculo.REGUA_PRESENCIAL,
        'pontuacao': {
            'conta': total_pontos_conta, 'cred': total_pontos_cred,
            'total': total_pontos_conta + total_pontos_cred,
        },
        'tabela_totais': {
            'conta': tabela_pontos_conta, 'cred': tabela_pontos_cred,
            'total': tabela_pontos_conta + tabela_pontos_cred,
        },
        'resumo_classificacao': resumo_classificacao,
        'resumo_status': resumo_status,
        'tabela': linhas_agregadas,
        'linhas_todas': linhas_todas,
    }


def _tally_por_subgrupo(equipe, p_val, chave_coluna, meta_conta, meta_cred):
    """Agrupa `equipe` pela coluna `chave_coluna` (ex.: Matricula_Supervisor)
    e conta quantos subgrupos bateram (meta_conta, meta_cred) somando pontos
    brutos M0/M1 — usado só pro tally de supervisores dentro do bloco
    Presencial da Empresa, que recebe a equipe já consolidada por coordenador
    (ao contrário do Coordenador, que recebe equipes_por_sup prontos por
    supervisor). Exclui produção pessoal do supervisor (auto_producao) e
    quem não tem `chave_coluna` preenchida (órfãos sem supervisor
    identificável) — não representam um supervisor real pra esse tally."""
    if 'origem' in equipe.columns:
        equipe = equipe[equipe['origem'] != 'auto_producao']
    equipe = equipe.dropna(subset=[chave_coluna])
    bateram, total = 0, 0
    for _, grupo in equipe.groupby(chave_coluna):
        pontos_conta, pontos_cred = _bruto_equipe(grupo, p_val)
        total += 1
        if pontos_conta >= meta_conta and pontos_cred >= meta_cred:
            bateram += 1
    return bateram, total


def kpis_gatilho_empresa(nome_bloco, projeto, grupos, prod, usr, quadrante, hoje=None, historico_anterior=None):
    """Boletim de Empresa: 1 linha agregada por coordenador (bloco Presencial)
    ou por supervisor (bloco Remoto — não existe camada de coordenador nesse
    projeto). `grupos` é a mesma lista (nome, status, equipe_df) que
    interface.py já monta hoje pro Completo/Comparativo, sem mudança."""
    hoje = hoje or pd.Timestamp.now().normalize()

    prod_vigente = calculo._prod_mes_vigente(prod)
    p_val = prod_vigente[prod_vigente['Status'].isin(calculo.STATUS_VALIDOS)]
    ano_vigente, mes_vigente = calculo.detecta_mes_ano(prod)
    incremento_previsto = _incremento_previsto_conta(prod_vigente, ano_vigente, mes_vigente)

    linhas_agregadas = []
    linhas_todas = []
    bateram_sup_total, total_sup_total = 0, 0
    total_bruto_conta, total_bruto_cred = 0.0, 0.0
    for nome, _status, equipe in grupos:
        # produção pessoal de um supervisor dentro do grupo (auto_producao,
        # ver monta_equipe_supervisor) não é um executivo de verdade — mesma
        # exclusão já feita em kpis_gatilho_supervisor/_coordenador antes de
        # avaliar a lista de executivos, senão o próprio supervisor aparece
        # como uma linha extra (normalmente "Zerado de Pontos") só na aba
        # Geral, inflando o total e descasando das abas por supervisor.
        equipe_exec = equipe[equipe['origem'] != 'auto_producao'] if 'origem' in equipe.columns else equipe
        linhas_grp = _avalia_executivos(_equipe_ativa(equipe_exec), p_val, quadrante,
                                         incremento_previsto, projeto, hoje, historico_anterior)
        # ver comentário equivalente em kpis_gatilho_coordenador — só pro
        # snapshot do histórico. No bloco Presencial `nome` é o coordenador
        # (a linha agrega vários supervisores dele), não o supervisor direto
        # de cada executivo; aceitável porque essa coluna é só informativa,
        # a comparação de Evolução usa a matrícula, não este campo.
        for r in linhas_grp:
            r['supervisor'] = nome
        linhas_todas.extend(linhas_grp)

        resumo_status_grp, resumo_classificacao_grp = _resume_linhas(linhas_grp)
        evolucao_equipe_grp = _conta_evolucao(linhas_grp)
        # gatilho do próprio grupo (coordenador ou supervisor Remoto) é
        # sempre bruto — toda a equipe do grupo, não só quem está ativo na
        # tabela de executivos (ver _bruto_equipe / kpis_gatilho_coordenador).
        opp_conta_grp = sum(r['opp_conta'] for r in linhas_grp)
        opp_cred_grp = sum(r['opp_cred'] for r in linhas_grp)

        # total absoluto de pontos do grupo (M0/M1, bruto) — independente da
        # unidade usada na linha (produtividade no Presencial, soma absoluta
        # no Remoto): alimenta o card "Pontuação M0/M1", que tem que ser
        # sempre pontos reais, nunca uma taxa.
        bruto_conta_grp, bruto_cred_grp = _bruto_equipe(equipe, p_val)
        total_bruto_conta += bruto_conta_grp
        total_bruto_cred += bruto_cred_grp

        if projeto == 'Presencial':
            # linha = coordenador: meta própria é produtividade (M0/M1+M2) —
            # oportunidade convertida pra taxa (ver kpis_gatilho_coordenador).
            produtividade_conta, produtividade_cred, func_equiv = _produtividade_equipe(
                equipe, p_val, ano_vigente, mes_vigente)
            meta_conta_grp, meta_cred_grp = GATILHO_COORDENADOR_PRESENCIAL
            pontos_proprios_conta, pontos_proprios_cred = produtividade_conta, produtividade_cred
            opp_proprios_conta, opp_proprios_cred = opp_conta_grp / func_equiv, opp_cred_grp / func_equiv
            # tally de supervisores: cada coordenador tem N supervisores
            # embaixo — não tem uma lista pronta aqui (ao contrário do
            # Coordenador, que recebe equipes_por_sup), então agrupa a
            # equipe consolidada do coordenador por Matricula_Supervisor.
            meta_conta_sup, meta_cred_sup = GATILHO_SUPERVISOR['Presencial']
            b_sup, t_sup = _tally_por_subgrupo(equipe, p_val, 'Matricula_Supervisor', meta_conta_sup, meta_cred_sup)
            bateram_sup_total += b_sup
            total_sup_total += t_sup
        else:
            # linha = supervisor Remoto: sem tier própria, reaproveita a do
            # Supervisor (300/120, absoluto, M0/M1) — mesma unidade da soma.
            equipe_sem_auto = equipe[equipe['origem'] != 'auto_producao'] if 'origem' in equipe.columns else equipe
            pontos_proprios_conta, pontos_proprios_cred = _bruto_equipe(equipe_sem_auto, p_val)
            meta_conta_grp, meta_cred_grp = GATILHO_SUPERVISOR['Remoto']
            opp_proprios_conta, opp_proprios_cred = opp_conta_grp, opp_cred_grp

        linhas_agregadas.append({
            'nome': nome, 'ini': calculo._iniciais(nome), 'ativos': len(linhas_grp),
            'resumo_status': resumo_status_grp, 'resumo_classificacao': resumo_classificacao_grp,
            'evolucao_equipe': evolucao_equipe_grp,
            'pontos_conta': pontos_proprios_conta, 'meta_conta': meta_conta_grp, 'opp_conta': opp_proprios_conta,
            'pontos_cred': pontos_proprios_cred, 'meta_cred': meta_cred_grp, 'opp_cred': opp_proprios_cred,
            'bateu_proprio': pontos_proprios_conta >= meta_conta_grp and pontos_proprios_cred >= meta_cred_grp,
        })

    linhas_agregadas.sort(key=lambda r: (not r['bateu_proprio'], -r['pontos_conta']))

    total_de_baixo = len(linhas_agregadas)
    bateram_de_baixo = sum(1 for r in linhas_agregadas if r['bateu_proprio'])
    pct_de_baixo = round(bateram_de_baixo / total_de_baixo * 100) if total_de_baixo else 0

    total_executivos = len(linhas_todas)
    bateram_executivos = sum(1 for r in linhas_todas if r['status'] == 'Atingiu')
    pct_executivos = round(bateram_executivos / total_executivos * 100) if total_executivos else 0

    resumo_status, resumo_classificacao = _resume_linhas(linhas_todas)
    # total do banner/"Total da tabela" = sempre pontos absolutos brutos
    # (total_bruto_conta/cred, calculado acima por grupo) — NÃO a soma das
    # linhas mostradas, porque no bloco Presencial a linha guarda produtividade
    # (uma taxa), não pontos, e somar taxas não dá um total de pontos válido.
    tabela_pontos_conta = total_bruto_conta
    tabela_pontos_cred = total_bruto_cred

    if projeto == 'Presencial':
        # bloco Presencial: linha de baixo = coordenadores; supervisores é um
        # tally extra (agrupado por Matricula_Supervisor, ver acima).
        gatilho_coordenadores = {'bateram': bateram_de_baixo, 'total': total_de_baixo, 'pct': pct_de_baixo}
        pct_sup = round(bateram_sup_total / total_sup_total * 100) if total_sup_total else 0
        gatilho_supervisores = {'bateram': bateram_sup_total, 'total': total_sup_total, 'pct': pct_sup}
    else:
        # bloco Remoto: não existe coordenador — a linha de baixo já É supervisor.
        gatilho_coordenadores = None
        gatilho_supervisores = {'bateram': bateram_de_baixo, 'total': total_de_baixo, 'pct': pct_de_baixo}

    return {
        'titular': {
            'nivel': 'empresa', 'nome': f'Almeida Kruger · {nome_bloco}', 'projeto': projeto,
            'coordenador': None,
        },
        'gatilho': {'bateram': bateram_executivos, 'total': total_executivos, 'pct': pct_executivos},
        'gatilho_supervisores': gatilho_supervisores,
        'gatilho_coordenadores': gatilho_coordenadores,
        'regua': calculo.REGUA_PRESENCIAL if projeto == 'Presencial' else calculo.REGUA_REMOTO,
        'pontuacao': {
            'conta': tabela_pontos_conta, 'cred': tabela_pontos_cred,
            'total': tabela_pontos_conta + tabela_pontos_cred,
        },
        'tabela_totais': {
            'conta': tabela_pontos_conta, 'cred': tabela_pontos_cred,
            'total': tabela_pontos_conta + tabela_pontos_cred,
        },
        'resumo_classificacao': resumo_classificacao,
        'resumo_status': resumo_status,
        'tabela': linhas_agregadas,
        'linhas_todas': linhas_todas,
    }
