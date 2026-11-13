r"""Abre chamados "Conta PJ" no portal Process & Operations para as contas Aguardando Liberação
das listas "Contas Fora do SLA" dos gerentes (mês corrente).

Uso:
    python rpa_chamados.py                  TESTE: preenche tudo, tira prints e NÃO envia
    python rpa_chamados.py --listar         só mostra quais CNPJs entrariam (não abre o navegador)
    python rpa_chamados.py --enviar         abre os chamados de verdade
    opções: --cnpj 12345678000199 (só esse)   --limite N (no máximo N chamados)

Não abre chamado para CNPJ que já está em chamados_abertos.csv.
O login (CPF + senha) é o mesmo do Parceiro Santander, lido do Cofre do Windows (AK_RPA_Santander).
"""
import argparse
import csv
import glob
import json
import os
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

import openpyxl
import win32cred
from playwright.sync_api import sync_playwright

PASTA = Path(__file__).parent
CFG = json.loads((PASTA / 'config.json').read_text(encoding='utf-8'))
REGISTRO = PASTA / 'chamados_abertos.csv'
PARA_PLANILHA = PASTA / 'para_planilha'
PRINTS = PASTA / 'prints'
LOGS = PASTA / 'logs'
MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho', 'Agosto',
         'Setembro', 'Outubro', 'Novembro', 'Dezembro']
CAMPOS_REGISTRO = ['cnpj', 'chamado', 'aberto_em', 'gerente', 'consultor', 'supervisor', 'status', 'data_status']


def log(msg):
    linha = f'{datetime.now():%d/%m/%Y %H:%M:%S}  {msg}'
    print(linha, flush=True)
    LOGS.mkdir(exist_ok=True)
    with open(LOGS / f'chamados_{date.today():%Y%m%d}.log', 'a', encoding='utf-8') as f:
        f.write(linha + '\n')


def norm(s):
    return unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().strip().lower()


def so_digitos(v):
    if isinstance(v, float):
        v = int(v)
    return re.sub(r'\D', '', str(v or '')).zfill(14)


# ---------------------------------------------------------------- listas dos gerentes

def pastas_do_mes(hoje):
    """A pasta do mês às vezes é '11.2026', às vezes 'Novembro': aceita as duas."""
    return [f'{hoje:%m.%Y}', MESES[hoje.month - 1]]


def contas_alvo(hoje):
    base = Path(os.path.expanduser(CFG['pasta_gerentes']))
    alvo = norm(CFG['status_alvo'])
    contas, vistos = [], set()
    for mes in pastas_do_mes(hoje):
        for arq in sorted(glob.glob(str(base / '*' / str(hoje.year) / mes / 'Contas Fora do SLA' / '*.xls*'))):
            if Path(arq).name.startswith('~$'):
                continue
            wb = openpyxl.load_workbook(arq, read_only=True, data_only=True)
            for ws in wb.worksheets:
                linhas = list(ws.iter_rows(values_only=True))
                if not linhas:
                    continue
                cab = [norm(c) for c in linhas[0]]
                if 'cnpj' not in cab or 'status' not in cab:
                    continue
                col = {c: i for i, c in enumerate(cab) if c}

                def pega(r, c):
                    return r[col[c]] if c in col and col[c] < len(r) else None

                for r in linhas[1:]:
                    if not pega(r, 'cnpj') or (alvo and alvo not in norm(pega(r, 'status'))):
                        continue
                    cnpj = so_digitos(pega(r, 'cnpj'))
                    if cnpj in vistos or cnpj == '0' * 14:
                        continue
                    vistos.add(cnpj)
                    data = pega(r, norm(CFG['coluna_data']))
                    contas.append({
                        'cnpj': cnpj,
                        'gerente': Path(arq).stem,
                        'consultor': pega(r, 'consultor') or '',
                        'supervisor': pega(r, 'supervisor') or '',
                        'sla': pega(r, 'sla'),
                        'status': str(pega(r, 'status')).strip(),
                        'data_status': data.strftime('%d/%m') if hasattr(data, 'strftime') else str(data or ''),
                    })
            wb.close()
    return contas


def ja_abertos():
    if not REGISTRO.exists():
        return {}
    with open(REGISTRO, encoding='utf-8-sig', newline='') as f:
        return {l['cnpj']: l['chamado'] for l in csv.DictReader(f, delimiter=';')}


def linha_para_planilha(conta, chamado):
    """Uma linha no TXT do dia, separada por TAB, na ordem das colunas do Controle de Chamados
    (id_chamado, Id, Data de abertura, Nome do Executivo, CNPJ, Nome supervisor, Detalhes,
    E-mail, Status): copiar tudo e colar na 1ª coluna livre da id_chamado."""
    PARA_PLANILHA.mkdir(exist_ok=True)
    arq = PARA_PLANILHA / f'chamados_{date.today():%Y-%m-%d}.txt'
    campos = [chamado, '', f'{date.today():%d/%m/%Y}', conta['consultor'], conta['cnpj'],
              conta['supervisor'], conta['status'], 'N/A', 'Aberto']
    with open(arq, 'a', encoding='utf-8-sig', newline='\r\n') as f:
        f.write('\t'.join(str(c) for c in campos) + '\n')


def registrar(conta, chamado):
    linha_para_planilha(conta, chamado)
    novo = not REGISTRO.exists()
    with open(REGISTRO, 'a', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_REGISTRO, delimiter=';', extrasaction='ignore')
        if novo:
            w.writeheader()
        w.writerow({**conta, 'chamado': chamado, 'aberto_em': f'{datetime.now():%d/%m/%Y %H:%M}'})


# ---------------------------------------------------------------- portal

def ler_credencial():
    try:
        c = win32cred.CredRead(CFG['credencial'], win32cred.CRED_TYPE_GENERIC)
    except Exception:
        raise SystemExit(f'Credencial {CFG["credencial"]} não encontrada no Cofre do Windows '
                         '(salvar com RPA Downloads\\credenciais.py salvar AK_RPA_Santander)')
    return c['UserName'], c['CredentialBlob'].decode('utf-16-le')


def login(page):
    """Mesmo login do Parceiro Santander: campos num componente fechado, digita pelo teclado."""
    cpf, senha = ler_credencial()
    page.goto(CFG['url_login'])
    page.wait_for_load_state('networkidle')
    with page.expect_popup() as info:
        page.get_by_role('button', name='Login').click()
    pop = info.value
    pop.wait_for_load_state('networkidle')
    pop.wait_for_timeout(3000)  # o componente de login termina de montar depois do networkidle
    # Os campos ficam num componente fechado (o Playwright não enxerga): clica no meio de cada caixa
    # pela posição na janela de login (480x720) e digita. Clicar em #form não dá foco no campo.
    pop.bring_to_front()
    pop.mouse.click(250, 276)  # Usuário (CPF)
    pop.wait_for_timeout(500)
    pop.keyboard.type(cpf, delay=150)
    pop.mouse.click(230, 406)  # Senha
    pop.wait_for_timeout(500)
    pop.keyboard.type(senha, delay=150)
    pop.screenshot(path=str(PRINTS / 'login_preenchido.png'))  # senha aparece mascarada
    alerta = pop.locator('#alert-message')
    try:
        with pop.expect_event('close', timeout=CFG['timeout_ms']):
            pop.get_by_role('button', name='Continuar').click()
    except Exception:
        if not pop.is_closed() and alerta.is_visible():
            raise RuntimeError(f'Login recusado: "{alerta.inner_text().strip()}" (robô não tenta de novo)')
        if not pop.is_closed():
            pop.screenshot(path=str(PRINTS / 'erro_login.png'))
        raise RuntimeError('A janela de login não fechou (token pedido? ver prints\\erro_login.png)')
    # A página principal só entra sozinha depois que a janela fecha: esperar sair do /login
    page.wait_for_url(lambda u: '/login' not in u, timeout=CFG['timeout_ms'])
    page.wait_for_load_state('networkidle')
    log(f'Entrou em {page.url.split("?")[0]}')
    log('Login ok')
    return re.sub(r'\D', '', cpf)


def preencher(page, nome, valor, mascara=False):
    campo = page.get_by_role('textbox', name=nome)
    campo.click()
    if mascara:  # campos com máscara (CPF/CNPJ): digita como uma pessoa
        campo.press('ControlOrMeta+A')
        campo.press('Delete')
        page.keyboard.type(valor, delay=40)
        certo = re.sub(r'\D', '', campo.input_value()) == re.sub(r'\D', '', valor)
    else:
        campo.fill(valor)
        certo = campo.input_value().strip() == valor.strip()
    if not certo:
        raise RuntimeError(f'Campo "{nome}" ficou "{campo.input_value()}", esperado "{valor}"')


def abrir_formulario(page):
    page.goto(CFG['url_tenant'])
    page.wait_for_load_state('networkidle')
    fechar = page.get_by_role('button', name='Fechar')
    if fechar.count() and fechar.first.is_visible():
        fechar.first.click()
    page.get_by_role('heading', name='Workflows').click()
    page.wait_for_load_state('networkidle')
    page.locator('header').filter(has_text='Minhas solicitaçõesAcompanhe').get_by_role('button').click()
    page.get_by_role('button', name='Conta PJ').click()
    page.get_by_role('button', name='Continuar').click()
    preencher(page, 'Defina o título da solicitação', CFG['titulo'])
    page.get_by_role('button', name='Ir para o formulário').click()


def escolher_escopo(page):
    """Escopo da solicitação: escolhe a opção pelo texto e confere o que ficou na caixa
    (filtrar a lista por texto pegava o bloco inteiro e clicava na opção errada)."""
    page.get_by_role('combobox').click()
    opcoes = page.get_by_role('option')
    opcoes.first.wait_for()
    textos = [t.strip() for t in opcoes.all_inner_texts()]
    certos = [i for i, t in enumerate(textos) if t.startswith(CFG['motivo'])]
    if len(certos) != 1:
        raise RuntimeError(f'Escopo "{CFG["motivo"]}" não encontrado uma única vez nas opções: {textos}')
    opcoes.nth(certos[0]).click()
    page.wait_for_timeout(500)
    ficou = page.locator('.p-dropdown-label, .p-select-label').first.inner_text().strip()
    if not ficou.startswith(CFG['motivo']):
        raise RuntimeError(f'Escopo ficou "{ficou}", esperado "{CFG["motivo"]}..."')


def descricao(conta):
    """Mesmo texto para todo status: '...está em <status> desde <última atualização>.'
    A planilha vem sem acento ('Aguardando Liberacao'): o texto usa a grafia do config."""
    status = CFG['status_texto'].get(norm(conta['status']), conta['status'].lower())
    return CFG['descricao'].format(status=status, data=conta['data_status'])


def um_chamado(page, conta, cpf, enviar, n):
    tag = f'{n:02d}_{conta["cnpj"]}'
    abrir_formulario(page)
    preencher(page, 'Aria Nome do solicitante', CFG['solicitante'])
    preencher(page, 'Aria CPF Solicitante', cpf, mascara=True)
    preencher(page, 'Aria CNPJ Parceiro', CFG['cnpj_parceiro'], mascara=True)
    escolher_escopo(page)
    preencher(page, 'Aria CNPJ do cliente', conta['cnpj'], mascara=True)
    preencher(page, 'Aria Descrição da solicitação', descricao(conta))
    page.screenshot(path=str(PRINTS / f'{tag}_formulario.png'), full_page=True)

    for i in range(1, 5):  # 4 telas de "Próximo" até o Finalizar
        page.get_by_role('button', name='Próximo').click()
        page.wait_for_timeout(800)
        page.screenshot(path=str(PRINTS / f'{tag}_passo{i}.png'), full_page=True)

    if not enviar:
        log(f'TESTE {conta["cnpj"]}: formulário completo, parado antes do Finalizar (prints {tag}_*)')
        return None

    page.get_by_role('button', name='Finalizar').first.click()
    page.get_by_role('button', name='Finalizar', exact=True).click()
    msg = page.get_by_text(re.compile(r'#STBR-[A-Z0-9-]+')).first
    msg.wait_for(timeout=CFG['timeout_ms'])
    chamado = re.search(r'#STBR-[A-Z0-9-]+', msg.inner_text()).group(0)
    page.screenshot(path=str(PRINTS / f'{tag}_criado.png'), full_page=True)
    registrar(conta, chamado)
    log(f'ABERTO {conta["cnpj"]}: {chamado}')
    page.get_by_role('button', name='Voltar para o início').click()
    return chamado


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--enviar', action='store_true')
    ap.add_argument('--listar', action='store_true')
    ap.add_argument('--cnpj')
    ap.add_argument('--limite', type=int)
    a = ap.parse_args()

    abertos = ja_abertos()
    contas = contas_alvo(date.today())
    log(f"{len(contas)} contas nas listas Contas Fora do SLA do mês (status: {CFG['status_alvo'] or 'todos'})")
    fila = [c for c in contas if c['cnpj'] not in abertos]
    for c in contas:
        if c['cnpj'] in abertos:
            log(f'  pula {c["cnpj"]}: já tem chamado {abertos[c["cnpj"]]}')
    if a.cnpj:
        fila = [c for c in fila if c['cnpj'] == so_digitos(a.cnpj)]
    if a.limite:
        fila = fila[:a.limite]
    for c in fila:
        log(f'  fila: {c["cnpj"]} | {c["gerente"]} | SLA {c["sla"]} | desde {c["data_status"]} | {c["consultor"]}')
    if a.listar or not fila:
        return

    PRINTS.mkdir(exist_ok=True)
    log(f'Modo {"ENVIO" if a.enviar else "TESTE (não envia)"}: {len(fila)} chamado(s)')
    ok = falhas = 0
    with sync_playwright() as p:
        b = p.chromium.launch(channel='msedge', headless=not CFG['mostrar_navegador'])
        page = b.new_context(locale='pt-BR', viewport={'width': 1400, 'height': 900}).new_page()
        page.set_default_timeout(CFG['timeout_ms'])
        cpf = login(page)
        for n, conta in enumerate(fila, 1):
            try:
                um_chamado(page, conta, cpf, a.enviar, n)
                ok += 1
            except Exception as e:
                falhas += 1
                page.screenshot(path=str(PRINTS / f'{n:02d}_{conta["cnpj"]}_ERRO.png'), full_page=True)
                log(f'ERRO {conta["cnpj"]}: {e}')
        b.close()
    log(f'Fim: {ok} ok, {falhas} com erro')


if __name__ == '__main__':
    main()
