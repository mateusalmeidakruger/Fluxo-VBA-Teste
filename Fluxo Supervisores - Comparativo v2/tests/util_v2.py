"""Utilitarios de teste do Comparativo v2: fixture de kpis e harness Playwright."""
import os
import pickle

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMINHO_FIXTURE = os.path.join(RAIZ, 'tests', 'fixtures', 'kpis_v2.pkl')


def carrega_fixture() -> dict:
    """Kpis reais gerados por dev/gerar_fixture_v2.py (rode-o se o arquivo faltar)."""
    with open(CAMINHO_FIXTURE, 'rb') as f:
        return pickle.load(f)


def abre_pagina(html: str, largura: int):
    """Abre `html` no Edge headless com viewport `largura` x 900. Retorna (browser, page)."""
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.launch(channel='msedge', headless=True)
    except Exception:
        pw.stop()
        raise
    browser._pw_ref = pw
    ctx = browser.new_context(viewport={'width': largura, 'height': 900}, device_scale_factor=1)
    page = ctx.new_page()
    page.set_content(html, wait_until='load')
    return browser, page


def fecha(browser):
    pw = getattr(browser, '_pw_ref', None)
    browser.close()
    if pw is not None:
        pw.stop()


def tem_rolagem_lateral(page) -> bool:
    return bool(page.evaluate('document.documentElement.scrollWidth > window.innerWidth'))
