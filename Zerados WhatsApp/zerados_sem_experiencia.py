"""Consultores ZERADOS de indicação no mês (até a base de hoje), por supervisor, SEM quem está em experiência
(até 90 dias de casa, mesma régua do boletim). Usa o próprio calculo_zerados do Fluxo Supervisores
(cópia Credenciamento & dia útil) só para leitura. Gera um .xlsx em saida\\<data>\\.

Uso: python -B zerados_sem_experiencia.py
"""
import os
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd

APP = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'
SAIDA = Path(__file__).resolve().parent / 'saida' / date.today().isoformat()
os.chdir(APP)
sys.path.insert(0, str(APP))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(errors='replace')

from calculo import calculo_zerados  # noqa: E402


def main():
    from app_web.app_headless import obter_app
    inst = obter_app()
    while not inst._dados_prontos and inst._dados_erro is None:
        time.sleep(2)
    if inst._dados_erro is not None:
        print(f'ERRO ao carregar dados: {inst._dados_erro}')
        return 1
    prod, usr, fve_ak, fve_jgk = inst._prod, inst._usr, inst._fve_ak, inst._fve_jgk
    linhas, resumo = [], []
    for _, sup in inst._sups.iterrows():
        kpi = calculo_zerados.kpis_zerados_supervisor(sup, prod, usr, fve_ak, fve_jgk, inst._ano, inst._mes)
        tab = kpi['tabela']
        elegiveis = [r for r in tab if r['status'] != 'EM EXPERIÊNCIA']
        zer = [r for r in elegiveis if r['indicacoes'] == 0]
        resumo.append({'Coordenador': sup.get('Nome_Coordenador'), 'Supervisor': sup['NomeUsuario'],
                       'Consultores (sem experiência)': len(elegiveis), 'Zerados': len(zer),
                       'Em experiência (fora da lista)': len(tab) - len(elegiveis)})
        for r in zer:
            linhas.append({'Coordenador': sup.get('Nome_Coordenador'), 'Supervisor': sup['NomeUsuario'],
                           'Consultor': r['nome'], 'Matrícula': r['matricula'], 'Situação': r['status'],
                           'Tempo de casa': r['tempo_casa'], 'Contas abertas no mês': r['aberta']})
    det = pd.DataFrame(linhas).sort_values(['Coordenador', 'Supervisor', 'Consultor'])
    res = pd.DataFrame(resumo).sort_values(['Coordenador', 'Supervisor'])
    res['% zerada'] = (res['Zerados'] / res['Consultores (sem experiência)'].where(lambda s: s > 0)).round(3)
    SAIDA.mkdir(parents=True, exist_ok=True)
    arq = SAIDA / f'Zerados_sem_experiencia_{date.today():%d-%m}.xlsx'
    with pd.ExcelWriter(arq) as w:
        res.to_excel(w, sheet_name='Por supervisor', index=False)
        det.to_excel(w, sheet_name='Consultores zerados', index=False)
    print(f'mes ref: {kpi.get("mes_ref")}/{kpi.get("ano_ref")}')
    print(res.to_string(index=False))
    print()
    for sup_nome, g in det.groupby('Supervisor', sort=False):
        print(f'## {sup_nome} ({len(g)})')
        for _, r in g.iterrows():
            print(f'   - {r["Consultor"]} [{r["Situação"]}, {r["Tempo de casa"]}]')
    print(f'\nArquivo: {arq}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
