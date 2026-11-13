r"""RPA da base do dia: baixa os arquivos do Portal AK e do Parceiro Santander.

Uso:
    python rpa.py                 roda tudo (Portal AK + Santander)
    python rpa.py portal_ak       só o Portal AK
    python rpa.py santander       só o Santander
    python rpa.py teste_login     só testa os logins, sem baixar nada
    ... --sem-entregar            baixa mas deixa em temp_downloads (não mexe na Entrada)

Os arquivos baixam primeiro em temp_downloads\ e só vão para Central\Entrada
quando TODOS do portal chegaram. Cada execução grava log e, se falhar, print da tela em logs\.
"""
import json
import shutil
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

from converter_fve import converter
from credenciais import ler
from token_email import OutlookWeb

PASTA = Path(__file__).parent
CFG = json.loads((PASTA / 'config.json').read_text(encoding='utf-8'))
TEMP = PASTA / 'temp_downloads'
LOGS = PASTA / 'logs'
# Edge instalado, não o Chromium de teste do Playwright: o Chromium de teste era morto por fora
# (antivírus) no fim de cada download; o Edge baixa normal. O perfil guarda a sessão do Outlook Web.
NAVEGADOR = CFG.get('navegador')
PERFIL = PASTA / CFG.get('pasta_perfil', 'perfil_navegador')
CARIMBO = datetime.now().strftime('%Y%m%d_%H%M%S')
ARQ_LOG = LOGS / f'rpa_{CARIMBO}.log'
URL_PORTAL = CFG['portal_ak']['url_login'].rsplit('/login', 1)[0]


def log(msg):
    linha = f'{datetime.now():%H:%M:%S} {msg}'
    print(linha)
    with ARQ_LOG.open('a', encoding='utf-8') as f:
        f.write(linha + '\n')


def print_erro(page, etapa):
    """Tira print de TODAS as abas abertas (o login do Santander roda numa aba à parte)."""
    for i, aba in enumerate(page.context.pages):
        destino = LOGS / f'erro_{CARIMBO}_{etapa}_aba{i}.png'
        try:
            aba.screenshot(path=str(destino), full_page=True)
            texto = ' '.join(aba.locator('body').inner_text().split())[:300]
            log(f'Print salvo em {destino.name} | {aba.url.split("?")[0]} | tela: {texto}')
        except Exception:
            pass


BAIXAR_TENTATIVAS = 3  # 1 + 2 novas tentativas quando o arquivo vem menor que o mínimo


def baixar(page, clique, nome_final):
    """Executa o clique que dispara o download e salva em temp_downloads com o nome final.
    Confere o tamanho mínimo do config (tamanho_minimo_bytes): em 05/11/2026 a Produção veio com
    0 bytes e chegou na Entrada; abaixo do mínimo baixa de novo e, se continuar pequeno, falha."""
    minimo = CFG.get('tamanho_minimo_bytes', {}).get(nome_final, 1)
    destino = TEMP / nome_final
    for tentativa in range(1, BAIXAR_TENTATIVAS + 1):
        with page.expect_download(timeout=CFG['timeout_ms'] * 5) as info:
            clique()
        info.value.save_as(str(destino))
        tamanho = destino.stat().st_size
        log(f'Baixado: {nome_final} ({tamanho:,} bytes)')
        if tamanho >= minimo:
            return destino
        log(f'AVISO: {nome_final} veio com {tamanho:,} bytes, abaixo do mínimo de {minimo:,} '
            f'(tentativa {tentativa} de {BAIXAR_TENTATIVAS})')
    raise RuntimeError(f'{nome_final} veio menor que o mínimo ({tamanho:,} < {minimo:,} bytes) '
                       f'em {BAIXAR_TENTATIVAS} tentativas; Entrada não foi tocada')


def data_ref(xlsx):
    """DataRef (dia 1 do mês) de uma planilha de Usuários, ou None se não tiver."""
    try:
        df = pd.read_excel(xlsx, engine='calamine')
        valores = pd.to_datetime(df['DataRef'], errors='coerce').dropna().unique()
        return pd.Timestamp(valores[0]).date() if len(valores) == 1 else None
    except Exception:
        return None


def retirar_usuarios_do_mesmo_mes(novo, alvo):
    """O validador reprova duas planilhas de Usuários com a mesma DataRef (U07): a que já estava
    na pasta com a DataRef do arquivo novo vai para Central\\Retirados da Entrada\\<hoje>."""
    ref = data_ref(novo)
    if ref is None or not alvo.parent.exists():
        return
    retirados = Path(CFG['pasta_entrada']).parent / 'Retirados da Entrada' / f'{date.today():%Y-%m-%d}'
    for p in alvo.parent.glob('*.xlsx'):
        if p.name.startswith('~$') or p.name.lower() == alvo.name.lower():
            continue
        if data_ref(p) == ref:
            retirados.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(retirados / p.name))
            log(f'Retirado da Entrada (mesma DataRef {ref:%m/%Y}): Usuarios\\{p.name} -> {retirados}')


def mover_para_entrada(arquivos):
    """arquivos: lista de (arquivo em temp_downloads, caminho relativo dentro da Entrada).
    Caminho absoluto vai para fora da Entrada (ex.: Produção do mês em Central\\Parcial)."""
    entrada = Path(CFG['pasta_entrada'])
    for arq, relativo in arquivos:
        alvo = entrada / relativo
        alvo.parent.mkdir(parents=True, exist_ok=True)
        if relativo == CFG['portal_ak']['arquivos']['usuarios']:
            retirar_usuarios_do_mesmo_mes(arq, alvo)
        shutil.move(str(arq), str(alvo))
        log(f'Movido para {alvo}' if Path(relativo).is_absolute() else f'Movido para Entrada: {relativo}')


# ---------------------------------------------------------------- Portal AK

def login_portal_ak(page):
    usuario, senha = ler(CFG['portal_ak']['credencial'])
    page.goto(CFG['portal_ak']['url_login'])
    page.locator('input[name="Login"]').fill(usuario)
    page.locator('input[name="senha"]').fill(senha)
    page.locator('button[type="submit"]').click()
    page.wait_for_load_state('networkidle')
    if '/login' in page.url.lower():
        raise RuntimeError('Login no Portal AK não passou da tela de login (senha errada ou expirada?)')
    log(f'Login Portal AK ok ({page.url})')


def abrir_tela(page, caminho):
    """Vai direto pelo endereço da tela (mais estável que clicar no menu)."""
    page.goto(URL_PORTAL + caminho)
    page.wait_for_load_state('networkidle')


def downloads_portal_ak(page):
    hoje = date.today()
    arq = CFG['portal_ak']['arquivos']
    saida = []

    # 1. Produção: Analítico, DataBase de 01/01 do ano até hoje, botão Gerencial
    abrir_tela(page, '/producoesAFConsulta')
    data_inicio = page.locator('input[name="_filtroProducao.DataInicio"]')
    data_inicio.fill(f'{hoje.year}-01-01')
    xlsx = baixar(page, lambda: page.get_by_role('button', name='Gerencial').click(), arq['producao'])
    saida.append((xlsx, arq['producao']))

    # 2. Produção do mês: mesma tela, DataBase do dia 1 do mês até hoje. Base da Diária e da Parcial;
    #    não entra nos fluxos, por isso vai para Central\Parcial e não para a Entrada (o validador
    #    só aceita 1 arquivo de Produção lá, regra P01)
    if arq.get('producao_mes'):
        data_inicio.fill(hoje.replace(day=1).isoformat())
        xlsx = baixar(page, lambda: page.get_by_role('button', name='Gerencial').click(), arq['producao_mes'])
        conferir_producao_mes(xlsx, hoje)
        saida.append((xlsx, Path(CFG['portal_ak']['pasta_parcial']) / arq['producao_mes']))

    # 2b. Parcial2: mesma tela, "Data base" = DATA_DIGITACAO, últimos 60 dias até hoje
    if arq.get('parcial2'):
        filtro_data = page.locator('select[name="_filtroProducao.FiltroDatasProducaoAF"]')
        filtro_data.select_option('DATA_DIGITACAO')
        data_inicio.fill((hoje - timedelta(days=60)).isoformat())
        page.locator('input[name="_filtroProducao.DataFim"]').fill(hoje.isoformat())
        xlsx = baixar(page, lambda: page.get_by_role('button', name='Gerencial').click(), arq['parcial2'])
        conferir_parcial2(xlsx, hoje)
        saida.append((xlsx, arq['parcial2']))
        filtro_data.select_option('DATA_BASE')  # devolve a tela como estava

    # 3. Usuários: Relatórios em Excel, mês corrente, primeiro Exportar (colaboradores internos e externos)
    abrir_tela(page, '/relatcontratacao')
    page.get_by_role('combobox').first.select_option(str(hoje.month))
    xlsx = baixar(page, lambda: page.get_by_role('button', name='Exportar').first.click(), 'usuarios_portal.xlsx')
    saida.append((preparar_usuarios(xlsx, hoje), arq['usuarios']))

    # 4. Contas Pendentes de Credenciamento: Relatórios Detalhados, terceiro Exportar
    abrir_tela(page, '/relatDetalhes')
    xlsx = baixar(page, lambda: page.get_by_role('button', name='Exportar').nth(2).click(), arq['pendentes'])
    saida.append((xlsx, arq['pendentes']))
    return saida


def conferir_producao_mes(xlsx, hoje):
    """Garante que o filtro pegou: DataBase só do mês corrente (se o dia 1 não entrou, viria o ano
    todo). Vazio só avisa: no começo do mês o Portal pode ainda não ter nada com DataBase do mês."""
    df = pd.read_excel(xlsx, sheet_name='Dados exportados', engine='calamine', usecols=['DataBase'])
    if df.empty:
        log('AVISO: Produção do mês veio vazia (nenhuma DataBase no mês ainda?)')
        return
    base = pd.to_datetime(df['DataBase'], errors='coerce')
    if base.min().date() < hoje.replace(day=1) or base.max().date() > hoje:
        raise RuntimeError(f'Produção do mês fora do período: DataBase de {base.min()} a {base.max()}, esperado {hoje.replace(day=1):%d/%m/%Y} a {hoje:%d/%m/%Y}')
    log(f'Produção do mês conferida: {len(df):,} linhas, DataBase de {base.min():%d/%m/%Y} a {base.max():%d/%m/%Y}')


def conferir_parcial2(xlsx, hoje):
    """Garante que o filtro pegou: DataDigitacao entre hoje-60 e hoje (se vier por DataBase, a
    digitação vai longe para trás e o arquivo não serve para os fluxos VBA)."""
    df = pd.read_excel(xlsx, sheet_name='Dados exportados', engine='calamine', usecols=['DataDigitacao'])
    dig = pd.to_datetime(df['DataDigitacao'], errors='coerce')
    ini = hoje - timedelta(days=60)
    if df.empty or dig.min().date() < ini or dig.max().date() > hoje:
        raise RuntimeError(f'Parcial2 fora do período: digitação de {dig.min()} a {dig.max()}, esperado {ini:%d/%m/%Y} a {hoje:%d/%m/%Y}')
    log(f'Parcial2 conferido: {len(df):,} linhas, digitação de {dig.min():%d/%m/%Y} a {dig.max():%d/%m/%Y}')


def preparar_usuarios(xlsx, hoje):
    """O Usuarios Atual de hoje é o export do portal + a coluna DataRef (dia 1 do mês) no fim."""
    df = pd.read_excel(xlsx, sheet_name=0, engine='calamine')  # o export do portal não abre no openpyxl
    df['DataRef'] = pd.Timestamp(hoje.year, hoje.month, 1)
    final = TEMP / 'Usuarios Atual.xlsx'
    df.to_excel(final, sheet_name='Dados exportados', index=False)
    xlsx.unlink()
    log(f'Usuários preparado: {len(df)} linhas, DataRef {hoje:%m/%Y}')
    return final


# ---------------------------------------------------------------- Parceiro Santander

URL_SANTANDER = 'https://www.parceirosantander.com.br/spa-base'
STATUS_FVE = ['Em Abertura - Web / Etapa', 'Em Análise', 'Aguardando Liberação', 'Devolução',
              'Análise Tecnologia', 'Conta aberta', 'Negada', 'Direcionada para a agência']


def login_santander(page):
    """CPF + senha (campos dentro de um componente fechado: digita pelo teclado, como uma pessoa),
    token pelo e-mail lido no Outlook Web e escolha do CNPJ da AK."""
    cpf, senha = ler(CFG['santander']['credencial'])
    page.goto(CFG['santander']['url'])
    with page.expect_popup() as info:
        page.get_by_role('button', name='Acessar o Portal').click()
    login = info.value
    login.wait_for_load_state('networkidle')
    login.locator('#form').click()
    login.keyboard.type(cpf, delay=80)
    login.keyboard.press('Tab')
    login.keyboard.type(senha, delay=80)
    login.keyboard.press('Enter')

    # Espera a tela de escolha do token OU uma mensagem de erro do login (sem tentar de novo:
    # repetir senha errada pode bloquear o acesso)
    opcao_email = login.locator('label').filter(has_text='@almeidakruger.com.br').locator('span').first
    alerta = login.locator('#alert-message')
    opcao_email.or_(alerta).first.wait_for()
    if alerta.is_visible():
        raise RuntimeError(f'Santander recusou o login: "{alerta.inner_text().strip()}" (robô não tenta de novo)')

    # Token: foto da caixa de entrada ANTES de pedir, para só aceitar e-mail novo
    outlook = OutlookWeb(page.context, log)
    outlook.preparar()
    login.locator('label').filter(has_text='@almeidakruger.com.br').locator('span').first.click()
    login.get_by_role('button', name='Enviar').click()
    try:
        token = outlook.esperar_token()
    finally:
        outlook.fechar()
    login.get_by_role('textbox', name='Código de validação').fill(token)
    # Depois do token o Santander fecha a aba de login sozinho e a página principal entra
    with login.expect_event('close', timeout=CFG['timeout_ms']):
        login.get_by_role('button', name='Continuar').click()
    page.wait_for_url(lambda u: 'landing-page' not in u, timeout=CFG['timeout_ms'])
    page.wait_for_load_state('networkidle')
    if 'select-cnpj' not in page.url:
        page.goto(URL_SANTANDER + '/access-area/select-cnpj')
        page.wait_for_load_state('networkidle')
    page.get_by_text('Ak Serviços De Vendas E').click()
    page.wait_for_load_state('networkidle')
    log(f'Login Santander ok ({page.url.split("?")[0]})')


DIAS_FATIA = 56  # a tela só aceita período "inferior a 60 dias": baixa em fatias e junta


def fatias_periodo(inicio, fim):
    """[(ini, fim), ...] cobrindo inicio..fim (inclusive) em pedaços de DIAS_FATIA dias."""
    saida = []
    while inicio <= fim:
        ate = min(inicio + timedelta(days=DIAS_FATIA - 1), fim)
        saida.append((inicio, ate))
        inicio = ate + timedelta(days=1)
    return saida


def preencher_data(page, seletor, valor):
    campo = page.locator(seletor)
    campo.click()
    campo.fill(valor)
    campo.press('Tab')
    page.wait_for_timeout(500)
    if campo.input_value() != valor:
        raise RuntimeError(f'Campo de data {seletor} ficou "{campo.input_value()}", esperado "{valor}"')


def gerar_fatia(page, ini, fim, n):
    """Relatórios > Criar novo > Conta Corrente: nome, período, 8 status, Gerar. Devolve o arquivo baixado."""
    # Vai direto pelo endereço (o menu lateral do Santander bloqueia cliques automáticos)
    page.goto(URL_SANTANDER + '/logged-area/reports/management')
    page.wait_for_load_state('networkidle')
    page.get_by_role('link', name='Criar novo relatório').click()
    page.get_by_role('button', name='Criar relatório').click()
    page.get_by_role('textbox', name='Nome do relatório').fill(f'FVE AK {n}')
    # O checkbox de verdade fica escondido: clica no rótulo, como uma pessoa
    for status in STATUS_FVE:
        caixa = page.get_by_role('checkbox', name=status)
        if not caixa.is_checked():
            page.locator('label').filter(has_text=status).first.click()
        if not caixa.is_checked():
            raise RuntimeError(f'Status "{status}" não ficou marcado')
    preencher_data(page, '#fve-datepicker-reportstart', f'{ini:%d/%m/%Y}')
    preencher_data(page, '#fve-datepicker-reportend', f'{fim:%d/%m/%Y}')

    log(f'Fatia {n}: formulário preenchido ({ini:%d/%m/%Y} a {fim:%d/%m/%Y}), gerando')
    gerar = page.get_by_role('button', name='Gerar relatório')
    destino = TEMP / f'fve_fatia_{n}.csv'
    try:
        with page.expect_download(timeout=CFG['timeout_ms'] * 2) as info:
            gerar.click()
    except PlaywrightTimeout:
        # Já aconteceu de o 1º clique só mostrar a mensagem e o arquivo sair no 2º
        log(f'Fatia {n}: sem download no 1º clique, tentando de novo')
        with page.expect_download(timeout=CFG['timeout_ms'] * 3) as info:
            gerar.click()
    info.value.save_as(str(destino))
    log(f'Fatia {n}: {ini:%d/%m/%Y} a {fim:%d/%m/%Y} baixada ({destino.stat().st_size:,} bytes)')
    return destino


def ler_linhas_fve(arq):
    """Linhas do CSV como o Santander mandou. Se um dia vier Excel de verdade (começa com PK), converte antes."""
    if arq.read_bytes()[:2] == b'PK':
        csv = arq.with_suffix('.conv.csv')
        converter(arq, csv)
        arq = csv
    return arq.read_text(encoding='utf-8').splitlines()


def downloads_santander(page):
    """FVE AK: mês corrente + os 5 anteriores (o que o validador pede), em fatias juntadas num CSV só."""
    hoje = date.today()
    mes, ano = hoje.month - 5, hoje.year
    if mes < 1:
        mes, ano = mes + 12, ano - 1
    inicio = date(ano, mes, 1)
    fatias = fatias_periodo(inicio, hoje)
    log(f'Relatório FVE AK: {inicio:%d/%m/%Y} a {hoje:%d/%m/%Y} em {len(fatias)} fatias, {len(STATUS_FVE)} status')

    cabecalho, por_id = None, {}
    for n, (ini, fim) in enumerate(fatias, 1):
        arq = gerar_fatia(page, ini, fim, n)
        linhas = ler_linhas_fve(arq)
        if not linhas or not linhas[0].startswith('"ID";'):
            raise RuntimeError(f'Fatia {n} veio sem o cabeçalho esperado: {linhas[:1]}')
        if cabecalho is None:
            cabecalho = linhas[0]
        elif linhas[0] != cabecalho:
            raise RuntimeError(f'Fatia {n} veio com colunas diferentes das outras')
        for l in linhas[1:]:
            por_id[l.split(';', 1)[0]] = l  # ID é único; se repetir entre fatias fica a última
        log(f'Fatia {n}: {len(linhas) - 1:,} linhas')
        for f in TEMP.glob(f'fve_fatia_{n}*'):
            f.unlink()

    # Conferência: a menor DATA INDICACAO tem que estar no primeiro mês pedido
    datas = [datetime.strptime(l.split(';')[3].strip('"'), '%d-%m-%Y').date() for l in por_id.values()]
    if not datas or (min(datas).year, min(datas).month) != (inicio.year, inicio.month):
        raise RuntimeError(f'FVE juntado não começa em {inicio:%m/%Y} (menor data: {min(datas) if datas else "nenhuma"})')

    minimo = CFG.get('linhas_minimas', {}).get('fve_ak', 1)
    if len(por_id) < minimo:
        raise RuntimeError(f'FVE AK juntado com só {len(por_id):,} linhas (mínimo {minimo:,})')

    nome = CFG['santander']['arquivos']['fve_ak']
    final = TEMP / nome
    with open(final, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join([cabecalho, *por_id.values()]) + '\n')
    log(f'FVE AK juntado: {len(por_id):,} linhas, indicações de {min(datas):%d/%m/%Y} a {max(datas):%d/%m/%Y}')
    return [(final, nome)]


# ---------------------------------------------------------------- execução

TENTATIVAS = 2  # o navegador do robô já fechou sozinho no meio de downloads (16/10 e 20/10): tenta de novo


def abrir_navegador(p):
    ctx = p.chromium.launch_persistent_context(
        str(PERFIL), channel=NAVEGADOR, headless=not CFG['mostrar_navegador'],
        accept_downloads=True, downloads_path=str(TEMP), locale='pt-BR')
    ctx.set_default_timeout(CFG['timeout_ms'])
    # Rastro para descobrir quem fecha abas/navegador no meio do caminho
    ctx.on('close', lambda _: log('[rastro] navegador do robô foi fechado'))
    ctx.on('page', lambda pg: (log(f'[rastro] aba nova aberta: {pg.url.split("?")[0]}'),
                               pg.on('close', lambda x: log(f'[rastro] aba fechada: {x.url.split("?")[0]}')),
                               pg.on('crash', lambda x: log(f'[rastro] aba TRAVOU: {x.url.split("?")[0]}'))))
    return ctx


def rodar_portal(p, nome, login, downloads, so_login, entregar=True):
    """Roda um portal num navegador novo; se cair no meio, abre outro e tenta de novo
    (menos quando o site recusou o login: repetir senha errada pode bloquear o acesso)."""
    for tentativa in range(1, TENTATIVAS + 1):
        if tentativa > 1:
            time.sleep(30)  # token pedido logo em seguida do anterior já demorou a chegar
        ctx = abrir_navegador(p)
        page = ctx.new_page()
        try:
            login(page)
            if not so_login:
                arquivos = downloads(page)
                if entregar:
                    mover_para_entrada(arquivos)
                else:
                    log(f'TESTE: arquivos ficaram em temp_downloads, Entrada não foi tocada')
            return True
        except Exception as e:
            log(f'FALHA {nome} (tentativa {tentativa} de {TENTATIVAS}): {e}')
            print_erro(page, nome)
            if 'recusou o login' in str(e) or 'não passou da tela de login' in str(e):
                return False
        finally:
            try:
                ctx.close()
            except Exception:
                pass  # já estava fechado
    return False


def main():
    args = [a.lower() for a in sys.argv[1:]]
    entregar = '--sem-entregar' not in args
    args = [a for a in args if a != '--sem-entregar']
    alvo = args[0] if args else 'tudo'
    so_login = alvo == 'teste_login'
    LOGS.mkdir(exist_ok=True)
    TEMP.mkdir(exist_ok=True)
    log(f'Início do RPA ({alvo})')
    ok = True
    with sync_playwright() as p:
        if alvo in ('tudo', 'portal_ak', 'teste_login'):
            ok &= rodar_portal(p, 'portal_ak', login_portal_ak, downloads_portal_ak, so_login, entregar)
        if alvo in ('tudo', 'santander', 'teste_login'):
            ok &= rodar_portal(p, 'santander', login_santander, downloads_santander, so_login, entregar)
    log('Fim do RPA: ' + ('SUCESSO' if ok else 'COM FALHAS'))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
