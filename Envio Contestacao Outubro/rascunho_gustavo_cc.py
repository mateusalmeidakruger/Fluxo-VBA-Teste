"""Abre em Rascunhos o e-mail da Contestação Outubro do Gustavo e inclui a Andressa no Cc
(o deeplink do Outlook Web ignora o parâmetro cc)."""
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PERFIL = Path(r'C:\Users\mateus.ferreira\Documents\Fluxo VBA Teste\RPA Downloads\perfil_edge')
SAIDA = Path(__file__).resolve().parent
CC = 'andressa.fontana@almeidakruger.com.br'

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(PERFIL), channel='msedge', headless=False,
                                               viewport={'width': 1400, 'height': 900})
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto('https://outlook.office.com/mail/drafts')
    itens = pg.locator('div[role="option"]', has_text='Contestação Outubro/26 - Coordenação Gustavo Kruger')
    itens.first.wait_for(timeout=60000)
    print('rascunhos com esse assunto:', itens.count())
    itens.first.click()
    cc = pg.locator('div[contenteditable="true"][aria-label="Cc"]')
    cc.wait_for(timeout=30000)
    cc.click()
    pg.keyboard.insert_text(CC)
    time.sleep(1)
    pg.keyboard.press('Enter')
    time.sleep(1)
    pg.locator('div[contenteditable="true"][role="textbox"]').last.click()
    pg.keyboard.press('Control+s')
    time.sleep(4)
    pg.screenshot(path=str(SAIDA / 'rascunho_gustavo_cc.png'))
    ctx.close()
print('ok')
