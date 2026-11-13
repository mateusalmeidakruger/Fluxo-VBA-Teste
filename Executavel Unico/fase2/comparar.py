r"""Compara a saída da Fase 2 com a do fluxo antigo no mesmo dia (só lê o .xlsm e o OneDrive).

Uso:  python comparar.py pendente_credenciamento

1. Roda o fluxo novo com a MESMA Resposta que o hub usou (Resposta_*.xlsx gravada na última execução).
2. Geral novo  x  aba Geral do .xlsm (o resultado do Power Query na última atualização).
3. Cada planilha por coordenador  x  a que o fluxo antigo gravou HOJE no OneDrive: valores e visual.
"""
import importlib
import os
import sys
from datetime import date, datetime

import openpyxl
import pandas as pd

from ak_core import config


ORDEM_DIFERENTE = []


def normalizar(df):
    out = df.copy()
    for c in out.columns:
        s = out[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            out[c] = s.dt.strftime('%Y-%m-%d')
        else:
            out[c] = s.map(lambda v: None if pd.isna(v) else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)))
    return out.reset_index(drop=True)


def diferencas(novo, antigo, rotulo):
    erros = []
    if list(novo.columns) != list(antigo.columns):
        return [f'{rotulo}: colunas diferentes {list(novo.columns)} x {list(antigo.columns)}']
    if len(novo) != len(antigo):
        erros.append(f'{rotulo}: {len(novo)} linhas no novo x {len(antigo)} no antigo')
    a, b = normalizar(novo).fillna('<vazio>'), normalizar(antigo).fillna('<vazio>')
    # A ordem das linhas do Power Query sai da junção (Table.NestedJoin), sem regra de negócio;
    # o fluxo novo mantém a ordem do Portal. Compara o conteúdo com as duas ordenadas igual.
    if not a.equals(b):
        a = a.sort_values(list(a.columns), ignore_index=True)
        b = b.sort_values(list(b.columns), ignore_index=True)
        ORDEM_DIFERENTE.append(rotulo)
    n = min(len(a), len(b))
    dif = a.iloc[:n] != b.iloc[:n]
    for c in a.columns:
        linhas = dif.index[dif[c]].tolist()
        if linhas:
            i = linhas[0]
            erros.append(f'{rotulo}: coluna "{c}" difere em {len(linhas)} linha(s); 1ª linha {i + 2}: '
                         f'novo={a.at[i, c]!r} antigo={b.at[i, c]!r}')
    return erros


def visual(caminho):
    ws = openpyxl.load_workbook(caminho).active
    cab = [(c.value, c.fill.fgColor.theme if c.fill.fgColor.type == 'theme' else c.fill.fgColor.rgb,
            c.font.b, c.font.sz) for c in ws[1]]
    fmt = [c.number_format for c in ws[2]] if ws.max_row > 1 else []
    larg = [round(ws.column_dimensions[c.column_letter].width or 0, 1) for c in ws[1]]
    return {'aba': ws.title, 'cabecalho': cab, 'formatos': fmt, 'larguras': larg,
            'filtro': ws.auto_filter.ref, 'fonte_dados': (ws['A2'].font.name, ws['A2'].font.sz) if ws.max_row > 1 else None}


def main(chave):
    mod = importlib.import_module(f'fluxos.{chave}')
    cfg = config.fluxo(chave)
    print(f'=== {cfg["nome"]}: rodando o fluxo novo com a Resposta do hub\n')
    r = mod.rodar(origem_resposta='antiga', log=lambda m: print('  ' + m))
    problemas = []

    print('\n=== Geral novo x aba Geral do .xlsm')
    antigo = pd.read_excel(cfg['xlsm_antigo'], sheet_name='Geral', engine='calamine')
    p = diferencas(r['geral'], antigo, 'Geral')
    print('  IGUAL' if not p else '\n'.join('  ' + x for x in p))
    problemas += p

    print('\n=== Planilhas por coordenador x OneDrive (só as gravadas hoje pelo fluxo antigo)')
    hoje = date.today()
    for nome, destino in r['plano']:
        if datetime.fromtimestamp(os.path.getmtime(destino)).date() != hoje:
            print(f'  {nome}: o arquivo do OneDrive não é de hoje, pulei')
            continue
        novo_arq = r['gerados'][nome]
        p = diferencas(pd.read_excel(novo_arq), pd.read_excel(destino), nome)
        vn, va = visual(novo_arq), visual(destino)
        p += [f'{nome}: visual "{k}" difere: novo={vn[k]} antigo={va[k]}' for k in vn if vn[k] != va[k]]
        print(f'  {nome}: ' + ('IGUAL (valores e visual)' if not p else '\n    ' + '\n    '.join(p)))
        problemas += p
    if r['sem_destino']:
        print(f'  Sem destino no OneDrive (o hub também apaga): {", ".join(r["sem_destino"])}')

    if ORDEM_DIFERENTE:
        print(f'\nObs.: mesmas linhas em outra ordem (o novo segue a ordem do Portal): {", ".join(ORDEM_DIFERENTE)}')
    print(f'\nRESULTADO:{"BATE com o fluxo antigo" if not problemas else f"{len(problemas)} diferença(s)"}')
    return not problemas


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.exit(0 if main(sys.argv[1]) else 1)
