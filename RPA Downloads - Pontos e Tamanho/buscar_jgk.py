r"""Busca o FVE JGK que a Andressa manda por e-mail e entrega em Central\Entrada\FVE JGK.csv.

O e-mail: de andressa.fontana@almeidakruger.com.br, assunto "FVE", anexo "ddmmaaaa - JGK.csv"
com a data do dia em que foi enviado. Lido no Outlook Web com o mesmo perfil do Edge do robô.

Janela: confere das 07:40 às 08:30, a cada 5 minutos. Se não chegar até o fim da janela,
registra "FVE JGK não chegou" e NÃO mexe na Entrada (o validador acusa o arquivo velho).

Uso:
    python buscar_jgk.py              espera a janela e entrega na Entrada
    python buscar_jgk.py --teste      confere uma vez agora e deixa em temp_downloads\jgk (não mexe na Entrada)
"""
import re
import shutil
import sys
import time
from datetime import date, datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from rpa import CFG, NAVEGADOR, PERFIL, LOGS, TEMP

REMETENTE = 'andressa.fontana@almeidakruger.com.br'
NOME_REMETENTE = re.compile(r'Andressa Fontana', re.I)  # como aparece na lista do Outlook
ASSUNTO = 'FVE'
ANEXO = re.compile(r'^(\d{8})\s*-\s*JGK\.csv$', re.I)
CNPJ_JGK = '05576819000115'
JANELA = ('07:40', '08:30')
INTERVALO_MIN = 5

URL_OUTLOOK = 'https://outlook.office.com/mail/inbox'
ITENS = 'div[role="option"]'
HORA_DE_HOJE = re.compile(r'(?<!, )\b\d{2}:\d{2}\b')  # hoje a lista mostra "08:09"; dias anteriores "Ter, 08:10"

CARIMBO = datetime.now().strftime('%Y%m%d_%H%M%S')
ARQ_LOG = LOGS / f'jgk_{CARIMBO}.log'
sys.stdout.reconfigure(errors='replace')


def log(msg):
    linha = f'{datetime.now():%H:%M:%S} {msg}'
    print(linha)
    with ARQ_LOG.open('a', encoding='utf-8') as f:
        f.write(linha + '\n')


def hora(hhmm):
    h, m = map(int, hhmm.split(':'))
    return datetime.now().replace(hour=h, minute=m, second=0, microsecond=0)


def procurar(page, pasta):
    """Uma conferência: pesquisa o e-mail de hoje e baixa o anexo. Devolve o arquivo ou None."""
    page.goto(URL_OUTLOOK)
    if 'login.microsoftonline' in page.url:
        raise RuntimeError('Outlook Web pediu login: rode "python token_email.py" e entre uma vez')
    page.wait_for_selector(ITENS, timeout=60000)
    page.wait_for_timeout(3000)  # o Outlook redireciona (office.com -> cloud.microsoft) logo depois de abrir
    caixa = page.locator('#topSearchInput')
    caixa.click()
    caixa.fill(f'from:{REMETENTE} {ASSUNTO}')
    caixa.press('Enter')
    # Só segue quando a lista virou o resultado da pesquisa (1º item da Andressa)
    try:
        page.locator(ITENS).filter(has_text=NOME_REMETENTE).first.wait_for(timeout=20000)
    except Exception:
        log('Pesquisa não trouxe nenhum e-mail da Andressa')
        return None
    page.wait_for_timeout(2000)

    hoje = [e for e in page.locator(ITENS).all()[:10]
            if 'anexo' in (r := e.get_attribute('aria-label') or '').lower() and HORA_DE_HOJE.search(r)
            and NOME_REMETENTE.search(r) and re.search(rf'\b{ASSUNTO}\b', r)]
    log(f'Pesquisa: {len(hoje)} e-mail(s) de hoje com anexo')
    if not hoje:
        return None

    alvo = f'{date.today():%d%m%Y}'
    for item in hoje:  # o mais recente primeiro
        item.click()
        # Cada anexo aberto tem aria-label "22102026 - JGK.csv Abrir 505 KB"
        anexos = page.locator('div[role="listbox"][aria-label*="anexo"] div[role="option"][aria-label*=".csv"]')
        try:
            anexos.first.wait_for(timeout=15000)
        except Exception:
            print_tela = LOGS / f'jgk_{CARIMBO}_sem_anexo.png'
            page.screenshot(path=str(print_tela))
            log(f'E-mail aberto, mas sem anexo .csv visível (print em {print_tela.name})')
            continue
        for anexo in anexos.all():
            nome = (anexo.get_attribute('aria-label') or '').split('.csv')[0] + '.csv'
            m = ANEXO.match(nome.strip())
            if not m:
                continue
            if m.group(1) != alvo:
                log(f'Ignorado: anexo "{nome}" não é de hoje ({alvo})')
                continue
            anexo.hover()
            anexo.get_by_role('button', name='Mais ações').click()
            with page.expect_download(timeout=CFG['timeout_ms']) as info:
                page.get_by_role('menuitem', name=re.compile('^Baixar')).click()
            destino = pasta / 'FVE JGK.csv'
            info.value.save_as(str(destino))
            log(f'Baixado: {nome} ({destino.stat().st_size:,} bytes)')
            return destino
    return None


def conferir(arq):
    """Mesmo formato do FVE: cabeçalho "ID";... e só linhas do corban JGK."""
    linhas = arq.read_text(encoding='utf-8').splitlines()
    if not linhas or not linhas[0].startswith('"ID";'):
        raise RuntimeError(f'FVE JGK veio sem o cabeçalho esperado: {linhas[:1]}')
    col = linhas[0].split(';').index('"CNPJ CORBAN"')
    outros = [l for l in linhas[1:] if l.split(';')[col].strip('"') != CNPJ_JGK]
    if outros:
        raise RuntimeError(f'FVE JGK tem {len(outros)} linhas de outro corban (arquivo trocado?)')
    minimo = CFG.get('linhas_minimas', {}).get('fve_jgk', 1)
    if len(linhas) - 1 < minimo:
        raise RuntimeError(f'FVE JGK com só {len(linhas) - 1:,} linhas (mínimo {minimo:,})')
    log(f'FVE JGK conferido: {len(linhas) - 1:,} linhas, todas do corban JGK')


def main():
    teste = '--teste' in sys.argv
    LOGS.mkdir(exist_ok=True)
    pasta = TEMP / 'jgk'
    pasta.mkdir(parents=True, exist_ok=True)
    fim = hora(JANELA[1])
    log(f'Início da busca do FVE JGK ({"TESTE, uma conferência" if teste else f"janela {JANELA[0]} a {JANELA[1]}"})')
    if not teste and datetime.now() < hora(JANELA[0]):
        time.sleep((hora(JANELA[0]) - datetime.now()).total_seconds())

    arq, tentativa = None, 0
    with sync_playwright() as p:
        while True:
            tentativa += 1
            try:
                # Perfil compartilhado com o rpa.py: se ele ainda estiver rodando, o Edge não abre; tenta na próxima
                ctx = p.chromium.launch_persistent_context(
                    str(PERFIL), channel=NAVEGADOR, headless=not CFG['mostrar_navegador'],
                    accept_downloads=True, downloads_path=str(pasta), locale='pt-BR')
                ctx.set_default_timeout(CFG['timeout_ms'])
                try:
                    arq = procurar(ctx.new_page(), pasta)
                finally:
                    ctx.close()
            except Exception as e:
                log(f'Conferência {tentativa} falhou: {e}')
            if arq:
                break
            log(f'Conferência {tentativa}: e-mail do FVE JGK de hoje ainda não chegou')
            if teste or datetime.now().replace(second=0) >= fim:
                break
            time.sleep(INTERVALO_MIN * 60)

    if not arq:
        log(f'Fim: FVE JGK NÃO CHEGOU até {JANELA[1]}, Entrada não foi tocada')
        sys.exit(2)
    try:
        conferir(arq)
    except Exception as e:
        log(f'Fim: FVE JGK REPROVADO ({e}), Entrada não foi tocada')
        sys.exit(1)
    if teste:
        log(f'TESTE: arquivo ficou em {arq}, Entrada não foi tocada')
    else:
        alvo = Path(CFG['pasta_entrada']) / 'FVE JGK.csv'
        shutil.move(str(arq), str(alvo))
        log(f'Movido para Entrada: {alvo.name}')
    log('Fim: SUCESSO')


if __name__ == '__main__':
    main()
