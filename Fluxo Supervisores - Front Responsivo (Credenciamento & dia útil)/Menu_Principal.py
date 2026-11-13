"""Ponto de entrada da interface web do Boletim AK.

Dê 2 cliques neste arquivo (ou rode `python Menu_Principal.py`) — ele sobe
um servidor local e abre a tela no seu navegador padrão automaticamente.
Pra encerrar, feche a janela do terminal (Ctrl+C).
"""
import os
import sys
import threading
import time
import webbrowser

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

HOST = '127.0.0.1'
PORTA = 5151


def _abrir_navegador():
    time.sleep(1.0)
    webbrowser.open(f'http://{HOST}:{PORTA}')


def main():
    from app_web.server import criar_app

    app = criar_app()
    threading.Thread(target=_abrir_navegador, daemon=True).start()
    print(f"Boletim AK rodando em http://{HOST}:{PORTA} — feche esta janela pra encerrar.")
    app.run(host=HOST, port=PORTA, debug=False, use_reloader=False, threaded=True)


if __name__ == '__main__':
    main()
