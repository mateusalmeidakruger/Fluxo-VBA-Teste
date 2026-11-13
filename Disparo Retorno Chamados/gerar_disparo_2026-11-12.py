"""Retorno dos chamados resolvidos (planilha ABERTURA DE CHAMADOS de 12/11/2026).

Gera envio_2026-11-11.csv/.json e abrir_emails_2026-11-11.html (links mailto,
um por supervisor). Mesmo padrão do disparo de 05/11.
"""
import csv
import json
import os
from urllib.parse import quote

PASTA = os.path.dirname(os.path.abspath(__file__))
DATA = "2026-11-12"
CC = "andressa.fontana@almeidakruger.com.br"
ASSINATURA = "Qualquer dúvida, fico à disposição.\n\nMateus Ferreira\nAnálise de Dados | Almeida Kruger"

# (chamado, consultor, cnpj, motivo da abertura, status, retorno)
# Resolvidos informados pelo Mateus em 12/11. Consultor/supervisor de 2247 e 2248 vêm do
# chamados_abertos.csv do RPA; de 2254, 2255 e 2256 vêm da Producao (motivo = StatusLink na abertura).
GRUPOS = [
    {"para": ["carlos.pinho@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Carlos e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2247", "Luis Fernando Neves da Rosa", "37.125.476/0001-69", "Aguardando liberação",
                "Conta aberta", "A proposta iniciada em 05/11 virou conta aberta em 11/11.")]},
    {"para": ["soraya.ramos@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Soraya e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2248", "Pedro Henrique da Silva Melo", "34.535.550/0001-27", "Em análise",
                "Resetada", "A proposta foi resetada em 11/11 por erro sistêmico. Já pode ser digitada de novo.")]},
    {"para": ["leticia.barcelos@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Letícia e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2254", "Camila Carolina Assuncao", "63.498.368/0001-41", "Proposta negada",
                "Negada", "A negativa veio do motor de riscos, por critérios internos de análise do banco."),
               ("#STBR-SPAR-CCPJ-2255", "Camila Carolina Assuncao", "45.993.257/0001-20", "Proposta negada",
                "Negada", "A negativa veio do motor de riscos, por critérios internos de análise do banco.")]},
    {"para": ["monique.jesus@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Monique e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2256", "Vitor Ribeiro da Fonseca", "69.651.846/0001-98", "Proposta negada",
                "Negada", "A proposta de 10/11 foi negada porque excedeu as tentativas de biometria. É preciso esperar cerca de 7 dias para digitar de novo.")]},
]


def montar(g):
    itens = g["itens"]
    motivos = sorted({i[3] for i in itens})
    if len(itens) == 1:
        _, consultor, cnpj, motivo, status, retorno = itens[0]
        assunto = f"Retorno chamado do {cnpj} - {motivo}"
        miolo = (f"O Santander respondeu o chamado aberto para a conta do(a) consultor(a) {consultor}.\n\n"
                 f"CNPJ: {cnpj}\nStatus da proposta: {status}\nRetorno do banco: {retorno}")
    else:
        cnpjs = ", ".join(i[2] for i in itens)
        assunto = f"Retorno chamados dos CNPJs {cnpjs} - {' / '.join(motivos)}"
        blocos = [f"{n}) CNPJ: {cnpj}\nConsultor(a): {consultor}\nStatus da proposta: {status}\nRetorno do banco: {retorno}"
                  for n, (_, consultor, cnpj, _, status, retorno) in enumerate(itens, 1)]
        miolo = (f"O Santander respondeu os {len(itens)} chamados abertos para as contas da equipe:\n\n"
                 + "\n\n".join(blocos))
    corpo = f"Olá, {g['saudacao']}!\n\n{miolo}\n\n{ASSINATURA}"
    return {"chamados": ", ".join(i[0] for i in itens), "para": "; ".join(g["para"]), "cc": CC,
            "assunto": assunto, "corpo": corpo}


def main():
    emails = [montar(g) for g in GRUPOS]
    with open(os.path.join(PASTA, f"envio_{DATA}.json"), "w", encoding="utf-8") as f:
        json.dump(emails, f, ensure_ascii=False, indent=1)
    with open(os.path.join(PASTA, f"envio_{DATA}.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(emails[0]), delimiter=";")
        w.writeheader()
        w.writerows(emails)

    lis = []
    for n, e in enumerate(emails, 1):
        para = ",".join(p.strip() for p in e["para"].split(";"))
        href = f"mailto:{para}?cc={quote(e['cc'])}&amp;subject={quote(e['assunto'])}&amp;body={quote(e['corpo'])}"
        lis.append(f"<li><a href=\"{href}\">{n}. {e['assunto']}</a><br><small>Para: {e['para']} · Cc: {e['cc']}</small></li>")
    html = ("<!doctype html><meta charset=utf-8><title>Retorno chamados 12/11</title>"
            "<body style='font-family:Segoe UI;max-width:800px;margin:24px auto;line-height:1.5'>"
            "<h2>Retorno dos chamados resolvidos (12/11)</h2>"
            "<p>Clique em cada um: o e-mail abre pronto no Outlook. Confira e clique em Enviar.</p>"
            "<ol style='list-style:none;padding:0'>" + "\n".join(lis) + "</ol></body>")
    with open(os.path.join(PASTA, f"abrir_emails_{DATA}.html"), "w", encoding="utf-8") as f:
        f.write(html)

    for e in emails:
        print("=" * 70)
        print("PARA:", e["para"], "| CC:", e["cc"])
        print("ASSUNTO:", e["assunto"])
        print(e["corpo"])


if __name__ == "__main__":
    main()
