r"""Simulação SEM ENVIO dos boletins da fila (Comparativo, Pontos, Produção x
Supervisor/Coordenador/Empresa) — mesmo caminho do RPA (app_headless), mas
este script não tem etapa de envio nenhuma: só gera em <pasta>\dashboards.

Uso:  python dev/simular_ativos.py [pasta_do_app]   (padrão: a pasta acima de dev/)
"""
import os
import sys
import time
from pathlib import Path

PASTA_APP = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
NIVEIS = ['supervisor', 'coordenador', 'empresa']
MODELOS = ['resumo', 'pontos', 'producao']


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    os.chdir(PASTA_APP)
    sys.path.insert(0, str(PASTA_APP))
    from app_web.app_headless import obter_app

    inst = obter_app()
    cursor = 0
    while not inst._dados_prontos and inst._dados_erro is None:
        time.sleep(2)
    if inst._dados_erro is not None:
        print('ERRO dados:', inst._dados_erro)
        return 1
    problemas = []
    for nivel in NIVEIS:
        for modelo in MODELOS:
            inst._modelo.set(modelo)
            inst._nivel.set(nivel)
            inst._filtro_var.set('Todos')
            inst._ultima_geracao = None
            inst._iniciar_geracao()
            while inst._running:
                time.sleep(2)
            itens, cursor = inst._queue.desde(cursor)
            ger = inst._ultima_geracao or {}
            print(f'{modelo}/{nivel}: {ger.get("ok")} de {ger.get("total")} gerados; falhas={ger.get("falhas")}', flush=True)
            if not ger.get('ok') or ger.get('falhas'):
                problemas.append(f'{modelo}/{nivel}')
                for msg, _tag in itens[-15:]:
                    print('   ', msg)
    print('PROBLEMAS:', problemas or 'nenhum')
    return 2 if problemas else 0


if __name__ == '__main__':
    sys.exit(main())
