"""Gera um HTML demo do boletim Produção Parceiro Santander com dados
completamente fictícios, todos os status e todos os casos de evolução."""
import os
import sys
import webbrowser
from datetime import date, timedelta

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJETO_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, PROJETO_DIR)

from calculo.calculo_producao import STAGE_META, _INDICE_DEAD_END
from render.render_producao import render_html_producao

PASTA_SAIDA = os.path.join(PROJETO_DIR, 'dashboards')

EXECUTIVOS = [
    ('00000000001', 'Ana Oliveira'),
    ('00000000002', 'Bruno Santos'),
    ('00000000003', 'Carla Mendes'),
]

HOJE = date.today()

LINHAS_DEMO = [
    # Progresso: EM ABERTURA - WEB → ETAPA CLIENTE
    {'exec': 0, 'cnpj': 11111111000101, 'status': 'ETAPA CLIENTE',      'ant': 'EM ABERTURA - WEB',     'mudanca': 'progresso', 'dias': 2},
    # Progresso: ETAPA CLIENTE → DEVOLUÇÃO
    {'exec': 0, 'cnpj': 22222222000102, 'status': 'DEVOLUCAO',          'ant': 'ETAPA CLIENTE',         'mudanca': 'progresso', 'dias': 5},
    # Progresso: DEVOLUÇÃO → EM ANÁLISE
    {'exec': 1, 'cnpj': 33333333000103, 'status': 'EM ANALISE',         'ant': 'DEVOLUCAO',             'mudanca': 'progresso', 'dias': 7},
    # Progresso: EM ANÁLISE → AGUARDANDO LIBERAÇÃO
    {'exec': 1, 'cnpj': 44444444000104, 'status': 'AGUARDANDO LIBERACAO','ant': 'EM ANALISE',           'mudanca': 'progresso', 'dias': 10},
    # Progresso: AGUARDANDO LIBERAÇÃO → APROVADA
    {'exec': 2, 'cnpj': 55555555000105, 'status': 'APROVADA',           'ant': 'AGUARDANDO LIBERACAO',  'mudanca': 'progresso', 'dias': 12},
    # Progresso: APROVADA → CONTA ABERTA
    {'exec': 2, 'cnpj': 66666666000106, 'status': 'CONTA ABERTA',       'ant': 'APROVADA',              'mudanca': 'progresso', 'dias': 15},
    # Progresso: EM ABERTURA - WEB → EM ANÁLISE (pulou etapas)
    {'exec': 0, 'cnpj': 77777777000107, 'status': 'EM ANALISE',         'ant': 'EM ABERTURA - WEB',     'mudanca': 'progresso', 'dias': 3},
    # Progresso: EM ANÁLISE → CONTA ABERTA (direto)
    {'exec': 1, 'cnpj': 88888888000108, 'status': 'CONTA ABERTA',       'ant': 'EM ANALISE',            'mudanca': 'progresso', 'dias': 20},
    # Novo: não existia no snapshot anterior
    {'exec': 2, 'cnpj': 99999999000109, 'status': 'EM ABERTURA - WEB',  'ant': None,                    'mudanca': 'novo',      'dias': 1},
    # Outro novo
    {'exec': 0, 'cnpj': 10101010000110, 'status': 'ETAPA CLIENTE',      'ant': None,                    'mudanca': 'novo',      'dias': 0},
    # Sem mudança (mesmo status)
    {'exec': 1, 'cnpj': 12121212000112, 'status': 'AGUARDANDO LIBERACAO','ant': None,                   'mudanca': None,        'dias': 8},
    # Sem mudança
    {'exec': 2, 'cnpj': 13131313000113, 'status': 'EM ANALISE',         'ant': None,                    'mudanca': None,        'dias': 14},
]

NOMES_REPRESENTANTES = [
    'Ricardo Ferreira', 'Juliana Costa', 'Marcos Almeida', 'Patrícia Lima',
    'Fernando Rocha', 'Camila Barbosa', 'Thiago Nunes', 'Letícia Souza',
    'Rafael Pereira', 'Daniela Martins', 'Gustavo Ribeiro', 'Isabela Castro',
]


def _meta(status_texto):
    chave = status_texto.strip().upper()
    m = STAGE_META.get(chave)
    if m:
        return {**m, 'label': m['label'] or status_texto.strip().title()}
    return {'indice': 0, 'label': status_texto.strip().title(), 'icone': 'info'}


def main():
    linhas = []
    for i, d in enumerate(LINHAS_DEMO):
        cpf, nome_exec = EXECUTIVOS[d['exec']]
        meta = _meta(d['status'])
        dt_ind = pd.Timestamp(HOJE - timedelta(days=d['dias']))
        dt_atu = pd.Timestamp(HOJE - timedelta(days=max(0, d['dias'] - 1)))
        linhas.append({
            'executivo_cpf': cpf,
            'executivo_nome': nome_exec,
            'cnpj': d['cnpj'],
            'cnpj_norm': str(d['cnpj']).zfill(14),
            'data_indicacao': dt_ind,
            'data_atualizacao': dt_atu,
            'status_texto': d['status'],
            'bucket': _bucket(d['status']),
            'stage': meta,
            'mudanca': d['mudanca'],
            'status_anterior': d['ant'],
            'representante_nome': NOMES_REPRESENTANTES[i],
            'representante_ddd': 11,
            'representante_telefone': 962960000 + i,
            'representante_email': f'{NOMES_REPRESENTANTES[i].split()[0].lower()}@email.com',
        })

    from collections import Counter
    buckets = Counter(l['bucket'] for l in linhas)

    kpi = {
        'titular': {'nivel': 'supervisor', 'nome': 'SUPERVISOR DEMO', 'matricula': '000000'},
        'executivos': [{'cpf': cpf, 'nome': nome} for cpf, nome in EXECUTIVOS],
        'status_presentes': sorted({l['status_texto'] for l in linhas}),
        'linhas': linhas,
        'resumo': {
            'total': len(linhas),
            'aberta': buckets.get('CONTA_ABERTA', 0),
            'banco': buckets.get('RESP_BANCO', 0),
            'ak': buckets.get('RESP_AK', 0),
            'web': buckets.get('EM_ABERTURA_WEB', 0),
            'negada': buckets.get('DERIVADA_NEGADA', 0),
        },
        'snapshot_hoje': [],
    }

    data_snapshot = HOJE - timedelta(days=1)
    html = render_html_producao(kpi, HOJE.year, HOJE.month, data_ultimo_snapshot=data_snapshot)

    os.makedirs(PASTA_SAIDA, exist_ok=True)
    caminho = os.path.join(PASTA_SAIDA, 'DEMO_ProducaoParceiroSantander.html')
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write(html)

    print(f'Demo gerado: {caminho}')
    webbrowser.open(caminho)


_BUCKET_MAP = {
    'CONTA ABERTA': 'CONTA_ABERTA',
    'APROVADA': 'RESP_BANCO',
    'AGUARDANDO LIBERACAO': 'RESP_BANCO',
    'EM ANALISE': 'RESP_BANCO',
    'DEVOLUCAO': 'RESP_AK',
    'ETAPA CLIENTE': 'RESP_AK',
    'EM ABERTURA - WEB': 'EM_ABERTURA_WEB',
    'NEGADA': 'DERIVADA_NEGADA',
    'DIRECIONADA PARA A AGENCIA': 'DERIVADA_NEGADA',
    'REJEITADA NAO ABRIR - WEB': 'DERIVADA_NEGADA',
}


def _bucket(status):
    return _BUCKET_MAP.get(status.strip().upper(), 'RESP_BANCO')


if __name__ == '__main__':
    main()
