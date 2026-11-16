"""Stubs mínimos que imitam a superfície do Tkinter usada por
`interface.BoletimApp`, o suficiente pra reaproveitar os métodos dessa
classe (geração/envio/exclusão/snapshot) sem um Tk real por baixo.

Toda a lógica de negócio em `BoletimApp` só toca widget através de
`self._btn_*`, `self._bar`, `self._lbl_*`, `self._log_txt`,
`self._filtro_combo` e `self.root.after(...)` — nunca decide nada com
base no retorno dessas chamadas. Por isso um stub "burro" que absorve
qualquer atributo/chamada é suficiente e muito mais simples/seguro do que
recriar um Tk real (ou reescrever os métodos)."""


class WidgetFake:
    """Absorve qualquer atributo ou chamada de método sem fazer nada.
    `btn._bg = RED`, `btn.disable()`, `label.configure(text=...)` etc.
    todos funcionam e não têm efeito nenhum."""

    def __getattr__(self, _nome):
        return self

    def __call__(self, *_args, **_kwargs):
        return self


class RootFake:
    """Substitui `self.root` — só precisa de `.after(delay, fn)`. Como
    não há mainloop de verdade, executa `fn` na hora, na mesma thread
    que chamou — é exatamente o comportamento que a geração/envio em
    background já espera (só queria "voltar pra thread principal do Tk",
    o que deixa de ser necessário sem Tk)."""

    def after(self, _delay_ms, fn=None):
        if fn is not None:
            fn()

    def __getattr__(self, _nome):
        return WidgetFake()


class ValorFake:
    """Substitui um `tk.StringVar` — só precisa de `.get()`/`.set()`."""

    def __init__(self, valor=''):
        self._valor = valor

    def get(self):
        return self._valor

    def set(self, valor):
        self._valor = valor
