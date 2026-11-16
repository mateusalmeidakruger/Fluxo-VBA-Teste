"""Gera abrir_emails_<data>.html com um mailto por coordenação: caminho + link da pasta
"Contestação Outubro" no SharePoint, cópia Andressa Fontana.

Gustavo Kruger e Mariana Freire Kruger NÃO recebem (pedido do Mateus).
Marcio Sckio está de férias: vai para a Letícia Barcelos.
"""
import os
from datetime import date
from pathlib import Path
from urllib.parse import quote

BASE = 'https://almeidakrugerbr.sharepoint.com/Documentos Partilhados/Analítico'
PASTA_SP = Path.home() / 'OneDrive - ALMEIDA KRUGER' / 'Intranet Almeida Kruger - Analítico'
REL = '2026/Novembro/Contestação Outubro'
CC = 'andressa.fontana@almeidakruger.com.br'
DESTINOS = [('ARAGON ARAUJO DE ARAGAO', 'Aragon', 'aragon.araujo@almeidakruger.com.br', False),
            ('LEANDRO AUGUSTO DE PONTES FIDELIS', 'Leandro', 'leandro.fidelis@almeidakruger.com.br', False),
            ('MARCIO SCKIO', 'Letícia', 'leticia.barcelos@almeidakruger.com.br', True)]
SAIDA = os.path.dirname(os.path.abspath(__file__))
DATA = f'{date.today():%Y-%m-%d}'


def url(rel):
    return quote(f'{BASE}/{rel}', safe=':/')


emails = []
for coord, saud, email, ferias in DESTINOS:
    pasta = PASTA_SP / coord / Path(REL)
    arqs = sorted(p.name for p in pasta.glob('*.xlsx'))
    assert arqs, f'sem planilha em {pasta}'
    sp_pasta = f'Analítico > {coord} > 2026 > Novembro > Contestação Outubro'
    intro = (f'Como o Marcio está de férias, segue para você a planilha de contestação de outubro da coordenação dele.'
             if ferias else 'Segue a planilha de contestação de outubro da sua coordenação.')
    corpo = '\n'.join([
        f'Oi, {saud}!', '', intro,
        'Ela já está preenchida com os CNPJs, o status do portal, a data do credenciamento, o motivo e o consultor/supervisor de cada um. '
        'Falta completar as colunas Evidência e Observação.', '',
        'Caminho no SharePoint:', sp_pasta, '',
        'Link da pasta:', url(f'{coord}/{REL}'), '',
        'Link da planilha:', *[url(f'{coord}/{REL}/{a}') + '?web=1' for a in arqs], '',
        'Qualquer dúvida, é só chamar.', '', 'Mateus Ferreira', 'Análise de Dados | Almeida Kruger'])
    assunto = 'Contestação Outubro/26 - Coordenação ' + coord.title()
    emails.append(dict(coord=coord, para=email, cc=CC, assunto=assunto, corpo=corpo))

itens = []
for e in emails:
    href = f"mailto:{e['para']}?cc={quote(e['cc'])}&amp;subject={quote(e['assunto'])}&amp;body={quote(e['corpo'])}"
    corpo_html = e['corpo'].replace('&', '&amp;').replace('<', '&lt;')
    itens.append(f"<li><a href=\"{href}\">{e['coord'].title()} &rarr; {e['para']} (cc {e['cc']})</a>"
                 f"<pre>{corpo_html}</pre></li>")
html = ("<!doctype html><meta charset=utf-8><title>Contestação Outubro - envio</title>"
        "<style>body{font-family:Arial;margin:24px;max-width:900px}li{margin-bottom:24px}"
        "pre{background:#f4f4f4;padding:12px;white-space:pre-wrap}</style>"
        "<h2>Contestação Outubro/26 &mdash; clique para abrir cada e-mail</h2><ol>" + ''.join(itens) + "</ol>")
out = os.path.join(SAIDA, f'abrir_emails_{DATA}.html')
with open(out, 'w', encoding='utf-8') as f:
    f.write(html)
for e in emails:
    print(f"=== {e['para']} | cc {e['cc']} | {e['assunto']}\n{e['corpo']}\n")
print(out)
