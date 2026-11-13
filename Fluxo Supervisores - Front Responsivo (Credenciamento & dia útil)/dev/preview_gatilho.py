"""Script descartável — gera um PDF (e um PNG do banner) de amostra do Gatilho com dados reais."""
import os
import sys

PROJETO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJETO_DIR)

from calculo import calculo
from calculo import calculo_gatilho as cg
from render.render import html_to_pdf
from render.render_gatilho import render_html_gatilho

prod, usr, fve_ak, fve_jgk = calculo.carrega(os.path.join(PROJETO_DIR, 'dados'))
quadrante = cg.calcula_classificacao(prod, usr)

sups = usr[(usr['Cargo'].astype(str).str.upper() == 'SUPERVISOR') & usr['DataDesligamento'].isna()]
sup_row = sups[sups['NomeUsuario'].str.contains('DANILO SAGI', case=False, na=False)].iloc[0]

kpi = cg.kpis_gatilho_supervisor(sup_row, prod, usr, quadrante)
html_str = render_html_gatilho(kpi, 2026, 7)
caminho_pdf = os.path.join(PROJETO_DIR, 'dashboards', '_preview_gatilho.pdf')
html_to_pdf(html_str, caminho_pdf, width='1280px', height='1800px')
print(f'OK: {caminho_pdf}')

from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={'width': 1280, 'height': 500})
    page.set_content(html_str, wait_until='networkidle')
    page.locator('.banner').screenshot(path=os.path.join(PROJETO_DIR, 'dashboards', '_preview_gatilho_banner.png'))
    page.locator('.tbl-wrap').screenshot(path=os.path.join(PROJETO_DIR, 'dashboards', '_preview_gatilho_tabela.png'))
    page.screenshot(path=os.path.join(PROJETO_DIR, 'dashboards', '_preview_gatilho_full.png'), full_page=True)
    browser.close()
print('OK: dashboards/_preview_gatilho_banner.png, _preview_gatilho_tabela.png, _preview_gatilho_full.png')
