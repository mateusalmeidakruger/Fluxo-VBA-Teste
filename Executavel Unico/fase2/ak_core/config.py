"""Configuração da Fase 2: lê fase2\\config.json (caminhos fora do código)."""
import json
from datetime import date
from pathlib import Path

PASTA_FASE2 = Path(__file__).resolve().parent.parent
CFG = json.loads((PASTA_FASE2 / 'config.json').read_text(encoding='utf-8'))

# O hub usa strftime('%B') com locale pt-BR; aqui o nome vem de uma lista, sem depender do locale.
MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho',
         'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']


def nome_mes(d: date) -> str:
    return MESES[d.month - 1]


def fluxo(chave: str) -> dict:
    return CFG['fluxos'][chave]


def pasta_saida(chave: str, d: date) -> Path:
    p = PASTA_FASE2 / CFG['pasta_saida_teste'] / chave / f'{d:%Y-%m-%d}'
    p.mkdir(parents=True, exist_ok=True)
    return p
