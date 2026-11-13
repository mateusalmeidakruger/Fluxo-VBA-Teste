"""Equivalente em Python da macro Separar_Abas_Com_Planilha1 (igual nos 6 fluxos VBA).

Uma planilha <COORDENADOR>.xlsx por coordenador, aba "Planilha1", com o visual da aba Geral:
cabeçalho azul (tema 4, -25%) em branco e negrito, colunas de resposta em vermelho, dados em
Aptos Narrow 9, datas em data curta, CNPJ sem notação científica e filtro no cabeçalho.
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.colors import Color
from openpyxl.utils import get_column_letter

FONTE = 'Aptos Narrow'
CAB_AZUL = PatternFill('solid', fgColor=Color(theme=4, tint=-0.249977111117893))
CAB_VERMELHO = PatternFill('solid', fgColor='FFC00000')
COLUNAS_VERMELHAS = {'Resposta Comercial', 'Observação'}


def _valor(v):
    if v is None or v is pd.NA or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    return v.item() if hasattr(v, 'item') else v


def gravar_planilha(df: pd.DataFrame, destino: Path, larguras: dict = None):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Planilha1'
    cols = list(df.columns)
    datas = {c for c in cols if pd.api.types.is_datetime64_any_dtype(df[c])}
    for j, c in enumerate(cols, 1):
        cel = ws.cell(1, j, c)
        cel.font = Font(name=FONTE, size=11, bold=True, color=Color(theme=0))
        cel.fill = CAB_VERMELHO if c in COLUNAS_VERMELHAS else CAB_AZUL
        if larguras and c in larguras:
            ws.column_dimensions[get_column_letter(j)].width = larguras[c]
    fonte_dados = Font(name=FONTE, size=9)
    esq = Alignment(horizontal='left')
    for i, linha in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(linha, 1):
            cel = ws.cell(i, j, _valor(v))
            cel.font = fonte_dados
            cel.alignment = esq
            if cols[j - 1] in datas:
                cel.number_format = 'mm-dd-yy'  # formato 14 do Excel: data curta do Windows (dd/mm/aaaa)
            elif cols[j - 1] == 'CNPJ':
                cel.number_format = '0'
    if len(df):
        ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}{len(df) + 1}'
    wb.save(destino)


def separar_por_coordenador(geral: pd.DataFrame, pasta: Path, larguras: dict = None) -> dict:
    """Uma planilha por coordenador (na ordem em que aparecem), sem os vazios. Devolve {arquivo: caminho}."""
    pasta = Path(pasta)
    coord = geral['Coordenador'].astype('string').str.strip()
    gerados = {}
    for nome in coord.dropna().loc[lambda s: s != ''].unique():
        destino = pasta / f'{nome}.xlsx'
        gravar_planilha(geral[coord == nome], destino, larguras)
        gerados[destino.name] = destino
    return gerados
