"""Envia os boletins gerados por gerar_coordenador.py para quem cobre o
coordenador, pelo enviar_email do Fluxo Supervisores (só importado).

Uso: python -B enviar_coordenador.py <pasta_saida> <email> "<Primeiro nome>" "<Coordenador>"
"""
import glob
import os
import sys

sys.path.insert(0, r"C:\Users\mateus.ferreira\Documents\Fluxo Supervisores")
from interface import INSTRUCAO_HTML, AVISO_CONTATO  # noqa: E402
from enviar import enviar_email  # noqa: E402

pasta, email, primeiro, coord = sys.argv[1:5]
ROTULOS = [('Comparativo_', 'Comparativo'), ('Zerados_', 'Acompanhamento Zerados'),
           ('ProducaoParceiroSantander_', 'Produção Parceiro Santander')]

for prefixo, label in ROTULOS:
    arq = glob.glob(os.path.join(pasta, prefixo + '*.html'))[0]
    partes = os.path.basename(arq).split('_')
    mes_nome, ano = partes[-5], partes[-4]
    assunto = f"{label} {mes_nome} {ano} — Coordenação {coord} — Almeida Kruger"
    corpo = (f"Oi, {primeiro}!\n\n"
             f"Segue em anexo o {label} consolidado da coordenacao do {coord} em {mes_nome}/{ano}."
             f"\n\n{INSTRUCAO_HTML}\n\n{AVISO_CONTATO}\n\nAbraco,\nAnalise de Dados AK")
    enviar_email(email, assunto, corpo, [arq])
    print(f"Enviado: {assunto} -> {email}")
