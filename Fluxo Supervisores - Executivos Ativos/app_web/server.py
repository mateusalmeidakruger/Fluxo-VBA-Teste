"""App Flask da interface web local — substitui a GUI Tkinter
(`interface.py`) sem duplicar nenhuma regra de negócio: toda geração,
envio, exclusão e snapshot continuam sendo os métodos reais de
`interface.BoletimApp`, só que numa instância "sem cabeça"
(`app_headless.BoletimAppHeadless`) que troca widgets por stubs. Este
módulo só expõe isso por HTTP em vez de botões."""
import json
import time

from flask import Flask, jsonify, render_template, request, Response

import interface as legado
from .app_headless import obter_app


def criar_app():
    app = Flask(__name__)
    inst = obter_app()

    @app.get('/')
    def index():
        return render_template('index.html')

    # ── Dados carregados ────────────────────────────────────

    @app.get('/api/status-dados')
    def status_dados():
        if inst._dados_erro:
            return jsonify({'pronto': False, 'erro': inst._dados_erro})
        if not inst._dados_prontos:
            return jsonify({'pronto': False, 'erro': None})
        n_pres = sum(1 for p in inst._projeto_por_sup.values() if p == 'Presencial')
        n_rem = sum(1 for p in inst._projeto_por_sup.values() if p == 'Remoto')
        return jsonify({
            'pronto': True,
            'erro': None,
            'ano': inst._ano,
            'mes': inst._mes,
            'mes_nome': legado.MESES[inst._mes],
            'n_supervisores': int(len(inst._sups)),
            'n_presencial': n_pres,
            'n_remoto': n_rem,
            'coordenadores': inst._coords_cache,
        })

    @app.get('/api/config')
    def config():
        return jsonify({
            'modelos': [{'chave': c, 'label': l, 'hint': h} for c, l, h in legado.MODELOS],
            'niveis': [{'chave': c, 'label': l, 'hint': h} for c, l, h in legado.NIVEIS],
        })

    # ── Geração ──────────────────────────────────────────────

    @app.post('/api/gerar')
    def gerar():
        if not inst._dados_prontos:
            return jsonify({'ok': False, 'erro': 'Dados ainda não carregados.'}), 409
        if inst._running:
            return jsonify({'ok': False, 'erro': 'Já existe uma operação em andamento.'}), 409

        corpo = request.get_json(force=True) or {}
        modelo = corpo.get('modelo', 'completo')
        nivel = corpo.get('nivel', 'supervisor')
        filtro = corpo.get('filtro', 'Todos')

        inst._modelo.set(modelo)
        inst._nivel.set(nivel)
        inst._filtro_var.set(filtro)
        inst._iniciar_geracao()
        return jsonify({'ok': True})

    @app.post('/api/cancelar')
    def cancelar():
        inst._cancelar()
        return jsonify({'ok': True})

    # ── Log e progresso ao vivo (SSE) ───────────────────────

    @app.get('/api/eventos')
    def eventos():
        def stream():
            indice = 0
            ultimo_progresso = None
            ultimo_status = None
            while True:
                enviou = False
                novos, indice = inst._queue.desde(indice)
                for msg, tag in novos:
                    yield f"data: {json.dumps({'tipo': 'log', 'msg': msg, 'tag': tag or 'dim'})}\n\n"
                    enviou = True
                if inst._progresso_atual != ultimo_progresso:
                    ultimo_progresso = dict(inst._progresso_atual)
                    yield f"data: {json.dumps({'tipo': 'progresso', **ultimo_progresso})}\n\n"
                    enviou = True
                if inst._status_atual != ultimo_status:
                    ultimo_status = inst._status_atual
                    yield f"data: {json.dumps({'tipo': 'status', 'texto': ultimo_status})}\n\n"
                    enviou = True
                if not enviou:
                    time.sleep(0.25)
        return Response(stream(), mimetype='text/event-stream')

    # ── Lote gerado / ações pós-geração ──────────────────────

    @app.get('/api/lote')
    def lote():
        blocos_presentes = sorted({b.get('bloco') for b in inst._boletins if b.get('bloco')})
        return jsonify({
            'running': inst._running,
            'nivel_gerado': inst._nivel_gerado,
            'modelo_gerado': inst._modelo_gerado,
            'count': len({b['pdf'] for b in inst._boletins}),
            'blocos_presentes': blocos_presentes,
            'pulados': inst._pulados_geracao,
            'zero_zerados': inst._zero_zerados_resultado,
            'ultima_geracao': inst._ultima_geracao,
        })

    @app.post('/api/enviar')
    def enviar():
        if inst._running:
            return jsonify({'ok': False, 'erro': 'Já existe uma operação em andamento.'}), 409
        if not inst._boletins:
            return jsonify({'ok': False, 'erro': 'Nada gerado pra enviar.'}), 409
        modo = (request.get_json(force=True) or {}).get('modo', 'todos')
        if modo == 'todos':
            lista = inst._boletins
        else:
            bloco = 'Presencial' if modo == 'presencial' else 'Remoto'
            lista = [b for b in inst._boletins if b.get('bloco') == bloco]
        inst._iniciar_envio_lista(lista)
        return jsonify({'ok': True})

    @app.post('/api/excluir')
    def excluir():
        if inst._running or not inst._boletins:
            return jsonify({'ok': False, 'erro': 'Nada pra excluir agora.'}), 409
        inst._excluir_boletins()
        return jsonify({'ok': True})

    @app.post('/api/snapshot-producao')
    def snapshot_producao():
        if inst._running or not inst._dados_prontos:
            return jsonify({'ok': False, 'erro': 'Dados ainda não carregados ou operação em andamento.'}), 409
        inst._iniciar_snapshot_producao()
        return jsonify({'ok': True})

    @app.get('/api/resumo-disparo')
    def resumo_disparo():
        return jsonify({'resumo': inst._ultimo_resumo})

    return app
