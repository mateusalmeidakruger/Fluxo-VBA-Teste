"""Evolução dos Zerados entre duas bases (ex.: sexta 06/11 x hoje), pelo mesmo cálculo do boletim
(calculo_zerados da cópia Credenciamento & dia útil, só leitura). Fora da lista: quem está em experiência.

Uso: python -B zerados_evolucao.py
     (base anterior = backup de 06/11 da Central; base atual = dados\\ da cópia)

Internamente roda uma vez por base (--foto <pasta_dados> <csv>), porque o app headless carrega uma base por processo.
"""
import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
APP = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'
ANTES = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Central' / 'backups' / '2026-11-09_091952' / 'Fluxo Supervisores'
DEPOIS = APP / 'dados'
SAIDA = AQUI / 'saida' / date.today().isoformat()


def foto(pasta, csv):
    os.chdir(APP)
    sys.path.insert(0, str(APP))
    import interface
    interface.PASTA_DADOS = str(pasta)
    from calculo import calculo_zerados
    from app_web.app_headless import obter_app
    inst = obter_app()
    while not inst._dados_prontos and inst._dados_erro is None:
        time.sleep(2)
    if inst._dados_erro is not None:
        raise SystemExit(f'ERRO ao carregar {pasta}: {inst._dados_erro}')
    linhas = []
    for _, sup in inst._sups.iterrows():
        kpi = calculo_zerados.kpis_zerados_supervisor(sup, inst._prod, inst._usr, inst._fve_ak, inst._fve_jgk,
                                                      inst._ano, inst._mes)
        for r in kpi['tabela']:
            linhas.append({'Coordenador': sup.get('Nome_Coordenador'), 'Supervisor': sup['NomeUsuario'],
                           'Matricula': r['matricula'], 'Consultor': r['nome'], 'Situacao': r['status'],
                           'Tempo de casa': r['tempo_casa'], 'Indicacoes': r['indicacoes'], 'Contas abertas': r['aberta']})
    pd.DataFrame(linhas).to_csv(csv, index=False, encoding='utf-8-sig')
    print(f'{pasta}: {len(linhas)} consultores; FVE até {max(inst._fve_ak["DATA INDICACAO"].max(), inst._fve_jgk["DATA INDICACAO"].max())}')


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    fa, fd = SAIDA / '_foto_antes.csv', SAIDA / '_foto_depois.csv'
    for pasta, csv in ((ANTES, fa), (DEPOIS, fd)):
        subprocess.run([sys.executable, '-B', __file__, '--foto', str(pasta), str(csv)], check=True)
    a, d = pd.read_csv(fa), pd.read_csv(fd)
    m = d.merge(a[['Matricula', 'Indicacoes', 'Contas abertas']], on='Matricula', how='left', suffixes=('', ' sexta'))
    m = m[m['Situacao'] != 'EM EXPERIÊNCIA']
    m['Zerado sexta'] = m['Indicacoes sexta'].fillna(0) == 0
    m['Zerado hoje'] = m['Indicacoes'] == 0
    m['Evolução'] = 'Seguiu indicando'
    m.loc[m['Zerado sexta'] & ~m['Zerado hoje'], 'Evolução'] = 'SAIU DOS ZERADOS'
    m.loc[m['Zerado sexta'] & m['Zerado hoje'], 'Evolução'] = 'Continua zerado'
    m.loc[~m['Zerado sexta'] & m['Zerado hoje'], 'Evolução'] = 'Entrou nos zerados'
    m.loc[m['Indicacoes sexta'].isna(), 'Evolução'] += ' (não estava na base de sexta)'
    m['Indicações no período'] = m['Indicacoes'] - m['Indicacoes sexta'].fillna(0)
    foco = m[m['Zerado sexta'] | m['Zerado hoje']].sort_values(['Coordenador', 'Supervisor', 'Evolução', 'Consultor'])
    res = (m.groupby(['Coordenador', 'Supervisor'])
           .agg(Consultores=('Matricula', 'size'), Zerados_sexta=('Zerado sexta', 'sum'), Zerados_hoje=('Zerado hoje', 'sum'),
                Sairam=('Evolução', lambda s: (s == 'SAIU DOS ZERADOS').sum()),
                Indicacoes_sexta=('Indicacoes sexta', 'sum'), Indicacoes_hoje=('Indicacoes', 'sum'))
           .reset_index())
    arq = SAIDA / f'Zerados_evolucao_sexta_x_{date.today():%d-%m}.xlsx'
    cols = ['Coordenador', 'Supervisor', 'Consultor', 'Situacao', 'Tempo de casa', 'Evolução',
            'Indicacoes sexta', 'Indicacoes', 'Contas abertas sexta', 'Contas abertas']
    with pd.ExcelWriter(arq) as w:
        res.to_excel(w, sheet_name='Por supervisor', index=False)
        foco[cols].rename(columns={'Indicacoes': 'Indicacoes hoje', 'Contas abertas': 'Contas abertas hoje'}) \
            .to_excel(w, sheet_name='Zerados sexta ou hoje', index=False)
    print(res.to_csv(sep='|', index=False))
    print(foco[cols].to_csv(sep='|', index=False))
    print(f'Arquivo: {arq}')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    if len(sys.argv) > 1 and sys.argv[1] == '--foto':
        foto(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        main()
