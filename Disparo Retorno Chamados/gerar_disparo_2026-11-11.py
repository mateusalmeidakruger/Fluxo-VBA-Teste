"""Retorno dos chamados resolvidos (planilha ABERTURA DE CHAMADOS de 11/11/2026).

Gera envio_2026-11-11.csv/.json e abrir_emails_2026-11-11.html (links mailto,
um por supervisor). Mesmo padrão do disparo de 05/11.
"""
import csv
import json
import os
from urllib.parse import quote

PASTA = os.path.dirname(os.path.abspath(__file__))
DATA = "2026-11-11"
CC = "andressa.fontana@almeidakruger.com.br"
ASSINATURA = "Qualquer dúvida, fico à disposição.\n\nMateus Ferreira\nAnálise de Dados | Almeida Kruger"

# (chamado, consultor, cnpj, motivo da abertura, status, retorno)
# Chamados com Status "Aberto" e resposta preenchida; 2234 (duplicado do 2229) fica de fora.
# 2231, 2236 e 2238 ainda sem resposta.
GRUPOS = [
    {"para": ["carlos.pinho@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Carlos e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2206", "Geise Viana Lira", "26.237.855/0001-24", "Reset do preenchimento",
                "Resetada", "Proposta resetada em 09/11. Agora dá para corrigir os dados do administrador e digitar de novo.")]},
    {"para": ["sheila.andrade@almeidakruger.com.br", "aragon.araujo@almeidakruger.com.br"],
     "saudacao": "Sheila e Aragon",
     "itens": [("#STBR-SPAR-CCPJ-2230", "Eduardo Epifanio dos Santos", "36.436.403/0001-25", "Aguardando liberação",
                "Resetada", "Proposta resetada em 09/11 por erro sistêmico.")]},
    {"para": ["monique.jesus@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Monique e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2225", "Kauane Ribeiro da Silva", "36.948.427/0001-63", "Aguardando liberação",
                "Pendente de atualização cadastral", "A conta não pode ser aberta pelo link digital porque o cliente precisa fazer atualização cadastral.")]},
    {"para": ["rafael.quintanilha@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Rafael e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2227", "Alexandre Roberto de Brito", "69.058.122/0001-35", "Aguardando liberação",
                "Resetada", "Proposta resetada em 09/11 por erro sistêmico.")]},
    {"para": ["leticia.barcelos@almeidakruger.com.br", "marcio.sckio@almeidakruger.com.br"],
     "saudacao": "Letícia e Márcio",
     "itens": [("#STBR-SPAR-CCPJ-2233", "Ione Aparecida Calixto Silva", "55.982.960/0001-96", "Aguardando liberação",
                "Negada", "Proposta de 30/10 negada no mesmo dia por validações internas. Só pode ser digitada de novo a partir de 29/11 (proposta negada não pode ser resetada).")]},
    # Coordenador é o Gustavo Kruger: vai só para a supervisora.
    {"para": ["angela.cometi@almeidakruger.com.br"],
     "saudacao": "Angela",
     "itens": [("#STBR-SPAR-CCPJ-2232", "Viviane Novais Santos", "43.061.741/0001-95", "Aguardando liberação",
                "Negada", "Proposta de 30/10 negada no mesmo dia por validações internas. Só pode ser digitada de novo a partir de 29/11 (proposta negada não pode ser resetada).")]},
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
    html = ("<!doctype html><meta charset=utf-8><title>Retorno chamados 11/11</title>"
            "<body style='font-family:Segoe UI;max-width:800px;margin:24px auto;line-height:1.5'>"
            "<h2>Retorno dos chamados resolvidos (11/11)</h2>"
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
