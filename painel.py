"""Painel Central dos fluxos AK.

Uma página só para: ver a base do dia (laudo do validador), distribuir, conferir as fontes
de cada fluxo VBA antes de rodar (pré-voo) e abrir os três apps que já existem.

O painel NÃO altera nenhum código nem planilha dos fluxos: só lê as pastas, roda os scripts
da Central (validador e distribuidor) e inicia os apps existentes como eles já são.

Uso: python painel.py  (ou dê dois cliques em "Iniciar Painel.bat") e abra http://localhost:5070
"""
import base64
import io
import json
import os
import re
import socket
import struct
import subprocess
import sys
import threading
import webbrowser
import zipfile
from datetime import date, datetime
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request

DOCS = Path(r'C:\Users\mateus.ferreira\Documents')
SATANICA = DOCS / 'Fluxo Planilhas' / 'Fluxo Planilhas Satanica'
CENTRAL = Path(__file__).resolve().parent / 'Central'
FLUXOS_VBA = SATANICA / 'Fluxos VBA'
PORTA = 5070

# Os três apps que já existem. O painel só os inicia (como estão) e abre a página de cada um.
APPS = [
    {'id': 'vba', 'nome': 'Fluxos VBA', 'descricao': 'Os 6 fluxos de contas: consolida respostas, roda as macros e distribui no OneDrive',
     'pasta': SATANICA / 'Codigos', 'script': 'Fluxo_Planilhas_Web.py', 'porta': 5000, 'exige_prevoo': True},
    {'id': 'sup', 'nome': 'Fluxo Supervisores', 'descricao': 'Boletins de supervisores, coordenadores e empresa, e o gatilho',
     'pasta': DOCS / 'Fluxo Supervisores', 'script': 'Menu_Principal.py', 'porta': 5151, 'exige_prevoo': False},
    {'id': 'dia', 'nome': 'Diária', 'descricao': 'Dashboard Comparativo e resumo para o Relatório Diário',
     'pasta': DOCS / 'Relatório Diária Atualizado' / 'Comparativo' / 'Codigo', 'script': 'Gerar_Dashboards.py', 'porta': 8050, 'exige_prevoo': False},
]

# Planilhas que o hub VBA roda (as outras aparecem no pré-voo, marcadas como fora do hub).
NO_HUB = {'Pendente de Abertura - VBA Macro', 'Pendente de Ativação', 'Contas Não Digitadas',
          'Pendente Credenciamento', 'Confirmacao Contas', 'Contas Fora SLA'}

# Pastas onde ficam as saídas do dia, e de onde o painel aceita abrir arquivos.
SAIDAS = [
    ('Diária', DOCS / 'Relatório Diária Atualizado' / 'Comparativo' / 'Saida'),
    ('Fluxo Supervisores', DOCS / 'Fluxo Supervisores' / 'dashboards'),
    ('Laudos da base', CENTRAL / 'laudos'),
]
RAIZES_PERMITIDAS = [p for _, p in SAIDAS] + [FLUXOS_VBA]

app = Flask(__name__, template_folder=str(Path(__file__).resolve().parent / 'templates'))
trava_tarefa = threading.Lock()


# ---------------------------------------------------------------- Base do dia

def laudo_de_hoje():
    pasta = CENTRAL / 'laudos'
    for arq in sorted(pasta.glob('*.json'), reverse=True) if pasta.exists() else []:
        laudo = json.loads(arq.read_text(encoding='utf-8'))
        if laudo.get('data_referencia') == date.today().isoformat():
            laudo['arquivo'] = arq.name
            return laudo
    return None


def ultima_distribuicao():
    pasta = CENTRAL / 'distribuicoes'
    regs = sorted(pasta.glob('*.json'), reverse=True) if pasta.exists() else []
    for arq in regs:
        reg = json.loads(arq.read_text(encoding='utf-8'))
        if reg['distribuido_em'][:10] == date.today().isoformat():
            return reg
    return None


def roda_script(script, *args):
    """Roda um script da Central e devolve (código de saída, texto)."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    proc = subprocess.run([sys.executable, '-B', script, *args], cwd=CENTRAL, capture_output=True,
                          timeout=900, env=env)
    texto = proc.stdout.decode('utf-8', 'replace') + proc.stderr.decode('utf-8', 'replace')
    texto = '\n'.join(l for l in texto.splitlines() if 'WARNING' not in l and 'warn(' not in l)
    return proc.returncode, texto.strip()


# ---------------------------------------------------------------- Pré-voo dos fluxos VBA

def consultas_power_query(xlsm):
    """Texto M das consultas guardadas na pasta de trabalho (leitura do arquivo, sem abrir o Excel)."""
    with zipfile.ZipFile(xlsm) as z:
        for nome in z.namelist():
            if not (nome.startswith('customXml/item') and nome.endswith('.xml')):
                continue
            bruto = z.read(nome)
            xml = bruto.decode('utf-16' if bruto[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8-sig')
            achado = re.search(r'<DataMashup[^>]*>([^<]+)</DataMashup>', xml)
            if achado:
                pacote = base64.b64decode(achado.group(1))
                tamanho = struct.unpack('<I', pacote[4:8])[0]
                with zipfile.ZipFile(io.BytesIO(pacote[8:8 + tamanho])) as zz:
                    return zz.read('Formulas/Section1.m').decode('utf-8-sig')
    return ''


def situacao_fonte(caminho, tipo):
    p = Path(caminho)
    hoje = date.today()
    if tipo == 'pasta':
        if not p.is_dir():
            return 'falta', 'A pasta não existe'
        arquivos = [a for a in p.iterdir() if a.is_file() and not a.name.startswith('~$')]
        if not arquivos:
            return 'falta', 'A pasta está vazia'
        recente = max(a.stat().st_mtime for a in arquivos)
    else:
        if not p.is_file():
            return 'falta', 'O arquivo não existe'
        recente = p.stat().st_mtime
    quando = datetime.fromtimestamp(recente)
    if quando.date() == hoje:
        return 'ok', f'Atualizado hoje às {quando:%H:%M}'
    return 'antigo', f'Última atualização em {quando:%d/%m às %H:%M}'


def prevoo():
    """Para cada planilha dos Fluxos VBA, confere se cada fonte do Power Query existe e é de hoje."""
    fluxos = []
    for xlsm in sorted(FLUXOS_VBA.rglob('*.xlsm')):
        m = consultas_power_query(xlsm)
        fontes = []
        vistos = set()
        for funcao, caminho in re.findall(r'(File\.Contents|Folder\.Files)\("([^"]+)"\)', m):
            if caminho in vistos:
                continue
            vistos.add(caminho)
            resposta = 'Resposta Comercia' in caminho  # consolidado pelo próprio hub na Parte 1
            tipo = 'pasta' if funcao == 'Folder.Files' else 'arquivo'
            estado, detalhe = situacao_fonte(caminho, tipo)
            if resposta and estado == 'antigo':
                estado, detalhe = 'info', detalhe + ' (o hub refaz este arquivo ao rodar)'
            fontes.append({'caminho': caminho, 'nome': Path(caminho).name, 'tipo': tipo,
                           'resposta': resposta, 'estado': estado, 'detalhe': detalhe})
        aberta = (xlsm.parent / ('~$' + xlsm.name)).exists()
        bloqueia = [f for f in fontes if not f['resposta'] and f['estado'] in ('falta', 'antigo')]
        bloqueia += [f for f in fontes if f['resposta'] and f['estado'] == 'falta']
        fluxos.append({'nome': xlsm.stem, 'no_hub': xlsm.stem in NO_HUB, 'aberta_no_excel': aberta,
                       'fontes': fontes, 'ok': not bloqueia and not aberta})
    return fluxos


# ---------------------------------------------------------------- Apps

def porta_aberta(porta):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(('127.0.0.1', porta)) == 0


def estado_geral():
    laudo = laudo_de_hoje()
    base_ok = bool(laudo) and laudo['status'] != 'REPROVADO'
    voo = prevoo()
    vba_ok = all(f['ok'] for f in voo if f['no_hub'])
    apps = []
    for a in APPS:
        motivo = None
        if not base_ok:
            motivo = 'Base do dia sem laudo aprovado'
        elif a['exige_prevoo'] and not vba_ok:
            motivo = 'O pré-voo encontrou fontes faltando ou antigas'
        apps.append({'id': a['id'], 'nome': a['nome'], 'descricao': a['descricao'], 'porta': a['porta'],
                     'rodando': porta_aberta(a['porta']), 'liberado': motivo is None, 'motivo': motivo})
    return {'hoje': date.today().strftime('%d/%m/%Y'), 'laudo': laudo, 'distribuicao': ultima_distribuicao(),
            'prevoo': voo, 'apps': apps}


# ---------------------------------------------------------------- Saídas do dia

def saidas_do_dia():
    hoje = date.today()
    grupos = []
    for titulo, pasta in SAIDAS:
        itens = []
        if pasta.exists():
            for arq in sorted(pasta.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                if arq.is_file() and datetime.fromtimestamp(arq.stat().st_mtime).date() == hoje and arq.suffix in ('.html', '.pdf', '.md', '.json', '.xlsx'):
                    itens.append({'nome': arq.name, 'caminho': str(arq),
                                  'hora': datetime.fromtimestamp(arq.stat().st_mtime).strftime('%H:%M')})
        grupos.append({'titulo': titulo, 'itens': itens})
    return grupos


# ---------------------------------------------------------------- Rotas

@app.route('/')
def index():
    return render_template('painel.html')


@app.route('/api/estado')
def api_estado():
    return jsonify(estado_geral())


@app.route('/api/saidas')
def api_saidas():
    return jsonify(saidas_do_dia())


@app.route('/api/validar', methods=['POST'])
def api_validar():
    if not trava_tarefa.acquire(blocking=False):
        return jsonify({'codigo': 1, 'texto': 'Já existe uma validação ou distribuição em andamento.'}), 409
    try:
        codigo, texto = roda_script('validador.py')
        return jsonify({'codigo': codigo, 'texto': texto})
    finally:
        trava_tarefa.release()


@app.route('/api/distribuir', methods=['POST'])
def api_distribuir():
    simular = request.json.get('simular', True)
    if not trava_tarefa.acquire(blocking=False):
        return jsonify({'codigo': 1, 'texto': 'Já existe uma validação ou distribuição em andamento.'}), 409
    try:
        codigo, texto = roda_script('distribuidor.py', *(['--simular'] if simular else []))
        return jsonify({'codigo': codigo, 'texto': texto})
    finally:
        trava_tarefa.release()


@app.route('/api/abrir-app', methods=['POST'])
def api_abrir_app():
    alvo = next((a for a in APPS if a['id'] == request.json.get('id')), None)
    if alvo is None:
        abort(404)
    estado = next(a for a in estado_geral()['apps'] if a['id'] == alvo['id'])
    if not estado['liberado']:
        return jsonify({'ok': False, 'texto': estado['motivo']}), 409
    url = f'http://localhost:{alvo["porta"]}'
    if not estado['rodando']:
        # Inicia o app como ele é, numa janela própria; ele mesmo abre o navegador.
        subprocess.Popen([sys.executable, alvo['script']], cwd=alvo['pasta'],
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        return jsonify({'ok': True, 'texto': f'{alvo["nome"]} iniciado; a página abre sozinha em {url}', 'url': None})
    return jsonify({'ok': True, 'texto': f'{alvo["nome"]} já estava rodando', 'url': url})


@app.route('/api/abrir-arquivo', methods=['POST'])
def api_abrir_arquivo():
    caminho = Path(request.json.get('caminho', '')).resolve()
    if not any(caminho.is_relative_to(r.resolve()) for r in RAIZES_PERMITIDAS) or not caminho.is_file():
        abort(403)
    os.startfile(caminho)
    return jsonify({'ok': True})


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')
    threading.Timer(1.2, lambda: webbrowser.open(f'http://localhost:{PORTA}')).start()
    print(f'Painel Central em http://localhost:{PORTA}  (Ctrl+C para encerrar)')
    app.run(host='127.0.0.1', port=PORTA, debug=False, threaded=True)
