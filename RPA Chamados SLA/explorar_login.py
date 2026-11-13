"""Abre o portal, clica em Login e lista os campos da janela de login (não digita nada)."""
from pathlib import Path
from playwright.sync_api import sync_playwright

PASTA = Path(__file__).parent
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    ctx = b.new_context(locale='pt-BR')
    page = ctx.new_page()
    page.goto('https://clients.toolsds.com/chassi/login')
    page.wait_for_load_state('networkidle')
    with page.expect_popup() as info:
        page.get_by_role('button', name='Login').click()
    pop = info.value
    pop.wait_for_load_state('networkidle')
    pop.wait_for_timeout(3000)
    print('URL popup:', pop.url.split('?')[0])
    for fr in pop.frames:
        for el in fr.locator('input, button').all():
            try:
                print(fr.name or 'main', el.evaluate("e => [e.tagName, e.type, e.id, e.name, e.placeholder, e.getAttribute('aria-label'), (e.innerText||'').slice(0,40)].join(' | ')"))
            except Exception as e:
                print('erro', e)
    pop.screenshot(path=str(PASTA / 'prints' / 'login_popup.png'))
    b.close()
