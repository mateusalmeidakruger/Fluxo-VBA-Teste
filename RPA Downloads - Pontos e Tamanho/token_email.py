r"""Lê o token do Santander no Outlook Web (mateus.ferreira@almeidakruger.com.br).

O Outlook novo não deixa outro programa ler os e-mails, então o robô abre o Outlook Web
no próprio navegador dele (a sessão fica salva em perfil_navegador\).

Como funciona: antes de pedir o token, tira uma foto da caixa de entrada; depois espera
aparecer um e-mail NOVO do Santander e tira o código dele. Assim nunca usa um token velho.

Teste avulso:  python token_email.py      (abre o Outlook Web para você fazer o primeiro login)
"""
import re
import time

URL_OUTLOOK = 'https://outlook.office.com/mail/inbox'
ITENS = 'div[role="option"]'          # cada e-mail da lista
REMETENTE = re.compile(r'santander', re.I)
CODIGO = re.compile(r'\b(\d{6})\b')   # ajustar se o token tiver outro tamanho


class OutlookWeb:
    def __init__(self, ctx, log=print):
        self.ctx, self.log = ctx, log
        self.page = None
        self.antes = set()

    def _rotulos(self):
        self.page.wait_for_selector(ITENS, timeout=60000)
        return [e.get_attribute('aria-label') or e.inner_text()
                for e in self.page.locator(ITENS).all()[:15]]

    def preparar(self):
        """Chamar ANTES de clicar em 'enviar token' no Santander."""
        self.page = self.ctx.new_page()
        self.page.goto(URL_OUTLOOK)
        if 'login.microsoftonline' in self.page.url:
            raise RuntimeError('Outlook Web pediu login: rode "python token_email.py" e entre uma vez')
        self.antes = set(self._rotulos())
        self.log(f'Outlook Web pronto ({len(self.antes)} e-mails na foto inicial)')

    def esperar_token(self, limite_s=300):
        """Espera o e-mail novo do Santander e devolve o código."""
        fim = time.time() + limite_s
        while time.time() < fim:
            for rot in self._rotulos():
                if rot not in self.antes and REMETENTE.search(rot):
                    m = CODIGO.search(rot)
                    if not m:  # código não está na prévia: abre o e-mail
                        self.page.locator(ITENS).filter(has_text=re.compile('santander', re.I)).first.click()
                        m = CODIGO.search(self.page.locator('div[role="document"]').inner_text())
                    if m:
                        self.log('Token recebido por e-mail')
                        return m.group(1)
            time.sleep(5)
        raise RuntimeError(f'Token do Santander não chegou em {limite_s}s')

    def fechar(self):
        if self.page:
            self.page.close()


def perfil_e_navegador():
    """Mesmo navegador e perfil do robô (config.json): Edge instalado + perfil_edge."""
    import json
    from pathlib import Path
    pasta = Path(__file__).parent
    cfg = json.loads((pasta / 'config.json').read_text(encoding='utf-8'))
    return pasta / cfg.get('pasta_perfil', 'perfil_navegador'), cfg.get('navegador')


def verificar_sessao(perfil, canal=None):
    """Abre o Outlook Web sem janela e diz se ainda está logado."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(perfil), channel=canal, headless=True, locale='pt-BR')
        pg = ctx.new_page()
        pg.goto(URL_OUTLOOK)
        try:
            pg.wait_for_selector(ITENS, timeout=45000)
            ok = True
        except Exception:
            ok = False
        url = pg.url
        ctx.close()
    if ok:
        return 'OK: Outlook Web logado, caixa de entrada visível.'
    return f'NÃO logado (parou em {url.split("?")[0]}). Rode de novo e conclua o login.'


if __name__ == '__main__':
    from playwright.sync_api import sync_playwright
    perfil, canal = perfil_e_navegador()
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(perfil), channel=canal, headless=False, locale='pt-BR')
        pg = ctx.new_page()
        pg.goto(URL_OUTLOOK)
        input('Entre no Outlook Web com mateus.ferreira@almeidakruger.com.br (marque "manter conectado") e tecle Enter aqui...')
        try:
            ctx.close()
        except Exception:
            pass  # a janela já foi fechada à mão: a sessão fica salva do mesmo jeito
    print('Sessão do Outlook salva no perfil do robô. Conferindo...')
    print(verificar_sessao(perfil, canal))
