"""Roda os 6 fluxos VBA pelo hub (Satanica\\Codigos\\Fluxo_Planilhas_Web.py) sem ninguém clicar.

Última etapa do rodar_dia.py. Só roda se a base de hoje já foi distribuída (logs\\pos_download_<data>.envio,
gravado pelo pos_download.py depois do LIBERAR do auditor e do distribuidor).

Como funciona:
  1. sobe o hub na porta 5000 sem abrir o navegador (o arquivo original não é alterado); se o hub já estiver
     aberto, usa ele e não fecha no fim;
  2. Edge headless abre o painel e usa o socket da própria página: 'iniciar' com 'todos';
  3. a confirmação da substituição é dada automaticamente (a base já passou pelo validador e pelo auditor);
  4. fluxo que der erro no 'todos' roda de novo sozinho, uma vez (falha intermitente da macro observada
     em 28/10/2026 no Pendente de Abertura e no Não Digitados, que funcionaram sozinhos);
  5. se algum continuar com erro, manda e-mail para o Mateus.

Roda uma vez por dia: no fim grava logs\\vba_<data>.feito.

Uso:
    python rodar_vba.py            o que o rodar_dia.py chama
    python rodar_vba.py --forcar   roda mesmo sem a base distribuída hoje ou se já rodou hoje
"""
import argparse
import socket
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DOCS = Path.home() / 'Documents'
HUB = DOCS / 'Fluxo Planilhas' / 'Fluxo Planilhas Satanica' / 'Codigos' / 'Fluxo_Planilhas_Web.py'
SUPERVISORES = DOCS / 'Fluxo VBA Teste' / 'Fluxo Supervisores - Front Responsivo'
EMAIL_AVISO = 'mateus.ferreira@almeidakruger.com.br'
URL = 'http://127.0.0.1:5000'
PASTA_LOGS = AQUI / 'logs'
LIMITE_RODADA_S = 90 * 60

# Sobe o hub como está, só trocando o webbrowser.open por nada (sem janela do navegador às 7h).
SUBIR_HUB = ('import runpy, sys, webbrowser; webbrowser.open = lambda *a, **k: True; '
             'sys.argv = [sys.argv[1]]; runpy.run_path(sys.argv[0], run_name="__main__")')

LOG = None


def log(msg):
    linha = f'[{datetime.now():%H:%M:%S}] {msg}'
    print(linha, flush=True)
    LOG.write(linha + '\n')
    LOG.flush()


def hub_no_ar():
    try:
        with socket.create_connection(('127.0.0.1', 5000), timeout=2):
            return True
    except OSError:
        return False


def sobe_hub():
    proc = subprocess.Popen([sys.executable, '-B', '-c', SUBIR_HUB, str(HUB)], cwd=HUB.parent,
                            stdout=LOG, stderr=LOG)
    for _ in range(60):
        if hub_no_ar():
            return proc
        if proc.poll() is not None:
            raise RuntimeError(f'o hub fechou ao subir (código {proc.returncode})')
        time.sleep(1)
    proc.kill()
    raise RuntimeError('o hub não respondeu na porta 5000 em 60s')


def rodada(pg, estado, fluxo):
    """Dispara 'todos' ou um índice e devolve {índice: 'concluido' | 'erro'}."""
    estado.update(conf=False, fim=False, prog={})
    pg.evaluate('(f) => socket.emit("iniciar", {fluxo: f})', fluxo)
    log(f'disparado: {fluxo}')
    inicio = time.time()
    while not estado['fim']:
        pg.wait_for_timeout(1000)
        if estado['conf']:
            estado['conf'] = False
            pg.evaluate('socket.emit("confirmar")')
            log('substituição confirmada')
        if time.time() - inicio > LIMITE_RODADA_S:
            pg.evaluate('socket.emit("parar")')
            raise RuntimeError(f'a rodada "{fluxo}" passou de {LIMITE_RODADA_S // 60} min')
    return {i: s for i, s in estado['prog'].items() if s in ('concluido', 'erro')}


def roda_fluxos():
    from playwright.sync_api import sync_playwright
    estado = {'conf': False, 'fim': False, 'prog': {}}

    def evento(tipo, a=None, b=None):
        if tipo == 'log':
            LOG.write(f'    [{b}] {a}\n')
            LOG.flush()
        elif tipo == 'status':
            log(f'hub: {a}')
        elif tipo == 'prog':
            estado['prog'][a] = b
        elif tipo == 'conf':
            estado['conf'] = True
        elif tipo == 'fim':
            estado['fim'] = True

    with sync_playwright() as p:
        br = p.chromium.launch(channel='msedge', headless=True)
        try:
            pg = br.new_page()
            pg.expose_function('pyEvento', evento)
            pg.goto(URL)
            pg.wait_for_function("typeof socket !== 'undefined' && socket.connected", timeout=30000)
            pg.evaluate("""() => {
              socket.on('log', d => pyEvento('log', d.msg, d.tag));
              socket.on('status', d => pyEvento('status', d.msg));
              socket.on('fluxo_progresso', d => pyEvento('prog', d.indice, d.status));
              socket.on('mostrar_confirmacao', () => pyEvento('conf'));
              socket.on('execucao_finalizada', () => pyEvento('fim'));
            }""")
            resultado = rodada(pg, estado, 'todos')
            for i in sorted(i for i, s in resultado.items() if s == 'erro'):
                log(f'fluxo {i} deu erro no "todos"; rodando sozinho')
                resultado.update(rodada(pg, estado, str(i)))
            return resultado
        finally:
            br.close()


def avisa(assunto, corpo):
    try:
        sys.path.insert(0, str(SUPERVISORES))
        from enviar import enviar_email
        enviar_email(destinatario=EMAIL_AVISO, assunto=assunto, corpo=corpo)
        log(f'Aviso enviado para {EMAIL_AVISO}')
    except Exception as e:
        log(f'Não consegui mandar o aviso por e-mail: {e}')


def main():
    global LOG
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    PASTA_LOGS.mkdir(exist_ok=True)
    LOG = open(PASTA_LOGS / f'vba_{datetime.now():%Y%m%d_%H%M%S}.log', 'a', encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--forcar', action='store_true', help='Roda sem a base distribuída hoje ou se já rodou hoje')
    args = ap.parse_args()

    hoje = date.today()
    feito = PASTA_LOGS / f'vba_{hoje.isoformat()}.feito'
    if not args.forcar:
        if not (PASTA_LOGS / f'pos_download_{hoje.isoformat()}.envio').exists():
            log('A base de hoje não foi distribuída (sem pos_download_<hoje>.envio). Fluxos VBA não rodam.')
            return 1
        if feito.exists():
            log(f'Os fluxos VBA de hoje já rodaram ({feito.name}). Use --forcar para rodar de novo.')
            return 0

    proc = None
    try:
        if hub_no_ar():
            log('Hub já estava aberto na porta 5000; vou usar ele e não fechar no fim.')
        else:
            proc = sobe_hub()
            log('Hub no ar (sem navegador).')
        resultado = roda_fluxos()
    except Exception as e:
        log(f'ERRO: {e!r}')
        avisa('[RPA AK] Fluxos VBA não rodaram',
              f'A rodada automática dos fluxos VBA de {hoje:%d/%m/%Y} deu erro:\n\n{e!r}\n\n'
              f'Log em {LOG.name}. Dá para rodar à mão pelo hub.')
        return 1
    finally:
        if proc and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)
            log('Hub fechado.')

    feito.write_text(datetime.now().isoformat(timespec='seconds'), encoding='utf-8')
    erros = sorted(i for i, s in resultado.items() if s == 'erro')
    log(f'Fluxos concluídos: {sum(s == "concluido" for s in resultado.values())} / {len(resultado)}')
    if erros or len(resultado) < 6:
        log(f'Com erro mesmo rodando sozinho: {erros}')
        avisa('[RPA AK] Fluxos VBA terminaram com erro',
              f'Na rodada automática de {hoje:%d/%m/%Y}, estes fluxos (índice do hub) não concluíram: {erros}.\n'
              f'Resultado por índice: {resultado}\n\nLog em {LOG.name}. Dá para rodar à mão pelo hub.')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
