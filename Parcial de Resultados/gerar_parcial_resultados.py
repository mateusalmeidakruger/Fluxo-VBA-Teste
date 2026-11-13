"""Parcial de Resultados AK e JGK no modelo das planilhas de Documents\Diária (11/11/2026).

Consolidação da skill parcial-consolidada-ak-v2 + regras do Mateus:
- sem Status REPESCAGEM; CNPJ duplicado removido (fica a 1ª linha);
- AK = Projeto Presencial (NÃO DIGITADO só do FVE AK, como no modelo de 09.11);
- JGK = Projeto Remoto e Remoto_Brasil.
Uso: python gerar_parcial_resultados.py <DD.MM.AAAA>
"""
import copy, glob, sys
from pathlib import Path
import openpyxl, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from parcial_core import consolidar

ROTULO = sys.argv[1]
DOCS = Path.home() / 'Documents'; ENT = DOCS / 'Fluxo VBA Teste' / 'Central' / 'Entrada'
DIARIA = DOCS / 'Diária'; SAIDA = Path.home() / 'Downloads'
PRODUCAO = DOCS / 'Fluxo VBA Teste' / 'Central' / 'Parcial' / 'Producao do Mes.xlsx'
o = consolidar(PRODUCAO,[ENT / 'FVE AK.csv', ENT / 'FVE JGK.csv'],
               [ENT / 'Usuarios' / 'Usuarios_Atual.xlsx', ENT / 'Usuarios' / 'Usuarios_Outubro.xlsx'],
               DIARIA / 'CNPJS de Fora.xlsx', '2026-11')
print('consolidado:', len(o), '| Projeto:', o.Projeto.value_counts(dropna=False).to_dict())
o = o[o.Status != 'REPESCAGEM']
nd_jgk = o.Status.str.startswith('NÃO') & o.Origem.astype(str).str.endswith('FVE JGK.csv')
nd_ak = o.Status.str.startswith('NÃO') & o.Origem.astype(str).str.endswith('FVE AK.csv')
grupos = {'AK': o[(o.Projeto == 'Presencial') & ~nd_jgk],
          'JGK': o[o.Projeto.isin(['Remoto', 'Remoto_Brasil'])]}
print('fora dos dois (sem Projeto):', o.Projeto.isna().sum(), '| JGK com não digitado vindo do FVE AK:',
      (o.Projeto.isin(['Remoto', 'Remoto_Brasil']) & nd_ak).sum(), '| AK não digitado do FVE JGK excluído:', ((o.Projeto == 'Presencial') & nd_jgk).sum())
MODELOS = {'AK': DIARIA / 'Parcial de Resultados - AK - 09.11.2026.xlsx', 'JGK': DIARIA / 'Parcial de Resultados - JGK - 06-11-2026.xlsx'}
for nome, g in grupos.items():
    antes = len(g); g = g.drop_duplicates('CNPJ Novo')
    print(f'{nome}: {len(g)} linhas ({antes - len(g)} duplicados removidos) | Status {g.Status.value_counts().to_dict()} | Projeto {g.Projeto.value_counts().to_dict()}')
    wb = openpyxl.load_workbook(MODELOS[nome]); ws = wb.active
    estilo = [copy.copy(c._style) for c in ws[2]]
    ws.delete_rows(2, ws.max_row)
    for i, r in enumerate(g.itertuples(index=False), start=2):
        cnpj = int(r[0])
        vals = ([202611, cnpj] if nome == 'AK' else ['11/2026', f'{cnpj:014d}']) + \
               [None, None, None, pd.Timestamp(r[6]).to_pydatetime(), r[7], None, None, None, None,
                'ALMEIDA KRUGER' if nome == 'AK' else 'JGK']
        for j, v in enumerate(vals, start=1):
            c = ws.cell(i, j, v); c._style = copy.copy(estilo[j - 1])
    ultima = len(g) + 1
    ws.auto_filter.ref = f'A1:L{ultima}'; ws.freeze_panes = 'A2'
    destino = SAIDA / f'Parcial de Resultados - {nome} - {ROTULO}.xlsx'
    wb.save(destino); print('SALVO:', destino)
