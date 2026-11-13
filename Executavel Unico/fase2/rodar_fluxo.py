r"""Roda um fluxo da Fase 2 em modo teste (saída em fase2\saida_teste, nada vai para o OneDrive).

Uso:
    python rodar_fluxo.py pendente_credenciamento
    python rodar_fluxo.py pendente_credenciamento --resposta-antiga   (usa a Resposta gravada pelo hub)
"""
import importlib
import sys

FLUXOS = ['pendente_credenciamento', 'confirmacao', 'pendente_ativacao', 'fora_sla', 'nao_digitados', 'pendente_abertura']

if __name__ == '__main__':
    args = sys.argv[1:]
    if not args or args[0] not in FLUXOS:
        raise SystemExit(__doc__ + f'\nFluxos disponíveis: {", ".join(FLUXOS)}')
    mod = importlib.import_module(f'fluxos.{args[0]}')
    mod.rodar(origem_resposta='antiga' if '--resposta-antiga' in args else 'onedrive')
