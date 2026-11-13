#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GERAR DASHBOARDS — Interface visual.
Aperte ▶ Run no VS Code: abre a interface no navegador automaticamente.
Feche o terminal para parar.
"""
import http.server, json, os, re, subprocess, sys, threading, webbrowser, glob
from pathlib import Path

PORT = 8050
BASE = Path(__file__).resolve().parent          # .../Codigo
SAIDA = BASE / ".." / "Saida"

# ============================================================================
# Leitura dos meses de comparativo_core.py
# ============================================================================
CORE_PATH = BASE / "comparativo_core.py"

_MES_NOME = {1:'janeiro',2:'fevereiro',3:'março',4:'abril',5:'maio',6:'junho',
             7:'julho',8:'agosto',9:'setembro',10:'outubro',11:'novembro',12:'dezembro'}

def detectar_mes():
    """Detecta o mês de referência automático (mesma lógica do comparativo_core)."""
    from datetime import date
    hoje = date.today()
    if hoje.day <= 5:
        return ((hoje.month - 2) % 12) + 1
    return hoje.month

# ============================================================================
# Apagar arquivos gerados
# ============================================================================
def apagar_arquivos(prefixo):
    """Apaga Dashboard_<prefixo>_*.html e Resumo_<prefixo>_*.json da pasta Saida."""
    apagados = []
    for padrao in [f'Dashboard_{prefixo}_*.html', f'Resumo_{prefixo}_*.json']:
        for arq in glob.glob(str(SAIDA / padrao)):
            try:
                os.remove(arq)
                apagados.append(os.path.basename(arq))
            except Exception as e:
                return {'ok': False, 'erro': f'Erro ao apagar {os.path.basename(arq)}: {e}'}
    if apagados:
        return {'ok': True, 'mensagem': f'Apagados: {", ".join(apagados)}'}
    return {'ok': True, 'mensagem': 'Nenhum arquivo encontrado para apagar.'}

# ============================================================================
# Handler HTTP
# ============================================================================
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # silencia logs normais do servidor
        pass

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, path):
        body = Path(path).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/' or self.path == '/index.html':
            self._html(BASE / 'interface.html')
        elif self.path == '/config':
            mes = detectar_mes()
            self._json({
                'comparativo': {'mes_atual': mes},
            })
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(length) if length else b''

        if self.path == '/gerar-comparativo':
            mes = None
            if body:
                try:
                    mes = json.loads(body).get('mes')
                except Exception:
                    pass
            extra_args = ['--mes', str(mes)] if mes else []
            result = self._rodar_script('gerar_dashboard.py', timeout=300, extra_args=extra_args)
            self._json(result, 200 if result['ok'] else 500)

        elif self.path == '/apagar-comparativo':
            result = apagar_arquivos('Comparativo')
            self._json(result, 200 if result['ok'] else 500)

        else:
            self.send_error(404)

    def _rodar_script(self, script, timeout=120, extra_args=None):
        """Executa um script Python e retorna o resultado."""
        script_path = BASE / script
        try:
            cmd = [sys.executable, str(script_path)] + (extra_args or [])
            proc = subprocess.run(
                cmd,
                capture_output=True, text=True, timeout=timeout,
                cwd=str(BASE),
                # os scripts escrevem a saída em UTF-8 (ver o bloco de
                # reconfigure no topo deles); sem dizer isso aqui, o Python
                # decodifica com a codepage do Windows e o texto chega com
                # acento quebrado na interface.
                encoding='utf-8', errors='replace',
            )
            saida = (proc.stdout + proc.stderr).strip()
            if proc.returncode == 0:
                return {'ok': True, 'mensagem': saida or 'Concluído com sucesso.'}
            else:
                return {'ok': False, 'erro': saida or f'Código de saída: {proc.returncode}'}
        except subprocess.TimeoutExpired:
            return {'ok': False, 'erro': f'Timeout: o script demorou mais de {timeout} segundos.'}
        except Exception as e:
            return {'ok': False, 'erro': str(e)}

# ============================================================================
# Main
# ============================================================================
def main():
    global PORT
    if '--port' in sys.argv:
        idx = sys.argv.index('--port')
        PORT = int(sys.argv[idx + 1])

    os.makedirs(SAIDA, exist_ok=True)
    server = http.server.HTTPServer(('127.0.0.1', PORT), Handler)
    url = f'http://localhost:{PORT}'
    print(f'╔══════════════════════════════════════════╗')
    print(f'║  Interface aberta em: {url}  ║')
    print(f'║  Feche este terminal para parar.         ║')
    print(f'╚══════════════════════════════════════════╝')

    # Abre no navegador automaticamente
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\nServidor encerrado.')
        server.server_close()

if __name__ == '__main__':
    main()
