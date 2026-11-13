r"""Abre o navegador em modo GRAVAÇÃO no portal de chamados (Process & Operations).

Uso:
    python gravar_caminho.py

Faça o caminho de UM chamado (login, "Conta PJ", formulário). Pode parar antes de enviar.
Feche o navegador no final. Os passos ficam em gravacoes\chamado.py.
Senha e CPF digitados são trocados por <SENHA> e <CPF> na gravação.
"""
import re
import subprocess
import sys
from pathlib import Path

PASTA = Path(__file__).parent
URL = 'https://clients.toolsds.com/chassi/login'

saida = PASTA / 'gravacoes' / 'chamado.py'
if saida.exists():  # guarda a gravação anterior em vez de perder
    saida.replace(saida.with_name('chamado_anterior.py'))
print('Gravando o portal de chamados. Faça o caminho de um chamado e feche o navegador no final.')
subprocess.run([sys.executable, '-m', 'playwright', 'codegen', '--target', 'python',
                '--lang', 'pt-BR', '-o', str(saida), URL])

if saida.exists():
    limpas = []
    for l in saida.read_text(encoding='utf-8').splitlines():
        if re.search(r'senha|password|pass', l, re.I):
            l = re.sub(r'\.fill\((["\']).*?\1\)', '.fill("<SENHA>")', l)
        # CPF (11 dígitos, com ou sem pontuação) vira <CPF>
        l = re.sub(r'\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b', '<CPF>', l)
        limpas.append(l)
    saida.write_text('\n'.join(limpas) + '\n', encoding='utf-8')
    print(f'Gravação salva em {saida} (senha e CPF removidos).')
else:
    print('Nada foi gravado.')
