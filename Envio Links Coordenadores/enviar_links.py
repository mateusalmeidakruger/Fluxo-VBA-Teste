"""Envia a cada coordenador os links SharePoint das planilhas dos fluxos VBA atualizadas HOJE.

Uso:
    python -B enviar_links.py            só mostra os e-mails (não envia)
    python -B enviar_links.py --enviar   envia (SMTP do Fluxo Supervisores)

Planilha que não foi atualizada hoje fica de fora (evita mandar link de arquivo velho).
O Marcio Sckio está de férias: os links dele vão para a Letícia Barcelos.
"""
import sys
import urllib.parse
from datetime import date, datetime
from pathlib import Path

APP = Path.home() / 'Documents' / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'
sys.path.insert(0, str(APP))
from enviar import enviar_email  # noqa: E402

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(errors='replace')

MESES = ['', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto', 'Setembro',
         'Outubro', 'Novembro', 'Dezembro']
BASE = 'https://almeidakrugerbr.sharepoint.com/Documentos Partilhados/Analítico'
PASTA = Path.home() / 'OneDrive - ALMEIDA KRUGER' / 'Intranet Almeida Kruger - Analítico'
FLUXOS = [('Pendente de Abertura', 'Pendente de Abertura'),
          ('CONTA E ADQ PENDENTE DE ATIVAÇÃO', 'Conta e ADQ Pendente de Ativação'),
          ('Contas Não Digitadas', 'Contas Não Digitadas'),
          ('Pendente Credenciamento', 'Pendente Credenciamento'),
          ('Confirmação Cliente', 'Confirmação Cliente'),
          ('Contas Fora do SLA', 'Contas Fora do SLA')]
EXTRAS = {}
# Gustavo Kruger e Mariana Freire Kruger NÃO recebem (pedido do Mateus, 10/11/2026)
DESTINOS = {'ARAGON ARAUJO DE ARAGAO': ('Aragon', 'ARAGON.ARAUJO@ALMEIDAKRUGER.COM.BR'),
            'LEANDRO AUGUSTO DE PONTES FIDELIS': ('Leandro', 'leandro.fidelis@almeidakruger.com.br'),
            'MARCIO SCKIO': ('Letícia', 'leticia.barcelos@almeidakruger.com.br')}
FERIAS = {'MARCIO SCKIO'}

HOJE = date.today()
DIA = f'{HOJE:%d/%m}'


def link(coord, fluxo, nome):
    rel = f'{coord}/{HOJE.year}/{MESES[HOJE.month]}/{fluxo}/{nome}.xlsx'
    arq = PASTA / rel
    if not arq.exists():
        return None, 'não existe'
    if datetime.fromtimestamp(arq.stat().st_mtime).date() != HOJE:
        return None, f'não foi atualizada hoje ({datetime.fromtimestamp(arq.stat().st_mtime):%d/%m})'
    return urllib.parse.quote(f'{BASE}/{rel}', safe=':/') + '?web=1', None


def corpo(coord, saudacao):
    linhas = [f'Oi, {saudacao}!', '']
    if coord in FERIAS:
        linhas += [f'Como o {coord.title()} está de férias, seguem para você os links das planilhas da coordenação '
                   f'dele, atualizadas hoje ({DIA}):', '']
    else:
        linhas += [f'Seguem os links das planilhas da sua coordenação, atualizadas hoje ({DIA}):', '']
    fora, n = [], 0
    for pasta, rotulo in FLUXOS:
        for nome in [coord] + EXTRAS.get((coord, pasta), []):
            url, motivo = link(coord, pasta, nome)
            extra = '' if nome == coord else f' ({nome.title()})'
            if url:
                linhas += [f'{rotulo}{extra}:', url, '']
                n += 1
            else:
                fora.append(f'{rotulo}{extra}: {motivo}')
    texto = '\n'.join(linhas + ['Qualquer dúvida, é só chamar.', '', 'Mateus Ferreira', 'Análise de Dados | Almeida Kruger'])
    return texto, n, fora


if __name__ == '__main__':
    enviar = '--enviar' in sys.argv
    for coord, (saudacao, email) in DESTINOS.items():
        assunto = f'Planilhas da coordenação - {DIA}' + (f' ({coord.title()})' if coord in FERIAS else '')
        texto, n, fora = corpo(coord, saudacao)
        for f in fora:
            print(f'  [fora] {coord}: {f}')
        if n == 0:
            print(f'PULADO: {coord} (nenhuma planilha de hoje)')
            continue
        if enviar:
            enviar_email(email, assunto, texto)
            print(f'enviado: {coord} -> {email} ({n} links)')
        else:
            print(f'=== {email} | {assunto} | {n} links\n{texto}\n')
