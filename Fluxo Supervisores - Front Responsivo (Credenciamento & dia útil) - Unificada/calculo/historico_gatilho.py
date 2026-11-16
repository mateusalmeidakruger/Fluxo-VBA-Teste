"""Histórico diário do boletim Gatilho — snapshot leve (matrícula/nome/status),
não os PDFs (esses continuam sendo apagados depois do envio, como sempre).
Serve só para o cálculo de evolução dia a dia em calculo_gatilho.py.

Um arquivo por dia (poucos KB cada) — não precisa zipar; um ano inteiro de
histórico pesa menos que um único PDF do boletim Completo.
"""
import glob
import os
from datetime import date

import pandas as pd

COLUNAS = ['matricula', 'nome', 'supervisor', 'status', 'classificacao', 'pontos_conta', 'pontos_cred']


def carrega_ultimo(pasta_historico, antes_de=None):
    """Carrega o snapshot mais recente salvo ANTES de `antes_de` (default:
    hoje) — não precisa ser exatamente ontem, pega o último disponível, o que
    cobre fim de semana/feriado/dia sem geração sem exigir nenhum tratamento
    especial. Retorna DataFrame indexado por matricula (string), ou None se
    não houver nenhum snapshot anterior."""
    antes_de = antes_de or date.today()
    if not os.path.isdir(pasta_historico):
        return None
    arquivos = sorted(glob.glob(os.path.join(pasta_historico, '*.csv')))
    anteriores = [a for a in arquivos if os.path.splitext(os.path.basename(a))[0] < antes_de.isoformat()]
    if not anteriores:
        return None
    df = pd.read_csv(anteriores[-1], dtype={'matricula': str})
    df = df.drop_duplicates(subset='matricula', keep='last')
    return df.set_index('matricula')


def carrega_mes(pasta_historico, ano, mes):
    """Carrega o último snapshot salvo DENTRO do mês (ano, mes) — usado pra
    consultar o resultado fechado do gatilho de um mês encerrado (ex.: o
    Zerados mostrando a previsão de gatilho do mês anterior ao de
    referência). Retorna None se a pasta não existir ou não houver nenhum
    snapshot salvo nesse mês (ex.: geração do Gatilho começou depois)."""
    if not os.path.isdir(pasta_historico):
        return None
    prefixo = f'{ano:04d}-{mes:02d}-'
    arquivos = sorted(glob.glob(os.path.join(pasta_historico, f'{prefixo}*.csv')))
    if not arquivos:
        return None
    df = pd.read_csv(arquivos[-1], dtype={'matricula': str})
    df = df.drop_duplicates(subset='matricula', keep='last')
    return df.set_index('matricula')


def salva_hoje(pasta_historico, linhas, hoje=None):
    """Grava/atualiza (upsert por matrícula) o snapshot de hoje. Chamado a
    cada geração do Gatilho — mesmo filtrada por coordenação, ou gerada mais
    de uma vez no mesmo dia — sem duplicar nem perder quem já estava no
    arquivo de hoje."""
    if not linhas:
        return
    hoje = hoje or date.today()
    os.makedirs(pasta_historico, exist_ok=True)
    caminho = os.path.join(pasta_historico, f'{hoje.isoformat()}.csv')

    novo = pd.DataFrame(linhas)
    novo['matricula'] = novo['matricula'].astype(str)

    if os.path.exists(caminho):
        existente = pd.read_csv(caminho, dtype={'matricula': str})
        existente = existente[~existente['matricula'].isin(novo['matricula'])]
        final = pd.concat([existente, novo], ignore_index=True)
    else:
        final = novo

    final.to_csv(caminho, index=False, columns=COLUNAS)
