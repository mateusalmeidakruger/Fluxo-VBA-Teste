"""Leitura única da base do dia, com os mesmos tipos que os Power Query aplicam.

Por padrão lê da Central\\Entrada (o que o RPA e o validador usam); cada função aceita um caminho
para ler de outra pasta (ex.: a "Fonte de Dados" do fluxo antigo, para comparar no mesmo dia).
"""
from pathlib import Path

import pandas as pd

from .config import CFG

ENTRADA = Path(CFG['pasta_central']) / 'Entrada'


# ---------------------------------------------------------------- conversões no estilo do Power Query

def inteiro(serie):
    """Int64.Type: número inteiro; o que não converte fica vazio (no PQ viraria célula de erro)."""
    return pd.to_numeric(serie, errors='coerce').round().astype('Int64')


def data(serie, dayfirst=False):
    """type date: só a data, sem hora."""
    return pd.to_datetime(serie, errors='coerce', dayfirst=dayfirst).dt.normalize()


def texto(serie):
    """type text: número vira texto, vazio continua vazio."""
    return serie.map(lambda v: v if pd.isna(v) or isinstance(v, str) else str(v))


def ler_xlsx(caminho, aba=0):
    # calamine abre os exports do Portal que o openpyxl recusa (estilos quebrados)
    return pd.read_excel(caminho, sheet_name=aba, engine='calamine')


# ---------------------------------------------------------------- fontes

def ler_producao(caminho=None):
    return ler_xlsx(caminho or ENTRADA / 'Producao.xlsx', 'Dados exportados')


def ler_parcial2(caminho=None):
    return ler_xlsx(caminho or ENTRADA / 'Parcial2.xlsx', 'Dados exportados')


def ler_pendentes(caminho=None):
    """Contas Pendentes de Credenciamento: vem do Portal com TODOS os status (filtrar no fluxo)."""
    return ler_xlsx(caminho or ENTRADA / 'Contas_Pendentes_Credenciamento.xlsx', 'Dados exportados')


def ler_csv_fve(caminho):
    for cod in ('utf-8-sig', 'latin-1'):
        try:
            return pd.read_csv(caminho, sep=';', dtype=str, encoding=cod)
        except UnicodeDecodeError:
            continue
    raise ValueError(f'FVE não abriu em utf-8 nem latin-1: {caminho}')


def ler_fve(caminho_ak=None, caminho_jgk=None, com_jgk=True):
    """FVE AK (+ JGK) num DataFrame só, com a coluna Origem = AK/JGK."""
    partes = [ler_csv_fve(caminho_ak or ENTRADA / 'FVE AK.csv').assign(Origem='AK')]
    if com_jgk:
        jgk = caminho_jgk or next((p for p in (ENTRADA / 'FVE JGK.csv', ENTRADA / 'FVE - JGK.csv') if p.exists()), None)
        if jgk:
            partes.append(ler_csv_fve(jgk).assign(Origem='JGK'))
    return pd.concat(partes, ignore_index=True)


def ler_usuarios(pasta=None):
    """Todas as planilhas de Usuários (uma por mês, cada uma com DataRef) empilhadas."""
    pasta = Path(pasta or ENTRADA / 'Usuarios')
    dfs = [ler_xlsx(p) for p in sorted(pasta.glob('*.xlsx')) if not p.name.startswith('~$')]
    return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()
