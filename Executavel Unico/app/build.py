"""Gera o AK_Central.exe (PyInstaller, pasta única em dist\\AK_Central).

Os fluxos NÃO entram no executável: ele roda o código das pastas de sempre. Por isso o build
varre os .py dos fluxos e da Central, descobre todas as bibliotecas que eles importam e as
coloca dentro do executável. Módulos locais dos fluxos (calculo, render, comparativo_core...)
ficam de fora, porque são lidos da pasta do fluxo na hora.

Uso: python build.py
"""
import ast
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
CFG = json.loads((AQUI / 'config.json').read_text(encoding='utf-8'))
DOCS = Path(os.path.expandvars(CFG['documentos']))

IGNORAR_PASTAS = {'__pycache__', '_descartados', 'dev', 'Diagnosticos', '.git', 'node_modules'}
# Pacotes que carregam submódulos dinamicamente e precisam ir inteiros.
COLETAR_INTEIROS = ['holidays', 'engineio', 'socketio', 'flask_socketio', 'win32com', 'python_calamine',
                    'openpyxl', 'jinja2', 'playwright', 'scipy.optimize', 'customtkinter']


def pastas_dos_fluxos():
    pastas = [Path(str(a['pasta']).replace('{documentos}', str(DOCS))) for a in CFG['apps']]
    pastas.append(Path(CFG['central'].replace('{documentos}', str(DOCS))))
    # a pasta raiz do Supervisores tem os pacotes calculo/ render/ app_web/
    return pastas


def arquivos_py(pasta):
    for raiz, dirs, arqs in os.walk(pasta):
        dirs[:] = [d for d in dirs if d not in IGNORAR_PASTAS and not d.startswith('_backup')]
        for a in arqs:
            if a.endswith('.py'):
                yield Path(raiz) / a


def nomes_locais(pasta):
    locais = set()
    for p in arquivos_py(pasta):
        locais.add(p.stem)
        rel = p.relative_to(pasta).parts
        if len(rel) > 1:
            locais.add(rel[0])
    return locais


def imports_de(arquivo):
    try:
        arvore = ast.parse(arquivo.read_text(encoding='utf-8', errors='replace'))
    except SyntaxError:
        return set()
    nomes = set()
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            nomes.update(a.name for a in no.names)
        elif isinstance(no, ast.ImportFrom) and no.module and not no.level:
            nomes.add(no.module)
    return nomes


def existe(modulo):
    try:
        return importlib.util.find_spec(modulo) is not None
    except (ImportError, ValueError):
        return False


def descobre_imports():
    achados, locais = set(), set()
    for pasta in pastas_dos_fluxos():
        if not pasta.exists():
            print(f'  aviso: pasta não encontrada, pulando: {pasta}')
            continue
        # a pasta do Supervisores fica acima de Codigo/ etc.; varre a pasta do app e a de cima quando é Codigo
        alvo = pasta.parent if pasta.name.lower() == 'codigo' else pasta
        locais |= nomes_locais(alvo)
        for arq in arquivos_py(alvo):
            achados |= imports_de(arq)
    ocultos = set()
    for nome in sorted(achados):
        raiz = nome.split('.')[0]
        if raiz in locais or raiz == '__future__':
            continue
        if existe(nome):
            ocultos.add(nome)
        elif existe(raiz):
            ocultos.add(raiz)
        else:
            print(f'  aviso: "{nome}" é importado por algum fluxo, mas não está instalado neste Python')
    return sorted(ocultos)


def main():
    import PyInstaller.__main__
    from PyInstaller.utils.hooks import collect_submodules

    print('Procurando as bibliotecas usadas pelos fluxos...')
    ocultos = descobre_imports()
    for pacote in COLETAR_INTEIROS:
        if existe(pacote):
            ocultos += collect_submodules(pacote)
    ocultos += ['engineio.async_drivers.threading', 'central']
    ocultos = sorted(set(ocultos))
    print(f'  {len(ocultos)} módulos serão incluídos.')

    sep = os.pathsep
    args = [
        str(AQUI / 'ak_central.py'),
        '--name', 'AK_Central',
        '--noconfirm', '--clean', '--onedir', '--console', '--noupx',
        '--icon', str(AQUI / 'app_icon.ico'),
        '--distpath', str(RAIZ / 'dist'),
        '--workpath', str(RAIZ / 'build'),
        '--specpath', str(RAIZ / 'build'),
        '--paths', str(AQUI),
        '--add-data', f'{AQUI / "templates"}{sep}templates',
        '--add-data', f'{AQUI / "static"}{sep}static',
        '--add-data', f'{AQUI / "config.json"}{sep}.',
        '--collect-data', 'holidays',
        '--collect-all', 'playwright',
        '--collect-all', 'python_calamine',
    ]
    for m in ocultos:
        args += ['--hidden-import', m]
    PyInstaller.__main__.run(args)

    destino = RAIZ / 'dist' / 'AK_Central'
    shutil.copy2(AQUI / 'config.json', destino / 'config.json')  # editável ao lado do .exe
    print(f'\nPronto: {destino / "AK_Central.exe"}')
    print(f'Configuração editável: {destino / "config.json"}')


if __name__ == '__main__':
    sys.setrecursionlimit(5000)
    main()
