"""Módulo de cálculo de KPIs - boletim mensal AK."""
import pandas as pd
import re
import zipfile
import os
import glob
import shutil
import warnings
from datetime import date, timedelta
warnings.filterwarnings('ignore')

# ─── Feriados nacionais brasileiros ──────────────────────
def _pascoa(ano):
    """Algoritmo de Meeus/Jones/Butcher para Páscoa."""
    a = ano % 19
    b, c = divmod(ano, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return date(ano, mes, dia + 1)

def feriados_nacionais(ano):
    """Retorna set de datas dos feriados nacionais brasileiros do ano.

    Régua única com o Comparativo (comparativo_core.py, holidays.Brazil) —
    decisão de 2026-10-29: só feriados nacionais OFICIAIS. Carnaval e Corpus
    Christi são ponto facultativo, não feriado nacional, e saíram da lista;
    antes eles faziam fev/jun terem menos dias úteis aqui do que no
    Comparativo. Sexta-feira Santa continua (é feriado nacional)."""
    p = _pascoa(ano)
    moveis = {
        p - timedelta(days=2),   # Sexta-feira Santa
        p,                       # Páscoa
    }
    fixos = {
        date(ano, 1, 1),   # Confraternização Universal
        date(ano, 4, 21),  # Tiradentes
        date(ano, 5, 1),   # Dia do Trabalho
        date(ano, 9, 7),   # Independência
        date(ano, 10, 12), # Nossa Senhora Aparecida
        date(ano, 11, 2),  # Finados
        date(ano, 11, 15), # Proclamação da República
        date(ano, 11, 20), # Consciência Negra
        date(ano, 12, 25), # Natal
    }
    return moveis | fixos

def dias_uteis_ate_ontem(ano, mes):
    """Conta dias úteis (seg-sex, sem feriados nacionais) do dia 1 até ontem.
    Se ontem for de um mês anterior, retorna o total de dias úteis do mês inteiro."""
    ontem = date.today() - timedelta(days=1)
    primeiro_dia = date(ano, mes, 1)
    # Se o mês analisado já passou, pega o mês inteiro
    if ontem.year > ano or (ontem.year == ano and ontem.month > mes):
        import calendar
        ultimo_dia = date(ano, mes, calendar.monthrange(ano, mes)[1])
    elif ontem.year == ano and ontem.month == mes:
        ultimo_dia = ontem
    else:
        # mês futuro — nenhum dia útil
        return 0
    feriados = feriados_nacionais(ano)
    dias = 0
    d = primeiro_dia
    while d <= ultimo_dia:
        if d.weekday() < 5 and d not in feriados:  # seg=0 ... sex=4
            dias += 1
        d += timedelta(days=1)
    return dias


def conta_dias_uteis_ate(ano, mes, dia_final):
    """Conta dias úteis (seg-sex, sem feriados nacionais) do dia 1 até
    `dia_final` (date, inclusive) dentro de (ano, mes) — mesma régua de
    `dias_uteis_ate_ontem`, mas com o fim da janela escolhido por quem
    chama (ex.: o fim da janela do Comparativo — ver calculo_resumo.py)."""
    primeiro_dia = date(ano, mes, 1)
    if dia_final < primeiro_dia:
        return 0
    feriados = feriados_nacionais(ano)
    dias = 0
    d = primeiro_dia
    while d <= dia_final:
        if d.weekday() < 5 and d not in feriados:
            dias += 1
        d += timedelta(days=1)
    return dias


def enesimo_dia_util(ano, mes, n):
    """Data do n-ésimo dia útil de (ano, mes), contando a partir do dia 1 —
    usado pra achar, no mês anterior, a data que corresponde à mesma
    quantidade de dias úteis já decorridos no mês corrente (o "fim" da
    janela de comparação naquele mês). Se `n` for maior que os dias úteis
    que o mês tem (mês anterior mais curto que o corrente), trava no
    último dia útil do mês em vez de estourar pro mês seguinte — o mesmo
    espírito do fallback de `dias_uteis_ate_ontem` pra mês já encerrado."""
    if n <= 0:
        raise ValueError("n precisa ser >= 1")
    feriados = feriados_nacionais(ano)
    d = date(ano, mes, 1)
    contados = 0
    ultimo_dia_util = d
    while d.month == mes:
        if d.weekday() < 5 and d not in feriados:
            contados += 1
            ultimo_dia_util = d
            if contados == n:
                return d
        d += timedelta(days=1)
    return ultimo_dia_util


# ─── Constantes ───────────────────────────────────────────
SUBST_CONTA_ABERTA = [
    'PENDENTE ATIVAÇÃO DA CONTA PJ',
    'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)',
    'CONTA ATIVA',
]

# Regra de "conta aberta" pro Portal AK (planilha de Produção) — não é a
# mesma regra de `SUBST_CONTA_ABERTA` acima (que não inclui "CONTA ABERTA
# DERIVADA"). Usada pelo boletim Comparativo/Resumo, nas tabelas que
# comparam mês atual x mesmo período do mês passado.
#
# IMPORTANTE — defasagem Portal AK x FVE: as indicações (FVE) são em tempo
# real, direto do parceiro Santander. Já o status da conta no nosso Portal AK
# (a planilha de Produção, usada aqui) leva de 2 a 3 dias pra refletir a
# abertura real — então "hoje" sempre vai parecer com menos contas abertas
# no Portal do que no FVE. Por isso quem usa essa regra pede uma data de
# corte própria (a data até a qual as contas abertas do Portal já estão
# atualizadas), em vez de comparar direto com "hoje".
#
# Sobre o Status (DIGITADO, VALIDADO e REPESCAGEM contam — não é bug):
# quem decide de QUAL MÊS é a conta é sempre a `DataAberturaConta`, nunca o
# Status. DIGITADO é o que foi aberto no mês vigente; VALIDADO é conta de
# mês anterior cuja análise já encerrou; REPESCAGEM é conta aberta no mês
# anterior que ainda está sendo reavaliada agora (pode estar pendente de
# ativação) — ela é fisicamente do mês passado (a `DataAberturaConta` prova
# isso), só que o snapshot da Produção ainda não fechou a análise dela.
# Sem REPESCAGEM aqui, a coluna do mês passado ficaria artificialmente
# zerada, já que boa parte do que abriu mês passado só aparece assim.
STATUS_ABERTURA_PORTAL = ('DIGITADO', 'VALIDADO', 'REPESCAGEM')
SUBST_CONTA_ABERTA_PORTAL = (
    'PENDENTE ATIVAÇÃO DA CONTA PJ',
    'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)',
    'CONTA ATIVA',
    'CONTA ABERTA DERIVADA',
)
SUBST_CONTA_PEND = [
    'PENDENTE ATIVAÇÃO DA CONTA PJ',
    'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)',
]
SUBST_CONTA_ATIVA = ['CONTA ATIVA']

SUBST_CRED_TODOS = [
    'PENDENTE INSTALAÇÃO MAQUINA GETNET',
    'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO',
    'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO (JA HOUVE MOVIMENTAÇÃO)',
    'CREDENCIAMENTO GETNET ATIVO',
]
SUBST_CRED_PEND = [
    'PENDENTE INSTALAÇÃO MAQUINA GETNET',
    'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO',
    'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO (JA HOUVE MOVIMENTAÇÃO)',
]
SUBST_CRED_ATIVO = ['CREDENCIAMENTO GETNET ATIVO']

STATUS_VALIDOS = ['DIGITADO', 'REPESCAGEM']

# ─── Presencial/Remoto por coordenador ─────────────────────
COORDENADORES_REMOTO = {'MARIANA KRUGER', 'MARIANA FREIRE KRUGER'}


def determina_projeto(nome_coordenador):
    """Presencial/Remoto a partir do nome do coordenador — Remoto só quando
    o coordenador é a Mariana; todo o resto é Presencial. Fonte única da
    classificação em todos os boletins — substitui o antigo critério por
    maioria de `Tipo_Consultor` da Produção, que vinha inconsistente e
    misturava supervisores presenciais no bloco Remoto."""
    if pd.isna(nome_coordenador):
        return 'Presencial'
    return 'Remoto' if str(nome_coordenador).strip().upper() in COORDENADORES_REMOTO else 'Presencial'

REGUA_PRESENCIAL = [('1º mês', 'recém-admitido', 12, 4),
                    ('2º e 3º mês', 'em adaptação', 14, 8),
                    ('4º mês em diante', 'maduro', 16, 12)]
REGUA_REMOTO = [('1º mês', 'recém-admitido', 12, 4),
                ('2º e 3º mês', 'em adaptação', 16, 6),
                ('4º mês em diante', 'maduro', 20, 8)]

# ─── Status FVE → bucket DAX ──────────────────────────────
def classifica_status_fve(s):
    if pd.isna(s) or str(s).strip() == '':
        return 'DESCONSIDERAR'
    su = str(s).strip().upper()
    if su == 'CONTA ABERTA':
        return 'CONTA_ABERTA'
    if su in ('CONTA DERIVADA', 'CONTA NEGADA', 'NEGADA', 'DIRECIONADA PARA A AGENCIA'):
        return 'DERIVADA_NEGADA'
    if su in ('CONTA DEVOLVIDA', 'DEVOLUCAO', 'ETAPA CLIENTE'):
        return 'RESP_AK'
    if su in ('AGUARDANDO LIBERACAO', 'EM ANALISE'):
        return 'RESP_BANCO'
    return 'EM_ABERTURA_WEB'

# ─── Fix XLSX corrompido ──────────────────────────────────
def fix_xlsx_styles(src_path, dst_dir='/tmp'):
    """Corrige styles.xml com aRGB inválido (caso da Producao)."""
    dst = os.path.join(dst_dir, os.path.basename(src_path).replace('.xlsx', '_fixed.xlsx'))
    if os.path.exists(dst):
        os.remove(dst)
    tmp = '/tmp/xlsx_extract'
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    with zipfile.ZipFile(src_path) as z:
        z.extractall(tmp)
    sty = os.path.join(tmp, 'xl', 'styles.xml')
    if os.path.exists(sty):
        with open(sty, 'r', encoding='utf-8') as f:
            content = f.read()
        content = re.sub(r'rgb="([0-9A-Fa-f]{1,7})"', r'rgb="FF000000"', content)
        with open(sty, 'w', encoding='utf-8') as f:
            f.write(content)
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for root, dirs, files in os.walk(tmp):
            for file in files:
                fp = os.path.join(root, file)
                arc = os.path.relpath(fp, tmp)
                zout.write(fp, arc)
    return dst

def _norm_matricula(serie):
    """Normaliza matrícula/CPF para string, removendo o sufixo '.0' que o
    Excel injeta quando a coluna tem células vazias e vira float."""
    s = serie.astype(str).str.strip()
    return s.str.replace(r'\.0$', '', regex=True)


# ─── Localiza arquivos na pasta (por padrão de nome, não nome exato) ──
def localiza_arquivos(pasta):
    """Encontra Producao (.xlsx), a SUBPASTA de snapshots de Usuários e os
    dois FVE (.csv) dentro de `pasta`."""
    def achar(padroes, esperado=1):
        candidatos = []
        for pad in padroes:
            candidatos.extend(glob.glob(os.path.join(pasta, pad)))
        candidatos = sorted(set(candidatos))
        if len(candidatos) < esperado:
            raise FileNotFoundError(
                f"Não encontrei {esperado} arquivo(s) para os padrões {padroes} em {pasta}. "
                f"Encontrados: {candidatos}"
            )
        return candidatos

    def achar_fve(tag):
        """Localiza o CSV do FVE identificando-o pela tag (AK/JGK) no nome —
        não pela ordem alfabética, pra não trocar os dados dos dois times
        se o nome dos arquivos mudar."""
        padroes = [f'*FVE*{tag}*.csv', f'*fve*{tag.lower()}*.csv']
        candidatos = []
        for pad in padroes:
            candidatos.extend(glob.glob(os.path.join(pasta, pad)))
        candidatos = sorted(set(candidatos))
        if len(candidatos) != 1:
            raise FileNotFoundError(
                f"Esperava exatamente 1 arquivo FVE {tag} (padrão *FVE*{tag}*.csv) em {pasta}, "
                f"encontrei {len(candidatos)}: {candidatos}"
            )
        return candidatos[0]

    prod = achar(['*roduc*.xlsx', '*roduç*.xlsx'], esperado=1)[0]
    fve_ak = achar_fve('AK')
    fve_jgk = achar_fve('JGK')
    return prod, pasta_usuarios(pasta), fve_ak, fve_jgk


def pasta_usuarios(pasta):
    """Acha a subpasta de snapshots mensais de Usuários dentro de `pasta`
    (hoje se chama "Usuarios") — comparação case-insensitive, não pelo nome
    exato, pra não quebrar se a capitalização mudar."""
    candidatos = [d for d in glob.glob(os.path.join(pasta, '*'))
                  if os.path.isdir(d) and os.path.basename(d).lower() == 'usuarios']
    if len(candidatos) != 1:
        raise FileNotFoundError(
            f"Esperava exatamente 1 subpasta 'Usuarios' em {pasta}, encontrei {len(candidatos)}: {candidatos}"
        )
    return candidatos[0]


def carrega_usuarios_historico(pasta_usr):
    """Empilha TODOS os snapshots mensais de Usuários de `pasta_usr` (um
    .xlsx por mês, cada um com uma coluna DataRef igual em toda a planilha —
    a data de referência daquele snapshot) e devolve o combinado, já
    normalizado (Matricula, Matricula_Supervisor, CPF_str) e ordenado por
    DataRef do mais recente pro mais antigo.

    Não decide "atual" vs "anterior" pelo NOME do arquivo — só pela própria
    coluna DataRef (o nome virar Usuarios_Setembro.xlsx no mês que vem não
    quebra nada). Cada arquivo precisa ter DataRef preenchido com um único
    valor, e dois arquivos não podem ter o mesmo DataRef (senão não dá pra
    saber qual é mais recente) — falha alto nos dois casos em vez de deixar
    a ordenação decidir por acaso."""
    arquivos = sorted(glob.glob(os.path.join(pasta_usr, '*.xlsx')))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo de Usuários (.xlsx) encontrado em {pasta_usr}.")

    partes = []
    datas_vistas = {}
    for caminho in arquivos:
        u = pd.read_excel(caminho)
        nome = os.path.basename(caminho)
        if 'DataRef' not in u.columns:
            raise ValueError(f"{nome} não tem a coluna DataRef.")
        datas = u['DataRef'].dropna().unique()
        if len(datas) != 1:
            raise ValueError(
                f"{nome} precisa ter exatamente 1 valor de DataRef (preenchido em toda a "
                f"planilha), encontrei {len(datas)}: {list(datas)}."
            )
        dt = pd.Timestamp(datas[0])
        if dt in datas_vistas:
            raise ValueError(
                f"{nome} e {datas_vistas[dt]} têm o mesmo DataRef ({dt.date()}) — não dá pra "
                "saber qual é mais recente. Corrija um dos dois."
            )
        datas_vistas[dt] = nome
        partes.append(u)

    hist = pd.concat(partes, ignore_index=True)
    hist['Matricula'] = _norm_matricula(hist['Matricula'])
    if 'Matricula_Supervisor' in hist.columns:
        hist['Matricula_Supervisor'] = _norm_matricula(hist['Matricula_Supervisor'])
    hist['CPF_str'] = _norm_matricula(hist['CPF'])
    return hist.sort_values('DataRef', ascending=False, kind='stable')


def carrega_usuarios_anterior(pasta):
    """Devolve, pra cascata do Resumo/Comparativo, 1 linha por matrícula que
    NÃO está no snapshot mais recente (o "Atual") — a aparição mais recente
    dela entre os snapshots mais antigos. Recupera quem já foi desligado e
    saiu por completo do snapshot atual, mas ainda tinha equipe/produção num
    mês anterior — não necessariamente o mês imediatamente anterior, pode
    ter sumido há 2, 3, 4 meses; generaliza a cascata de 2 níveis pra N
    snapshots empilhados em `pasta/Usuarios/`.

    `pasta` é a pasta de dados (mesma recebida por `localiza_arquivos`), não
    a subpasta de Usuários diretamente. Devolve None se só existir o
    snapshot atual (cascata não é obrigatória pros outros boletins, que nem
    chamam esta função)."""
    hist = carrega_usuarios_historico(pasta_usuarios(pasta))
    data_atual = hist['DataRef'].max()
    anteriores = hist[hist['DataRef'] < data_atual]
    if len(anteriores) == 0:
        return None
    return anteriores.drop_duplicates(subset='Matricula', keep='first')


# ─── Carrega dados ────────────────────────────────────────
def carrega(pasta):
    prod_path, pasta_usr, fve_ak_path, fve_jgk_path = localiza_arquivos(pasta)

    # Producao com fix
    prod_fixed = fix_xlsx_styles(prod_path)
    prod = pd.read_excel(prod_fixed)
    hist = carrega_usuarios_historico(pasta_usr)
    usr = hist[hist['DataRef'] == hist['DataRef'].max()].reset_index(drop=True)
    fve_ak = pd.read_csv(fve_ak_path, sep=';', encoding='utf-8')
    fve_jgk = pd.read_csv(fve_jgk_path, sep=';', encoding='utf-8')

    # normaliza matrícula da Producao para string (remove sufixo .0 que o
    # Excel injeta quando a coluna tem células vazias e vira float) — usr já
    # vem normalizado (Matricula/Matricula_Supervisor/CPF_str) de
    # carrega_usuarios_historico.
    prod['Matricula'] = _norm_matricula(prod['Matricula'])

    # normaliza CPF do FVE para string
    fve_ak['CPF_str'] = _norm_matricula(fve_ak['CPF PROMOTOR'])
    fve_jgk['CPF_str'] = _norm_matricula(fve_jgk['CPF PROMOTOR'])

    # DATA INDICACAO / DATA ULTIMA ATUALIZACAO → datetime
    for f in (fve_ak, fve_jgk):
        f['DATA INDICACAO'] = pd.to_datetime(f['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce')
        f['DATA ULTIMA ATUALIZACAO'] = pd.to_datetime(f['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y', errors='coerce')
        f['bucket'] = f['STATUS'].apply(classifica_status_fve)

    return prod, usr, fve_ak, fve_jgk


# ─── Correções de qualidade do FVE (Zerados, Comparativo, Pontos, Produção) ─
_CACHE_CORRIGE_FVE = {'chave': None, 'valor': None}


def corrige_fve(fve_ak, fve_jgk, prod, usr, ano_ref, mes_ref):
    """Aplica duas correções de qualidade de dados do FVE e devolve cópias
    corrigidas de (fve_ak, fve_jgk). Não mexe no Completo/Gatilho, que
    continuam lendo o FVE cru vindo de `carrega()`.

    Uma geração de boletim (supervisor/coordenador/empresa) chama esta
    função várias vezes seguidas com exatamente os mesmos `fve_ak, fve_jgk,
    prod, usr, ano_ref, mes_ref` (mesmo objeto, mesmo mês) — por exemplo,
    montar 1 boletim de coordenador recalculava a correção 1x pro
    agregado e mais 1x por supervisor da equipe. Como a função é pura
    (mesma entrada sempre gera a mesma saída), cacheia-se só a última
    chamada: se a chave bater, devolve cópias do resultado já calculado em
    vez de reprocessar o FVE inteiro contra a Produção/Usuarios de novo."""
    chave = (id(fve_ak), id(fve_jgk), id(prod), id(usr), ano_ref, mes_ref)
    if _CACHE_CORRIGE_FVE['chave'] == chave:
        cache_ak, cache_jgk = _CACHE_CORRIGE_FVE['valor']
        return cache_ak.copy(), cache_jgk.copy()

    fve_ak = _corrige_fve_supervisor(fve_ak, prod, usr)
    fve_jgk = _corrige_fve_supervisor(fve_jgk, prod, usr)
    fve_ak = _corrige_data_indicacao_defasada(fve_ak, ano_ref, mes_ref)
    fve_jgk = _corrige_data_indicacao_defasada(fve_jgk, ano_ref, mes_ref)

    _CACHE_CORRIGE_FVE['chave'] = chave
    _CACHE_CORRIGE_FVE['valor'] = (fve_ak, fve_jgk)
    return fve_ak.copy(), fve_jgk.copy()


def _corrige_fve_supervisor(fve, prod, usr):
    """É comum o supervisor lançar a indicação no FVE porque o consultor não
    conseguiu — nesse caso o CPF do FVE é o do supervisor, não o do
    consultor real. Corrige buscando o CNPJ da indicação na Produção
    (Produto == CONTA_CORRENTE_PJ): se achar, reatribui ao CPF do consultor
    responsável por aquele CNPJ; se não achar, mantém como está (a
    indicação continua contando pro supervisor)."""
    cpfs_supervisor = set(usr.loc[usr['Cargo'].astype(str).str.upper() == 'SUPERVISOR', 'CPF_str'])
    if not cpfs_supervisor:
        return fve
    fve = fve.copy()
    mask_sup = fve['CPF_str'].isin(cpfs_supervisor)
    if not mask_sup.any():
        return fve

    prod_conta = prod[prod['Produto'] == 'CONTA_CORRENTE_PJ'].sort_values('DataBase')
    cnpj_para_matricula = prod_conta.drop_duplicates(subset='Cnpj', keep='last').set_index('Cnpj')['Matricula']
    matricula_para_cpf = usr.drop_duplicates(subset='Matricula').set_index('Matricula')['CPF_str']

    novo_cpf = fve.loc[mask_sup, 'CNPJ EMPRESA'].map(cnpj_para_matricula).map(matricula_para_cpf)
    fve.loc[mask_sup, 'CPF_str'] = novo_cpf.combine_first(fve.loc[mask_sup, 'CPF_str'])
    return fve


def _corrige_data_indicacao_defasada(fve, ano_ref, mes_ref):
    """Depois de certo tempo uma conta pode ser indicada de novo sem que a
    DATA INDICACAO seja atualizada (só a DATA ULTIMA ATUALIZACAO muda) — a
    reindicação real fica invisível no mês em que de fato aconteceu. Quando
    a ATUALIZACAO cai no mês de referência do boletim e já se passaram mais
    de 30 dias desde a INDICACAO original, a INDICACAO passa a valer a data
    da ATUALIZACAO (a indicação passa a contar no mês da reindicação)."""
    if 'DATA ULTIMA ATUALIZACAO' not in fve.columns:
        return fve
    fve = fve.copy()
    dias_desde_indicacao = (fve['DATA ULTIMA ATUALIZACAO'] - fve['DATA INDICACAO']).dt.days
    mask = (
        (fve['DATA ULTIMA ATUALIZACAO'].dt.year == ano_ref) &
        (fve['DATA ULTIMA ATUALIZACAO'].dt.month == mes_ref) &
        (dias_desde_indicacao > 30)
    )
    fve.loc[mask, 'DATA INDICACAO'] = fve.loc[mask, 'DATA ULTIMA ATUALIZACAO']
    return fve

# ─── Detecta mês/ano a partir da DataBase da Producao ────
def detecta_mes_ano(prod):
    """Retorna (ano, mes) do mês vigente = o mais recente presente na coluna
    DataBase (não o mais frequente — a planilha pode trazer o mês atual e o
    anterior juntos, e o vigente é sempre o mais recente dos dois, mesmo que
    tenha menos linhas que o anterior, ex.: início de mês)."""
    periodos = prod['DataBase'].dt.to_period('M').dropna()
    if len(periodos) == 0:
        raise ValueError("Não foi possível detectar mês/ano na coluna DataBase da Producao.")
    periodo = periodos.max()
    return periodo.year, periodo.month


def _prod_mes_vigente(prod):
    """Restringe a Producao ao mês vigente (o mais recente na DataBase) —
    usado sempre que a lógica for sobre o time/produção atual (equipe,
    cards, pontos). Comparativos com o mês anterior usam `prod` inteiro,
    sem passar por aqui, filtrando por outra coluna de data conforme o caso."""
    ano, mes = detecta_mes_ano(prod)
    return prod[prod['DataBase'].dt.to_period('M') == pd.Period(year=ano, month=mes, freq='M')]

# ─── Helpers de pessoa/linha, usados em qualquer nível de agregação ──
def status_pessoa(row):
    if pd.notna(row.get('DataDesligamento')):
        return 'DESLIGADO'
    elif pd.notna(row.get('Situacao')):
        return str(row['Situacao']).upper()
    return 'ATIVO'


def executivos_ativos(equipe):
    """Quantos executivos (cargo CONSULTOR) da equipe estão ativos no
    cadastro: sem `DataDesligamento` e sem `Situacao` (férias, afastamento,
    gestante etc.) — mesma régua do card "consultores ativos" (seção 3.4 do
    DOCUMENTACAO.md), só que sem contar o próprio supervisor (Lista C de
    `monta_equipe_supervisor`, cargo SUPERVISOR). Conta por matrícula, pra
    ninguém entrar duas vezes. Decisão do usuário, 2026-11-16."""
    if equipe is None or len(equipe) == 0:
        return 0
    mask = equipe['DataDesligamento'].isna() & equipe['Situacao'].isna()
    if 'Cargo' in equipe.columns:
        mask &= equipe['Cargo'].astype(str).str.upper() == 'CONSULTOR'
    return int(equipe.loc[mask, 'Matricula'].nunique())


def executivos_em_ferias(equipe):
    """Executivos (CONSULTOR, não desligados) com Situacao FÉRIAS — só pra
    explicar, no Pontos, a diferença entre "executivos ativos" e o total de
    linhas das faixas (que inclui férias)."""
    if equipe is None or len(equipe) == 0:
        return 0
    sit = equipe['Situacao'].fillna('').astype(str).str.strip().str.upper()
    mask = equipe['DataDesligamento'].isna() & sit.isin(['FERIAS', 'FÉRIAS'])
    if 'Cargo' in equipe.columns:
        mask &= equipe['Cargo'].astype(str).str.upper() == 'CONSULTOR'
    return int(equipe.loc[mask, 'Matricula'].nunique())


def _iniciais(nome):
    partes = nome.split()
    ini = (partes[0][0] + partes[-1][0]) if len(partes) > 1 else partes[0][:2]
    return ini.upper()


def _linha_grupo(nome, status, matriculas, cpfs, p_val, fve_eq):
    """Uma linha das tabelas detalhadas, para um grupo de matrículas — um
    consultor único (nível supervisor) ou o time inteiro de um supervisor/
    coordenador (nível coordenador/empresa, onde a linha é agregada)."""
    pc = p_val[p_val['Matricula'].isin(matriculas)]

    total_c = pc['Pontos'].sum()
    m01_c = pc[pc['Produto'].isin(['CONTA_CORRENTE_PJ', 'CREDENCIAMENTO'])]['Pontos'].sum()
    opp_c_conta = pc[pc['Produto'] == 'CONTA_CORRENTE_PJ']['OportunidadesDePontos'].sum()
    opp_c_cred = pc[pc['Produto'] == 'CREDENCIAMENTO']['OportunidadesDePontos'].sum()

    ind_c = len(fve_eq[fve_eq['CPF_str'].isin(cpfs)])
    ca_c = pc[(pc['Produto'] == 'CONTA_CORRENTE_PJ') & (pc['Substatus'].isin(SUBST_CONTA_ABERTA))]['Cnpj'].nunique()
    cp_c = pc[(pc['Produto'] == 'CONTA_CORRENTE_PJ') & (pc['Substatus'].isin(SUBST_CONTA_PEND))]['Cnpj'].nunique()
    cat_c = pc[(pc['Produto'] == 'CONTA_CORRENTE_PJ') & (pc['Substatus'].isin(SUBST_CONTA_ATIVA))]['Cnpj'].nunique()
    cr_c = pc[(pc['Produto'] == 'CREDENCIAMENTO') & (pc['Substatus'].isin(SUBST_CRED_TODOS))]['Cnpj'].nunique()
    cra_c = pc[(pc['Produto'] == 'CREDENCIAMENTO') & (pc['Substatus'].isin(SUBST_CRED_ATIVO))]['Cnpj'].nunique()

    ini = _iniciais(nome)
    linha_pts = {
        'nome': nome, 'ini': ini, 'status': status,
        'total': int(total_c), 'm01': int(m01_c),
        'opp_conta': int(opp_c_conta), 'opp_cred': int(opp_c_cred),
    }
    linha_qtd = {
        'nome': nome, 'ini': ini, 'status': status,
        'indic': ind_c, 'cabertas': ca_c, 'cpend': cp_c, 'cativas': cat_c,
        'cred': cr_c, 'cred_ativos': cra_c,
    }
    return linha_pts, linha_qtd


# ─── Monta a equipe de consultores de um supervisor (Usuarios + órfãos) ─
def monta_equipe_supervisor(sup_matr, sup_nome, prod, usr, usr_anterior=None):
    # ─── Lista A: equipe atual em Usuarios_Atual ────────
    equipe_a = usr[(usr['Matricula_Supervisor'] == sup_matr) &
                   (usr['Cargo'].str.upper() == 'CONSULTOR')].copy()
    equipe_a['origem'] = 'usuarios'

    # ─── Lista B: matrículas órfãs (existem na Producao sob este sup, não em
    # Usuarios) — só no mês vigente, senão alguém que produziu só no mês
    # anterior (e já não está em Usuarios) apareceria como órfão zerado ─
    prod = _prod_mes_vigente(prod)
    prod_sup = prod[
        (prod['NomeSupervisor'].fillna('').str.upper().str.strip() == str(sup_nome).upper().strip())
    ]
    matr_em_usr = set(usr['Matricula'].tolist())
    orfas_matr = set(prod_sup['Matricula'].tolist()) - matr_em_usr

    partes = [equipe_a]

    if orfas_matr:
        # construir registros sintéticos vindos da Producao
        orfas_data = []
        for m in orfas_matr:
            linhas = prod_sup[prod_sup['Matricula'] == m]
            if len(linhas) == 0:
                continue
            l = linhas.iloc[0]
            orfas_data.append({
                'Matricula': m,
                'NomeUsuario': l['NomeExecutivoLegal'],
                'CPF_str': '__orfao__' + str(m),  # CPF não disponível
                'Cargo': 'CONSULTOR',
                'Situacao': 'DESLIGADO',
                'DataDesligamento': pd.Timestamp('2000-01-01'),  # marca como desligado
                'DiasTrabalhados': 0,
                'Matricula_Supervisor': sup_matr,
            })
        equipe_b = pd.DataFrame(orfas_data)
        equipe_b['origem'] = 'orfao'
        partes.append(equipe_b)

    # ─── Lista C: o próprio supervisor (ele vendeu pessoalmente) — como o
    # cargo dele é SUPERVISOR (não CONSULTOR), a Lista A nunca o inclui, e
    # como a matrícula já está em Usuarios_Atual, a Lista B (que só pega
    # quem não tem cadastro nenhum) também não. Sem isso, essa produção fica
    # invisível em todo boletim. Não faz sentido exigir produção este mês
    # (`prod_sup`) pra incluí-lo: contas abertas vêm do FVE, fonte
    # independente da Produção — um supervisor pode ter aberto conta pelo
    # FVE sem ter credenciamento no mês, e esse gate fazia o CPF dele sumir
    # do agregado do coordenador nesse caso (causou divergência entre o
    # Fluxo Comparativo e a conferência manual/o dashboard Comparativo,
    # decisão do usuário, 2026-09-18). Incluir sempre é inofensivo: se ele
    # não vendeu nada, o CPF/matrícula simplesmente não bate com nenhuma
    # linha de FVE/Produção.
    if sup_matr not in set(equipe_a['Matricula'].tolist()):
        sup_usr_row = usr[usr['Matricula'] == sup_matr]
        if len(sup_usr_row) > 0:
            r = sup_usr_row.iloc[0]
            equipe_c = pd.DataFrame([{
                'Matricula': r['Matricula'],
                'NomeUsuario': r['NomeUsuario'],
                'CPF_str': r['CPF_str'],
                'Cargo': r.get('Cargo'),
                'Situacao': r.get('Situacao'),
                'DataDesligamento': r.get('DataDesligamento'),
                'DiasTrabalhados': r.get('DiasTrabalhados'),
                'Matricula_Supervisor': r.get('Matricula_Supervisor'),
            }])
            equipe_c['origem'] = 'auto_producao'
            partes.append(equipe_c)

    # ─── Lista D: cascata pro mês anterior — gente que já foi desligada e
    # saiu POR COMPLETO de Usuarios_Atual (nem sobra a linha marcada como
    # desligada), então não é pega nem pela Lista A nem pela Lista B (que só
    # olha a Produção do mês vigente — quem só produziu no mês anterior e já
    # não trabalha mais não aparece lá). Sem isso, a produção/conta aberta
    # que essa pessoa gerou no mês anterior (via FVE, por CPF) desaparece da
    # comparação — foi exatamente o caso que causou a divergência entre o
    # Fluxo Comparativo e a conferência manual (decisão do usuário,
    # 2026-09-17). Usa o CPF do snapshot antigo (só ele identifica a pessoa
    # no FVE) e marca sempre como desligado — se ela sumiu do Usuarios_Atual,
    # não trabalha mais aqui, não importa o que a Situacao do snapshot antigo
    # dizia (lá ela podia estar ativa ainda).
    if usr_anterior is not None:
        # exclui quem já está em Usuarios_Atual (sob QUALQUER supervisor —
        # gente ativa que só trocou de time não é "desligada", ver acima) e
        # quem já entrou por Lista B/C nesta equipe.
        matriculas_ja_incluidas = matr_em_usr | set(pd.concat(partes, ignore_index=True)['Matricula'])
        cand = usr_anterior[
            (usr_anterior['Matricula_Supervisor'] == sup_matr) &
            (usr_anterior['Cargo'].astype(str).str.upper() == 'CONSULTOR') &
            (~usr_anterior['Matricula'].isin(matriculas_ja_incluidas))
        ]
        if len(cand) > 0:
            equipe_d = pd.DataFrame([{
                'Matricula': r['Matricula'],
                'NomeUsuario': r['NomeUsuario'],
                'CPF_str': r['CPF_str'],
                'Cargo': 'CONSULTOR',
                'Situacao': 'DESLIGADO',
                'DataDesligamento': pd.Timestamp('2000-01-01'),
                'DiasTrabalhados': 0,
                'Matricula_Supervisor': sup_matr,
            } for _, r in cand.iterrows()])
            equipe_d['origem'] = 'cascata_mes_anterior'
            partes.append(equipe_d)

    equipe = pd.concat(partes, ignore_index=True) if len(partes) > 1 else partes[0]
    return equipe


def busca_pessoa_valida(usr, nome):
    """Acha o cadastro de uma pessoa em Usuarios_Atual pelo nome, exigindo
    e-mail preenchido e (se a coluna existir) que não esteja desligada.
    Usado pra resolver o coordenador a partir do nome de referência gravado
    no cadastro do supervisor — esse nome às vezes não tem cadastro próprio
    válido (ex.: pessoa que já saiu e a hierarquia do supervisor, que está
    afastado, nunca foi atualizada). Retorna None nesse caso, pra quem
    chamar decidir pular o agregado em vez de quebrar o lote inteiro."""
    if pd.isna(nome):
        return None
    match = usr[usr['NomeUsuario'].str.upper().str.strip() == str(nome).upper().strip()]
    if 'DataDesligamento' in usr.columns:
        match = match[match['DataDesligamento'].isna()]
    # Consultor nunca pode ser resolvido como coordenador/destinatário de
    # Empresa — só confere nome + e-mail + desligamento, sem isso um
    # Nome_Coordenador desatualizado/errado no cadastro do supervisor
    # (apontando pro nome de um consultor) faria a pessoa errada receber o
    # boletim inteiro do time.
    if 'Cargo' in usr.columns:
        match = match[match['Cargo'].astype(str).str.upper().str.strip() != 'CONSULTOR']
    match = match[match['Email'].notna() & (match['Email'].astype(str).str.strip() != '')]
    if len(match) == 0:
        return None
    return match.iloc[0]


def busca_coordenador_para_hierarquia(usr, coord_nome, equipe_total):
    """Resolve o cadastro do coordenador pra entrar na tabela agregada de
    Empresa/Coordenador — mesma ideia de `interface._supervisores_para_
    hierarquia` (não replicada aqui até agora): um coordenador desligado
    não deve sumir da hierarquia enquanto a equipe dele (`equipe_total`, já
    montada por `monta_equipe_coordenador`) ainda tiver alguém ativo — só
    quando não sobrar mais ninguém é que ele desaparece de vez.

    Tenta primeiro `busca_pessoa_valida` (ativo + e-mail válido — caminho
    normal). Se não achar, procura no cadastro sem exigir e-mail:
    coordenadores ativos sem e-mail não recebem boletim individual, mas
    ainda precisam aparecer na visão geral da empresa. Coordenadores
    desligados entram quando a equipe tiver alguém ativo."""
    row = busca_pessoa_valida(usr, coord_nome)
    if row is not None:
        return row
    if pd.isna(coord_nome):
        return None
    match = usr[usr['NomeUsuario'].str.upper().str.strip() == str(coord_nome).upper().strip()]
    if 'Cargo' in usr.columns:
        match = match[match['Cargo'].astype(str).str.upper().str.strip() != 'CONSULTOR']
    if len(match) == 0:
        return None
    if 'DataDesligamento' in usr.columns:
        ativos = match[match['DataDesligamento'].isna()]
        if len(ativos) > 0:
            return ativos.iloc[0]
    else:
        return match.iloc[0]
    candidato = match.iloc[0]
    if 'DataDesligamento' not in equipe_total.columns:
        equipe_ativa = len(equipe_total) > 0
    else:
        equipe_ativa = bool(equipe_total['DataDesligamento'].isna().any())
    return candidato if equipe_ativa else None


def monta_equipe_coordenador(coord_nome, sups_do_coord, prod, usr, usr_anterior=None):
    """sups_do_coord: linhas (Usuarios_Atual) dos supervisores de um mesmo
    coordenador. Retorna (equipes_por_sup, equipe_total, grupos_sem_supervisor)
    — a lista por supervisor é reaproveitada tanto pra tabela do coordenador
    quanto pro agrupamento no boletim de empresa.

    grupos_sem_supervisor: lista de (nome_supervisor_orfao, equipe_df) —
    gente vinculada a este coordenador cujo NomeSupervisor não bate com
    nenhum supervisor ativo (vaga aberta 'TBA...' ou supervisor que saiu sem
    reposição), agrupada pelo nome do time (ex.: 'TBA CENTRO PARANA') pra o
    coordenador saber exatamente qual vaga precisa de atenção, em vez de um
    rótulo genérico. Descoberta em duas fontes, porque nenhuma das duas
    sozinha é suficiente:
    1. Produção do mês cujo NomeCoordenador bate com este coordenador —
       pega quem já produziu algo, mesmo sem cadastro correspondente em
       Usuarios_Atual (`__orfao_coord__`, ver abaixo).
    2. Cadastro em Usuarios_Atual cujo Nome_Coordenador bate com este
       coordenador — pega quem ainda não produziu nada esse mês (ex.:
       admitido há poucos dias), que a fonte 1 nunca enxergaria. Sem essa
       segunda fonte, essas pessoas ficam invisíveis em todo boletim,
       inclusive no de Zerados — que é justamente o boletim cujo propósito
       é mostrar quem ainda não indicou nada.
    Sem nenhuma das duas, esses pontos ficariam fora de todo boletim, já
    que monta_equipe_supervisor só herda órfãos supervisor por
    supervisor."""
    equipes_por_sup = [
        (sup_row, monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr, usr_anterior))
        for _, sup_row in sups_do_coord.iterrows()
    ]
    equipe_total = pd.concat([eq for _, eq in equipes_por_sup], ignore_index=True)

    matr_conhecidas = set(equipe_total['Matricula'].tolist())
    prod = _prod_mes_vigente(prod)
    prod_coord = prod[
        prod['NomeCoordenador'].fillna('').str.upper().str.strip() == str(coord_nome).upper().strip()
    ]
    orfas_matr = set(prod_coord['Matricula'].tolist()) - matr_conhecidas

    grupos_por_nome = {}  # nome_supervisor_orfao -> lista de registros (dict)

    if orfas_matr:
        prod_orfas = prod_coord[prod_coord['Matricula'].isin(orfas_matr)]
        nomes_sup_orfao = prod_orfas['NomeSupervisor'].fillna('(sem supervisor na Producao)')
        for nome_sup_orfao, grupo in prod_orfas.groupby(nomes_sup_orfao):
            for m in grupo['Matricula'].unique():
                # "Órfão de supervisor" (vaga TBA / supervisor sem reposição) não
                # é o mesmo que "sem cadastro" — a pessoa pode ter registro
                # normal em Usuarios_Atual (DiasTrabalhados, Situacao reais),
                # só não está vinculada a um supervisor ativo. Usar o cadastro
                # real quando existir; só sintetizar zerado quando a matrícula
                # não aparecer em Usuarios_Atual de jeito nenhum.
                usr_row = usr[usr['Matricula'] == m]
                if len(usr_row) > 0:
                    r = usr_row.iloc[0]
                    registro = {
                        'Matricula': m,
                        'NomeUsuario': r['NomeUsuario'],
                        'CPF_str': r['CPF_str'],
                        'Cargo': 'CONSULTOR',
                        'Situacao': r.get('Situacao'),
                        'DataDesligamento': r.get('DataDesligamento'),
                        'DiasTrabalhados': r.get('DiasTrabalhados'),
                        'Matricula_Supervisor': None,
                    }
                else:
                    l = grupo[grupo['Matricula'] == m].iloc[0]
                    registro = {
                        'Matricula': m,
                        'NomeUsuario': l['NomeExecutivoLegal'],
                        'CPF_str': '__orfao_coord__' + str(m),  # CPF não disponível
                        'Cargo': 'CONSULTOR',
                        'Situacao': 'DESLIGADO',
                        'DataDesligamento': pd.Timestamp('2000-01-01'),
                        'DiasTrabalhados': 0,
                        'Matricula_Supervisor': None,
                    }
                grupos_por_nome.setdefault(nome_sup_orfao, []).append(registro)
                matr_conhecidas.add(m)

    # Segunda fonte (ver docstring): cadastro em Usuarios_Atual aponta pra
    # este coordenador mas a matrícula não apareceu nem na equipe dos
    # supervisores ativos nem na produção do mês — normalmente quem acabou
    # de entrar e ainda não lançou nenhuma indicação.
    usr_coord = usr[
        (usr['Nome_Coordenador'].fillna('').str.upper().str.strip() == str(coord_nome).upper().strip()) &
        (usr['Cargo'].astype(str).str.upper() == 'CONSULTOR')
    ]
    for _, r in usr_coord.iterrows():
        m = r['Matricula']
        if m in matr_conhecidas:
            continue
        nome_sup_orfao = r.get('Nome_Supervisor') or '(sem supervisor cadastrado)'
        registro = {
            'Matricula': m,
            'NomeUsuario': r['NomeUsuario'],
            'CPF_str': r['CPF_str'],
            'Cargo': 'CONSULTOR',
            'Situacao': r.get('Situacao'),
            'DataDesligamento': r.get('DataDesligamento'),
            'DiasTrabalhados': r.get('DiasTrabalhados'),
            'Matricula_Supervisor': None,
        }
        grupos_por_nome.setdefault(nome_sup_orfao, []).append(registro)
        matr_conhecidas.add(m)

    grupos_sem_supervisor = []
    for nome_sup_orfao, registros in grupos_por_nome.items():
        eq_grupo = pd.DataFrame(registros)
        eq_grupo['origem'] = 'orfao_coordenador'
        # Grupo 100% desligado (nenhum membro ativo) não é uma vaga real
        # aberta pra chamar atenção do coordenador — é resíduo de produção
        # de gente que já saiu, sob o nome de um supervisor que também já
        # saiu. Descarta pra não poluir o boletim com uma linha zerada.
        if eq_grupo['DataDesligamento'].notna().all():
            continue
        grupos_sem_supervisor.append((nome_sup_orfao, eq_grupo))

    if grupos_sem_supervisor:
        equipe_total = pd.concat(
            [equipe_total] + [eq for _, eq in grupos_sem_supervisor], ignore_index=True)

    return equipes_por_sup, equipe_total, grupos_sem_supervisor


# ─── Núcleo de cálculo (cards, FVE, produtividade) — nível-agnóstico ──
def kpis_time(equipe, prod, usr, fve_ak, fve_jgk, projeto_forcado=None):
    cpfs_equipe = equipe['CPF_str'].tolist()
    matr_equipe = equipe['Matricula'].tolist()

    # mês vigente = o mais recente na DataBase da Producao inteira (a planilha
    # pode trazer o mês atual e o anterior juntos — os cards abaixo (contas,
    # credenciamento, pontos) são sempre só do mês vigente; quem precisar do
    # mês anterior também usa `prod`/`DataBase` sem esse filtro, fora daqui)
    _ano, _mes = detecta_mes_ano(prod)
    prod_vigente = _prod_mes_vigente(prod)

    p = prod_vigente[prod_vigente['Matricula'].isin(matr_equipe)].copy()
    p_val = p[p['Status'].isin(STATUS_VALIDOS)]

    # projeto sempre vem de fora agora (ver determina_projeto) — quem chama
    # decide pelo coordenador do time antes de entrar aqui.
    projeto = projeto_forcado or 'Presencial'

    # FVE: busca o CPF do promotor nos dois arquivos combinados (sem filtro de
    # data — cada um já traz só o mês vigente). Times deixaram de ser 100% de
    # um projeto só, então o mesmo CPF pode ter a indicação registrada no
    # arquivo do outro projeto — escolher um só dos dois pela classificação
    # da equipe deixa indicação real de fora (ver README).
    fve_todos = pd.concat([fve_ak, fve_jgk], ignore_index=True)
    fve_eq = fve_todos[fve_todos['CPF_str'].isin(cpfs_equipe)].copy()
    fve_eq = fve_eq[fve_eq['bucket'] != 'DESCONSIDERAR']

    # ─── Helpers ────────────────────────────────────────
    def filtra(produto, substatus_list=None):
        d = p_val[p_val['Produto'] == produto]
        if substatus_list:
            d = d[d['Substatus'].isin(substatus_list)]
        return d

    def count_cnpj(produto, substatus_list=None):
        return filtra(produto, substatus_list)['Cnpj'].nunique()

    def soma_pts(produto):
        return p_val[p_val['Produto'] == produto]['Pontos'].sum()

    def soma_opp(produto):
        return p_val[p_val['Produto'] == produto]['OportunidadesDePontos'].sum()

    # ─── Cards Conta ────────────────────────────────────
    conta_abertas = count_cnpj('CONTA_CORRENTE_PJ', SUBST_CONTA_ABERTA)
    conta_pend = count_cnpj('CONTA_CORRENTE_PJ', SUBST_CONTA_PEND)
    conta_ativas = count_cnpj('CONTA_CORRENTE_PJ', SUBST_CONTA_ATIVA)
    conta_m2_total = count_cnpj('CONTA_CORRENTE_PJ_M2')
    conta_m2_pend = count_cnpj('CONTA_CORRENTE_PJ_M2', SUBST_CONTA_PEND)
    conta_m2_ativas = count_cnpj('CONTA_CORRENTE_PJ_M2', SUBST_CONTA_ATIVA)

    # ─── Cards Credenciamento ───────────────────────────
    cred_realiz = count_cnpj('CREDENCIAMENTO', SUBST_CRED_TODOS)
    cred_pend = count_cnpj('CREDENCIAMENTO', SUBST_CRED_PEND)
    cred_ativos = count_cnpj('CREDENCIAMENTO', SUBST_CRED_ATIVO)
    cred_m2_total = count_cnpj('CREDENCIAMENTO_M2')
    cred_m2_pend = count_cnpj('CREDENCIAMENTO_M2', SUBST_CRED_PEND)
    cred_m2_ativos = count_cnpj('CREDENCIAMENTO_M2', SUBST_CRED_ATIVO)

    # ─── Pontuação ──────────────────────────────────────
    pts_conta_m01 = soma_pts('CONTA_CORRENTE_PJ')
    pts_cred_m01 = soma_pts('CREDENCIAMENTO')
    pts_conta_m2 = soma_pts('CONTA_CORRENTE_PJ_M2')
    pts_cred_m2 = soma_pts('CREDENCIAMENTO_M2')
    pts_m01 = pts_conta_m01 + pts_cred_m01
    pts_m2 = pts_conta_m2 + pts_cred_m2
    pts_total = pts_m01 + pts_m2

    # ─── Oportunidade ───────────────────────────────────
    opp_conta = soma_opp('CONTA_CORRENTE_PJ')
    opp_cred = soma_opp('CREDENCIAMENTO')
    opp_total = opp_conta + opp_cred

    # ─── Produtividade ──────────────────────────────────
    # _ano/_mes já detectados acima (mês vigente da Producao inteira)
    if len(fve_eq) > 0:
        _hoje = pd.Timestamp(date.today())
        fve_eq = fve_eq[
            (fve_eq['DATA INDICACAO'].dt.year == _ano) &
            (fve_eq['DATA INDICACAO'].dt.month == _mes) &
            (fve_eq['DATA INDICACAO'] < _hoje)
        ]

    consultores_ativos = equipe[equipe['Situacao'].isna() & equipe['DataDesligamento'].isna()]
    soma_dias_equipe = equipe['DiasTrabalhados'].fillna(0).sum()
    du = dias_uteis_ate_ontem(_ano, _mes)
    du = max(du, 1)  # evita divisão por zero
    func_equiv = soma_dias_equipe / du
    if func_equiv == 0:
        func_equiv = 1

    prod_total_pts = pts_total / func_equiv
    prod_total_conta = (pts_conta_m01 + pts_conta_m2) / func_equiv
    prod_total_get = (pts_cred_m01 + pts_cred_m2) / func_equiv

    prod_m01_pts = pts_m01 / func_equiv
    prod_m01_conta = pts_conta_m01 / func_equiv
    prod_m01_get = pts_cred_m01 / func_equiv

    _dt_conta = pd.to_datetime(p['DataAberturaConta'], errors='coerce')
    _contas_mes = p[
        (p['Status'] == 'DIGITADO') &
        (p['Produto'] == 'CONTA_CORRENTE_PJ') &
        (p['Substatus'].isin(SUBST_CONTA_ABERTA + ['CONTA ABERTA DERIVADA'])) &
        (_dt_conta.dt.year == _ano) &
        (_dt_conta.dt.month == _mes)
    ]['Cnpj'].nunique() if len(p) > 0 else 0
    prod_contas_abertas = _contas_mes / func_equiv
    prod_contas_ativas = conta_ativas / func_equiv

    _dt_cred = pd.to_datetime(p['DataCredenciamento'], errors='coerce')
    _cred_mes = p[
        (p['Status'] == 'DIGITADO') &
        (p['Produto'] == 'CREDENCIAMENTO') &
        (_dt_cred.dt.year == _ano) &
        (_dt_cred.dt.month == _mes)
    ]['Cnpj'].nunique() if len(p) > 0 else 0
    prod_cred_realiz = _cred_mes / func_equiv
    prod_cred_ativos = cred_ativos / func_equiv

    # ─── FVE Gráfico (por dia) ──────────────────────────
    fve_chart_data = []
    if len(fve_eq) > 0:
        dias_com_indicacao = sorted(fve_eq['DATA INDICACAO'].dt.day.unique())
        for d in dias_com_indicacao:
            dia_data = fve_eq[fve_eq['DATA INDICACAO'].dt.day == d]
            buckets = dia_data['bucket'].value_counts()
            fve_chart_data.append({
                'dia': f"{d:02d}",
                'aberta': int(buckets.get('CONTA_ABERTA', 0)),
                'banco': int(buckets.get('RESP_BANCO', 0)),
                'ak': int(buckets.get('RESP_AK', 0)),
                'web': int(buckets.get('EM_ABERTURA_WEB', 0)),
                'negada': int(buckets.get('DERIVADA_NEGADA', 0)),
            })

    _fve_vc = fve_eq['bucket'].value_counts() if len(fve_eq) > 0 else pd.Series(dtype=int)

    return {
        'projeto': projeto,
        'p_val': p_val,
        'fve_eq': fve_eq,
        'equipe': {
            'total': len(equipe),
            'ativos': len(consultores_ativos),
            'soma_dias': int(soma_dias_equipe),
            'func_equiv': round(func_equiv, 2),
            'dias_uteis': du,
        },
        'fve': {
            'total': len(fve_eq),
            'media_dia': round(len(fve_eq) / max(len(set(fve_eq['DATA INDICACAO'].dt.date)), 1), 1) if len(fve_eq) > 0 else 0,
            'dias_com_ind': len(set(fve_eq['DATA INDICACAO'].dt.date)),
            'chart': fve_chart_data,
            'totais': {
                'aberta': int(_fve_vc.get('CONTA_ABERTA', 0)),
                'banco': int(_fve_vc.get('RESP_BANCO', 0)),
                'ak': int(_fve_vc.get('RESP_AK', 0)),
                'web': int(_fve_vc.get('EM_ABERTURA_WEB', 0)),
                'negada': int(_fve_vc.get('DERIVADA_NEGADA', 0)),
            },
        },
        'conta_m01': {'abertas': conta_abertas, 'pend': conta_pend, 'ativas': conta_ativas},
        'conta_m2': {'total': conta_m2_total, 'pend': conta_m2_pend, 'ativas': conta_m2_ativas},
        'cred_m01': {'realiz': cred_realiz, 'pend': cred_pend, 'ativos': cred_ativos},
        'cred_m2': {'total': cred_m2_total, 'pend': cred_m2_pend, 'ativos': cred_m2_ativos},
        'pontos': {
            'total': int(pts_total),
            'm01': int(pts_m01), 'm01_conta': int(pts_conta_m01), 'm01_cred': int(pts_cred_m01),
            'm2': int(pts_m2), 'm2_conta': int(pts_conta_m2), 'm2_cred': int(pts_cred_m2),
        },
        'oportunidade': {'total': int(opp_total), 'conta': int(opp_conta), 'cred': int(opp_cred)},
        'regua': REGUA_PRESENCIAL if projeto == 'Presencial' else REGUA_REMOTO,
        'produtividade': {
            'total_pts': round(prod_total_pts, 2),
            'total_conta': round(prod_total_conta, 2),
            'total_get': round(prod_total_get, 2),
            'm01_pts': round(prod_m01_pts, 2),
            'm01_conta': round(prod_m01_conta, 2),
            'm01_get': round(prod_m01_get, 2),
            'contas_abertas': round(prod_contas_abertas, 2),
            'contas_ativas': round(prod_contas_ativas, 2),
            'cred_realiz': round(prod_cred_realiz, 2),
            'cred_ativos': round(prod_cred_ativos, 2),
        },
    }


def _monta_resultado(titular, core, tabela_pts, tabela_qtd, linha_label):
    return {
        'titular': titular,
        'linha_label': linha_label,
        'equipe': core['equipe'],
        'fve': core['fve'],
        'conta_m01': core['conta_m01'],
        'conta_m2': core['conta_m2'],
        'cred_m01': core['cred_m01'],
        'cred_m2': core['cred_m2'],
        'pontos': core['pontos'],
        'oportunidade': core['oportunidade'],
        'regua': core['regua'],
        'produtividade': core['produtividade'],
        'tabela_pts': sorted(tabela_pts, key=lambda r: -r['total']),
        'tabela_qtd': sorted(tabela_qtd, key=lambda r: -r['cabertas']),
    }


# ─── Nível 1: boletim de supervisor — tabela com 1 linha por consultor ─
def kpis_supervisor(sup_row, prod, usr, fve_ak, fve_jgk):
    sup_matr = sup_row['Matricula']
    sup_nome = sup_row['NomeUsuario']
    equipe = monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)
    projeto = determina_projeto(sup_row.get('Nome_Coordenador'))
    core = kpis_time(equipe, prod, usr, fve_ak, fve_jgk, projeto_forcado=projeto)

    tabela_pts, tabela_qtd = [], []
    for _, c in equipe.iterrows():
        status = status_pessoa(c)
        lp, lq = _linha_grupo(c['NomeUsuario'], status, [c['Matricula']], [c['CPF_str']],
                               core['p_val'], core['fve_eq'])
        tabela_pts.append(lp)
        tabela_qtd.append(lq)

    titular = {
        'nivel': 'supervisor',
        'matricula': sup_matr,
        'nome': sup_row['NomeUsuario'],
        'coordenador': sup_row.get('Nome_Coordenador', '—'),
        'projeto': core['projeto'],
        'dias_trab': int(sup_row.get('DiasTrabalhados', 0)),
        'dias_proj': int(sup_row.get('ProjecaoDiasTrabalhados', 0)),
    }
    return _monta_resultado(titular, core, tabela_pts, tabela_qtd, linha_label=('Consultor', 'Consultores'))


# ─── Nível 2: boletim de coordenador — tabela com 1 linha por supervisor ─
def kpis_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr, fve_ak, fve_jgk,
                      grupos_sem_supervisor=None):
    # coordenador só existe no Presencial (Remoto não tem essa camada).
    core = kpis_time(equipe_total, prod, usr, fve_ak, fve_jgk, projeto_forcado='Presencial')

    tabela_pts, tabela_qtd = [], []
    for sup_row, eq in equipes_por_sup:
        status = status_pessoa(sup_row)
        lp, lq = _linha_grupo(sup_row['NomeUsuario'], status, eq['Matricula'].tolist(), eq['CPF_str'].tolist(),
                               core['p_val'], core['fve_eq'])
        tabela_pts.append(lp)
        tabela_qtd.append(lq)

    for nome_sup_orfao, eq in (grupos_sem_supervisor or []):
        lp, lq = _linha_grupo(nome_sup_orfao, '—', eq['Matricula'].tolist(), eq['CPF_str'].tolist(),
                               core['p_val'], core['fve_eq'])
        tabela_pts.append(lp)
        tabela_qtd.append(lq)

    titular = {
        'nivel': 'coordenador',
        'matricula': coord_row['Matricula'],
        'nome': coord_row['NomeUsuario'],
        'coordenador': None,
        'projeto': core['projeto'],
        'dias_trab': int(coord_row['DiasTrabalhados']) if pd.notna(coord_row.get('DiasTrabalhados')) else None,
        'dias_proj': int(coord_row['ProjecaoDiasTrabalhados']) if pd.notna(coord_row.get('ProjecaoDiasTrabalhados')) else None,
    }
    return _monta_resultado(titular, core, tabela_pts, tabela_qtd, linha_label=('Supervisor', 'Supervisores'))


# ─── Nível 3: boletim de empresa — 1 bloco por projeto, nunca somados ──
def kpis_empresa(nome_bloco, projeto, grupos, prod, usr, fve_ak, fve_jgk):
    """grupos: lista de (nome, status, equipe_df). No bloco Presencial, cada
    grupo é um coordenador (equipe = todos os consultores sob ele); no bloco
    Remoto (que hoje não tem camada de coordenador) cada grupo é um
    supervisor."""
    equipe_total = pd.concat([eq for _, _, eq in grupos], ignore_index=True)
    core = kpis_time(equipe_total, prod, usr, fve_ak, fve_jgk, projeto_forcado=projeto)

    tabela_pts, tabela_qtd = [], []
    for nome, status, eq in grupos:
        lp, lq = _linha_grupo(nome, status, eq['Matricula'].tolist(), eq['CPF_str'].tolist(),
                               core['p_val'], core['fve_eq'])
        tabela_pts.append(lp)
        tabela_qtd.append(lq)

    linha_label = ('Coordenador', 'Coordenadores') if nome_bloco == 'Presencial' else ('Supervisor', 'Supervisores')
    titular = {
        'nivel': 'empresa',
        'matricula': None,
        'nome': f'Almeida Kruger · {nome_bloco}',
        'coordenador': None,
        'projeto': projeto,
        'dias_trab': None,
        'dias_proj': None,
    }
    return _monta_resultado(titular, core, tabela_pts, tabela_qtd, linha_label=linha_label)

if __name__ == '__main__':
    import sys
    pasta_teste = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dados')
    prod, usr, fve_ak, fve_jgk = carrega(pasta_teste)
    ano, mes = detecta_mes_ano(prod)
    print(f"Mês detectado na Producao: {mes}/{ano}")

    sup = usr[(usr['Cargo'].str.upper() == 'SUPERVISOR')].iloc[0]
    print(f"Supervisor: {sup['NomeUsuario']} (mat {sup['Matricula']})")

    kpi = kpis_supervisor(sup, prod, usr, fve_ak, fve_jgk)

    import json
    print(json.dumps({k: v for k, v in kpi.items() if k not in ('tabela_pts', 'tabela_qtd', 'fve')}, indent=2, default=str, ensure_ascii=False))
