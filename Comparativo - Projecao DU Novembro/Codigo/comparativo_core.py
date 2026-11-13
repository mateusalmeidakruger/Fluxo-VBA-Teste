#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NÚCLEO DE DADOS do Comparativo AK.
Carrega, limpa, cruza e agrega tudo. Sem geração de HTML aqui — só os números.
Mês de referência: detectado automaticamente ou via --mes N.
Rode `python3 comparativo_core.py` para ver os agregados no terminal.
"""
import pandas as pd, unicodedata, re, calendar, os, glob
from datetime import date, timedelta
import holidays


def _so_data(serie, **kw):
    """Converte para date (vazio = None). Não usa `.dt.date`: no pandas 3,
    quando a coluna inteira é vazia (NaT) ela continua datetime64 e qualquer
    comparação com date quebra ("Invalid comparison ... and date")."""
    s = pd.to_datetime(serie, errors='coerce', **kw)
    return pd.Series([x.date() if pd.notna(x) else None for x in s], index=s.index, dtype=object)

# ---------------------------------------------------------------------------
# Terminal do Windows em cp1252/cp1250 não aceita acento: sem isso um simples
# print("Consistência...") derruba o script inteiro com UnicodeEncodeError,
# depois de todo o trabalho pesado já ter sido feito. Força UTF-8 na saída.
# ---------------------------------------------------------------------------
import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# ============================================================================
# 1. CONFIGURAÇÃO DA RODADA  (detecção automática — aceita --mes N do CLI)
# ============================================================================
# Aceita --mes N para forçar o mês de referência. Sem argumento:
#   - dia 1 a 5 do mês  → assume mês anterior (ex.: 2/out → setembro)
#   - dia 6 em diante   → assume mês corrente
_HOJE = date.today()
_MES_CLI = None
if '--mes' in _sys.argv:
    _idx = _sys.argv.index('--mes')
    if _idx + 1 < len(_sys.argv):
        _MES_CLI = int(_sys.argv[_idx + 1])

if _MES_CLI is not None:
    MES_ATUAL = _MES_CLI
elif _HOJE.day <= 5:
    MES_ATUAL = ((_HOJE.month - 2) % 12) + 1
else:
    MES_ATUAL = _HOJE.month

MES_ANT = ((MES_ATUAL - 2) % 12) + 1
ANO = _HOJE.year if MES_ATUAL <= _HOJE.month else _HOJE.year - 1
_FIM_MES = date(ANO, MES_ATUAL, calendar.monthrange(ANO, MES_ATUAL)[1])

_MES_PT = {1:'janeiro',2:'fevereiro',3:'março',4:'abril',5:'maio',6:'junho',
           7:'julho',8:'agosto',9:'setembro',10:'outubro',11:'novembro',12:'dezembro'}
print(f"  Mês de referência: {_MES_PT[MES_ATUAL]} x {_MES_PT[MES_ANT]} {ANO}"
      f"  [{'--mes' if _MES_CLI else 'auto'}]")
# Leitor de Excel: usa o calamine (mais rápido) se estiver instalado; senão cai
# no openpyxl, que já vem com a instalação padrão do pandas para .xlsx.
try:
    import python_calamine  # noqa: F401
    ENGINE = "calamine"
except ImportError:
    ENGINE = "openpyxl"
# Estrutura de pastas:  <raiz>/Codigo (scripts) · <raiz>/Dados · <raiz>/Dashboards
_BASE  = os.path.dirname(os.path.abspath(__file__))   # .../Codigo
PASTA  = os.path.join(_BASE, "..", "Dados")           # arquivos de entrada
SAIDA  = os.path.join(_BASE, "..", "Saida")      # onde os dashboards e resumos são gerados

BR = holidays.Brazil()                         # só feriados NACIONAIS (regra AK)

# ---------------------------------------------------------------------------
# Dias úteis
# ---------------------------------------------------------------------------
def eh_du(d):
    return d.weekday() < 5 and d not in BR

def du_intervalo(ini, fim):
    """lista de dias úteis entre ini e fim (inclusive)."""
    out, d = [], ini
    while d <= fim:
        if eh_du(d): out.append(d)
        d += timedelta(days=1)
    return out

def primeiros_n_du(ano, mes, n):
    """Primeiros n dias úteis de (ano, mes). Para no fim do mês: se o mês tem
    menos de n dias úteis (ex.: novembro/2026 com 19 comparado a dezembro com
    22), devolve só os que existem, em vez de invadir o mês seguinte."""
    out, d = [], date(ano, mes, 1)
    while len(out) < n and d.month == mes:
        if eh_du(d): out.append(d)
        d += timedelta(days=1)
    return out

def du_mes_cheio(ano, mes):
    last = calendar.monthrange(ano, mes)[1]
    return du_intervalo(date(ano, mes, 1), date(ano, mes, last))

def janela_par(corte):
    """Dado o corte no mês atual, devolve (ini_atual, fim_atual, ini_ant, fim_ant, n_du).

    ini_ant é sempre o DIA 1 do calendário do mês anterior (igual ini_a) —
    só `fim_ant` usa dia útil (o N-ésimo). Antes `ini_ant` vinha de
    `du_ant[0]` (o primeiro dia ÚTIL do mês anterior), o que corta fora o
    início do mês sempre que ele começa em fim de semana/feriado (ex.:
    agosto/2026 começa num sábado — 01 e 02/08 ficavam de fora da janela
    "mês anterior" mesmo tendo registros nessas datas). O range é sempre
    contínuo por calendário; um fim de semana dentro do range ainda conta
    se algum registro cair nele — só a CONTAGEM de N é por dia útil."""
    ini_a = date(ANO, MES_ATUAL, 1)
    du_a = du_intervalo(ini_a, corte)
    n = len(du_a)
    if n == 0:
        return ini_a, corte, date(ANO, MES_ANT, 1), corte, 0
    du_ant = primeiros_n_du(ANO, MES_ANT, n)     # mesmos N dias úteis do mês anterior
    # `fim_atual` é o N-ésimo DIA ÚTIL (du_a[-1]), NÃO o `corte` cru. Quando o
    # corte cai em fim de semana/feriado (ex.: 20/09/2026, domingo), terminar a
    # janela no corte joga para dentro do mês atual registros de dias que não
    # são dia útil, enquanto o mês anterior termina exatamente no N-ésimo dia
    # útil -> a comparação deixa de ser "mesmos N dias úteis" e o total da
    # tabela passa a divergir do último ponto do gráfico Histórico do ano
    # (que sempre usa primeiros_n_du). Nada se perde: o range é contínuo por
    # calendário, então esses dias entram assim que o corte avançar para o
    # próximo dia útil.
    return ini_a, du_a[-1], date(ANO, MES_ANT, 1), du_ant[-1], n

# ---------------------------------------------------------------------------
# Normalização
# ---------------------------------------------------------------------------
def norm(s):
    if pd.isna(s): return ''
    s = str(s).upper().strip()
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', s)

def digits(s):
    return re.sub(r'\D', '', str(s)) if pd.notna(s) else ''

def cpf11(s):
    return digits(s).zfill(11) if digits(s) else ''

MARIANA = {'12958', 'REMOTO'}
MARIANA_NOMES = {'MARIANA FREIRE KRUGER', 'MARIANA KRUGER'}   # nome da coordenadora Remoto

# ============================================================================
# 2. USUÁRIOS  (fonte da verdade de hierarquia, status, projeto)
# ============================================================================
def status_func(r):
    if pd.notna(r['DataDesligamento']): return 'Desligado'
    sit = r['Situacao']
    if pd.isna(sit) or str(sit).strip() == '': return 'Ativo'
    if norm(sit) == 'FERIAS': return 'Ferias'
    return 'Licenca'

CARGOS_ACIMA = ('COORDENADOR/GERENTE', 'GERENTE', 'SOCIO GERENTE', 'MASTER', 'DIRETOR')

def is_remoto(r):
    if str(r['Matricula']) in MARIANA: return True
    if norm(r['NomeUsuario']) in MARIANA_NOMES: return True
    if norm(r['Cargo']) in CARGOS_ACIMA: return False
    if str(r['Matricula_Coordenador']) in MARIANA: return True
    if norm(r['Nome_Coordenador']) in MARIANA_NOMES: return True
    return False

def carrega_usuarios(u):
    """Normaliza um DataFrame de Usuários já lido: status_calc, projeto, cpf, mat."""
    u = u.copy()
    u['DataAdmissao'] = pd.to_datetime(u['DataAdmissao'], errors='coerce')
    u['DataDesligamento'] = pd.to_datetime(u['DataDesligamento'], errors='coerce')
    u['status_calc'] = u.apply(status_func, axis=1)
    u['projeto'] = u.apply(lambda r: 'Remoto' if is_remoto(r) else 'Presencial', axis=1)
    u['cpf'] = u['CPF'].map(cpf11)
    u['mat'] = u['Matricula'].astype(str)
    return u

# ============================================================================
# 2b. HISTÓRICO DE USUÁRIOS — subpasta Dados/Usuarios/, 1 arquivo por mês,
#     cada um com uma coluna DataRef igual em toda a planilha. Quem é "Atual"
#     e quem é "mês anterior" vem da própria DataRef, não do NOME do arquivo
#     (isso já causou bug: "Agosto" vindo antes de "Atual" em ordem
#     alfabética — ver histórico, decisão do usuário 2026-09-18).
# ============================================================================
def _pasta_usuarios():
    candidatos = [d for d in glob.glob(os.path.join(PASTA, '*'))
                  if os.path.isdir(d) and os.path.basename(d).lower() == 'usuarios']
    if len(candidatos) != 1:
        raise FileNotFoundError(
            f"Esperava exatamente 1 subpasta 'Usuarios' em {PASTA}, encontrei {len(candidatos)}: {candidatos}"
        )
    return candidatos[0]

def _carrega_usuarios_historico():
    """Empilha todos os snapshots mensais, cada um validado (DataRef único,
    sem colisão entre arquivos) e normalizado, ordenados do mais recente
    pro mais antigo."""
    pasta_usr = _pasta_usuarios()
    arquivos = sorted(glob.glob(os.path.join(pasta_usr, '*.xlsx')))
    if not arquivos:
        raise FileNotFoundError(f"Nenhum arquivo de Usuários (.xlsx) encontrado em {pasta_usr}.")
    partes, datas_vistas = [], {}
    for caminho in arquivos:
        bruto = pd.read_excel(caminho, engine=ENGINE)
        nome = os.path.basename(caminho)
        if 'DataRef' not in bruto.columns:
            raise ValueError(f"{nome} não tem a coluna DataRef.")
        datas = bruto['DataRef'].dropna().unique()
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
        partes.append(carrega_usuarios(bruto))
    hist = pd.concat(partes, ignore_index=True)
    return hist.sort_values('DataRef', ascending=False, kind='stable')

HIST = _carrega_usuarios_historico()
_DATA_ATUAL = HIST['DataRef'].max()
UA = HIST[HIST['DataRef'] == _DATA_ATUAL].reset_index(drop=True)

# UJ = o snapshot do mês anterior EXATO (ANO/MES_ANT) — usado pela análise
# de movimentação mês a mês (consultor ativo lá x aqui). Precisa ser
# exatamente esse mês, não "o snapshot mais recente disponível que não é o
# atual" — por isso é achado pela DataRef exata, não pela cascata abaixo.
_ano_ant = ANO - 1 if MES_ANT > MES_ATUAL else ANO
_data_ant = pd.Timestamp(_ano_ant, MES_ANT, 1)
_uj_exato = HIST[HIST['DataRef'] == _data_ant]
if _uj_exato.empty:
    raise FileNotFoundError(
        f"Não encontrei o snapshot de Usuários com DataRef={_data_ant.date()} (mês anterior, "
        f"{MES_ANT}/{_ano_ant}) em {_pasta_usuarios()}."
    )
UJ = _uj_exato.reset_index(drop=True)

# pool de cascata pro build_lookup: TODOS os snapshots mais antigos que o
# atual (não só o mês anterior imediato — alguém pode ter sumido há mais
# tempo) — sempre marcado Desligado, não importa o que o snapshot antigo
# dizia (se sumiu da UA, não trabalha mais aqui). Separado de UJ pra não
# contaminar a análise de movimentação acima, que precisa do status
# ORIGINAL do mês anterior.
_HIST_CASCATA = HIST[HIST['DataRef'] < _DATA_ATUAL].copy()
_HIST_CASCATA['status_calc'] = 'Desligado'
_HIST_CASCATA['DataDesligamento'] = _HIST_CASCATA['DataDesligamento'].fillna(pd.Timestamp('2000-01-01'))

# ---- lookups com CASCATA: Atual primeiro, senão o snapshot mais recente
# onde a pessoa ainda aparecer ----------------------------------------------
def build_lookup(key):
    base = UA.drop_duplicates(key).set_index(key)
    extra = _HIST_CASCATA[~_HIST_CASCATA[key].isin(UA[key])].drop_duplicates(key).set_index(key).copy()
    if not extra.empty:
        _sa = (UA[(UA['Cargo'] == 'SUPERVISOR') & (UA['DataDesligamento'].isna())]
               .drop_duplicates('NomeUsuario')
               .set_index('NomeUsuario')[['Nome_Coordenador', 'Matricula_Coordenador', 'projeto']])
        _m = extra['Nome_Supervisor'].isin(_sa.index)
        if _m.any():
            _s = extra.loc[_m, 'Nome_Supervisor']
            extra.loc[_m, 'Nome_Coordenador'] = _s.map(_sa['Nome_Coordenador'])
            extra.loc[_m, 'Matricula_Coordenador'] = _s.map(_sa['Matricula_Coordenador'])
            extra.loc[_m, 'projeto'] = _s.map(_sa['projeto'])
    return pd.concat([base, extra])

LK_CPF = build_lookup('cpf')
LK_MAT = build_lookup('mat')

CAMPOS = ['NomeUsuario', 'Cargo', 'projeto', 'Nome_Supervisor', 'Nome_Coordenador',
          'Matricula_Coordenador', 'status_calc']

def resolve(lookup, chave):
    """Devolve dict de atributos da pessoa (ou None)."""
    if chave in lookup.index:
        r = lookup.loc[chave]
        if isinstance(r, pd.DataFrame): r = r.iloc[0]
        return {c: r[c] for c in CAMPOS}
    return None

# ---------------------------------------------------------------------------
# Atribuição hierárquica: consultor -> seu supervisor; supervisor -> ele mesmo;
# coordenador -> nível coordenação.  Sempre devolve (coordenacao, supervisao).
# ---------------------------------------------------------------------------
def bucket(pessoa):
    if pessoa is None: return (None, None, None)
    cargo = norm(pessoa['Cargo'])
    coord = pessoa['Nome_Coordenador']
    proj = pessoa['projeto']
    if cargo == 'CONSULTOR':
        return (coord, pessoa['Nome_Supervisor'], proj)
    if cargo == 'SUPERVISOR':
        return (coord, pessoa['NomeUsuario'], proj)          # supervisor cai nele mesmo
    if cargo in ('COORDENADOR/GERENTE', 'GERENTE'):
        return (pessoa['NomeUsuario'], 'Coordenação', proj)  # coordenador -> nível coord
    return (coord, pessoa['Nome_Supervisor'], proj)

# ============================================================================
# 3. FVE  ->  Indicações  e  Contas abertas   (cruza por CPF)
# ============================================================================
def carrega_fve():
    a = pd.read_csv(f"{PASTA}/FVE AK.csv", sep=';', encoding='latin-1', dtype=str)
    b = pd.read_csv(f"{PASTA}/FVE JGK.csv", sep=';', encoding='latin-1', dtype=str)
    f = pd.concat([a, b], ignore_index=True)
    f['cpf'] = f['CPF PROMOTOR'].map(cpf11)
    f['dt_indic'] = _so_data(f['DATA INDICACAO'], format='%d-%m-%Y')
    f['dt_atu']   = _so_data(f['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y')
    f['cnpj'] = f['CNPJ EMPRESA'].map(digits)
    # atribuição hierárquica por CPF
    at = f['cpf'].map(lambda c: bucket(resolve(LK_CPF, c)))
    f['coord'] = at.map(lambda t: t[0]); f['superv'] = at.map(lambda t: t[1]); f['proj'] = at.map(lambda t: t[2])
    return f

FVE = carrega_fve()
FVE['conta_aberta'] = FVE['STATUS'].map(norm) == 'CONTA ABERTA'
_ONTEM = date.today() - timedelta(days=1)
_TETO = min(_ONTEM, _FIM_MES)
CORTE_INDIC = min(FVE['dt_indic'].dropna().max(), _TETO)
CORTE_CONTAS_FVE = min(FVE.loc[FVE['conta_aberta'], 'dt_atu'].dropna().max(), _TETO)

def conta_unica(df, datecol, ini, fim, extra=None):
    m = (df[datecol] >= ini) & (df[datecol] <= fim)
    if extra is not None: m &= extra
    return df[m].groupby(['coord', 'superv', 'proj'])['cnpj'].nunique()

def total_unico(df, datecol, ini, fim, extra=None):
    m = (df[datecol] >= ini) & (df[datecol] <= fim)
    if extra is not None: m &= extra
    return df[m]['cnpj'].nunique()

# ---- Contas abertas e indicações do FVE (fonte única do dashboard unificado) ----
def fve_contas_grupo(ini, fim):
    """CNPJ único de contas abertas do FVE, por (coord, superv)."""
    m = FVE['conta_aberta'] & (FVE['dt_atu'] >= ini) & (FVE['dt_atu'] <= fim)
    return FVE[m].groupby(['coord', 'superv'])['cnpj'].nunique()

def fve_indic_grupo(ini, fim):
    """CNPJ único de indicações do FVE, por (coord, superv)."""
    m = (FVE['dt_indic'] >= ini) & (FVE['dt_indic'] <= fim)
    return FVE[m].groupby(['coord', 'superv'])['cnpj'].nunique()

def fve_contas_total(ini, fim, proj=None):
    """Total CNPJ único de contas abertas do FVE."""
    m = FVE['conta_aberta'] & (FVE['dt_atu'] >= ini) & (FVE['dt_atu'] <= fim)
    if proj is not None: m &= (FVE['proj'] == proj)
    return int(FVE[m]['cnpj'].nunique())

def fve_indic_total(ini, fim, proj=None):
    """Total CNPJ único de indicações do FVE."""
    m = (FVE['dt_indic'] >= ini) & (FVE['dt_indic'] <= fim)
    if proj is not None: m &= (FVE['proj'] == proj)
    return int(FVE[m]['cnpj'].nunique())

def fve_contas_por_cpf(ini, fim):
    """CNPJ único de contas abertas do FVE, por CPF (para faixas/gatilho)."""
    m = FVE['conta_aberta'] & (FVE['dt_atu'] >= ini) & (FVE['dt_atu'] <= fim)
    return FVE[m].groupby('cpf')['cnpj'].nunique()

def fve_indic_por_cpf(ini, fim):
    """CNPJ único de indicações do FVE, por CPF."""
    m = (FVE['dt_indic'] >= ini) & (FVE['dt_indic'] <= fim)
    return FVE[m].groupby('cpf')['cnpj'].nunique()

# ============================================================================
# 4. PRODUCAO  ->  Credenciamento (cruza por Matricula) + pontos p/ gatilho
# ============================================================================
# Substatus que contam como "conta aberta" (regra do BI)
SUBSTATUS_CONTA_ABERTA = {
    'PENDENTE ATIVAÇÃO DA CONTA PJ',
    'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)',
    'CONTA ATIVA',
}
STATUS_PROD = ['DIGITADO', 'REPESCAGEM', 'VALIDADO']

def carrega_producao():
    p = pd.read_excel(f"{PASTA}/Producao.xlsx", engine=ENGINE)
    p['DataCredenciamento'] = _so_data(p['DataCredenciamento'])
    p['DataAberturaConta'] = _so_data(p['DataAberturaConta'])
    p['DataBase'] = pd.to_datetime(p['DataBase'], errors='coerce')
    p['ano_mes'] = p['DataBase'].dt.to_period('M')
    p['Pontos'] = pd.to_numeric(p['Pontos'], errors='coerce').fillna(0)
    p['cnpj'] = p['Cnpj'].map(digits)
    p['mat'] = p['Matricula'].astype(str)
    # Remoto robusto: hierarquia Usuarios OU NomeCoordenador da própria Produção = Mariana
    # (pega quem já saiu da base de Usuários mas produziu como Remoto em meses passados)
    p['eh_remoto'] = p['NomeCoordenador'].map(norm).isin(MARIANA_NOMES)
    at = p['mat'].map(lambda m: bucket(resolve(LK_MAT, m)))
    p['coord'] = at.map(lambda t: t[0]); p['superv'] = at.map(lambda t: t[1]); p['proj'] = at.map(lambda t: t[2])
    p['eh_remoto'] = p['eh_remoto'] | (p['proj'] == 'Remoto')   # Usuarios OU NomeCoordenador
    return p

PROD = carrega_producao()
CORTE_CONTAS = min(PROD['DataAberturaConta'].dropna().max(), _FIM_MES)
def corte_robusto(datas, limite=0.30):
    """Último DIA ÚTIL do mês atual com volume "de dia cheio".

    O max() cru da coluna engana: a Produção é extraída no meio do dia e
    pode trazer 1 ou 2 registros soltos de um dia ainda não processado (ex.:
    extração de 21/09/2026 às 18h48 tinha 1 credenciamento em 21/09 contra
    ~100/dia nos dias anteriores). Contar esse dia como dia útil faz a janela
    do mês anterior ganhar um dia inteiro (20/08, 105 credenciamentos) e o
    comparativo fica inflado para trás.
    Regra: anda para trás a partir do último dia útil com registro e para no
    primeiro cujo volume seja >= `limite` x mediana dos dias úteis do mês.
    """
    d = pd.Series(pd.to_datetime(datas, errors='coerce')).dropna().dt.date
    mx = d.max()
    if pd.isna(mx):
        return mx
    mx = min(mx, _FIM_MES)
    ini = date(ANO, MES_ATUAL, 1)
    cont = d[(d >= ini) & (d <= mx)].value_counts()
    du_vol = {k: v for k, v in cont.items() if eh_du(k)}
    if len(du_vol) < 3:
        return mx
    med = float(pd.Series(list(du_vol.values())).median())
    for k in sorted(du_vol, reverse=True):
        if du_vol[k] >= limite * med:
            return k
    return mx

_CRED_MASK = (PROD['Produto'] == 'CREDENCIAMENTO') & (PROD['Status'].isin(STATUS_PROD))
CORTE_CRED_BRUTO = PROD['DataCredenciamento'].dropna().max()   # max cru da coluna (só referência)
CORTE_CRED = corte_robusto(PROD.loc[_CRED_MASK, 'DataCredenciamento'])   # último dia útil com volume real
if CORTE_CRED != CORTE_CRED_BRUTO:
    print(f"  [corte credenciamento] max da coluna = {CORTE_CRED_BRUTO}, "
          f"mas o último dia útil com volume real é {CORTE_CRED} -> usando {CORTE_CRED}")
TEM_CRED = CORTE_CRED >= date(ANO, MES_ATUAL, 1)            # True se há credenciamento no mês corrente
# Nesta cópia o credenciamento fica FORA por padrão (pedido de 11/11/2026: o Portal
# costuma chegar desatualizado). Usa o mesmo caminho de quando o mês ainda não tem
# nenhum credenciamento. --com-cred traz de volta (se a base tiver o mês).
if '--com-cred' not in _sys.argv:
    TEM_CRED = False
    print('  [credenciamento] fora deste dashboard (padrão da cópia; use --com-cred para incluir)')

def cred_unico(ini, fim, por_grupo=True):
    m = (PROD['Produto'] == 'CREDENCIAMENTO') \
        & (PROD['Status'].isin(STATUS_PROD)) \
        & (PROD['DataCredenciamento'] >= ini) & (PROD['DataCredenciamento'] <= fim)
    if por_grupo:
        return PROD[m].groupby(['coord', 'superv', 'proj'])['cnpj'].nunique()
    return PROD[m]['cnpj'].nunique()

# ---- Contas abertas — regra do BI: vem da PRODUÇÃO, por DataAberturaConta -----
def _mask_contas(ini, fim):
    return (PROD['Produto'] == 'CONTA_CORRENTE_PJ') \
        & (PROD['Status'].isin(STATUS_PROD)) \
        & (PROD['Substatus'].isin(SUBSTATUS_CONTA_ABERTA)) \
        & (PROD['DataAberturaConta'] >= ini) & (PROD['DataAberturaConta'] <= fim)

def contas_unico(ini, fim, por_grupo=True):
    m = _mask_contas(ini, fim)
    if por_grupo:
        return PROD[m].groupby(['coord', 'superv', 'proj'])['cnpj'].nunique()
    return PROD[m]['cnpj'].nunique()

# ---- Histórico mensal — Contas abertas (FVE) + Credenciamento (Produção) ----
#
# Contas abertas: vêm do FVE (status "Conta Aberta" + DATA ULTIMA ATUALIZACAO),
# separadas por proj (Presencial/Remoto) via CPF — a cascata de Usuarios.
# Credenciamento: continua da Produção, separado pelo NomeCoordenador cru.
#
# Cada métrica compara sempre os primeiros N dias úteis de cada mês — nunca o
# mês fechado inteiro. N é fixo por métrica (CORTE_CONTAS_FVE para contas,
# CORTE_CRED para credenciamento).
def historico_mensal(ano, mes_ate, projeto=None, coord=None):
    """Lista de dicts {mes, contas, cred} de janeiro até mes_ate (inclusive).

    `projeto`: None (tudo), 'Presencial' ou 'Remoto'.
    `coord`: None (todas as coordenações) ou nome cru do coordenador, para
    restringir o histórico só à coordenação dele.
    Contas abertas vêm do FVE (proj via CPF).
    Credenciamento vem da Produção (NomeCoordenador cru)."""
    # filtro FVE por projeto
    fve_m = FVE[FVE['conta_aberta']]
    if projeto is not None:
        fve_m = fve_m[fve_m['proj'] == projeto]
    if coord is not None:
        fve_m = fve_m[fve_m['coord'] == coord]
    # filtro Produção por projeto (credenciamento)
    prod_m = pd.Series(True, index=PROD.index)
    if projeto is not None:
        eh_remoto_bruto = PROD['NomeCoordenador'].map(norm).isin(MARIANA_NOMES)
        prod_m &= eh_remoto_bruto if projeto == 'Remoto' else ~eh_remoto_bruto
    if coord is not None:
        prod_m &= PROD['coord'] == coord
    m_cred_base = (PROD['Produto'] == 'CREDENCIAMENTO') & (PROD['Status'].isin(STATUS_PROD)) & prod_m
    n_contas = len(du_intervalo(date(ano, mes_ate, 1), CORTE_CONTAS_FVE))
    n_cred = len(du_intervalo(date(ano, mes_ate, 1), CORTE_CRED)) if TEM_CRED else 0
    out = []
    for mes in range(1, mes_ate + 1):
        # início sempre no dia 1 do calendário (não no primeiro dia ÚTIL) —
        # mesmo motivo do fix em `janela_par`: um mês que começa em fim de
        # semana/feriado não pode perder esses dias do range.
        ini_mes = date(ano, mes, 1)
        du_c = primeiros_n_du(ano, mes, n_contas)
        ca = int(fve_m[(fve_m['dt_atu'] >= ini_mes) & (fve_m['dt_atu'] <= du_c[-1])]['cnpj'].nunique())
        if n_cred > 0:
            du_r = primeiros_n_du(ano, mes, n_cred)
            cr = int(PROD[m_cred_base & (PROD['DataCredenciamento'] >= ini_mes) & (PROD['DataCredenciamento'] <= du_r[-1])]['cnpj'].nunique())
        else:
            cr = 0
        out.append({'mes': mes, 'contas': ca, 'cred': cr})
    return out

# ============================================================================
# 5. TIME ATIVO  (consultores efetivamente trabalhando)
#
#    Regra (ajustada em 23/09/2026 — antes, desde 01/09/2026, férias também
#    não contava): conta quem está DE FATO trabalhando ou vai voltar a
#    trabalhar em prazo certo.
#      · Cargo = CONSULTOR
#      · sem desligamento
#      · Situacao vazia OU FÉRIAS contam — férias tem prazo certo pra
#        voltar; AFASTAMENTO e GESTANTE NÃO contam, porque o retorno é
#        indeterminado (decisão do usuário)
#
#    Mês corrente  -> Usuarios_Atual, baixado no dia. Não precisa de regra de
#                     data: a planilha já reflete a situação de hoje.
#    Mês anterior  -> snapshot (Usuarios_Julho). A planilha está congelada e
#                     desatualizada, então aqui a regra de DATA é obrigatória:
#                     quem foi ADMITIDO até o fim da janela e não foi
#                     DESLIGADO até lá estava trabalhando no período analisado.
# ============================================================================
def _sem_afastamento(cons):
    """Situacao vazia ou FÉRIAS = trabalhando (ou volta em prazo certo).
    AFASTAMENTO e GESTANTE = fora (retorno indeterminado)."""
    sit_norm = cons['Situacao'].map(norm)
    return (sit_norm == '') | (sit_norm == 'FERIAS')

def atuando(u, fim_janela=None):
    cons = u[u['Cargo'] == 'CONSULTOR'].copy()
    if fim_janela is None:
        # mês corrente: planilha atualizada, basta estar ativo hoje
        ativo = cons['DataDesligamento'].isna() & _sem_afastamento(cons)
    else:
        # mês anterior: reconstrói quem estava trabalhando no fim da janela
        adm_ok = cons['DataAdmissao'].dt.normalize() <= pd.Timestamp(fim_janela)
        deslig_ok = cons['DataDesligamento'].isna() | (cons['DataDesligamento'].dt.normalize() > pd.Timestamp(fim_janela))
        ativo = adm_ok & deslig_ok & _sem_afastamento(cons)
    cons = cons[ativo]
    return cons.groupby(['Nome_Coordenador', 'Nome_Supervisor']).size(), cons

def atuando_resolvido(u, fim_janela=None):
    """Como `atuando()`, mas agrupa pela hierarquia ATUAL (via bucket/resolve,
    com cascata) em vez do Nome_Coordenador/Nome_Supervisor gravado no
    próprio snapshot. Necessário para comparar o time do mês anterior sob o
    coordenador de HOJE: quando um coordenador assume a equipe de outro que
    saiu (ex.: Aragon assumindo a equipe da Maísa), o snapshot antigo (UJ)
    ainda tem o nome do coordenador anterior gravado — `atuando()` cru
    prende esse time ao nome de quem já saiu, e a produtividade do mês
    anterior nunca fecha para o coordenador atual. Usado só onde o time
    precisa "seguir" a hierarquia atual (produtividade/cards); onde a
    hierarquia EXATA da época importa (`consultores_perdidos`), continua
    usando `atuando()`."""
    cons = u[u['Cargo'] == 'CONSULTOR'].copy()
    if fim_janela is None:
        ativo = cons['DataDesligamento'].isna() & _sem_afastamento(cons)
    else:
        adm_ok = cons['DataAdmissao'].dt.normalize() <= pd.Timestamp(fim_janela)
        deslig_ok = cons['DataDesligamento'].isna() | (cons['DataDesligamento'].dt.normalize() > pd.Timestamp(fim_janela))
        ativo = adm_ok & deslig_ok & _sem_afastamento(cons)
    cons = cons[ativo]
    at = cons['mat'].map(lambda m: bucket(resolve(LK_MAT, m)))
    coord = at.map(lambda t: t[0]); superv = at.map(lambda t: t[1])
    return pd.Series(1, index=cons.index).groupby([coord, superv]).sum(), cons

# ============================================================================
# 5b. CONSULTORES EQUIVALENTES  (denominador da produtividade)
#     "Quantos consultores a equipe teve de fato em pé durante a janela."
#
#     A coluna DiasTrabalhados da base de usuários já é
#         dias de contrato até o fim da cobertura do arquivo  −  ausências
#     (validado: a reconstrução por admissão/desligamento bate exatamente em
#     454 de 484 consultores em agosto e 501 de 535 em julho, e nos demais o
#     valor da coluna é sempre MENOR, nunca maior — a diferença é férias,
#     afastamento e gestante).
#
#     O problema é que cada arquivo cobre um período diferente: o do mês
#     corrente vai até o corte, o snapshot do mês anterior cobre o mês inteiro.
#     Comparar as duas colunas cruas seria comparar 20 dias úteis contra 23.
#     Por isso o recorte abaixo:
#       · admissão e desligamento entram EXATOS (é o que precisa ser exato:
#         quem entrou depois da janela não conta nenhum dia);
#       · as ausências são rateadas proporcionalmente, porque o arquivo diz
#         quantos dias a pessoa perdeu, não em que dias ela os perdeu.
#
#     Quando a janela coincide com a cobertura do arquivo (caso do mês
#     corrente), a conta colapsa e devolve exatamente DiasTrabalhados.
# ============================================================================
def fim_cobertura(u, ano, mes):
    """Último dia útil coberto pelo arquivo, deduzido do máximo de DiasTrabalhados."""
    cons = u[u['Cargo'] == 'CONSULTOR']
    n = int(pd.to_numeric(cons['DiasTrabalhados'], errors='coerce').fillna(0).max())
    dus = du_mes_cheio(ano, mes)
    if n <= 0: return dus[0]
    return dus[min(n, len(dus)) - 1]

def dias_na_janela(u, ano, mes, fim_janela, fim_arquivo=None):
    """(Series de dias por consultor dentro da janela, DataFrame dos consultores)."""
    ini = date(ano, mes, 1)
    if fim_arquivo is None:
        fim_arquivo = fim_cobertura(u, ano, mes)
    cons = u[u['Cargo'] == 'CONSULTOR'].copy()
    trabalhados = pd.to_numeric(cons['DiasTrabalhados'], errors='coerce').fillna(0)
    dias = []
    for (_, r), trab in zip(cons.iterrows(), trabalhados):
        adm = r['DataAdmissao'].date() if pd.notna(r['DataAdmissao']) else ini
        des = r['DataDesligamento'].date() if pd.notna(r['DataDesligamento']) else None
        p_ini = max(ini, adm)
        f_arq = min(fim_arquivo, des) if des else fim_arquivo
        f_jan = min(fim_janela,  des) if des else fim_janela
        t_arq = len(du_intervalo(p_ini, f_arq))       # dias de contrato até o fim do arquivo
        t_jan = len(du_intervalo(p_ini, f_jan))       # dias de contrato dentro da janela
        ausencias = max(0.0, t_arq - float(trab))     # férias, afastamento, gestante
        aus_jan = ausencias * (t_jan / t_arq) if t_arq > 0 else 0.0
        dias.append(max(0.0, t_jan - aus_jan))
    return pd.Series(dias, index=cons.index, dtype=float), cons

def equivalentes(u, ano, mes, fim_janela, n_du, fim_arquivo=None, projeto=None):
    """Series (Nome_Coordenador, Nome_Supervisor) -> consultores equivalentes.

    Sem filtro de status: a coluna DiasTrabalhados já desconta quem não
    trabalhou. Filtrar desligados ou afastados aqui descontaria duas vezes e
    inflaria a produtividade (regra da UsuariosAK)."""
    dias, cons = dias_na_janela(u, ano, mes, fim_janela, fim_arquivo)
    if projeto is not None:
        m = cons['projeto'] == projeto
        dias, cons = dias[m], cons[m]
    return (dias / n_du).groupby([cons['Nome_Coordenador'], cons['Nome_Supervisor']]).sum()

def produtividade(producao, equiv):
    """Produção da janela ÷ consultores equivalentes. None quando não há base."""
    return (producao / equiv) if equiv and equiv > 0 else None

# ============================================================================
# 5c. CONSULTORES PERDIDOS (explica quedas entre meses)
#     Compara UJ (snapshot mes anterior) x UA (atual).
#     Um consultor e "perdido" se estava ativo em UJ e agora esta desligado,
#     de ferias, afastado ou gestante em UA — E produziu no mes anterior.
# ============================================================================
_STATUS_MOTIVO_AK = {
    'Ferias': 'Férias', 'Licenca': 'Afastamento/Licença',
    'Desligado': 'Desligado(a)',
}

def consultores_perdidos(ini_ant, fim_ant):
    """Retorna DataFrame com consultores que produziram no mes anterior
    mas nao estao mais ativos no mes corrente.

    Contas abertas vêm do FVE (por CPF). Credenciamento da Produção (por matrícula).
    Colunas: mat, NomeUsuario, projeto, Nome_Supervisor, Nome_Coordenador,
             motivo, indic_ant, contas_ant, cred_ant.
    """
    _, cons_ant = atuando(UJ, fim_janela=fim_ant)
    mats_ant = set(cons_ant['mat'])
    _, cons_atu = atuando(UA)
    mats_atu = set(cons_atu['mat'])
    perdidos_mats = mats_ant - mats_atu
    if not perdidos_mats:
        return pd.DataFrame()

    # mapear mat -> cpf para buscar no FVE
    mat_cpf = {}
    for df_u in [UJ, UA]:
        for _, r in df_u[df_u['mat'].isin(perdidos_mats)].iterrows():
            if r['mat'] not in mat_cpf and r['cpf']:
                mat_cpf[r['mat']] = r['cpf']

    prod_indic_cpf = fve_indic_por_cpf(ini_ant, fim_ant)
    prod_contas_cpf = fve_contas_por_cpf(ini_ant, fim_ant)
    prod_cred = cred_por_mat(ini_ant, fim_ant) if TEM_CRED else pd.Series(dtype=int)

    rows = []
    for mat in perdidos_mats:
        cpf = mat_cpf.get(mat, '')
        ic = int(prod_indic_cpf.get(cpf, 0)) if cpf else 0
        ca = int(prod_contas_cpf.get(cpf, 0)) if cpf else 0
        cr = int(prod_cred.get(mat, 0)) if TEM_CRED else 0
        if ic == 0 and ca == 0 and cr == 0:
            continue

        ua_row = UA[UA['mat'] == mat]
        motivo = 'Desligado(a)'
        if not ua_row.empty:
            r = ua_row.iloc[0]
            motivo = _STATUS_MOTIVO_AK.get(r['status_calc'], r['status_calc'])
        uj_row = UJ[UJ['mat'] == mat]
        if uj_row.empty:
            continue
        p = uj_row.iloc[0]
        rows.append({
            'mat': mat,
            'NomeUsuario': p['NomeUsuario'],
            'projeto': p.get('projeto', ''),
            'Nome_Supervisor': p['Nome_Supervisor'],
            'Nome_Coordenador': p['Nome_Coordenador'],
            'motivo': motivo,
            'indic_ant': ic,
            'contas_ant': ca,
            'cred_ant': cr,
        })

    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df = df.sort_values('contas_ant', ascending=False)
    return df

# ============================================================================
# 6. GATILHO — classificação por consultor (janela = 3 meses anteriores)
#    Regra idêntica à validada em gatilho_classificacao.py (245/245 x Quadrante).
# ============================================================================
_MC = pd.Period(f"{ANO}-{MES_ATUAL:02d}", "M")
JANELA_GAT = [_MC - 3, _MC - 2, _MC - 1]                       # mai, jun, jul/26
REGRA1 = {pd.Period("2026-03","M"), pd.Period("2026-04","M"), pd.Period("2026-05","M")}

def _mes_casa(adm, per):
    return (per.year-adm.year)*12 + (per.month-adm.month) + 1

def _lim_r2(proj, mc):
    if proj == 'Presencial':
        return (12,4) if mc<=1 else (14,8) if mc<=3 else (16,12)
    return (12,4) if mc<=1 else (16,6) if mc<=3 else (20,8)

def _bateu(proj, per, adm, conta, get, cm2, gm2):
    m01, m012 = conta+get, conta+get+cm2+gm2
    if per in REGRA1:
        return (m012>=50 or m01>=30) if proj=='Presencial' else (m012>=60 or m01>=40)
    tc,tg = _lim_r2(proj, _mes_casa(adm,per))
    return conta>=tc and get>=tg

CLASSIF = {3:'Verde',2:'Amarelo',1:'Vermelho',0:'Plano de Ação'}

def classificacao_consultores():
    """DataFrame: mat, Consultor, coord, superv, proj, classif (só elegíveis)."""
    u = UA
    pop = u[(u['Cargo']=='CONSULTOR') & (u['status_calc']=='Ativo') &
            ((pd.Timestamp(date(ANO,MES_ATUAL,28)) - u['DataAdmissao']).dt.days >= 90)].copy()
    prod = PROD[PROD['ano_mes'].isin(JANELA_GAT)]
    agg = prod.groupby(['mat','ano_mes','Produto'])['Pontos'].sum().reset_index()
    piv = agg.pivot_table(index=['mat','ano_mes'],columns='Produto',values='Pontos',fill_value=0)
    for c in ['CONTA_CORRENTE_PJ','CREDENCIAMENTO','CONTA_CORRENTE_PJ_M2','CREDENCIAMENTO_M2']:
        if c not in piv.columns: piv[c]=0
    lut = {(m,p):row for (m,p),row in piv.iterrows()}
    out=[]
    for r in pop.itertuples():
        mat=str(r.Matricula); adm=r.DataAdmissao; proj=r.projeto; nb=0
        for per in JANELA_GAT:
            row = lut.get((mat,per))
            conta = row['CONTA_CORRENTE_PJ'] if row is not None else 0
            get   = row['CREDENCIAMENTO'] if row is not None else 0
            cm2   = row['CONTA_CORRENTE_PJ_M2'] if row is not None else 0
            gm2   = row['CREDENCIAMENTO_M2'] if row is not None else 0
            nb += int(_bateu(proj,per,adm,conta,get,cm2,gm2))
        out.append({'mat':mat,'Consultor':r.NomeUsuario,'coord':r.Nome_Coordenador,
                    'superv':r.Nome_Supervisor,'proj':proj,'cpf':r.cpf,'classif':CLASSIF[nb]})
    return pd.DataFrame(out)

# ---- produção por PESSOA nas janelas (para montar as faixas) -----------------
# Contas e credenciamento vêm da PRODUÇÃO -> ambos por Matricula.
def contas_por_mat(ini,fim):
    return PROD[_mask_contas(ini,fim)].groupby('mat')['cnpj'].nunique()

def cred_por_mat(ini,fim):
    m=(PROD['Produto']=='CREDENCIAMENTO')&(PROD['Status'].isin(STATUS_PROD))\
      &(PROD['DataCredenciamento']>=ini)&(PROD['DataCredenciamento']<=fim)
    return PROD[m].groupby('mat')['cnpj'].nunique()

def faixas(classif_df, coord=None):
    """Soma contas/cred (mês ant e mês atual) por classificação. Se coord dado, filtra.
    Contas abertas vêm do FVE (por CPF). Credenciamento da Produção (por matrícula)."""
    df = classif_df if coord is None else classif_df[classif_df['coord']==coord]
    ia,fa,ja,fj,_ = janela_par(CORTE_CONTAS_FVE)
    ca_a=fve_contas_por_cpf(ia,fa); ca_j=fve_contas_por_cpf(ja,fj)
    if TEM_CRED:
        ib,fb,jb,fjb,_ = janela_par(CORTE_CRED)
        cr_a=cred_por_mat(ib,fb); cr_j=cred_por_mat(jb,fjb)
    df=df.copy()
    df['ca_j']=df['cpf'].map(ca_j).fillna(0); df['ca_a']=df['cpf'].map(ca_a).fillna(0)
    if TEM_CRED:
        df['cr_j']=df['mat'].map(cr_j).fillna(0); df['cr_a']=df['mat'].map(cr_a).fillna(0)
    else:
        df['cr_j']=0; df['cr_a']=0
    g=df.groupby('classif').agg(n=('mat','size'),ca_j=('ca_j','sum'),ca_a=('ca_a','sum'),
                                cr_j=('cr_j','sum'),cr_a=('cr_a','sum'))
    return g.reindex(['Verde','Amarelo','Vermelho','Plano de Ação']).fillna(0).astype(int)

# ============================================================================
# 7. RESUMO NO TERMINAL
# ============================================================================
if __name__ == '__main__':
    for nome, corte in [('INDICAÇÕES', CORTE_INDIC), ('CONTAS', CORTE_CONTAS), ('CRED', CORTE_CRED)]:
        ia, fa, ja, fj, n = janela_par(corte)
        print(f"{nome}: {n} DU | Ago {ia}..{fa} | Jul {ja}..{fj}")

    print("\n===== TOTAIS PRESENCIAL (todas coordenações) =====")
    # Indicações (FVE)
    ia, fa, ja, fj, n = janela_par(CORTE_INDIC)
    e = FVE['proj'] == 'Presencial'
    print(f"  {'Indicações':16} Jul {total_unico(FVE,'dt_indic',ja,fj,e):5} -> Ago {total_unico(FVE,'dt_indic',ia,fa,e):5}")
    # Contas abertas (PRODUÇÃO, DataAberturaConta)
    ia, fa, ja, fj, n = janela_par(CORTE_CONTAS); pres = PROD['proj']=='Presencial'
    jul = PROD[_mask_contas(ja,fj)&pres]['cnpj'].nunique(); ago = PROD[_mask_contas(ia,fa)&pres]['cnpj'].nunique()
    print(f"  {'Contas abertas':16} Jul {jul:5} -> Ago {ago:5}  ({(ago/jul-1)*100:+.0f}%)")
    # Credenciamento (PRODUÇÃO, DataCredenciamento)
    ia, fa, ja, fj, n = janela_par(CORTE_CRED)
    jm=(PROD['Produto']=='CREDENCIAMENTO')&(PROD['Status'].isin(STATUS_PROD))&pres
    jul=PROD[jm&(PROD['DataCredenciamento']>=ja)&(PROD['DataCredenciamento']<=fj)]['cnpj'].nunique()
    ago=PROD[jm&(PROD['DataCredenciamento']>=ia)&(PROD['DataCredenciamento']<=fa)]['cnpj'].nunique()
    print(f"  {'Credenciamento':16} Jul {jul:5} -> Ago {ago:5}  ({(ago/jul-1)*100:+.0f}%)")

    at_a, _ = atuando(UA); at_j, _ = atuando(UJ, fim_janela=date(ANO, MES_ANT, du_mes_cheio(ANO,MES_ANT)[-1].day))
    # atuando presencial: coordenadores presenciais
    print("\n  Atuando (consultores) — total base:")
    print("   Atual:", int(at_a.sum()), " Julho:", int(at_j.sum()))

    print("\n===== POR COORDENAÇÃO (contas abertas, Presencial) =====")
    ia, fa, ja, fj, n = janela_par(CORTE_CONTAS)
    jul = contas_unico(ja,fj).xs('Presencial',level=2,drop_level=True).groupby(level=0).sum()
    ago = contas_unico(ia,fa).xs('Presencial',level=2,drop_level=True).groupby(level=0).sum()
    comp = pd.DataFrame({'jul':jul,'ago':ago}).fillna(0).astype(int)
    comp['var%'] = ((comp['ago']/comp['jul']-1)*100).round(0)
    print(comp.sort_values('ago',ascending=False).to_string())
