"""Cria no Outlook Web (caixa do Mateus) o rascunho da Contestação Outubro para o Gustavo Kruger
e os supervisores dele, cópia Andressa Fontana. Usa o perfil_edge do RPA Downloads (já logado).
Não envia: só salva em Rascunhos. Pedido do Mateus em 16/11/2026.
"""
import sys
import time
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

PERFIL = Path(r'C:\Users\mateus.ferreira\Documents\Fluxo VBA Teste\RPA Downloads\perfil_edge')
SAIDA = Path(__file__).resolve().parent
BASE = 'https://almeidakrugerbr.sharepoint.com/Documentos Partilhados/Analítico'
REL = 'GUSTAVO KRUGER/2026/Novembro/Contestação Outubro'

PARA = ['j.gustavokruger@almeidakruger.com.br',
        'angela.cometi@almeidakruger.com.br',
        'daniele.santiago@almeidakruger.com.br',
        'danilo.luso@almeidakruger.com.br',
        'rita.bertholino@almeidakruger.com.br',
        'renatosabio7@gmail.com']
CC = ['andressa.fontana@almeidakruger.com.br']
ASSUNTO = 'Contestação Outubro/26 - Coordenação Gustavo Kruger'


def url(rel):
    return quote(f'{BASE}/{rel}', safe=':/')


CORPO = [
    'Oi, Gustavo e equipe!', '',
    'Segue a planilha de contestação de outubro da coordenação.',
    'Ela já está preenchida com os CNPJs, o status do portal, a data do credenciamento, o motivo e o consultor/supervisor de cada um. '
    'Falta completar as colunas Evidência e Observação.', '',
    'Caminho no SharePoint:', 'Analítico > GUSTAVO KRUGER > 2026 > Novembro > Contestação Outubro', '',
    'Link da pasta:', url(REL), '',
    'Link da planilha:', url(f'{REL}/Contestacao_Outubro.xlsx') + '?web=1', '',
    'Qualquer dúvida, é só chamar.', '', 'Mateus Ferreira', 'Análise de Dados | Almeida Kruger']

if '--previa' in sys.argv:
    print('Para:', '; '.join(PARA)); print('Cc:', '; '.join(CC)); print('Assunto:', ASSUNTO); print('\n'.join(CORPO))
    sys.exit()

link = ('https://outlook.office.com/mail/deeplink/compose?to=' + quote(','.join(PARA))
        + '&cc=' + quote(','.join(CC)) + '&subject=' + quote(ASSUNTO))
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PERFIL), channel='msedge', headless=False,
                                               viewport={'width': 1400, 'height': 900})
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto(link)
    corpo = pg.locator('div[contenteditable="true"][aria-label*="Corpo"], div[contenteditable="true"][aria-label*="body"], div[contenteditable="true"][role="textbox"]').last
    corpo.wait_for(timeout=60000)
    time.sleep(3)
    corpo.click()
    pg.keyboard.press('Control+Home')
    for linha in CORPO:
        if linha:
            pg.keyboard.insert_text(linha)
        pg.keyboard.press('Shift+Enter')
    time.sleep(1)
    pg.keyboard.press('Control+s')
    time.sleep(4)
    pg.screenshot(path=str(SAIDA / 'rascunho_gustavo.png'))
    ctx.close()
print('ok', SAIDA / 'rascunho_gustavo.png')
