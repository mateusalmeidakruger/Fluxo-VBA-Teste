"""Snapshot de auditoria do selo 'Conta Aberta' do boletim Zerados.

Grava um arquivo Excel por mês, na primeira geração do Zerados no/após o
cutoff (5º dia útil — ver `calculo_zerados.N_DIAS_UTEIS_SELO_CONTA_ABERTA`).
Depois de salvo, NUNCA é sobrescrito: é o registro oficial de quem
conquistou o selo naquele mês, com a composição e o status de cada
consultor da equipe no momento do cálculo — serve de prova caso alguém
questione o resultado depois. No mês seguinte o nome do arquivo muda e um
novo snapshot é criado do zero.
"""
import os
from datetime import date

import pandas as pd

from . import calculo_zerados

MESES_NOME = {
    1: 'Janeiro', 2: 'Fevereiro', 3: 'Marco', 4: 'Abril', 5: 'Maio', 6: 'Junho',
    7: 'Julho', 8: 'Agosto', 9: 'Setembro', 10: 'Outubro', 11: 'Novembro', 12: 'Dezembro',
}


def caminho_snapshot(pasta_historico, ano, mes):
    return os.path.join(pasta_historico, f'Selo_ContaAberta_{MESES_NOME[mes]}_{ano}.xlsx')


def salva_snapshot_se_dia_de_divulgacao(pasta_historico, sups, prod, usr, fve_ak, fve_jgk, ano, mes,
                                         hoje=None, log=None):
    """Se hoje já passou do cutoff do selo (estritamente depois, nunca no
    próprio dia) e o snapshot deste mês ainda não existe, calcula e grava.
    Se já existir, não faz nada — o arquivo já salvo é o registro oficial.
    Retorna True se gravou agora, False caso contrário (ainda não é dia, ou
    já tinha sido salvo).

    Por que `hoje <= cutoff` (e não `<`) bloqueia: o banco pode processar
    uma conta durante a noite do próprio dia do cutoff, depois do
    expediente — isso só aparece na base quando ela é baixada de novo no
    dia seguinte. Gerar (e congelar) o selo no próprio dia do cutoff
    correria o risco de fechar o mês ANTES dessa conta aparecer,
    penalizando quem bateu a meta em cima da hora. Por isso o snapshot só
    pode nascer a partir do dia seguinte ao cutoff, quando a base já
    reflete o dia inteiro do cutoff."""
    hoje = hoje or date.today()
    cutoff = calculo_zerados.cutoff_selo(ano, mes)
    if hoje <= cutoff:
        return False

    caminho = caminho_snapshot(pasta_historico, ano, mes)
    if os.path.exists(caminho):
        return False

    resumo_linhas, detalhe_linhas = calculo_zerados.selo_detalhe_todos_supervisores(
        sups, prod, usr, fve_ak, fve_jgk, ano, mes, hoje=hoje)

    os.makedirs(pasta_historico, exist_ok=True)
    resumo_df = pd.DataFrame(resumo_linhas)
    detalhe_df = pd.DataFrame(detalhe_linhas)
    with pd.ExcelWriter(caminho, engine='openpyxl') as writer:
        resumo_df.to_excel(writer, sheet_name='Resumo por Supervisor', index=False)
        detalhe_df.to_excel(writer, sheet_name='Detalhe por Consultor', index=False)

    if log:
        n_conquistaram = int(resumo_df['conquistou_selo'].sum()) if len(resumo_df) else 0
        log(f"Selo Conta Aberta: snapshot de auditoria salvo em "
            f"{os.path.basename(caminho)} ({n_conquistaram} supervisor(es) "
            f"conquistaram — esse arquivo agora é o registro oficial do mês).", 'ok')

    return True
