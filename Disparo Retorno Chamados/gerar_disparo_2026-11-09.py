"""Retorno dos chamados resolvidos (planilha ABERTURA DE CHAMADOS de 09/11/2026).

Gera envio_2026-11-09.csv/.json e abrir_emails_2026-11-09.html (links mailto,
um por supervisor). Mesmo padrão do disparo de 05/11.
"""
import csv
import json
import os
from urllib.parse import quote

PASTA = os.path.dirname(os.path.abspath(__file__))
DATA = "2026-11-09"
CC = "andressa.fontana@almeidakruger.com.br"
ASSINATURA = "Qualquer dúvida, fico à disposição.\n\nMateus Ferreira\nAnálise de Dados | Almeida Kruger"

# (chamado, consultor, cnpj, motivo da abertura, status, retorno)
GRUPOS = [
    {"para": ["pablo.pinheiro@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Pablo e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2209", "Jacira de Souza da Cruz de Oliveira", "48.582.672/0001-89", "Em análise",
                "Resetada", "A proposta de 05/03 consta como finalizada no sistema e pode ser considerada resetada. Causa: erro sistêmico.")]},
    {"para": ["sheila.andrade@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Sheila e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2210", "Fabiane Teixeira Muniz", "63.282.909/0001-08", "Aguardando liberação",
                "Negada", "Proposta de 05/10 negada em 06/10 por validações internas. A redigitação só pode ser feita após 30 dias (proposta negada não pode ser resetada)."),
               ("#STBR-SPAR-CCPJ-2211", "Islane Daniele Alves da Silva", "69.058.868/0001-49", "Aguardando liberação",
                "Negada", "Proposta de 16/10 negada em 19/10 por validações internas. A redigitação só pode ser feita após 30 dias.")]},
    # Coordenador é o Gustavo Kruger: vai só para a supervisora.
    {"para": ["daniele.santiago@almeidakruger.com.br"],
     "saudacao": "Daniele",
     "itens": [("#STBR-SPAR-CCPJ-2212 / #STBR-SPAR-CCPJ-2201", "Beatriz Vitoria Serrano de Farias", "44.451.309/0001-73", "Aguardando liberação",
                "Conta aberta", "A conta foi aberta em 05/11."),
               ("#STBR-SPAR-CCPJ-2213", "Edson dos Reis Silva", "64.666.900/0001-55", "Aguardando liberação",
                "Resetada", "A proposta de 21/09 consta como resetada no sistema.")]},
    {"para": ["eduardo.oliveira@almeidakruger.com.br", "leandro.fidelis@almeidakruger.com.br"],
     "saudacao": "Eduardo e Leandro",
     "itens": [("#STBR-SPAR-CCPJ-2219", "Tauana Graciano", "38.242.684/0001-00", "Aguardando liberação",
                "Devolvida", "Proposta devolvida em 21/10: o documento enviado não é contrato.")]},
    {"para": ["monique.biajante@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Monique e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2224", "Adriana Franco dos Santos", "66.617.327/0001-15", "Aguardando liberação",
                "Conta aberta", "A proposta seguiu o fluxo e a conta foi aberta em 05/11.")]},
    {"para": ["leticia.barcelos@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Letícia e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2226", "Renee Mendes Gomes", "62.177.192/0001-63", "Aguardando liberação",
                "Resetada", "Proposta resetada em 04/11 por erro sistêmico.")]},
    {"para": ["ana.moraes@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Ana Paula e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2086", "Marcelli Freitas Vidal", "67.637.289/0001-25", "Proposta resetada",
                "Resetada", "Proposta resetada por erro sistêmico.")]},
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
    html = ("<!doctype html><meta charset=utf-8><title>Retorno chamados 09/11</title>"
            "<body style='font-family:Segoe UI;max-width:800px;margin:24px auto;line-height:1.5'>"
            "<h2>Retorno dos chamados resolvidos (09/11)</h2>"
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
