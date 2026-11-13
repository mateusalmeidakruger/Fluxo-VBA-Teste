"""Nível Coordenador de UM coordenador de férias pela cópia "Credenciamento & dia útil" (a que a fila usa),
gerado pelo próprio app headless e enviado para quem cobre. Nada do Fluxo é alterado:
- o coordenador escolhido conta como ATIVO só neste processo;
- o histórico (gatilho/produção) NÃO é gravado, para não trocar o snapshot do dia por um parcial;
- correção em memória do pandas 3 no credenciamento (série só com NaT em .dt.date fica datetime64).

Uso: python -B coordenador_ferias_v2.py "MARCIO SCKIO" resumo,pontos,producao             só gera
     python -B coordenador_ferias_v2.py "MARCIO SCKIO" resumo,pontos,producao --enviar <email> "<Primeiro>"
"""
import os
import sys
import time
from pathlib import Path

import pandas as pd

APP = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'
os.chdir(APP)
sys.path.insert(0, str(APP))
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(errors='replace')

import interface  # noqa: E402
from calculo import calculo, calculo_resumo as cr  # noqa: E402
from enviar import enviar_email  # noqa: E402

COORD = sys.argv[1]
MODELOS = sys.argv[2].split(',')
ENVIAR = '--enviar' in sys.argv
if ENVIAR:
    i = sys.argv.index('--enviar')
    EMAIL, PRIMEIRO = sys.argv[i + 1], sys.argv[i + 2]

ROTULOS = {'resumo': 'Comparativo', 'pontos': 'Pontos', 'producao': 'Produção Parceiro Santander',
           'zerados': 'Acompanhamento Zerados', 'gatilho': 'Gatilho'}


def _credenciamentos_no_periodo(prod, matriculas, intervalo, nome_atribuicao=None, campo_atribuicao=None):
    d = cr._credenciamentos_portal(prod, matriculas, nome_atribuicao, campo_atribuicao)
    if len(d) == 0:
        return 0
    inicio, fim = intervalo
    datas = pd.to_datetime(d['DataCredenciamento'], errors='coerce').dt.normalize()
    return int(d[(datas >= pd.Timestamp(inicio)) & (datas <= pd.Timestamp(fim))]['Cnpj'].nunique())


cr._credenciamentos_no_periodo = _credenciamentos_no_periodo

_status_original = calculo.status_pessoa


def _status(row):
    if row is not None and str(row.get('NomeUsuario', '')).strip().upper() == COORD.upper():
        return 'ATIVO'
    return _status_original(row)


calculo.status_pessoa = _status
interface.historico_producao.salva_hoje = lambda *a, **k: None
interface.historico_gatilho.salva_hoje = lambda *a, **k: None


def espera(inst, cursor):
    while inst._running:
        itens, cursor = inst._queue.desde(cursor)
        for msg, _ in itens:
            print(f'    {msg}', flush=True)
        time.sleep(2)
    itens, cursor = inst._queue.desde(cursor)
    for msg, _ in itens:
        print(f'    {msg}', flush=True)
    return cursor


def main():
    from app_web.app_headless import obter_app
    inst = obter_app()
    while not inst._dados_prontos and inst._dados_erro is None:
        time.sleep(2)
    if inst._dados_erro is not None:
        print(f'ERRO ao carregar dados: {inst._dados_erro}')
        return 1
    mes_nome, ano = interface.MESES[inst._mes], inst._ano
    cursor, arquivos = 0, []
    for modelo in MODELOS:
        inst._modelo.set(modelo)
        inst._nivel.set('coordenador')
        inst._filtro_var.set(COORD)
        inst._ultima_geracao = None
        inst._iniciar_geracao()
        cursor = espera(inst, cursor)
        meus = [b for b in inst._boletins if str(b['nome']).strip().upper() == COORD.upper()]
        if len(meus) != 1:
            print(f'ERRO: {modelo} gerou {len(meus)} boletim(ns) do {COORD}; nada enviado.')
            return 2
        arquivos.append((modelo, meus[0]['pdf']))
        print(f'OK {modelo}: {meus[0]["pdf"]}')
    if not ENVIAR:
        return 0
    for modelo, arq in arquivos:
        label = ROTULOS.get(modelo, modelo)
        assunto = f"{label} {mes_nome} {ano} — Coordenação {COORD.title()} — Almeida Kruger"
        corpo = (f"Oi, {PRIMEIRO}!\n\n"
                 f"Segue em anexo o {label} consolidado da coordenacao do {COORD.title()} em {mes_nome}/{ano}."
                 f"\n\n{interface.INSTRUCAO_HTML}\n\n{interface.AVISO_CONTATO}\n\nAbraco,\nAnalise de Dados AK")
        enviar_email(EMAIL, assunto, corpo, [arq])
        print(f'Enviado: {assunto} -> {EMAIL}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
