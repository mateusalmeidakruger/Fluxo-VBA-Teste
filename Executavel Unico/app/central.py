"""Painel do AK Central.

Evolução do painel.py de Fluxo VBA Teste, com:
- caminhos e apps num config.json ao lado do executável (nada fixo no código);
- a sequência do dia: validar -> veredito do auditor -> distribuir -> liberar os apps;
- os apps iniciados pelo próprio executável, rodando o código das pastas de sempre.

O painel não altera código nem planilha dos fluxos: lê as pastas, roda o validador e o
distribuidor da Central e inicia os apps como eles são.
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

CONGELADO = getattr(sys, 'frozen', False)
PASTA_APP = Path(sys.executable).parent if CONGELADO else Path(__file__).resolve().parent
RECURSOS = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))


# ---------------------------------------------------------------- Configuração

def _expande(valor, docs):
    return Path(str(valor).replace('{documentos}', str(docs)))


def carrega_config():
    arq = PASTA_APP / 'config.json'
    if not arq.exists():
        arq = RECURSOS / 'config.json'
    bruto = json.loads(arq.read_text(encoding='utf-8'))
    docs = Path(os.path.expandvars(bruto['documentos']))
    cfg = {
        'arquivo': str(arq),
        'porta': int(bruto.get('porta', 5070)),
        'central': _expande(bruto['central'], docs),
        'fluxos_vba': _expande(bruto['fluxos_vba'], docs),
        'no_hub': set(bruto['no_hub']),
        'exigir_auditor': bool(bruto.get('exigir_auditor', True)),
        'exigir_distribuicao': bool(bruto.get('exigir_distribuicao', True)),
        'apps': [],
        'saidas': [(s['titulo'], _expande(s['pasta'], docs)) for s in bruto['saidas']],
    }
    for a in bruto['apps']:
        cfg['apps'].append({**a, 'pasta': _expande(a['pasta'], docs),
                            'dados': [_expande(d, docs) for d in a.get('dados', [])]})
    return cfg


CFG = carrega_config()
CENTRAL = CFG['central']
RAIZES_PERMITIDAS = [p for _, p in CFG['saidas']]
EXTENSOES_ABRIVEIS = {'.html', '.pdf', '.md', '.json', '.xlsx', '.csv', '.txt'}

app = Flask(__name__, template_folder=str(RECURSOS / 'templates'), static_folder=str(RECURSOS / 'static'))
trava_tarefa = threading.Lock()


def corpo_json():
    return request.get_json(silent=True) or {}


# ---------------------------------------------------------------- Base do dia

def _jsons_de_hoje(pasta, campo_data):
    hoje = date.today().isoformat()
    for arq in sorted(pasta.glob('*.json'), reverse=True) if pasta.exists() else []:
        try:
            reg = json.loads(arq.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if str(reg.get(campo_data, ''))[:10] == hoje:
            reg['arquivo'] = arq.name
            return reg
    return None


def laudo_de_hoje():
    return _jsons_de_hoje(CENTRAL / 'laudos', 'data_referencia')


def ultima_distribuicao():
    return _jsons_de_hoje(CENTRAL / 'distribuicoes', 'distribuido_em')


def veredito_de_hoje():
    """Veredito do auditor (camada 2) registrado hoje, para o laudo de hoje."""
    reg = _jsons_de_hoje(CENTRAL / 'auditorias', 'registrado_em')
    laudo = laudo_de_hoje()
    if reg and laudo and reg.get('laudo') != laudo['arquivo']:
        reg['desatualizado'] = True  # foi dado para um laudo anterior
    return reg


def roda_script(script, *args):
    """Roda um script da Central e devolve (código de saída, texto)."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    try:
        proc = subprocess.run([sys.executable, '-B', script, *args], cwd=CENTRAL, capture_output=True,
                              timeout=900, env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        return 1, f'{script} passou de 15 minutos e foi interrompido.'
    texto = proc.stdout.decode('utf-8', 'replace') + proc.stderr.decode('utf-8', 'replace')
    linhas = [l for l in texto.splitlines() if not re.search(r'\bwarnings?\.warn\(|UserWarning', l)]
    return proc.returncode, '\n'.join(linhas).strip()


# ---------------------------------------------------------------- Pré-voo dos fluxos VBA

def consultas_power_query(xlsm):
    """Texto M das consultas guardadas na pasta de trabalho (lê o arquivo, sem abrir o Excel)."""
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
    """Para pastas, olha o arquivo MAIS ANTIGO: um arquivo novo não esconde os velhos."""
    p = Path(caminho)
    hoje = date.today()
    if tipo == 'pasta':
        if not p.is_dir():
            return 'falta', 'A pasta não existe'
        arquivos = [a for a in p.iterdir() if a.is_file() and not a.name.startswith('~$')]
        if not arquivos:
            return 'falta', 'A pasta está vazia'
        quando = datetime.fromtimestamp(min(a.stat().st_mtime for a in arquivos))
        if quando.date() == hoje:
            return 'ok', f'{len(arquivos)} arquivo(s), todos de hoje'
        antigos = sum(1 for a in arquivos if datetime.fromtimestamp(a.stat().st_mtime).date() != hoje)
        return 'antigo', f'{antigos} de {len(arquivos)} arquivo(s) não são de hoje (o mais antigo é de {quando:%d/%m})'
    if not p.is_file():
        return 'falta', 'O arquivo não existe'
    quando = datetime.fromtimestamp(p.stat().st_mtime)
    if quando.date() == hoje:
        return 'ok', f'Atualizado hoje às {quando:%H:%M}'
    return 'antigo', f'Última atualização em {quando:%d/%m às %H:%M}'


def prevoo():
    """Para cada planilha do hub, confere se cada fonte do Power Query existe e é de hoje."""
    fluxos = []
    pasta = CFG['fluxos_vba']
    for xlsm in sorted(pasta.rglob('*.xlsm')) if pasta.exists() else []:
        if xlsm.stem not in CFG['no_hub']:
            continue  # o Capacity e outras planilhas fora do hub não entram no AK Central
        try:
            m = consultas_power_query(xlsm)
        except (OSError, zipfile.BadZipFile, KeyError, ValueError) as erro:
            fluxos.append({'nome': xlsm.stem, 'aberta_no_excel': False, 'fontes': [], 'ok': False,
                           'erro': f'Não deu para ler as consultas: {erro}'})
            continue
        fontes, vistos = [], set()
        for funcao, caminho in re.findall(r'(File\.Contents|Folder\.Files)\("([^"]+)"\)', m):
            if caminho in vistos:
                continue
            vistos.add(caminho)
            resposta = 'Resposta Comercia' in caminho  # o próprio hub refaz este arquivo
            tipo = 'pasta' if funcao == 'Folder.Files' else 'arquivo'
            estado, detalhe = situacao_fonte(caminho, tipo)
            if resposta and estado == 'antigo':
                estado, detalhe = 'info', detalhe + ' (o hub refaz este arquivo ao rodar)'
            fontes.append({'caminho': caminho, 'nome': Path(caminho).name, 'tipo': tipo,
                           'resposta': resposta, 'estado': estado, 'detalhe': detalhe})
        aberta = (xlsm.parent / ('~$' + xlsm.name)).exists()
        bloqueia = [f for f in fontes if (not f['resposta'] and f['estado'] in ('falta', 'antigo'))
                    or (f['resposta'] and f['estado'] == 'falta')]
        fluxos.append({'nome': xlsm.stem, 'aberta_no_excel': aberta, 'fontes': fontes,
                       'ok': not bloqueia and not aberta, 'erro': None})
    return fluxos


# ---------------------------------------------------------------- Apps

def porta_aberta(porta):
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(('127.0.0.1', porta)) == 0


def dados_do_app(a):
    """Arquivos de dados que o app lê: existem e são de hoje? (aviso, não bloqueia)"""
    itens = []
    for p in a['dados']:
        tipo = 'pasta' if not p.suffix else 'arquivo'
        estado, detalhe = situacao_fonte(p, tipo)
        itens.append({'nome': p.name, 'caminho': str(p), 'estado': estado, 'detalhe': detalhe})
    return itens


def etapas():
    laudo = laudo_de_hoje()
    veredito = veredito_de_hoje()
    dist = ultima_distribuicao()
    laudo_ok = bool(laudo) and laudo.get('status') != 'REPROVADO'
    auditor_ok = (not CFG['exigir_auditor']) or (bool(veredito) and veredito.get('veredito') == 'LIBERAR'
                                                  and not veredito.get('desatualizado'))
    dist_ok = (not CFG['exigir_distribuicao']) or (bool(dist) and bool(laudo) and dist.get('laudo') == laudo['arquivo'])
    return laudo, veredito, dist, laudo_ok, auditor_ok, dist_ok


def estado_geral():
    laudo, veredito, dist, laudo_ok, auditor_ok, dist_ok = etapas()
    voo = prevoo()
    vba_ok = all(f['ok'] for f in voo)
    apps = []
    for a in CFG['apps']:
        motivo = None
        if not laudo_ok:
            motivo = 'A base de hoje ainda não tem laudo aprovado.'
        elif not auditor_ok:
            motivo = 'Falta o veredito LIBERAR do auditor para o laudo de hoje.'
        elif not dist_ok:
            motivo = 'A base de hoje ainda não foi distribuída.'
        elif a.get('exige_prevoo') and not vba_ok:
            motivo = 'O pré-voo encontrou fontes faltando, antigas ou planilha aberta no Excel.'
        apps.append({'id': a['id'], 'nome': a['nome'], 'descricao': a['descricao'], 'porta': a['porta'],
                     'pasta': str(a['pasta']), 'rodando': porta_aberta(a['porta']),
                     'liberado': motivo is None, 'motivo': motivo, 'dados': dados_do_app(a)})
    return {
        'hoje': date.today().strftime('%d/%m/%Y'),
        'congelado': CONGELADO,
        'config': CFG['arquivo'],
        'exigir_auditor': CFG['exigir_auditor'],
        'exigir_distribuicao': CFG['exigir_distribuicao'],
        'laudo': laudo, 'veredito': veredito, 'distribuicao': dist,
        'etapas': {'laudo': laudo_ok, 'auditor': auditor_ok, 'distribuicao': dist_ok},
        'prevoo': voo, 'apps': apps,
    }


# ---------------------------------------------------------------- Saídas do dia

def saidas_do_dia():
    hoje = date.today()
    grupos = []
    for titulo, pasta in CFG['saidas']:
        itens = []
        if pasta.exists():
            for arq in sorted(pasta.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
                quando = datetime.fromtimestamp(arq.stat().st_mtime)
                if arq.is_file() and quando.date() == hoje and arq.suffix.lower() in EXTENSOES_ABRIVEIS:
                    itens.append({'nome': arq.name, 'caminho': str(arq), 'hora': quando.strftime('%H:%M')})
        grupos.append({'titulo': titulo, 'itens': itens})
    return grupos


# ---------------------------------------------------------------- Rotas

@app.route('/')
def index():
    return render_template('central.html')


@app.route('/api/estado')
def api_estado():
    return jsonify(estado_geral())


@app.route('/api/saidas')
def api_saidas():
    return jsonify(saidas_do_dia())


def _com_trava(funcao):
    if not trava_tarefa.acquire(blocking=False):
        return jsonify({'codigo': 1, 'texto': 'Já existe uma validação ou distribuição em andamento.'}), 409
    try:
        codigo, texto = funcao()
        return jsonify({'codigo': codigo, 'texto': texto})
    finally:
        trava_tarefa.release()


@app.route('/api/validar', methods=['POST'])
def api_validar():
    return _com_trava(lambda: roda_script('validador.py'))


@app.route('/api/auditor', methods=['POST'])
def api_auditor():
    """Registra o veredito da camada 2 (agente auditor-base), dado para o laudo de hoje."""
    corpo = corpo_json()
    veredito = corpo.get('veredito')
    if veredito not in ('LIBERAR', 'SEGURAR'):
        return jsonify({'ok': False, 'texto': 'O veredito precisa ser LIBERAR ou SEGURAR.'}), 400
    laudo = laudo_de_hoje()
    if not laudo or laudo.get('status') == 'REPROVADO':
        return jsonify({'ok': False, 'texto': 'Valide a base antes: não há laudo aprovado de hoje.'}), 409
    pasta = CENTRAL / 'auditorias'
    pasta.mkdir(parents=True, exist_ok=True)
    agora = datetime.now()
    reg = {'registrado_em': agora.isoformat(timespec='seconds'), 'veredito': veredito,
           'laudo': laudo['arquivo'], 'observacao': str(corpo.get('observacao', ''))[:2000]}
    (pasta / f'{agora:%Y-%m-%d_%H%M%S}.json').write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding='utf-8')
    return jsonify({'ok': True, 'texto': f'Veredito {veredito} registrado.'})


@app.route('/api/distribuir', methods=['POST'])
def api_distribuir():
    simular = corpo_json().get('simular', True)
    _, _, _, laudo_ok, auditor_ok, _ = etapas()
    if not simular and not (laudo_ok and auditor_ok):
        return jsonify({'codigo': 1, 'texto': 'A distribuição real exige laudo aprovado e o veredito LIBERAR do auditor.'}), 409
    return _com_trava(lambda: roda_script('distribuidor.py', *(['--simular'] if simular else [])))


@app.route('/api/abrir-app', methods=['POST'])
def api_abrir_app():
    alvo = next((a for a in CFG['apps'] if a['id'] == corpo_json().get('id')), None)
    if alvo is None:
        abort(404)
    estado = next(a for a in estado_geral()['apps'] if a['id'] == alvo['id'])
    url = f'http://localhost:{alvo["porta"]}'
    if estado['rodando']:
        return jsonify({'ok': True, 'texto': f'{alvo["nome"]} já está aberto.', 'url': url})
    if not estado['liberado']:
        return jsonify({'ok': False, 'texto': estado['motivo']}), 409
    script = alvo['pasta'] / alvo['script']
    if not script.is_file():
        return jsonify({'ok': False, 'texto': f'Script não encontrado: {script}'}), 404
    # Dentro do .exe, sys.executable é o próprio AK_Central.exe, que roda o script (ak_central.py).
    subprocess.Popen([sys.executable, str(script)], cwd=alvo['pasta'],
                     creationflags=getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))
    return jsonify({'ok': True, 'texto': f'{alvo["nome"]} está iniciando; a página dele abre sozinha.', 'url': None})


@app.route('/api/abrir-arquivo', methods=['POST'])
def api_abrir_arquivo():
    caminho = Path(str(corpo_json().get('caminho', ''))).resolve()
    if (not any(caminho.is_relative_to(r.resolve()) for r in RAIZES_PERMITIDAS)
            or not caminho.is_file() or caminho.suffix.lower() not in EXTENSOES_ABRIVEIS):
        abort(403)
    os.startfile(caminho)
    return jsonify({'ok': True})


@app.route('/api/abrir-pasta', methods=['POST'])
def api_abrir_pasta():
    """Abre no Explorer a pasta de Entrada da Central."""
    pasta = CENTRAL / 'Entrada'
    if pasta.is_dir():
        os.startfile(pasta)
    return jsonify({'ok': pasta.is_dir()})


def main():
    porta = int(os.environ.get('AK_CENTRAL_PORTA', CFG['porta']))
    url = f'http://localhost:{porta}'
    if porta_aberta(porta):
        print(f'O AK Central já está aberto em {url}')
        webbrowser.open(url)
        return
    if not os.environ.get('AK_CENTRAL_SEM_NAVEGADOR'):
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f'AK Central em {url}  (feche esta janela para encerrar)')
    print(f'Configuração: {CFG["arquivo"]}')
    app.run(host='127.0.0.1', port=porta, debug=False, threaded=True)


if __name__ == '__main__':
    main()
