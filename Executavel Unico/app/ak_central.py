"""AK Central: ponto de entrada único dos fluxos AK.

Sem argumentos, abre o painel (central.py). Com um script .py como argumento, roda esse script
com o Python que vem dentro do executável, a partir da pasta dele. É assim que o painel inicia os
apps e que os apps chamam os próprios scripts auxiliares: dentro do .exe, sys.executable é o
próprio AK_Central.exe, então `[sys.executable, 'script.py', ...]` volta para cá.

    AK_Central.exe                              -> painel
    AK_Central.exe --run C:\\...\\Menu_Principal.py -> roda o scriptr
    AK_Central.exe -B validador.py              -> idem (flags do Python são ignoradas)
"""
import multiprocessing
import os
import runpy
import sys
from pathlib import Path

FLAGS_PYTHON = {'-B', '-u', '-E', '-s', '-I', '-O', '-X'}


def prepara_saida():
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass


def roda_script(script, argumentos):
    caminho = Path(script)
    if not caminho.is_absolute():
        caminho = Path.cwd() / caminho
    caminho = caminho.resolve()
    if not caminho.is_file():
        print(f'AK Central: script não encontrado: {caminho}', file=sys.stderr)
        return 2
    sys.argv = [str(caminho), *argumentos]
    sys.path.insert(0, str(caminho.parent))
    try:
        runpy.run_path(str(caminho), run_name='__main__')
    except SystemExit as fim:
        return fim.code if isinstance(fim.code, int) else (0 if fim.code is None else 1)
    return 0


def aponta_navegadores_playwright():
    """Dentro do .exe, o Playwright procuraria o Chromium dentro do pacote. Usa o já instalado no PC."""
    if getattr(sys, 'frozen', False) and 'PLAYWRIGHT_BROWSERS_PATH' not in os.environ:
        instalados = Path(os.environ.get('LOCALAPPDATA', '')) / 'ms-playwright'
        if instalados.is_dir():
            os.environ['PLAYWRIGHT_BROWSERS_PATH'] = str(instalados)


def main():
    multiprocessing.freeze_support()
    prepara_saida()
    aponta_navegadores_playwright()
    args = sys.argv[1:]
    while args and (args[0] in FLAGS_PYTHON or args[0].startswith('-X')):
        args.pop(0)
    if args and args[0] == '--run':
        args.pop(0)
    if args and args[0].lower().endswith('.py'):
        sys.exit(roda_script(args[0], args[1:]))

    import central
    central.main()


if __name__ == '__main__':
    main()
