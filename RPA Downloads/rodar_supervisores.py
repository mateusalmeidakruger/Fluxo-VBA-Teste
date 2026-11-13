"""Gera (e, com --enviar, envia) os boletins do Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil) sem abrir tela.

Usa o mesmo objeto do app web (app_web.app_headless.BoletimAppHeadless), então as regras, os
e-mails e o resumo para o Mateus e a Andressa são exatamente os do botão Enviar do app.

Uso:
    python rodar_supervisores.py            só gera em dashboards\\ (nada sai por e-mail)
    python rodar_supervisores.py --enviar   gera e envia cada combinação logo depois de gerar
"""
import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

PASTA_APP = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'

NIVEIS = ['supervisor', 'coordenador', 'empresa']
MODELOS = ['resumo', 'pontos', 'producao']  # Comparativo, Pontos, Produção Santander; Zerados saiu e Pontos voltou a partir de 13/11/2026 (pedido do Mateus, 12/11)
ESPERA_DADOS_S = 600
ESPERA_ETAPA_S = 1800


def log(msg):
    print(f'[{datetime.now():%H:%M:%S}] {msg}', flush=True)


def despeja_log(inst, cursor):
    """Imprime o que o app registrou desde o último cursor e devolve o novo cursor."""
    itens, cursor = inst._queue.desde(cursor)
    for msg, _tag in itens:
        print(f'    {msg}', flush=True)
    return cursor


def espera_parar(inst, cursor, limite_s):
    fim = time.time() + limite_s
    while inst._running:
        if time.time() > fim:
            inst._cancel = True
            raise TimeoutError(f'passou de {limite_s // 60} min')
        cursor = despeja_log(inst, cursor)
        time.sleep(2)
    return despeja_log(inst, cursor)


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--enviar', action='store_true', help='Envia os e-mails depois de gerar cada combinação')
    args = ap.parse_args()

    os.chdir(PASTA_APP)
    sys.path.insert(0, str(PASTA_APP))
    from app_web.app_headless import obter_app

    log(f'Carregando dados de {PASTA_APP / "dados"}')
    inst = obter_app()
    cursor = 0
    fim = time.time() + ESPERA_DADOS_S
    while not inst._dados_prontos and inst._dados_erro is None:
        if time.time() > fim:
            log('ERRO: os dados não carregaram em 10 min')
            return 1
        cursor = despeja_log(inst, cursor)
        time.sleep(2)
    cursor = despeja_log(inst, cursor)
    if inst._dados_erro is not None:
        log(f'ERRO ao carregar os dados: {inst._dados_erro}')
        return 1

    problemas = []
    for nivel in NIVEIS:
        for modelo in MODELOS:
            rotulo = f'{modelo}/{nivel}'
            log(f'Gerando {rotulo}')
            inst._modelo.set(modelo)
            inst._nivel.set(nivel)
            inst._filtro_var.set('Todos')
            inst._ultima_geracao = None
            try:
                inst._iniciar_geracao()
                cursor = espera_parar(inst, cursor, ESPERA_ETAPA_S)
            except TimeoutError as e:
                problemas.append(f'{rotulo}: geração {e}')
                log(f'ERRO: {rotulo} geração {e}')
                continue
            ger = inst._ultima_geracao or {}
            if ger.get('falhas'):
                problemas.append(f'{rotulo}: {len(ger["falhas"])} pulado(s)/falho(s) na geração')
            if not ger.get('ok'):
                problemas.append(f'{rotulo}: nenhum boletim gerado')
                log(f'AVISO: {rotulo} não gerou boletim')
                continue
            log(f'{rotulo}: {ger["ok"]} de {ger["total"]} gerados')
            if not args.enviar:
                continue
            log(f'Enviando {rotulo}')
            inst._ultimo_resumo = None
            try:
                inst._iniciar_envio_lista(list(inst._boletins))
                cursor = espera_parar(inst, cursor, ESPERA_ETAPA_S)
            except TimeoutError as e:
                problemas.append(f'{rotulo}: envio {e}')
                log(f'ERRO: {rotulo} envio {e}')
                continue
            res = inst._ultimo_resumo or {}
            if res.get('falhas'):
                problemas.append(f'{rotulo}: {len(res["falhas"])} falha(s) no envio')
            log(f'{rotulo}: {res.get("ok", 0)} de {res.get("total", 0)} e-mail(s) enviado(s)')

    if problemas:
        log('Concluído com problemas:')
        for p in problemas:
            log(f'  - {p}')
        return 2
    log('Concluído sem problemas.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
