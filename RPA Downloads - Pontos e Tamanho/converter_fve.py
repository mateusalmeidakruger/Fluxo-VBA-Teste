r"""Converte o FVE baixado em Excel para o CSV que o validador lê.

Formato de saída (igual ao FVE AK.csv de hoje): separador ;, campos entre aspas (vazio sem aspas), LF,
UTF-8 sem BOM, datas dd-mm-aaaa, CPF PROMOTOR com 11 e CNPJ CORBAN com 14 dígitos.

Uso avulso:  python converter_fve.py "arquivo.xlsx" "FVE AK.csv"
"""
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

COLUNAS_DATA = ['DATA INDICACAO', 'DATA ULTIMA ATUALIZACAO']
# Só as chaves que os fluxos cruzam; os demais campos ficam como o Santander manda (ele não completa zeros).
DIGITOS = {'CPF PROMOTOR': 11, 'CNPJ CORBAN': 14}


def _texto(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ''
    if isinstance(v, (datetime, date, pd.Timestamp)):
        return v.strftime('%d-%m-%Y')
    if isinstance(v, float) and v.is_integer():
        return str(int(v))  # 12345.0 -> 12345 (Excel guarda número como float)
    return str(v)


def converter(xlsx, csv_saida):
    df = pd.read_excel(xlsx, dtype=object)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.map(_texto)
    for col in COLUNAS_DATA:
        if col in df.columns:  # data que veio como texto aaaa-mm-dd vira dd-mm-aaaa
            iso = df[col].str.match(r'^\d{4}-\d{2}-\d{2}')
            df.loc[iso, col] = pd.to_datetime(df.loc[iso, col].str[:10]).dt.strftime('%d-%m-%Y')
    for col, n in DIGITOS.items():
        if col in df.columns:
            num = df[col].str.fullmatch(r'\d+')
            df.loc[num, col] = df.loc[num, col].str.zfill(n)
    # Igual ao arquivo do Santander: campo com valor entre aspas, campo vazio sem aspas, quebra LF.
    campo = lambda s: '"' + s.replace('"', '""') + '"' if s else ''
    with open(csv_saida, 'w', encoding='utf-8', newline='\n') as f:
        for linha in [list(df.columns)] + df.values.tolist():
            f.write(';'.join(campo(s) for s in linha) + '\n')
    return len(df)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(f'{converter(Path(sys.argv[1]), Path(sys.argv[2]))} linhas convertidas')
