"""Versão "sem cabeça" de `interface.BoletimApp` — reaproveita 100% dos
métodos de geração/envio/exclusão/snapshot (nenhuma regra de negócio
duplicada), só troca os widgets Tk por stubs (`tk_stub.py`) e o
carregamento automático de dados no `__init__` continua igual, só que
disparado de verdade (sem esperar nenhum mainloop).

Por que subclassear em vez de reescrever: `BoletimApp` já é, na prática,
uma camada fina de orquestração em cima de `calculo/`/`render/` puros —
os únicos pontos que tocam Tk são `self.root.after(...)` (vira síncrono
com `RootFake`) e um punhado de widgets (`self._btn_*`, `self._bar`,
`self._lbl_*`, `self._log_txt`, `self._filtro_combo`), sempre chamados
de forma "fire and forget" (o retorno nunca é usado pra decidir nada).
Um stub burro nesses pontos é suficiente e evita reimplementar ~1900
linhas de regras de 7 modelos × 3 níveis à mão, com todo o risco de
introduzir uma divergência de comportamento nesse processo."""
import threading

import interface as legado
from .tk_stub import RootFake, WidgetFake, ValorFake


class HistoricoEventos:
    """Substitui `queue.Queue` como destino de `self._queue` (usado por
    `BoletimApp._log`, herdado sem alteração). Uma `Queue` é destrutiva —
    cada `get_nowait()` remove o item de vez, então se a conexão SSE cair
    e o navegador reconectar (o `EventSource` faz isso sozinho), tudo que
    a conexão antiga já tinha retirado da fila mas não chegou a entregar
    (a conexão morreu no meio) some pra sempre. Aqui cada conexão SSE lê a
    partir do próprio cursor (`desde`), sem nunca remover nada — reconectar
    só reenvia o que aquela conexão específica ainda não tinha visto."""

    def __init__(self):
        self._lock = threading.Lock()
        self._itens = []

    def put(self, item):
        with self._lock:
            self._itens.append(item)

    def desde(self, indice):
        """Retorna (itens novos a partir de `indice`, índice atual)."""
        with self._lock:
            return self._itens[indice:], len(self._itens)


class BoletimAppHeadless(legado.BoletimApp):
    def __init__(self):
        # Não chama super().__init__() — ele monta widgets Tk reais via
        # _build() e agenda _poll() (consumidor Tk da fila de log). Aqui
        # replicamos só o estado (idêntico ao BoletimApp.__init__) e
        # trocamos os widgets por stubs.
        self.root = RootFake()

        self._queue = HistoricoEventos()
        self._running = False
        self._cancel = False
        self._boletins = []
        self._pulados_geracao = []
        self._zero_zerados_resultado = None
        self._nivel_gerado = None
        self._modelo_gerado = None

        self._dados_prontos = False
        self._prod = self._usr = self._fve_ak = self._fve_jgk = None
        self._quadrante = None
        self._ano = self._mes = None
        self._sups = None
        self._sups_hierarquia = None
        self._projeto_por_sup = {}
        self._coords_cache = []
        self._dados_erro = None

        self._modelo = ValorFake('zerados')
        self._nivel = ValorFake('supervisor')
        self._filtro_var = ValorFake('Todos')

        for nome_widget in ('_btn_gerar', '_btn_enviar', '_btn_excluir', '_btn_snapshot',
                             '_bar', '_lbl_prog', '_lbl_status', '_log_txt', '_filtro_combo'):
            setattr(self, nome_widget, WidgetFake())

        # Substitutos do estado que os widgets stubados engoliriam (ver
        # _prog/_status abaixo) — consultáveis por /api/lote e /api/eventos.
        self._progresso_atual = {'pct': 0, 'label': 'Carregando dados...'}
        self._status_atual = 'Carregando dados...'
        self._ultima_geracao = None
        self._ultimo_resumo = None

        threading.Thread(target=self._carregar_dados_background, daemon=True).start()

    # ── Overrides — só bookkeeping extra, nenhuma regra de negócio ─

    def _prog(self, pct, label):
        self._progresso_atual = {'pct': pct, 'label': label}

    def _status(self, txt):
        self._status_atual = txt

    def _dados_falharam(self, erro):
        # `_dados_falharam` (herdado) só loga — guardamos o erro também em
        # `_dados_erro` pra expor via /api/status-dados sem precisar ler log.
        self._dados_erro = erro
        super()._dados_falharam(erro)

    def _fim_geracao(self, ok, falhas, total, cancelado=False):
        self._ultima_geracao = {'ok': ok, 'falhas': list(falhas), 'total': total, 'cancelado': cancelado}
        super()._fim_geracao(ok, falhas, total, cancelado)

    def _enviar_resumo_disparo(self, nivel, mes_nome, total, ok, falhas, cancelado, enviados=None,
                                selos_conquistados=None, modelo='completo'):
        self._ultimo_resumo = {
            'nivel': nivel, 'mes_nome': mes_nome, 'ano': self._ano, 'modelo': modelo,
            'total': total, 'ok': ok, 'falhas': list(falhas), 'cancelado': cancelado,
            'enviados': list(enviados) if enviados else [],
            'selos_conquistados': list(selos_conquistados) if selos_conquistados else [],
            'pulados': list(self._pulados_geracao),
            'zero_zerados': self._zero_zerados_resultado,
        }
        super()._enviar_resumo_disparo(nivel, mes_nome, total, ok, falhas, cancelado, enviados,
                                        selos_conquistados, modelo=modelo)


_instancia = None
_lock_instancia = threading.Lock()


def obter_app():
    """Singleton — um processo web, uma instância (mesmo modelo de hoje:
    um usuário local, uma operação por vez)."""
    global _instancia
    with _lock_instancia:
        if _instancia is None:
            _instancia = BoletimAppHeadless()
        return _instancia
