"""Histórico diário do boletim Produção Parceiro Santander — snapshot leve
(CNPJ/executivo/status), um arquivo por dia. Serve para detectar mudanças
de status entre gerações, seguindo o mesmo padrão de historico_gatilho."""
import glob
import os
import re
import shutil
from datetime import date, datetime

import pandas as pd

COLUNAS = ['cnpj', 'executivo_cpf', 'executivo_nome', 'supervisor', 'status', 'stage_indice']
_RE_DATA = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _snapshots_validos(pasta_historico):
    if not os.path.isdir(pasta_historico):
        return []
    todos = sorted(glob.glob(os.path.join(pasta_historico, '*.csv')))
    return [a for a in todos if _RE_DATA.match(os.path.splitext(os.path.basename(a))[0])]


def carrega_ultimo(pasta_historico, antes_de=None):
    """Carrega o snapshot mais recente salvo ATÉ `antes_de` (default: hoje),
    inclusive o próprio dia — assim uma segunda geração no mesmo dia já
    compara com o snapshot que a primeira geração salvou."""
    antes_de = antes_de or date.today()
    arquivos = _snapshots_validos(pasta_historico)
    anteriores = [a for a in arquivos if os.path.splitext(os.path.basename(a))[0] <= antes_de.isoformat()]
    if not anteriores:
        return None
    df = pd.read_csv(anteriores[-1], dtype={'cnpj': str, 'executivo_cpf': str})
    df['stage_indice'] = pd.to_numeric(df['stage_indice'], errors='coerce').fillna(0).astype(int)
    df = df.drop_duplicates(subset='cnpj', keep='last')
    return df.set_index('cnpj')


def data_ultimo_snapshot(pasta_historico, antes_de=None):
    """Retorna a data (date) do último snapshot, ou None."""
    antes_de = antes_de or date.today()
    arquivos = _snapshots_validos(pasta_historico)
    anteriores = [a for a in arquivos if os.path.splitext(os.path.basename(a))[0] <= antes_de.isoformat()]
    if not anteriores:
        return None
    nome = os.path.splitext(os.path.basename(anteriores[-1]))[0]
    return date.fromisoformat(nome)


def _backup_se_existir(caminho, pasta_historico):
    if not os.path.exists(caminho):
        return
    pasta_bak = os.path.join(pasta_historico, '_backup')
    os.makedirs(pasta_bak, exist_ok=True)
    nome_base = os.path.splitext(os.path.basename(caminho))[0]
    ts = datetime.now().strftime('%H%M%S')
    destino = os.path.join(pasta_bak, f'{nome_base}_bak_{ts}.csv')
    shutil.copy2(caminho, destino)


def salva_hoje(pasta_historico, linhas, hoje=None):
    """Grava/atualiza (upsert por CNPJ) o snapshot de hoje.
    Se já existir um arquivo para hoje, cria backup automático antes."""
    if not linhas:
        return
    hoje = hoje or date.today()
    os.makedirs(pasta_historico, exist_ok=True)
    caminho = os.path.join(pasta_historico, f'{hoje.isoformat()}.csv')

    _backup_se_existir(caminho, pasta_historico)

    novo = pd.DataFrame(linhas)
    novo['cnpj'] = novo['cnpj'].astype(str)

    if os.path.exists(caminho):
        existente = pd.read_csv(caminho, dtype={'cnpj': str, 'executivo_cpf': str})
        existente = existente[~existente['cnpj'].isin(novo['cnpj'])]
        final = pd.concat([existente, novo], ignore_index=True)
    else:
        final = novo

    final.to_csv(caminho, index=False, columns=COLUNAS)
