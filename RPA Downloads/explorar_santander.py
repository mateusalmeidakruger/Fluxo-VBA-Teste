r"""Exploração da tela de relatório do Santander (não entrega nada, só salva prints e HTML em logs\explorar\).

Uso:  python explorar_santander.py
"""
from datetime import date, timedelta

import rpa
from playwright.sync_api import sync_playwright

SAIDA = rpa.LOGS / 'explorar'


def foto(page, nome):
    page.screenshot(path=str(SAIDA / f'{nome}.png'), full_page=True)
    (SAIDA / f'{nome}.html').write_text(page.content(), encoding='utf-8')
    rpa.log(f'foto {nome} | {page.url}')


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    rpa.TEMP.mkdir(exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(rpa.PERFIL), headless=False, accept_downloads=True,
            downloads_path=str(rpa.TEMP), locale='pt-BR')
        ctx.set_default_timeout(rpa.CFG['timeout_ms'])
        page = ctx.new_page()
        try:
            # sessão pode ter sobrado do perfil: tenta ir direto
            page.goto(rpa.URL_SANTANDER + '/logged-area/reports/management')
            page.wait_for_load_state('networkidle')
            page.wait_for_timeout(3000)
            if 'logged-area' not in page.url:
                rpa.log('Sem sessão salva, fazendo login')
                rpa.login_santander(page)
                page.goto(rpa.URL_SANTANDER + '/logged-area/reports/management')
                page.wait_for_load_state('networkidle')
            else:
                rpa.log('Sessão do Santander reaproveitada (sem token)')
            foto(page, '01_ver_relatorios')
            page.get_by_role('link', name='Criar novo relatório').click()
            page.wait_for_timeout(2000)
            foto(page, '02_criar_novo')
            page.get_by_role('button', name='Criar relatório').click()
            page.wait_for_timeout(2000)
            foto(page, '03_formulario')

            # campos de período: quantos textbox "Período" existem e como são
            per = page.get_by_role('textbox', name='Período')
            rpa.log(f'textbox Período: {per.count()}')
            for i in range(per.count()):
                rpa.log(f'  [{i}] {per.nth(i).evaluate("e => e.outerHTML")[:400]}')
            bloco = page.locator('label').filter(has_text='Em Análise').first
            rpa.log('label status: ' + bloco.evaluate('e => e.outerHTML')[:600])

            page.get_by_role('textbox', name='Nome do relatório').fill('FVE AK teste')
            for st in rpa.STATUS_FVE:
                page.locator('label').filter(has_text=st).first.click()
                rpa.log(f'  {st}: marcado={page.get_by_role("checkbox", name=st).is_checked()}')
            fim = date.today()
            ini = fim - timedelta(days=30)
            campo = per.first
            campo.click()
            campo.fill(f'{ini:%d/%m/%Y}')
            page.wait_for_timeout(1500)
            foto(page, '04_periodo_digitado')
            campo.press('Tab')
            page.wait_for_timeout(1000)
            rpa.log(f'valor do campo depois do Tab: {campo.input_value()!r}')
            foto(page, '05_preenchido')

            gerar = page.get_by_role('button', name='Gerar relatório')
            rpa.log(f'botões Gerar: {gerar.count()}')
            gerar.first.click()
            page.wait_for_timeout(4000)
            foto(page, '06_apos_gerar_1')
            rpa.log(f'botões Gerar agora: {gerar.count()} | texto: ' +
                    ' '.join(page.locator('body').inner_text().split())[-600:])
            if gerar.count():
                try:
                    with page.expect_download(timeout=120000) as info:
                        gerar.last.click()
                    destino = rpa.TEMP / 'explorar_FVE.xlsx'
                    info.value.save_as(str(destino))
                    rpa.log(f'DOWNLOAD ok: {destino.stat().st_size:,} bytes')
                except Exception as e:
                    rpa.log(f'sem download no 2º clique: {e}')
            page.wait_for_timeout(3000)
            foto(page, '07_final')
        except Exception as e:
            rpa.log(f'ERRO exploração: {e}')
            foto(page, '99_erro')
        finally:
            ctx.close()


if __name__ == '__main__':
    main()
