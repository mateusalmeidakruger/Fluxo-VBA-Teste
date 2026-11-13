r"""Abre o navegador em modo GRAVAÇÃO para registrar os cliques até cada download.

Uso:
    python gravar_caminho.py portal_ak
    python gravar_caminho.py santander

Faça o caminho normalmente (login, menus, filtros, checkbox, baixar) e feche o navegador.
Os cliques ficam em gravacoes\<nome>.py. As senhas digitadas são apagadas da gravação.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).parent
CFG = json.loads((PASTA / 'config.json').read_text(encoding='utf-8'))
URLS = {'portal_ak': CFG['portal_ak']['url_login'], 'santander': CFG['santander']['url']}

nome = sys.argv[1].strip().lower() if len(sys.argv) > 1 else ''
if nome not in URLS:
    print('Qual portal gravar?  1 = portal_ak   2 = santander')
    nome = {'1': 'portal_ak', '2': 'santander'}.get(input('Digite 1 ou 2: ').strip(), nome)
if nome not in URLS:
    raise SystemExit(__doc__)
print(f'Gravando: {nome}. Faça o caminho todo e feche o navegador no final.')

saida = PASTA / 'gravacoes' / f'{nome}.py'
if saida.exists():  # guarda a gravação anterior em vez de perder
    saida.replace(saida.with_name(f'{nome}_anterior.py'))
subprocess.run([sys.executable, '-m', 'playwright', 'codegen', '--target', 'python',
                '--lang', 'pt-BR', '-o', str(saida), URLS[nome]])

# Tira as senhas do arquivo gravado: toda linha que preenche campo de senha vira <SENHA>.
if saida.exists():
    linhas = saida.read_text(encoding='utf-8').splitlines()
    limpas = [re.sub(r'\.fill\((["\']).*?\1\)', '.fill("<SENHA>")', l)
              if re.search(r'senha|password|pass', l, re.I) else l for l in linhas]
    saida.write_text('\n'.join(limpas) + '\n', encoding='utf-8')
    print(f'Gravação salva em {saida} (senhas removidas).')
else:
    print('Nada foi gravado.')
