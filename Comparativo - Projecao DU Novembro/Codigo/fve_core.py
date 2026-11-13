#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NUCLEO DE DADOS do FVE (Almeida Kruger).

Camada de dados compartilhada usada por Codigo/gerar_dashboard_zerados.py:
dias uteis, janela, cascata de usuarios (subpasta Dados/Usuarios/, por
DataRef), cruzamento por CPF, hierarquia e time ativo.

Escopo: apenas INDICACOES e CONTAS ABERTAS, ambos vindos do FVE do Parceiro
Santander (dados em tempo real). NAO usa Producao.xlsx, nao tem credenciamento
e nao tem gatilho.

Janela: os N dias uteis ja decorridos do mes corrente (o dia de hoje NUNCA
entra, porque ainda esta sendo produzido) contra os N primeiros dias uteis do
mes anterior.

Rode `python3 fve_core.py` para ver os agregados no terminal.
"""
import os, re, glob, calendar, unicodedata
from datetime import date, timedelta

import pandas as pd
import holidays


def _so_data(serie, **kw):
    """Converte para date (vazio = None). Não usa `.dt.date`: no pandas 3,
    quando a coluna inteira é vazia (NaT) ela continua datetime64 e qualquer
    comparação com date quebra ("Invalid comparison ... and date")."""
    s = pd.to_datetime(serie, errors='coerce', **kw)
    return pd.Series([x.date() if pd.notna(x) else None for x in s], index=s.index, dtype=object)

# ============================================================================
# 1. CONFIGURACAO DA RODADA  (detecção automática — aceita --mes N do CLI)
# ============================================================================
import sys as _sys
HOJE = date.today()
_MES_CLI = None
if '--mes' in _sys.argv:
    _idx = _sys.argv.index('--mes')
    if _idx + 1 < len(_sys.argv):
        _MES_CLI = int(_sys.argv[_idx + 1])

if _MES_CLI is not None:
    MES_ATUAL = _MES_CLI
elif HOJE.day <= 5:
    MES_ATUAL = ((HOJE.month - 2) % 12) + 1
else:
    MES_ATUAL = HOJE.month

MES_ANT = ((MES_ATUAL - 2) % 12) + 1
ANO = HOJE.year if MES_ATUAL <= HOJE.month else HOJE.year - 1
_FIM_MES = date(ANO, MES_ATUAL, calendar.monthrange(ANO, MES_ATUAL)[1])
# Leitor de Excel: usa o calamine (mais rápido) se estiver instalado; senão cai
# no openpyxl, que já vem com a instalação padrão do pandas para .xlsx.
try:
    import python_calamine  # noqa: F401
    ENGINE = "calamine"
except ImportError:
    ENGINE = "openpyxl"

_BASE = os.path.dirname(os.path.abspath(__file__))          # .../Codigo
PASTA = os.path.join(_BASE, "..", "Dados")
SAIDA = os.path.join(_BASE, "..", "Saida")

MES_NOME = {1: "janeiro", 2: "fevereiro", 3: "marco", 4: "abril", 5: "maio",
            6: "junho", 7: "julho", 8: "agosto", 9: "setembro",
            10: "outubro", 11: "novembro", 12: "dezembro"}
MES_NOME[3] = "março"

BR = holidays.Brazil()                     # so feriados NACIONAIS (regra AK)

# ============================================================================
# 2. DIAS UTEIS
# ============================================================================
def eh_du(d):
    return d.weekday() < 5 and d not in BR

def du_intervalo(ini, fim):
    out, d = [], ini
    while d <= fim:
        if eh_du(d):
            out.append(d)
        d += timedelta(days=1)
    return out

def primeiros_n_du(ano, mes, n):
    out, d = [], date(ano, mes, 1)
    while len(out) < n:
        if eh_du(d):
            out.append(d)
        d += timedelta(days=1)
    return out

def du_mes_cheio(ano, mes):
    return du_intervalo(date(ano, mes, 1), date(ano, mes, calendar.monthrange(ano, mes)[1]))

def janela():
    """(du_atual, du_anterior) — mesma quantidade de dias uteis nos dois lados."""
    corte = min(HOJE - timedelta(days=1), _FIM_MES)
    du_a = du_intervalo(date(ANO, MES_ATUAL, 1), corte)
    if not du_a:
        raise SystemExit("Nenhum dia util decorrido no mes corrente antes de hoje.")
    du_p = primeiros_n_du(ANO, MES_ANT, len(du_a))
    return du_a, du_p

# ============================================================================
# 3. NORMALIZACAO
# ============================================================================
def norm(s):
    if pd.isna(s):
        return ''
    s = str(s).upper().strip()
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', s)

def digits(s):
    return re.sub(r'\D', '', str(s)) if pd.notna(s) else ''

def cpf11(s):
    return digits(s).zfill(11) if digits(s) else ''

_MINUSC = {'DE', 'DA', 'DO', 'DAS', 'DOS', 'E'}

def titulo(nome):
    """Nome proprio legivel: 'MAYSA SOUZA MOREIRA' -> 'Maysa Souza Moreira'."""
    if nome is None or (isinstance(nome, float) and pd.isna(nome)):
        return ''
    partes = str(nome).strip().split()
    out = []
    for i, p in enumerate(partes):
        pn = norm(p)
        if i > 0 and pn in _MINUSC:
            out.append(p.lower())
        else:
            out.append(p[:1].upper() + p[1:].lower())
    return ' '.join(out)

MARIANA = {'12958', 'REMOTO'}
MARIANA_NOMES = {'MARIANA FREIRE KRUGER', 'MARIANA KRUGER'}

# ============================================================================
# 4. USUARIOS (fonte da verdade de hierarquia, status e projeto)
# ============================================================================
CARGOS_ACIMA = ('COORDENADOR/GERENTE', 'GERENTE', 'SOCIO GERENTE', 'MASTER', 'DIRETOR')

def is_remoto(r):
    """Remoto = equipe da Mariana Kruger. Presencial = todo o resto.

    Atencao: na base de Usuarios os 5 COORDENADORES PRESENCIAIS tambem tem a
    Mariana como Nome_Coordenador (ela esta acima deles na hierarquia). Por isso
    a regra de 'coordenador da pessoa e a Mariana' vale so para quem esta ABAIXO
    do nivel de coordenacao; um coordenador so e Remoto se for a propria Mariana.
    """
    if str(r['Matricula']) in MARIANA:
        return True
    if norm(r['NomeUsuario']) in MARIANA_NOMES:
        return True
    if norm(r['Cargo']) in CARGOS_ACIMA:
        return False
    if str(r['Matricula_Coordenador']) in MARIANA:
        return True
    if norm(r['Nome_Coordenador']) in MARIANA_NOMES:
        return True
    return False

def carrega_usuarios(u):
    """Normaliza um DataFrame de Usuários já lido: projeto, cpf."""
    u = u.copy()
    u['DataAdmissao'] = pd.to_datetime(u['DataAdmissao'], errors='coerce')
    u['DataDesligamento'] = pd.to_datetime(u['DataDesligamento'], errors='coerce')
    u['projeto'] = u.apply(lambda r: 'Remoto' if is_remoto(r) else 'Presencial', axis=1)
    u['cpf'] = u['CPF'].map(cpf11)
    return u

# ---- subpasta Dados/Usuarios/: 1 arquivo por mes, cada um com DataRef -------
def _pasta_usuarios():
    candidatos = [d for d in glob.glob(os.path.join(PASTA, '*'))
                  if os.path.isdir(d) and os.path.basename(d).lower() == 'usuarios']
    if len(candidatos) != 1:
        raise FileNotFoundError(
            f"Esperava exatamente 1 subpasta 'Usuarios' em {PASTA}, encontrei {len(candidatos)}: {candidatos}"
        )
    return candidatos[0]

def _carrega_usuarios_historico():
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

_HIST = _carrega_usuarios_historico()
_DATA_ATUAL = _HIST['DataRef'].max()
UA = _HIST[_HIST['DataRef'] == _DATA_ATUAL].reset_index(drop=True)

_ano_ant = ANO - 1 if MES_ANT > MES_ATUAL else ANO
_data_ant = pd.Timestamp(_ano_ant, MES_ANT, 1)
_up_exato = _HIST[_HIST['DataRef'] == _data_ant]
if _up_exato.empty:
    raise FileNotFoundError(
        f"Não encontrei o snapshot de Usuários com DataRef={_data_ant.date()} (mês anterior, "
        f"{MES_ANT}/{_ano_ant}) em {_pasta_usuarios()}."
    )
UP = _up_exato.reset_index(drop=True)

# ---- cascata: Usuarios_Atual primeiro, senao o snapshot do mes anterior -----
_base = UA.drop_duplicates('cpf').set_index('cpf')
_extra = UP[~UP['cpf'].isin(UA['cpf'])].drop_duplicates('cpf').set_index('cpf').copy()
if not _extra.empty:
    _sup_atual = (UA[(UA['Cargo'] == 'SUPERVISOR') & (UA['DataDesligamento'].isna())]
                  .drop_duplicates('NomeUsuario')
                  .set_index('NomeUsuario')[['Nome_Coordenador', 'projeto']])
    _remap = _extra['Nome_Supervisor'].isin(_sup_atual.index)
    if _remap.any():
        _s = _extra.loc[_remap, 'Nome_Supervisor']
        _extra.loc[_remap, 'Nome_Coordenador'] = _s.map(_sup_atual['Nome_Coordenador'])
        _extra.loc[_remap, 'projeto'] = _s.map(_sup_atual['projeto'])
LK_CPF = pd.concat([_base, _extra])

CAMPOS = ['NomeUsuario', 'Cargo', 'projeto', 'Nome_Supervisor', 'Nome_Coordenador']

def resolve(chave):
    if chave and chave in LK_CPF.index:
        r = LK_CPF.loc[chave]
        if isinstance(r, pd.DataFrame):
            r = r.iloc[0]
        return {c: r[c] for c in CAMPOS}
    return None

def bucket(pessoa):
    """consultor -> supervisao dele; supervisor -> ele mesmo; coordenador -> nivel coordenacao."""
    if pessoa is None:
        return (None, None, None)
    cargo = norm(pessoa['Cargo'])
    if cargo == 'CONSULTOR':
        return (pessoa['Nome_Coordenador'], pessoa['Nome_Supervisor'], pessoa['projeto'])
    if cargo == 'SUPERVISOR':
        return (pessoa['Nome_Coordenador'], pessoa['NomeUsuario'], pessoa['projeto'])
    if cargo in ('COORDENADOR/GERENTE', 'GERENTE'):
        return (pessoa['NomeUsuario'], 'Coordenação', pessoa['projeto'])
    return (pessoa['Nome_Coordenador'], pessoa['Nome_Supervisor'], pessoa['projeto'])

# ============================================================================
# 5. FVE -> indicacoes e contas abertas (cruza por CPF do promotor)
# ============================================================================
def carrega_fve():
    a = pd.read_csv(os.path.join(PASTA, "FVE AK.csv"), sep=';', encoding='latin-1', dtype=str)
    b = pd.read_csv(os.path.join(PASTA, "FVE JGK.csv"), sep=';', encoding='latin-1', dtype=str)
    f = pd.concat([a, b], ignore_index=True)
    f['cpf'] = f['CPF PROMOTOR'].map(cpf11)
    f['dt_indic'] = _so_data(f['DATA INDICACAO'], format='%d-%m-%Y')
    f['dt_atu'] = _so_data(f['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y')
    f['cnpj'] = f['CNPJ EMPRESA'].map(digits)
    f['conta_aberta'] = f['STATUS'].map(norm) == 'CONTA ABERTA'
    at = f['cpf'].map(lambda c: bucket(resolve(c)))
    f['coord'] = at.map(lambda t: t[0])
    f['superv'] = at.map(lambda t: t[1])
    f['proj'] = at.map(lambda t: t[2])
    return f

FVE = carrega_fve()

def _mask(datecol, ini, fim, extra=None):
    m = (FVE[datecol] >= ini) & (FVE[datecol] <= fim)
    if extra is not None:
        m = m & extra
    return m

def total_cnpj(datecol, ini, fim, extra=None):
    """Contagem de CNPJ unico (nunca somar quebras: CNPJ pode repetir entre times)."""
    return FVE[_mask(datecol, ini, fim, extra)]['cnpj'].nunique()

def por_grupo(datecol, ini, fim, nivel, extra=None):
    """nivel = 'coord' ou 'superv'. Devolve Series CNPJ unico por grupo."""
    return FVE[_mask(datecol, ini, fim, extra)].groupby(nivel)['cnpj'].nunique()

def indic(ini, fim, extra=None):
    return total_cnpj('dt_indic', ini, fim, extra)

def contas(ini, fim, extra=None):
    return total_cnpj('dt_atu', ini, fim, extra & FVE['conta_aberta'] if extra is not None else FVE['conta_aberta'])

# ============================================================================
# 6. TIME ATIVO (consultores efetivamente trabalhando)
#    Entra: Cargo = CONSULTOR, sem desligamento e Situacao vazia.
#    NAO entra: desligado, FERIAS, AFASTAMENTO, GESTANTE (regra de 01/09/2026).
#    Mes corrente -> Usuarios_Atual, sem filtro de data (planilha baixada no dia).
#    Mes anterior -> snapshot congelado, com regra de data obrigatoria.
# ============================================================================
def _situacao_vazia(c):
    return c['Situacao'].isna() | (c['Situacao'].astype(str).str.strip() == '')

def time_ativo(u, fim_janela=None):
    """DataFrame dos consultores que estavam de fato trabalhando."""
    c = u[u['Cargo'] == 'CONSULTOR'].copy()
    if fim_janela is None:
        m = c['DataDesligamento'].isna() & _situacao_vazia(c)
    else:
        adm = c['DataAdmissao'].dt.normalize() <= pd.Timestamp(fim_janela)
        des = c['DataDesligamento'].isna() | (c['DataDesligamento'].dt.normalize() > pd.Timestamp(fim_janela))
        m = adm & des & _situacao_vazia(c)
    return c[m]

def produtividade(prod, base):
    """Producao da janela / time ativo do proprio mes. None quando nao ha base."""
    if base is None or base <= 0:
        return None
    return prod / base

# ============================================================================
# 7. CONSULTORES PERDIDOS (explica quedas entre meses)
#    Compara UP (snapshot mes anterior) x UA (atual).
#    Um consultor e "perdido" se estava ativo em UP e agora esta desligado,
#    de ferias, afastado ou gestante em UA — E produziu indicacoes ou contas
#    abertas no mes anterior (mes cheio).
# ============================================================================
_STATUS_MOTIVO = {
    'FERIAS': 'Férias', 'AFASTAMENTO': 'Afastamento',
    'GESTANTE': 'Licença gestante',
}

def consultores_perdidos(ini_ant, fim_ant):
    """Retorna DataFrame com consultores que produziram no mes anterior
    mas nao estao mais ativos no mes corrente.

    Colunas: cpf, NomeUsuario, Cargo, projeto, Nome_Supervisor,
             Nome_Coordenador, motivo, indic_ant, contas_ant.
    """
    # consultores ativos no mes anterior
    ta_p = time_ativo(UP, fim_janela=fim_ant)
    cpfs_ant = set(ta_p['cpf'])

    # consultores ativos agora
    ta_a = time_ativo(UA)
    cpfs_atu = set(ta_a['cpf'])

    # quem sumiu
    perdidos_cpfs = cpfs_ant - cpfs_atu
    if not perdidos_cpfs:
        return pd.DataFrame()

    # produção no mês anterior (mes cheio) por CPF
    mask_indic = (FVE['dt_indic'] >= ini_ant) & (FVE['dt_indic'] <= fim_ant)
    prod_indic = FVE[mask_indic].groupby('cpf')['cnpj'].nunique()

    mask_contas = ((FVE['dt_atu'] >= ini_ant) & (FVE['dt_atu'] <= fim_ant)
                   & FVE['conta_aberta'])
    prod_contas = FVE[mask_contas].groupby('cpf')['cnpj'].nunique()

    rows = []
    for cpf in perdidos_cpfs:
        ic = int(prod_indic.get(cpf, 0))
        ca = int(prod_contas.get(cpf, 0))
        if ic == 0 and ca == 0:
            continue  # sem producao relevante, nao reportar

        # descobrir motivo via UA (se consta la com status/desligamento)
        ua_row = UA[UA['cpf'] == cpf]
        motivo = 'Desligado(a)'
        if not ua_row.empty:
            r = ua_row.iloc[0]
            if pd.notna(r['DataDesligamento']):
                motivo = 'Desligado(a)'
            else:
                sit = norm(str(r.get('Situacao', '')))
                motivo = _STATUS_MOTIVO.get(sit, sit if sit else 'Desligado(a)')
        else:
            # nao consta em UA -> saiu da empresa
            motivo = 'Desligado(a)'

        # dados hierarquicos do snapshot anterior
        up_row = UP[UP['cpf'] == cpf]
        if up_row.empty:
            continue
        p = up_row.iloc[0]
        rows.append({
            'cpf': cpf,
            'NomeUsuario': p['NomeUsuario'],
            'Cargo': p['Cargo'],
            'projeto': p.get('projeto', ''),
            'Nome_Supervisor': p['Nome_Supervisor'],
            'Nome_Coordenador': p['Nome_Coordenador'],
            'motivo': motivo,
            'indic_ant': ic,
            'contas_ant': ca,
        })

    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df = df.sort_values('indic_ant', ascending=False)
    return df

# ============================================================================
# 8. RESUMO NO TERMINAL
# ============================================================================
if __name__ == '__main__':
    du_a, du_p = janela()
    ia, fa, ip, fp = du_a[0], du_a[-1], du_p[0], du_p[-1]
    print(f"Janela: {len(du_a)} dia(s) util(eis)")
    print(f"  {MES_NOME[MES_ATUAL]}: {ia:%d/%m} a {fa:%d/%m}")
    print(f"  {MES_NOME[MES_ANT]}: {ip:%d/%m} a {fp:%d/%m}")
    pres = FVE['proj'] == 'Presencial'
    print("\nPRESENCIAL")
    print(f"  Indicacoes    {indic(ip, fp, pres):5} -> {indic(ia, fa, pres):5}")
    print(f"  Contas abertas{contas(ip, fp, pres):5} -> {contas(ia, fa, pres):5}")
    ta_a = time_ativo(UA)
    ta_p = time_ativo(UP, fim_janela=fp)
    print(f"  Time ativo    {(ta_p['projeto']=='Presencial').sum():5} -> {(ta_a['projeto']=='Presencial').sum():5}")
