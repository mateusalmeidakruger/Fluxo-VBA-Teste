"""Interface gráfica — Boletim AK (tema escuro)."""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import os
import sys
import queue
import unicodedata
from datetime import datetime

import pandas as pd

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from calculo import calculo
from render.render import render_html, html_to_pdf, verificar_gerador_pdf, MESES, build_rows_pts_html, build_rows_qtd_html
from enviar import buscar_email, enviar_email
from calculo import calculo_resumo
from render.render_resumo import render_html_resumo, build_rows_comparativa_html, build_row_totais_html, \
    build_chart_resumo_html, build_saldo_card_html
from render.render_resumo_v2 import render_html_resumo_v2, linhas_html as linhas_v2_html, \
    total_html as total_v2_html, thead_v2, hero_aba_html, ordena_linhas as ordena_linhas_v2
from calculo import calculo_gatilho
from calculo import historico_gatilho
from render.render_gatilho import render_html_gatilho, build_rows_gatilho_html
from calculo import calculo_zerados
from calculo import historico_selo
from render.render_zerados import render_html_zerados, build_rows_zerados_html, build_rows_zerados_agregado_html
from calculo import calculo_pontos
from render.render_pontos import (render_html_pontos, build_rows_pontos_fve_html,
                                   build_rows_pontos_fve_agregado_html, build_rows_pontos_pts_html,
                                   build_rows_pontos_pts_agregado_html, build_linha_total_dash_fve_html,
                                   build_linha_total_dash_pts_html)
from calculo import calculo_producao
from calculo import historico_producao
from render.render_producao import render_html_producao
from render import render_interativo
from render.render_supervisor_html import salvar_html_supervisor

# ─── Paleta ───────────────────────────────────────────────
BG      = '#0f1117'
SURFACE = '#1a1b26'
CARD    = '#20223a'
BORDER  = '#2a2c42'
TEXT    = '#c8ccd8'
MUTED   = '#555870'
ACCENT  = '#4f8ef7'
ACCENT_H= '#3a72d8'
GREEN   = '#2ec27e'
GREEN_H = '#23a066'
RED     = '#e05c5c'
RED_H   = '#c44040'
AMBER   = '#e8b84b'
AMBER_H = '#c9a041'
TEAL    = '#0d9488'
TEAL_H  = '#0a7a70'
F_TITLE = ('Segoe UI', 14, 'bold')
F_SUB   = ('Segoe UI', 9)
F_BTN   = ('Segoe UI', 10, 'bold')
F_LABEL = ('Segoe UI', 9)
F_LOG   = ('Consolas', 9)

PASTA_DADOS  = os.path.join(SCRIPT_DIR, 'dados')
PASTA_SAIDA  = os.path.join(SCRIPT_DIR, 'dashboards')
PASTA_HISTORICO_GATILHO = os.path.join(SCRIPT_DIR, 'historico', 'gatilho')
PASTA_HISTORICO_PRODUCAO = os.path.join(SCRIPT_DIR, 'historico', 'producao')
PASTA_HISTORICO_SELO = os.path.join(SCRIPT_DIR, 'historico', 'selo')

NIVEIS = [
    ('supervisor', 'Supervisor', 'Um HTML por supervisor, com os consultores dele (filtrável por consultor).'),
    ('coordenador', 'Coordenador', 'Um PDF por coordenador, com os supervisores dele. '
                                    '(Só Presencial — o Remoto tem um único supervisor.)'),
    ('empresa', 'Empresa (Geral)', '2 PDFs pra você: visão geral Presencial (por coordenador) '
                                    'e Remoto (por supervisor).'),
]

MODELOS = [
    ('resumo', 'Comparativo', 'Versão enxuta — indicações e credenciamento, sem pontuação.'),
    ('resumo_v2', 'Comparativo v2', 'Comparativo com layout para celular, projeção do mês no topo e glossário.'),
    ('gatilho', 'Gatilho', 'Progresso pra bater o gatilho (Conta + GET do mês) — por executivo no '
                           'Supervisor, agregado por equipe no Coordenador e na Empresa.'),
    ('zerados', 'Zerados', 'Acompanhamento de indicações FVE — mostra quais consultores '
                           'indicaram e quais estão zerados no mês.'),
    ('pontos', 'Pontos', 'Indicação FVE (última indicação, dias sem indicar, total) + Pontos M0/M1 '
                         '(Conta/Credenciamento) e Oportunidade de Pontos.'),
    ('producao', 'Produção Parceiro Santander', 'A planilha do FVE em si — uma linha por indicação/CNPJ '
                                 'da equipe, últimos 30 dias (tempo de vida de um link), filtrável por '
                                 'executivo, status, supervisor e coordenador. Sempre HTML.'),
]

# Modelos cujo nível fica travado em Supervisor por enquanto (ainda não têm
# ramo de Coordenador/Empresa implementado) — ver _selecionar_modelo.
MODELOS_SO_SUPERVISOR = set()

# Nível Supervisor desses modelos sai em HTML com filtro por consultor (ver
# render/render_supervisor_html.py) em vez de PDF — 2026-10-21. Valor =
# rótulo do <title> do arquivo.
ROTULO_SUPERVISOR_HTML = {
    'resumo': 'Comparativo',
    'resumo_v2': 'Comparativo',
    'gatilho': 'Gatilho',
    'zerados': 'Zerados',
    'pontos': 'Pontos',
}

# Nível Coordenador/Empresa desses modelos vira HTML interativo (abas Geral /
# Por Supervisor / Por Consultor) em vez de PDF agregado — ver
# render/render_interativo.py. Nível Supervisor nunca entra aqui, continua
# sempre PDF. Cresce conforme cada boletim ganha seu adapter.
MODELOS_INTERATIVOS = {'zerados', 'gatilho', 'resumo', 'resumo_v2', 'completo', 'pontos', 'producao'}

# Modelos que usam o cálculo do Comparativo (calculo_resumo + usr_anterior).
# O v2 (2026-10-29) só troca o render — ver render/render_resumo_v2.py.
MODELOS_COMPARATIVO = ('resumo', 'resumo_v2')

ANDRESSA_NOME = 'ANDRESSA GIOSTRI FONTANA COUTINHO'

# Nivel Empresa: quem recebe cada bloco do boletim geral. O Remoto e restrito
# a um subconjunto de quem recebe o Presencial (geral).
DESTINATARIOS_EMPRESA = {
    'Presencial': [
        ANDRESSA_NOME,
        'MARIANA FREIRE KRUGER',
    ],
    'Remoto': [
        ANDRESSA_NOME,
        'MARIANA FREIRE KRUGER',
    ],
}


# ─── Botão flat com hover ──────────────────────────────────
class FlatButton(tk.Label):
    def __init__(self, parent, text, bg, bg_hover, command=None, **kw):
        super().__init__(parent, text=text, bg=bg, fg='white',
                         font=F_BTN, cursor='hand2', padx=20, pady=10,
                         relief='flat', **kw)
        self._bg       = bg
        self._bg_hover = bg_hover
        self._command  = command
        self.bind('<Enter>',    self._on_enter)
        self.bind('<Leave>',    self._on_leave)
        self.bind('<Button-1>', self._on_click)

    def _on_enter(self, _):
        if str(self['state']) != 'disabled':
            self.configure(bg=self._bg_hover)

    def _on_leave(self, _):
        self.configure(bg=self._bg if str(self['state']) != 'disabled' else BORDER)

    def _on_click(self, _):
        if str(self['state']) != 'disabled' and self._command:
            self._command()

    def disable(self):
        self.configure(state='disabled', bg=BORDER, fg=MUTED, cursor='arrow')

    def enable(self):
        self.configure(state='normal', bg=self._bg, fg='white', cursor='hand2')


# ─── Barra de progresso personalizada (Frame + place) ─────
class ProgressBar(tk.Frame):
    def __init__(self, parent, width=560, height=6, **kw):
        super().__init__(parent, bg=BORDER, width=width, height=height, **kw)
        self.pack_propagate(False)
        self._bar_w = width
        self._bar_h = height
        self._fill = tk.Frame(self, bg=ACCENT)
        self._fill.place(x=0, y=0, width=0, height=height)

    def set(self, pct):
        filled = int(self._bar_w * max(0, min(100, pct)) / 100)
        self._fill.place(x=0, y=0, width=filled, height=self._bar_h)

    def reset(self):
        self.set(0)


# ─── App principal ─────────────────────────────────────────
class BoletimApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Boletim AK")
        self.root.geometry("840x780")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        self._queue    = queue.Queue()
        self._running  = False
        self._cancel   = False
        self._boletins: list[dict] = []
        self._pulados_geracao: list[dict] = []
        self._zero_zerados_resultado = None
        self._nivel_gerado = None
        self._modelo_gerado = None

        # ─── Dados carregados em segundo plano, uma vez só ────
        self._dados_prontos = False
        self._prod = self._usr = self._fve_ak = self._fve_jgk = None
        self._quadrante = None
        self._ano = self._mes = None
        self._sups = None
        self._sups_hierarquia = None
        self._projeto_por_sup = {}
        self._coords_cache = []

        self._build()
        self._poll()
        # o carregamento só pode disparar dentro do mainloop (senão o
        # `root.after` chamado de dentro da thread de fundo, quando ela
        # termina, quebra com "main thread is not in main loop")
        self.root.after(10, lambda: threading.Thread(
            target=self._carregar_dados_background, daemon=True).start())

    # ── Layout ────────────────────────────────────────────

    def _build(self):
        header = tk.Frame(self.root, bg=SURFACE)
        header.pack(fill='x')

        inner_h = tk.Frame(header, bg=SURFACE)
        inner_h.pack(padx=24, pady=18)

        tk.Label(inner_h, text="Boletim AK", font=F_TITLE,
                 bg=SURFACE, fg=TEXT).pack(anchor='w')
        tk.Label(inner_h, text="Gerador de PDFs mensais · Almeida Kruger",
                 font=F_SUB, bg=SURFACE, fg=MUTED).pack(anchor='w')

        tk.Frame(self.root, bg=ACCENT, height=2).pack(fill='x')

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill='both', expand=True, padx=24, pady=16)

        info = tk.Frame(body, bg=CARD)
        info.pack(fill='x', pady=(0, 16))

        self._info_row(info, "Dados",  PASTA_DADOS,  top=True)
        tk.Frame(info, bg=BORDER, height=1).pack(fill='x')
        self._info_row(info, "Saida",  PASTA_SAIDA)

        # ─── Modelo do boletim (completo x resumo) ─────────
        tk.Label(body, text="MODELO DO BOLETIM", font=('Segoe UI', 7, 'bold'),
                 bg=BG, fg=MUTED).pack(anchor='w', pady=(0, 6))

        self._modelo = tk.StringVar(value='zerados')
        modelo_frame = tk.Frame(body, bg=BG)
        modelo_frame.pack(fill='x')
        MODELO_COLS = 4
        modelo_frame.columnconfigure(tuple(range(MODELO_COLS)), weight=1)

        self._btn_modelos = {}
        for i, (val, label, _hint) in enumerate(MODELOS):
            row, col = divmod(i, MODELO_COLS)
            b = FlatButton(modelo_frame, label, bg=CARD, bg_hover=BORDER,
                           command=lambda v=val: self._selecionar_modelo(v))
            b.grid(row=row, column=col, sticky='ew',
                   padx=(0 if col == 0 else 4, 0), pady=(0 if row == 0 else 4, 0))
            self._btn_modelos[val] = b

        self._lbl_modelo_hint = tk.Label(body, text=MODELOS[0][2], font=F_SUB,
                                          bg=BG, fg=MUTED, anchor='w', justify='left',
                                          wraplength=792)
        self._lbl_modelo_hint.pack(anchor='w', pady=(6, 14), fill='x')

        # ─── Nível do boletim (sempre visível, sem popup) ──
        tk.Label(body, text="NÍVEL DO BOLETIM", font=('Segoe UI', 7, 'bold'),
                 bg=BG, fg=MUTED).pack(anchor='w', pady=(0, 6))

        self._nivel = tk.StringVar(value='supervisor')
        seg_frame = tk.Frame(body, bg=BG)
        seg_frame.pack(fill='x')
        seg_frame.columnconfigure((0, 1, 2), weight=1)

        self._btn_niveis = {}
        for i, (val, label, _hint) in enumerate(NIVEIS):
            b = FlatButton(seg_frame, label, bg=CARD, bg_hover=BORDER,
                           command=lambda v=val: self._selecionar_nivel(v))
            b.grid(row=0, column=i, sticky='ew', padx=(0 if i == 0 else 4, 0))
            self._btn_niveis[val] = b

        self._lbl_nivel_hint = tk.Label(body, text=NIVEIS[0][2], font=F_SUB,
                                         bg=BG, fg=MUTED, anchor='w', justify='left',
                                         wraplength=792)
        self._lbl_nivel_hint.pack(anchor='w', pady=(6, 14), fill='x')

        # ─── Filtro por coordenação (n/a no nível Empresa) ─ 
        tk.Label(body, text="FILTRAR POR COORDENAÇÃO", font=('Segoe UI', 7, 'bold'),
                 bg=BG, fg=MUTED).pack(anchor='w', pady=(0, 6))
        self._filtro_var = tk.StringVar(value='Todos')
        self._filtro_combo = ttk.Combobox(body, textvariable=self._filtro_var,
                                           state='disabled', values=['Todos'], font=F_LABEL)
        self._filtro_combo.pack(fill='x', pady=(0, 16))

        btn_frame = tk.Frame(body, bg=BG)
        btn_frame.pack(fill='x', pady=(0, 16))
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=1)
        btn_frame.columnconfigure(2, weight=1)

        self._btn_gerar = FlatButton(btn_frame, "▶  Gerar Boletins",
                                      bg=ACCENT, bg_hover=ACCENT_H,
                                      command=self._iniciar_geracao)
        self._btn_gerar.disable()
        self._btn_gerar.grid(row=0, column=0, sticky='ew', padx=(0, 6))

        self._btn_enviar = FlatButton(btn_frame, "✉  Enviar E-mails",
                                       bg=GREEN, bg_hover=GREEN_H,
                                       command=self._mostrar_opcoes_envio)
        self._btn_enviar.disable()
        self._btn_enviar.grid(row=0, column=1, sticky='ew', padx=(6, 6))

        self._btn_excluir = FlatButton(btn_frame, "✕  Excluir",
                                        bg=RED, bg_hover=RED_H,
                                        command=self._excluir_boletins)
        self._btn_excluir.disable()
        self._btn_excluir.grid(row=0, column=2, sticky='ew', padx=(6, 0))

        self._btn_snapshot = FlatButton(btn_frame, "📸  Salvar Snapshot Produção",
                                         bg=TEAL, bg_hover=TEAL_H,
                                         command=self._iniciar_snapshot_producao)
        self._btn_snapshot.disable()
        self._btn_snapshot.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(8, 0))
        self._btn_snapshot.grid_remove()

        prog_frame = tk.Frame(body, bg=BG)
        prog_frame.pack(fill='x', pady=(0, 6))

        self._lbl_prog = tk.Label(prog_frame, text="Carregando dados...",
                                   font=F_LABEL, bg=BG, fg=MUTED)
        self._lbl_prog.pack(anchor='w', pady=(0, 6))

        self._bar = ProgressBar(body, width=792)
        self._bar.pack(fill='x', pady=(0, 16))

        tk.Label(body, text="LOG DE EXECUÇÃO", font=('Segoe UI', 7, 'bold'),
                 bg=BG, fg=MUTED).pack(anchor='w', pady=(0, 4))

        log_frame = tk.Frame(body, bg=SURFACE, highlightbackground=BORDER,
                              highlightthickness=1)
        log_frame.pack(fill='both', expand=True)

        self._log_txt = tk.Text(
            log_frame, font=F_LOG, bg=SURFACE, fg=TEXT,
            insertbackground=TEXT, relief='flat',
            padx=12, pady=10, state='disabled',
            selectbackground=BORDER, selectforeground=TEXT,
        )
        sb = ttk.Scrollbar(log_frame, orient='vertical',
                           command=self._log_txt.yview)
        self._log_txt.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self._log_txt.pack(side='left', fill='both', expand=True)

        self._log_txt.tag_config('ok',    foreground=GREEN)
        self._log_txt.tag_config('erro',  foreground=RED)
        self._log_txt.tag_config('info',  foreground=ACCENT)
        self._log_txt.tag_config('aviso', foreground=AMBER)
        self._log_txt.tag_config('dim',   foreground=MUTED)

        bar = tk.Frame(self.root, bg=SURFACE, height=28)
        bar.pack(fill='x', side='bottom')
        bar.pack_propagate(False)
        self._lbl_status = tk.Label(bar, text="Carregando dados...",
                                     font=('Segoe UI', 8), bg=SURFACE, fg=MUTED)
        self._lbl_status.pack(side='left', padx=14)

        self._atualizar_botoes_modelo()
        self._atualizar_disponibilidade_niveis()

    def _info_row(self, parent, label, path, top=False):
        f = tk.Frame(parent, bg=CARD)
        f.pack(fill='x', padx=16, pady=8)
        tk.Label(f, text=label.upper(), font=('Segoe UI', 7, 'bold'),
                 bg=CARD, fg=MUTED, width=6, anchor='w').pack(side='left')
        tk.Label(f, text=path, font=('Segoe UI', 9),
                 bg=CARD, fg=TEXT, anchor='w').pack(side='left', padx=(8, 0))

    # ── Log ───────────────────────────────────────────────

    def _log(self, msg, tag=''):
        self._queue.put((msg, tag))

    def _poll(self):
        try:
            while True:
                msg, tag = self._queue.get_nowait()
                self._log_txt.configure(state='normal')
                self._log_txt.insert('end', msg + '\n', tag or 'dim')
                self._log_txt.see('end')
                self._log_txt.configure(state='disabled')
        except queue.Empty:
            pass
        self.root.after(80, self._poll)

    def _status(self, txt):
        self._lbl_status.configure(text=txt)

    def _prog(self, pct, label):
        self._bar.set(pct)
        self._lbl_prog.configure(text=label, fg=TEXT if pct > 0 else MUTED)

    # ── Modelo do boletim ─────────────────────────────────

    def _atualizar_botoes_modelo(self):
        for val, btn in self._btn_modelos.items():
            selecionado = (self._modelo.get() == val)
            cor = ACCENT if selecionado else CARD
            cor_hover = ACCENT_H if selecionado else BORDER
            btn._bg = cor
            btn._bg_hover = cor_hover
            btn.configure(bg=cor, fg='white' if selecionado else TEXT)

    def _selecionar_modelo(self, v):
        if self._running:
            return
        self._modelo.set(v)
        self._atualizar_botoes_modelo()
        hint = next(h for val, _l, h in MODELOS if val == v)
        self._lbl_modelo_hint.configure(text=hint)
        self._atualizar_disponibilidade_niveis()

    # ── Nível do boletim ──────────────────────────────────

    def _atualizar_disponibilidade_niveis(self):
        """Alguns modelos (ver MODELOS_SO_SUPERVISOR) ainda não têm ramo de
        Coordenador/Empresa implementado — trava o nível em Supervisor e
        desabilita os outros botões pra não deixar gerar uma combinação que
        ainda não existe."""
        restrito = self._modelo.get() in MODELOS_SO_SUPERVISOR
        if restrito and self._nivel.get() != 'supervisor':
            self._selecionar_nivel('supervisor')
        self._atualizar_botoes_nivel()
        for val, btn in self._btn_niveis.items():
            if restrito and val != 'supervisor':
                btn.disable()
        if self._modelo.get() == 'producao':
            self._btn_snapshot.grid()
            if self._dados_prontos and not self._running:
                self._btn_snapshot.enable()
        else:
            self._btn_snapshot.grid_remove()

    def _atualizar_botoes_nivel(self):
        for val, btn in self._btn_niveis.items():
            selecionado = (self._nivel.get() == val)
            cor = ACCENT if selecionado else CARD
            cor_hover = ACCENT_H if selecionado else BORDER
            btn._bg = cor
            btn._bg_hover = cor_hover
            btn.configure(bg=cor, fg='white' if selecionado else TEXT)

    def _selecionar_nivel(self, v):
        if self._running:
            return
        self._nivel.set(v)
        self._atualizar_botoes_nivel()
        hint = next(h for val, _l, h in NIVEIS if val == v)
        self._lbl_nivel_hint.configure(text=hint)

        if v == 'empresa':
            self._filtro_var.set('Todos')
            self._filtro_combo.configure(state='disabled')
        elif self._dados_prontos:
            self._filtro_combo.configure(state='readonly')

    # ── Carregamento de dados (uma vez, em background) ────

    def _carregar_dados_background(self):
        try:
            self._log(f"Carregando dados de: {PASTA_DADOS}", 'info')
            prod, usr, fve_ak, fve_jgk = calculo.carrega(PASTA_DADOS)
            data_ref = pd.Timestamp(usr['DataRef'].iloc[0]).strftime('%d/%m/%Y') if len(usr) else '?'
            self._log(f"  Usuarios: snapshot mais recente com DataRef {data_ref}", 'info')
            usr_anterior = calculo.carrega_usuarios_anterior(PASTA_DADOS)
            ano, mes = calculo.detecta_mes_ano(prod)
            sups = _supervisores_ativos(usr)
            # equipes de Coordenador/Empresa usam um universo maior de
            # supervisores que a geração individual (ver _supervisores_para_
            # hierarquia) — inclui quem saiu mas ainda tem consultor ativo
            # apontando pra ele no cadastro.
            sups_hierarquia = _supervisores_para_hierarquia(usr)

            quadrante = calculo_gatilho.calcula_classificacao(prod, usr)

            projeto_por_sup = {}
            for _, s in sups_hierarquia.iterrows():
                eq = calculo.monta_equipe_supervisor(s['Matricula'], s['NomeUsuario'], prod, usr)
                projeto_forcado = calculo.determina_projeto(s.get('Nome_Coordenador'))
                core = calculo.kpis_time(eq, prod, usr, fve_ak, fve_jgk, projeto_forcado=projeto_forcado)
                projeto_por_sup[s['Matricula']] = core['projeto']

            presencial_matrs = {m for m, p in projeto_por_sup.items() if p == 'Presencial'}
            sups_presencial = sups_hierarquia[sups_hierarquia['Matricula'].isin(presencial_matrs)]

            coords = []
            chave_coord = sups_presencial['Nome_Coordenador'].fillna('(sem coordenador)')
            for coord_nome, _g in sups_presencial.groupby(chave_coord):
                if calculo.busca_pessoa_valida(usr, coord_nome) is not None:
                    coords.append(coord_nome)
            coords = sorted(coords)

            self.root.after(0, lambda: self._dados_carregados(
                prod, usr, fve_ak, fve_jgk, ano, mes, sups, sups_hierarquia, projeto_por_sup, coords, quadrante,
                usr_anterior))
        except Exception as e:
            msg = str(e)
            self.root.after(0, lambda: self._dados_falharam(msg))

    def _dados_carregados(self, prod, usr, fve_ak, fve_jgk, ano, mes, sups, sups_hierarquia, projeto_por_sup, coords,
                           quadrante=None, usr_anterior=None):
        self._prod, self._usr, self._fve_ak, self._fve_jgk = prod, usr, fve_ak, fve_jgk
        self._usr_anterior = usr_anterior
        self._quadrante = quadrante
        self._ano, self._mes = ano, mes
        self._sups = sups
        self._sups_hierarquia = sups_hierarquia
        self._projeto_por_sup = projeto_por_sup
        self._coords_cache = coords
        self._dados_prontos = True

        self._filtro_combo.configure(values=['Todos'] + coords)
        if self._nivel.get() != 'empresa':
            self._filtro_combo.configure(state='readonly')

        mes_nome = MESES[mes]
        n_pres = sum(1 for p in projeto_por_sup.values() if p == 'Presencial')
        n_rem = sum(1 for p in projeto_por_sup.values() if p == 'Remoto')
        self._log(f"Periodo: {mes_nome} {ano}  ·  {len(sups)} supervisores ativos "
                  f"({n_pres} Presencial, {n_rem} Remoto)  ·  {len(coords)} coordenadores validos\n", 'info')
        self._status(f"Dados prontos — {mes_nome} {ano}")
        self._prog(0, "Pronto para gerar.")
        if not self._running:
            self._btn_gerar.enable()
            if self._modelo.get() == 'producao':
                self._btn_snapshot.enable()

    def _dados_falharam(self, erro):
        self._log(f"Erro ao carregar dados: {erro}", 'erro')
        self._status("Falha ao carregar dados.")
        self._prog(0, "Falha ao carregar dados.")

    # ── Botão cancelar ────────────────────────────────────

    def _mostrar_cancelar(self):
        self._btn_gerar._bg = RED
        self._btn_gerar._bg_hover = RED_H
        self._btn_gerar._command = self._cancelar
        self._btn_gerar.configure(text="■  Cancelar", bg=RED, fg='white',
                                   state='normal', cursor='hand2')

    def _restaurar_btn_gerar(self):
        self._btn_gerar._bg = ACCENT
        self._btn_gerar._bg_hover = ACCENT_H
        self._btn_gerar._command = self._iniciar_geracao
        self._btn_gerar.configure(text="▶  Gerar Boletins", bg=ACCENT, fg='white',
                                   state='normal', cursor='hand2')

    def _cancelar(self):
        self._cancel = True
        self._btn_gerar.disable()
        self._status("Cancelando...")

    # ── Snapshot Produção (sem gerar HTMLs) ──────────────

    def _iniciar_snapshot_producao(self):
        if self._running or not self._dados_prontos:
            return
        self._running = True
        self._cancel = False
        self._btn_gerar.disable()
        self._btn_snapshot.disable()
        self._btn_enviar.disable()
        self._btn_excluir.disable()
        self._bar.reset()
        self._lbl_prog.configure(text="Salvando snapshot de produção...", fg=TEXT)
        self._status("Salvando snapshot...")

        self._log_txt.configure(state='normal')
        self._log_txt.delete('1.0', 'end')
        self._log_txt.configure(state='disabled')

        threading.Thread(target=self._salvar_snapshot_producao, daemon=True).start()

    def _salvar_snapshot_producao(self):
        try:
            prod, usr = self._prod, self._usr
            fve_ak, fve_jgk = self._fve_ak, self._fve_jgk
            ano, mes = self._ano, self._mes
            sups = self._sups
            snapshot_total = []
            total = len(sups)

            self._log(f"Snapshot de Produção — {total} supervisor(es)\n", 'info')

            for i, (_, sup) in enumerate(sups.iterrows()):
                if self._cancel:
                    self._log(f"\nCancelado após {i} supervisor(es).", 'aviso')
                    break

                nome = sup['NomeUsuario']
                pct = int(i / total * 100)
                self.root.after(0, lambda p=pct, n=nome, idx=i, t=total:
                    self._prog(p, f"{n}  ({idx + 1} / {t})"))

                situacao_sup = calculo.status_pessoa(sup)
                if situacao_sup != 'ATIVO':
                    continue
                equipe_check = calculo.monta_equipe_supervisor(sup['Matricula'], nome, prod, usr)
                if len(equipe_check) == 0:
                    continue

                try:
                    kpi = calculo_producao.kpis_producao_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes)
                    snapshot_total.extend(kpi.get('snapshot_hoje', []))
                    self._log(f"  ✓  {nome} ({len(kpi.get('snapshot_hoje', []))} CNPJs)", 'ok')
                except Exception as e:
                    self._log(f"  ✗  {nome}: {e}", 'erro')

            if snapshot_total and not self._cancel:
                historico_producao.salva_hoje(PASTA_HISTORICO_PRODUCAO, snapshot_total)
                self._log(f"\nSnapshot salvo — {len(snapshot_total)} CNPJ(s) em {PASTA_HISTORICO_PRODUCAO}", 'ok')

            self.root.after(0, lambda: self._prog(100, f"Snapshot: {len(snapshot_total)} CNPJs"))
            self.root.after(0, lambda: self._status("Snapshot salvo."))
        except Exception as e:
            self._log(f"Erro: {e}", 'erro')
        finally:
            self._running = False
            self._cancel = False
            self.root.after(0, self._restaurar_btn_gerar)
            self.root.after(0, lambda: self._btn_snapshot.enable())

    def _excluir_boletins(self):
        if self._running or not self._boletins:
            return
        excluidos = self._excluir_pdfs(
            [b['pdf'] for b in self._boletins], motivo="excluído manualmente")
        self._boletins = []
        self._btn_enviar.disable()
        self._btn_excluir.disable()
        self._log(f"\n{excluidos} boletim(ns) excluído(s).", 'info')
        self._status("Boletins excluídos.")
        self._prog(0, "Pronto para gerar.")

    # ── Geração ───────────────────────────────────────────

    def _iniciar_geracao(self):
        if self._running or not self._dados_prontos:
            return
        self._running = True
        self._cancel  = False
        self._boletins = []
        self._pulados_geracao = []
        self._zero_zerados_resultado = None
        self._btn_enviar.disable()
        self._btn_excluir.disable()
        self._bar.reset()
        self._lbl_prog.configure(text="Gerando boletins...", fg=TEXT)
        self._status("Gerando boletins...")
        self._mostrar_cancelar()

        self._log_txt.configure(state='normal')
        self._log_txt.delete('1.0', 'end')
        self._log_txt.configure(state='disabled')

        threading.Thread(target=self._gerar, daemon=True).start()

    def _gerar(self):
        try:
            nivel = self._nivel.get()
            self._nivel_gerado = nivel
            modelo = self._modelo.get()
            self._modelo_gerado = modelo
            filtro = self._filtro_var.get()
            prod, usr, fve_ak, fve_jgk = self._prod, self._usr, self._fve_ak, self._fve_jgk
            ano, mes = self._ano, self._mes
            mes_nome = MESES[mes]
            sups = self._sups
            sups_hierarquia = self._sups_hierarquia
            projeto_por_sup = self._projeto_por_sup


            os.makedirs(PASTA_SAIDA, exist_ok=True)

            # Todos os modelos, menos 'producao' (que salva HTML), dependem do
            # Playwright/Chromium pra virar PDF. Confere antes de começar: se
            # faltar, para aqui com a instrução de instalação em vez de falhar
            # boletim por boletim (e ainda gravar o histórico do dia sem PDF).
            if modelo != 'producao':
                erro_pdf = verificar_gerador_pdf()
                if erro_pdf:
                    self._log("Não foi possível gerar PDFs neste computador.", 'erro')
                    self._log(f"  {erro_pdf}", 'erro')
                    self._fim_geracao(0, [('Gerador de PDF', erro_pdf)], 0)
                    return

            if modelo == 'zerados':
                ano, mes = calculo_zerados.detecta_mes_ano_fve(fve_ak, fve_jgk)
                mes_nome = MESES[mes]
                self._log(f"Zerados: mês detectado pelo FVE → {mes_nome}/{ano}", 'info')
                try:
                    historico_selo.salva_snapshot_se_dia_de_divulgacao(
                        PASTA_HISTORICO_SELO, sups_hierarquia, prod, usr, fve_ak, fve_jgk, ano, mes,
                        log=self._log)
                except Exception as e:
                    self._log(f"Aviso: falha ao salvar snapshot de auditoria do selo Conta Aberta: {e}", 'aviso')
                # populado por _gerar_nivel_supervisor/coordenador/empresa, só com
                # quem de fato entrou NESTE lote (respeita nivel + filtro) — ver
                # `_registra_zero_zerados`.
                self._zero_zerados_resultado = {'zero_indicacao': [], 'zero_indicacao_e_aberta': []}

            if nivel == 'supervisor':
                alvo = sups if filtro == 'Todos' else \
                    sups[sups['Nome_Coordenador'].astype(str).str.strip() == filtro]
                self._gerar_nivel_supervisor(alvo, prod, usr, fve_ak, fve_jgk, ano, mes, mes_nome, modelo)

            elif nivel == 'coordenador':
                presencial_matrs = {m for m, p in projeto_por_sup.items() if p == 'Presencial'}
                sups_presencial = sups_hierarquia[sups_hierarquia['Matricula'].isin(presencial_matrs)]
                chave_coord = sups_presencial['Nome_Coordenador'].fillna('(sem coordenador)')
                grupos = list(sups_presencial.groupby(chave_coord))
                if filtro != 'Todos':
                    grupos = [(c, g) for c, g in grupos if c == filtro]
                self._gerar_nivel_coordenador(grupos, prod, usr, fve_ak, fve_jgk, ano, mes, mes_nome, modelo)

            else:  # empresa
                presencial_matrs = {m for m, p in projeto_por_sup.items() if p == 'Presencial'}
                remoto_matrs = {m for m, p in projeto_por_sup.items() if p == 'Remoto'}
                sups_presencial = sups_hierarquia[sups_hierarquia['Matricula'].isin(presencial_matrs)]
                sups_remoto = sups_hierarquia[sups_hierarquia['Matricula'].isin(remoto_matrs)]
                self._gerar_nivel_empresa(sups_presencial, sups_remoto, usr,
                                          prod, fve_ak, fve_jgk, ano, mes, mes_nome, modelo)

        except Exception as e:
            self._log(f"Erro critico: {e}", 'erro')
            self._running = False
            self._cancel = False
            self.root.after(0, self._restaurar_btn_gerar)
            self.root.after(0, lambda: self._prog(0, "Falha."))
            self.root.after(0, lambda: self._status("Erro."))

    def _registrar_pulado(self, nome, nivel, equipe_label, motivo):
        """Registra um supervisor/coordenador que nao teve PDF gerado nem
        e-mail enfileirado — de ferias/afastamento/gestante, ou sem ninguem
        na equipe ainda (comum em transferencia de equipe). Fica de fora de
        `_boletins` (nao gera PDF a toa) e de `falhas` (nao e um erro), mas
        entra em `_pulados_geracao` pra aparecer detalhado no resumo do
        disparo (ver `_texto_resumo_envio`)."""
        motivo_txt = 'sem equipe (0 consultores)' if motivo == 'SEM EQUIPE' else motivo.capitalize()
        equipe_txt = f", coordenação {equipe_label}" if equipe_label and pd.notna(equipe_label) else ""
        self._log(f"  -  {nome}: pulado ({motivo_txt}) — sem PDF/e-mail", 'aviso')
        self._pulados_geracao.append({
            'nome': nome, 'nivel': nivel, 'equipe_label': equipe_label, 'motivo': motivo_txt,
            'detalhe': f"{nivel}{equipe_txt}",
        })

    def _registra_zero_zerados(self, nivel, nome, resumo):
        """Zerados: loga e acumula quando uma equipe (não-vazia) DESTE LOTE
        (só quem entrou na geração — respeita nível/filtro escolhidos) está
        com 0 zerados de indicação — e, mais raro ainda, também 0 zerados de
        conta aberta. Aparece no log na hora e alimenta o painel/e-mail de
        resumo (`self._zero_zerados_resultado`, iniciado em `_gerar`)."""
        if resumo['total'] == 0 or resumo['zerados'] != 0:
            return
        self._log(f"  🎯  {nome}: nenhum consultor zerado de indicação", 'ok')
        self._zero_zerados_resultado['zero_indicacao'].append(
            {'nivel': nivel, 'nome': nome, 'equipe_total': resumo['total']})
        if resumo['zerados_aberta'] == 0:
            self._log(f"  🏆  {nome}: indicação e conta aberta em 100% da equipe", 'ok')
            self._zero_zerados_resultado['zero_indicacao_e_aberta'].append(
                {'nivel': nivel, 'nome': nome, 'equipe_total': resumo['total']})

    def _gerar_nivel_supervisor(self, sups, prod, usr, fve_ak, fve_jgk, ano, mes, mes_nome, modelo='completo'):
        total = len(sups)
        if total == 0:
            self._log("Nenhum supervisor encontrado com esse filtro.", 'aviso')
            self._fim_geracao(0, [], 0)
            return

        # Gatilho: carrega o snapshot mais recente ANTES de hoje (pega o
        # último disponível, não precisa ser exatamente ontem) pra calcular a
        # coluna "Evolução" de cada consultor, e acumula as linhas de hoje pra
        # salvar no fim — vira o snapshot que o dia seguinte vai comparar.
        historico_anterior = historico_gatilho.carrega_ultimo(PASTA_HISTORICO_GATILHO) if modelo == 'gatilho' else None
        snapshot_hoje = []

        hist_producao_anterior = historico_producao.carrega_ultimo(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        data_snapshot_producao = historico_producao.data_ultimo_snapshot(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        snapshot_producao_hoje = []

        ok, falhas = 0, []
        for i, (_, sup) in enumerate(sups.iterrows()):
            if self._cancel:
                self._log(f"\nCancelado apos {ok} boletim(ns).", 'aviso')
                break

            nome = sup['NomeUsuario']
            pct = int(i / total * 100)
            self.root.after(0, lambda p=pct, n=nome, idx=i, t=total:
                self._prog(p, f"{n}  ({idx + 1} / {t})"))

            # Supervisor de ferias/afastamento/gestante nao ve o e-mail, e
            # supervisor sem ninguem embaixo (equipe em processo de
            # transferencia) so geraria um PDF zerado — pula os dois casos,
            # sem gerar PDF nem contar como falha, e registra o motivo pro
            # resumo do disparo (ver _registrar_pulado).
            situacao_sup = calculo.status_pessoa(sup)
            if situacao_sup != 'ATIVO':
                self._registrar_pulado(nome, 'Supervisor', sup.get('Nome_Coordenador'), situacao_sup)
                continue
            equipe_check = calculo.monta_equipe_supervisor(sup['Matricula'], nome, prod, usr)
            if len(equipe_check) == 0:
                self._registrar_pulado(nome, 'Supervisor', sup.get('Nome_Coordenador'), 'SEM EQUIPE')
                continue

            try:
                if modelo == 'resumo':
                    kpi = calculo_resumo.kpis_resumo_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                                 usr_anterior=self._usr_anterior)
                    html_str = render_html_resumo(kpi, ano, mes)
                    arquivo = f"Comparativo_{mes_nome}_{ano}_{_slug(nome)}.html"
                elif modelo == 'resumo_v2':
                    kpi = calculo_resumo.kpis_resumo_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                                 usr_anterior=self._usr_anterior)
                    html_str = render_html_resumo_v2(kpi, ano, mes)
                    arquivo = f"ComparativoV2_{mes_nome}_{ano}_{_slug(nome)}.html"
                elif modelo == 'gatilho':
                    kpi = calculo_gatilho.kpis_gatilho_supervisor(sup, prod, usr, self._quadrante,
                                                                   historico_anterior=historico_anterior)
                    html_str = render_html_gatilho(kpi, ano, mes)
                    arquivo = f"Gatilho_{mes_nome}_{ano}_{_slug(nome)}.html"
                    snapshot_hoje.extend({
                        'matricula': r['matricula'], 'nome': r['nome'], 'supervisor': nome,
                        'status': r['status'], 'classificacao': r['classificacao'],
                        'pontos_conta': r['pontos_conta'], 'pontos_cred': r['pontos_cred'],
                    } for r in kpi['tabela'])
                elif modelo == 'zerados':
                    kpi = calculo_zerados.kpis_zerados_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes)
                    html_str = render_html_zerados(kpi, ano, mes)
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Zerados_{mes_ref_nome}_{kpi['ano_ref']}_{_slug(nome)}.html"
                    self._registra_zero_zerados('supervisor', nome, kpi['resumo'])
                elif modelo == 'pontos':
                    kpi = calculo_pontos.kpis_pontos_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes)
                    html_str = render_html_pontos(kpi, ano, mes)
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Pontos_{mes_ref_nome}_{kpi['ano_ref']}_{_slug(nome)}.html"
                elif modelo == 'producao':
                    kpi = calculo_producao.kpis_producao_supervisor(sup, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                                     historico_anterior=hist_producao_anterior)
                    html_str = render_html_producao(kpi, ano, mes, data_ultimo_snapshot=data_snapshot_producao)
                    arquivo = f"ProducaoParceiroSantander_{mes_nome}_{ano}_{_slug(nome)}.html"
                    snapshot_producao_hoje.extend(kpi.get('snapshot_hoje', []))
                else:
                    kpi = calculo.kpis_supervisor(sup, prod, usr, fve_ak, fve_jgk)
                    html_str = render_html(kpi, ano, mes)
                    arquivo = f"Boletim_{mes_nome}_{ano}_{_slug(nome)}.pdf"
                caminho = os.path.join(PASTA_SAIDA, arquivo)
                if modelo in ('producao', 'resumo_v2'):
                    # o v2 já é a página completa (ordenação/responsivo
                    # próprios) — não passa pelo supervisor_shell do v1.
                    with open(caminho, 'w', encoding='utf-8') as f:
                        f.write(html_str)
                elif modelo in ROTULO_SUPERVISOR_HTML:
                    # 2026-10-21: nível Supervisor sai em HTML (com filtro
                    # por consultor) em vez de PDF — o miolo é o mesmo
                    # html_str de sempre, ver render/render_supervisor_html.py.
                    salvar_html_supervisor(
                        html_str, f"{ROTULO_SUPERVISOR_HTML[modelo]} · {str(nome).title()}", caminho)
                else:
                    html_to_pdf(html_str, caminho)

                email = _email_valido(sup.get('Email'))
                bloco = self._projeto_por_sup.get(sup['Matricula'], 'Presencial')
                selo_conquistado = (modelo == 'zerados' and kpi.get('selo_conta_aberta', {}).get('conquistado', False))
                self._boletins.append({'nome': nome, 'email': email, 'pdf': caminho, 'bloco': bloco,
                                        'selo_conquistado': selo_conquistado})
                self._log(f"  ✓  {nome}", 'ok')
                ok += 1
            except Exception as e:
                self._log(f"  ✗  {nome}", 'erro')
                self._log(f"     {e}", 'erro')
                falhas.append((nome, str(e)))

        if modelo == 'gatilho' and snapshot_hoje:
            historico_gatilho.salva_hoje(PASTA_HISTORICO_GATILHO, snapshot_hoje)
            self._log(f"Histórico do gatilho atualizado ({len(snapshot_hoje)} consultor(es)).", 'info')

        if modelo == 'producao' and snapshot_producao_hoje and not self._cancel:
            historico_producao.salva_hoje(PASTA_HISTORICO_PRODUCAO, snapshot_producao_hoje)
            self._log(f"Histórico de produção atualizado ({len(snapshot_producao_hoje)} CNPJ(s)).", 'info')

        self._fim_geracao(ok, falhas, total, cancelado=self._cancel)

    def _gerar_nivel_coordenador(self, grupos, prod, usr, fve_ak, fve_jgk, ano, mes, mes_nome, modelo='completo'):
        total = len(grupos)
        if total == 0:
            self._log("Nenhum coordenador encontrado com esse filtro.", 'aviso')
            self._fim_geracao(0, [], 0)
            return

        # mesma lógica do nível Supervisor (ver lá) — gerar no nível
        # Coordenador também alimenta e consulta o histórico do gatilho, pra
        # 'Evolução'/'Evolução da Equipe' funcionarem independente de qual
        # nível a pessoa gerar primeiro no dia.
        historico_anterior = historico_gatilho.carrega_ultimo(PASTA_HISTORICO_GATILHO) if modelo == 'gatilho' else None
        snapshot_hoje = []

        hist_producao_anterior = historico_producao.carrega_ultimo(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        data_snapshot_producao = historico_producao.data_ultimo_snapshot(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        snapshot_producao_hoje = []

        ok, falhas = 0, []
        for i, (coord_nome, grupo_sups) in enumerate(grupos):
            if self._cancel:
                self._log(f"\nCancelado apos {ok} boletim(ns).", 'aviso')
                break

            pct = int(i / total * 100)
            self.root.after(0, lambda p=pct, n=coord_nome, idx=i, t=total:
                self._prog(p, f"{n}  ({idx + 1} / {t})"))

            coord_row = calculo.busca_pessoa_valida(usr, coord_nome)
            if coord_row is None:
                nomes_sups = ', '.join(grupo_sups['NomeUsuario'])
                self._log(f"  -  {coord_nome}: sem cadastro/e-mail valido "
                          f"({len(grupo_sups)} supervisor(es): {nomes_sups})", 'aviso')
                falhas.append((coord_nome, 'sem cadastro/e-mail válido'))
                continue

            # mesma ideia do nível Supervisor (ver lá): coordenador de
            # ferias/afastamento/gestante ou sem nenhum supervisor/consultor
            # embaixo (equipe em transferencia) e pulado, sem gerar PDF nem
            # contar como falha.
            situacao_coord = calculo.status_pessoa(coord_row)
            if situacao_coord != 'ATIVO':
                self._registrar_pulado(coord_row['NomeUsuario'], 'Coordenador', None, situacao_coord)
                continue

            try:
                equipes_por_sup, equipe_total, grupos_sem_supervisor = \
                    calculo.monta_equipe_coordenador(
                        coord_nome, grupo_sups, prod, usr,
                        usr_anterior=(self._usr_anterior if modelo in MODELOS_COMPARATIVO else None))
                if len(equipe_total) == 0:
                    self._registrar_pulado(coord_row['NomeUsuario'], 'Coordenador', None, 'SEM EQUIPE')
                    continue
                if modelo == 'resumo':
                    kpi = calculo_resumo.kpis_resumo_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                                  fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor,
                                                                  usr_anterior=self._usr_anterior)
                    sup_rows = [(None, sup_row) for sup_row, _eq in equipes_por_sup]
                    kpis_sup_fn = lambda sup_row: calculo_resumo.kpis_resumo_supervisor(
                        sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=self._usr_anterior)
                    # sem aba "Por Consultor": ela repetia a mesma
                    # informação que já aparece dentro de cada board da aba
                    # "Por Executivo" (1 tabela por supervisor, com os
                    # consultores dele) — decisão do usuário, 2026-09-23.
                    html_str = render_interativo.render_html_interativo(
                        'Comparativo', render_html_resumo, kpis_sup_fn, kpi, sup_rows, ano, mes,
                        tabelas_consultor=[('tabela_comparativa', build_rows_comparativa_html)],
                        thead_consultor_fn=render_interativo.thead_resumo, mostrar_aba_consultor=False)
                    arquivo = f"Comparativo_{mes_nome}_{ano}_Coordenador_{_slug(coord_nome)}.html"
                elif modelo == 'resumo_v2':
                    kpi = calculo_resumo.kpis_resumo_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                                  fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor,
                                                                  usr_anterior=self._usr_anterior)
                    sup_rows = [(None, sup_row) for sup_row, _eq in equipes_por_sup]
                    kpis_sup_fn = lambda sup_row: calculo_resumo.kpis_resumo_supervisor(
                        sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=self._usr_anterior)
                    mes_ant_v2, mes_atual_v2 = _meses_v2(kpi)
                    html_str = render_interativo.render_html_interativo(
                        'Comparativo', render_html_resumo_v2, kpis_sup_fn, kpi, sup_rows, ano, mes,
                        tabelas_consultor=[('tabela_comparativa', lambda ls: linhas_v2_html(
                            ordena_linhas_v2(ls), mes_ant_v2, mes_atual_v2))],
                        thead_consultor_fn=lambda k: [thead_v2(k, 'Consultor')], mostrar_aba_consultor=False,
                        shell_template='comparativo_v2/shell_interativo.html')
                    arquivo = f"ComparativoV2_{mes_nome}_{ano}_Coordenador_{_slug(coord_nome)}.html"
                elif modelo == 'gatilho':
                    kpi = calculo_gatilho.kpis_gatilho_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                                    self._quadrante,
                                                                    historico_anterior=historico_anterior)
                    # selo Gatilho em Experiência sempre na granularidade de
                    # supervisor (ver calculo_gatilho.selo_resumo_gatilho_equipes),
                    # mesma ideia do selo Conta Aberta do Zerados.
                    kpi['selo_gatilho_resumo'] = calculo_gatilho.selo_resumo_gatilho_equipes(
                        equipes_por_sup, prod, usr, self._quadrante)
                    sup_rows = [(None, sup_row) for sup_row, _eq in equipes_por_sup]
                    kpis_sup_fn = lambda sup_row: calculo_gatilho.kpis_gatilho_supervisor(
                        sup_row, prod, usr, self._quadrante, historico_anterior=historico_anterior)
                    html_str = render_interativo.render_html_interativo(
                        'Gatilho', render_html_gatilho, kpis_sup_fn, kpi, sup_rows, ano, mes,
                        tabelas_consultor=[('tabela', build_rows_gatilho_html)],
                        thead_consultor_fn=render_interativo.thead_gatilho,
                        mostrar_aba_consultor=False, filtro_classificacao=True)
                    arquivo = f"Gatilho_{mes_nome}_{ano}_Coordenador_{_slug(coord_nome)}.html"
                    snapshot_hoje.extend({
                        'matricula': r['matricula'], 'nome': r['nome'], 'supervisor': r['supervisor'],
                        'status': r['status'], 'classificacao': r['classificacao'],
                        'pontos_conta': r['pontos_conta'], 'pontos_cred': r['pontos_cred'],
                    } for r in kpi['linhas_todas'])
                elif modelo == 'zerados':
                    kpi = calculo_zerados.kpis_zerados_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                                    fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor)
                    self._registra_zero_zerados('coordenador', coord_row['NomeUsuario'], kpi['resumo'])
                    # selo "Conta Aberta" sempre na granularidade de
                    # supervisor (é quem o programa premia) — grupos sem
                    # supervisor (vaga aberta) não entram, não há quem premiar.
                    kpi['selo_resumo'] = calculo_zerados.selo_resumo_equipes(
                        equipes_por_sup, prod, usr, fve_ak, fve_jgk, ano, mes)
                    # a aba Geral já é 1 linha por supervisor — não repete
                    # isso numa aba "Por Supervisor"; só entra a aba
                    # filtrável por consultor (ver render_interativo.py).
                    sup_rows_com_linhas = [
                        (None, sup_row['NomeUsuario'],
                         _com_supervisor(calculo_zerados.kpis_zerados_supervisor(
                             sup_row, prod, usr, fve_ak, fve_jgk, ano, mes)['tabela'], sup_row['NomeUsuario']))
                        for sup_row, _eq in equipes_por_sup
                    ]
                    # grupos sem supervisor (vaga aberta, ex. "TBA ...") já
                    # entram no total da Geral (kpis_zerados_coordenador
                    # acima) — sem incluí-los aqui também, o total
                    # recalculado ao vivo na aba Por Consultor (soma só o
                    # que está na tela) sempre fica atrás do total da Geral.
                    for nome_grupo, eq_grupo in (grupos_sem_supervisor or []):
                        tabela_grupo = calculo_zerados.kpis_zerados_avulso(
                            eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes)
                        sup_rows_com_linhas.append((None, nome_grupo, _com_supervisor(tabela_grupo, None)))
                    aba_consultores = render_interativo.monta_aba_consultores(
                        'consultores', 'Por Consultor', sup_rows_com_linhas, build_rows_zerados_html,
                        render_interativo.thead_zerados(kpi)[0], filtro_coordenador=False,
                        banner_html=render_interativo.banner_zerados_html(
                            'Consultores', 'Indicações FVE · Almeida Kruger'))
                    html_str = render_interativo.render_html_dashboard(
                        'Zerados', kpi, render_html_zerados, ano, mes, [aba_consultores])
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Zerados_{mes_ref_nome}_{kpi['ano_ref']}_Coordenador_{_slug(coord_nome)}.html"
                elif modelo == 'pontos':
                    kpi = calculo_pontos.kpis_pontos_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                                  fve_ak, fve_jgk, ano, mes, grupos_sem_supervisor)
                    # 2 abas "Por Consultor" (uma por tabela) — a aba Geral
                    # já é 1 linha por supervisor, mesma ideia do Zerados.
                    # Calcula 1x por supervisor (não 2x) e reaproveita as duas
                    # tabelas que kpis_pontos_supervisor já retorna juntas.
                    kpis_por_sup = [
                        (sup_row, calculo_pontos.kpis_pontos_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes))
                        for sup_row, _eq in equipes_por_sup
                    ]
                    sup_rows_com_linhas_fve = [
                        (None, sup_row['NomeUsuario'], kpi_sup['tabela_fve']) for sup_row, kpi_sup in kpis_por_sup]
                    sup_rows_com_linhas_pts = [
                        (None, sup_row['NomeUsuario'], kpi_sup['tabela_pontos']) for sup_row, kpi_sup in kpis_por_sup]
                    # inclui os grupos sem supervisor (vaga aberta) também na
                    # aba "Por Consultor" — decisão do usuário, 2026-08-13:
                    # eles já entram no total do banner (via kpis_pontos_
                    # coordenador acima), então precisam aparecer aqui pra
                    # fechar a conta (diferente do Zerados, que não faz isso).
                    for nome_grupo, eq_grupo in (grupos_sem_supervisor or []):
                        tab_fve_g, tab_pts_g = calculo_pontos.kpis_pontos_avulso(
                            eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes)
                        sup_rows_com_linhas_fve.append((None, nome_grupo, tab_fve_g))
                        sup_rows_com_linhas_pts.append((None, nome_grupo, tab_pts_g))
                    aba_consultores_fve = render_interativo.monta_aba_consultores(
                        'consultores_fve', 'Por Consultor · Indicações', sup_rows_com_linhas_fve,
                        build_rows_pontos_fve_html, render_interativo.thead_pontos_fve(kpi), filtro_coordenador=False,
                        banner_html=render_interativo.banner_pontos_fve_html(
                            'Consultores', 'Indicações FVE · Almeida Kruger'),
                        linha_total_html=build_linha_total_dash_fve_html(), filtro_faixa=True,
                        chave_ordenacao='data-dias-sem-indicar')
                    aba_consultores_pts = render_interativo.monta_aba_consultores(
                        'consultores_pontos', 'Por Consultor · Pontos', sup_rows_com_linhas_pts,
                        build_rows_pontos_pts_html, render_interativo.thead_pontos_pts(kpi), filtro_coordenador=False,
                        banner_html=render_interativo.banner_pontos_pts_html(
                            'Consultores', 'Pontos M0/M1 · Almeida Kruger'),
                        linha_total_html=build_linha_total_dash_pts_html(), filtro_faixa=True,
                        chave_ordenacao='data-pontos-total')
                    html_str = render_interativo.render_html_dashboard(
                        'Pontos', kpi, render_html_pontos, ano, mes, [aba_consultores_fve, aba_consultores_pts],
                        sincroniza_supervisor=True)
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Pontos_{mes_ref_nome}_{kpi['ano_ref']}_Coordenador_{_slug(coord_nome)}.html"
                elif modelo == 'producao':
                    kpi = calculo_producao.kpis_producao_coordenador(
                        coord_row, equipes_por_sup, equipe_total, prod, usr, fve_ak, fve_jgk, ano, mes,
                        grupos_sem_supervisor, historico_anterior=hist_producao_anterior)
                    html_str = render_html_producao(kpi, ano, mes, data_ultimo_snapshot=data_snapshot_producao)
                    arquivo = f"ProducaoParceiroSantander_{mes_nome}_{ano}_Coordenador_{_slug(coord_nome)}.html"
                    snapshot_producao_hoje.extend(kpi.get('snapshot_hoje', []))
                else:
                    kpi = calculo.kpis_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr, fve_ak, fve_jgk,
                                                   grupos_sem_supervisor)
                    sup_rows = [(None, sup_row) for sup_row, _eq in equipes_por_sup]
                    kpis_sup_fn = lambda sup_row: calculo.kpis_supervisor(sup_row, prod, usr, fve_ak, fve_jgk)
                    html_str = render_interativo.render_html_interativo(
                        'Completo', render_html, kpis_sup_fn, kpi, sup_rows, ano, mes,
                        tabelas_consultor=[('tabela_pts', build_rows_pts_html, 'Pontuação'),
                                           ('tabela_qtd', build_rows_qtd_html, 'Quantidade')],
                        thead_consultor_fn=render_interativo.thead_completo)
                    arquivo = f"Boletim_{mes_nome}_{ano}_Coordenador_{_slug(coord_nome)}.html"
                caminho = os.path.join(PASTA_SAIDA, arquivo)
                if modelo in MODELOS_INTERATIVOS:
                    with open(caminho, 'w', encoding='utf-8') as f:
                        f.write(html_str)
                else:
                    html_to_pdf(html_str, caminho)

                email = _email_valido(coord_row.get('Email'))
                # Coordenador só existe pro Presencial (Remoto tem um único
                # supervisor, sem camada de coordenação) — ver NIVEIS.
                self._boletins.append({'nome': coord_row['NomeUsuario'], 'email': email, 'pdf': caminho,
                                        'bloco': 'Presencial'})
                self._log(f"  ✓  {coord_nome}", 'ok')
                ok += 1
            except Exception as e:
                self._log(f"  ✗  {coord_nome}", 'erro')
                self._log(f"     {e}", 'erro')
                falhas.append((coord_nome, str(e)))

        if modelo == 'gatilho' and snapshot_hoje:
            historico_gatilho.salva_hoje(PASTA_HISTORICO_GATILHO, snapshot_hoje)
            self._log(f"Histórico do gatilho atualizado ({len(snapshot_hoje)} consultor(es)).", 'info')

        if modelo == 'producao' and snapshot_producao_hoje and not self._cancel:
            historico_producao.salva_hoje(PASTA_HISTORICO_PRODUCAO, snapshot_producao_hoje)
            self._log(f"Histórico de produção atualizado ({len(snapshot_producao_hoje)} CNPJ(s)).", 'info')

        self._fim_geracao(ok, falhas, total, cancelado=self._cancel)

    def _gerar_nivel_empresa(self, sups_presencial, sups_remoto, usr, prod, fve_ak, fve_jgk, ano, mes, mes_nome,
                              modelo='completo'):
        grupos_presencial = []
        sup_rows_presencial = []
        coordenadores_presencial = []
        chave_coord = sups_presencial['Nome_Coordenador'].fillna('(sem coordenador)')
        for coord_nome, grupo_sups in sups_presencial.groupby(chave_coord):
            equipes_por_sup, equipe_total, grupos_sem_supervisor = \
                calculo.monta_equipe_coordenador(
                    coord_nome, grupo_sups, prod, usr,
                    usr_anterior=(self._usr_anterior if modelo in MODELOS_COMPARATIVO else None))
            # coordenador desligado com equipe ainda ativa continua aparecendo
            # (mesma regra do supervisor, ver _supervisores_para_hierarquia) —
            # só some de vez quando ninguém da equipe seguir ativo.
            coord_row = calculo.busca_coordenador_para_hierarquia(usr, coord_nome, equipe_total)
            if coord_row is None:
                continue
            grupos_presencial.append((coord_nome, calculo.status_pessoa(coord_row), equipe_total))
            sup_rows_presencial.extend((coord_nome, sup_row) for sup_row, _eq in equipes_por_sup)
            # guardado à parte pra montar a aba "Por Supervisor" do
            # dashboard (Zerados) — precisa recalcular o kpi por
            # coordenador na hora, só quando esse modelo pedir (ver abaixo).
            coordenadores_presencial.append(
                (coord_nome, coord_row, equipes_por_sup, equipe_total, grupos_sem_supervisor))

        grupos_remoto = [
            (sr['NomeUsuario'], calculo.status_pessoa(sr),
             calculo.monta_equipe_supervisor(sr['Matricula'], sr['NomeUsuario'], prod, usr,
                                              self._usr_anterior if modelo in MODELOS_COMPARATIVO else None))
            for _, sr in sups_remoto.iterrows()
        ]
        sup_rows_remoto = [(None, sr) for _, sr in sups_remoto.iterrows()]

        # sob quais sup_rows a aba "Por Supervisor"/"Por Consultor" (boletim
        # interativo) constrói os painéis/filtros de cada bloco — ver
        # MODELOS_INTERATIVOS/render_interativo.py.
        sup_rows_por_bloco = {'Presencial': sup_rows_presencial, 'Remoto': sup_rows_remoto}

        blocos = [('Presencial', grupos_presencial), ('Remoto', grupos_remoto)]
        blocos = [(n, g) for n, g in blocos if g]
        total = len(blocos)
        if total == 0:
            self._log("Nenhum grupo disponivel pra montar o boletim de empresa.", 'aviso')
            self._fim_geracao(0, [], 0)
            return

        # mesma lógica do nível Supervisor/Coordenador (ver lá).
        historico_anterior = historico_gatilho.carrega_ultimo(PASTA_HISTORICO_GATILHO) if modelo == 'gatilho' else None
        snapshot_hoje = []

        hist_producao_anterior = historico_producao.carrega_ultimo(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        data_snapshot_producao = historico_producao.data_ultimo_snapshot(PASTA_HISTORICO_PRODUCAO) if modelo == 'producao' else None
        snapshot_producao_hoje = []

        ok, falhas = 0, []
        for i, (nome_bloco, grupos) in enumerate(blocos):
            if self._cancel:
                self._log(f"\nCancelado apos {ok} boletim(ns).", 'aviso')
                break
            pct = int(i / total * 100)
            self.root.after(0, lambda p=pct, n=nome_bloco, idx=i, t=total:
                self._prog(p, f"Empresa {n}  ({idx + 1} / {t})"))
            try:
                if modelo == 'resumo':
                    kpi = calculo_resumo.kpis_resumo_empresa(nome_bloco, nome_bloco, grupos,
                                                              prod, usr, fve_ak, fve_jgk, ano, mes,
                                                              usr_anterior=self._usr_anterior)
                    # gráfico do bloco inteiro (sem filtro) — painel 'total'
                    # do chart-switch em toda aba (ver
                    # render_interativo.monta_chart_switch).
                    chart_total_html = build_chart_resumo_html(kpi['fve']['chart'])
                    if nome_bloco == 'Presencial':
                        # aqui a aba Geral só desce até coordenador — por
                        # isso entram também as abas "Por Supervisor" (lista
                        # todo mundo, filtrável por coordenador) e "Por
                        # Consultor" (filtrável por coordenador + supervisor);
                        # Empresa/Remoto não precisa da 1ª, já que a Geral
                        # dela já é 1 linha por supervisor (ver ramo `else`
                        # abaixo) — mesma ideia de Zerados/Pontos (ver
                        # render_interativo.py).
                        coord_rows_com_linhas = []
                        sup_rows_com_linhas = []
                        charts_por_coord = {}
                        charts_por_sup = {}
                        for coord_nome_c, coord_row_c, equipes_por_sup_c, equipe_total_c, grupos_sem_sup_c \
                                in coordenadores_presencial:
                            kpi_coord = calculo_resumo.kpis_resumo_coordenador(
                                coord_row_c, equipes_por_sup_c, equipe_total_c, prod, usr,
                                fve_ak, fve_jgk, ano, mes, grupos_sem_sup_c,
                                usr_anterior=self._usr_anterior)
                            coord_rows_com_linhas.append((coord_nome_c, kpi_coord['tabela_comparativa']))
                            charts_por_coord[coord_nome_c] = build_chart_resumo_html(kpi_coord['fve']['chart'])
                            for sup_row, _eq in equipes_por_sup_c:
                                kpi_sup = calculo_resumo.kpis_resumo_supervisor(
                                    sup_row, prod, usr, fve_ak, fve_jgk, ano, mes,
                                    usr_anterior=self._usr_anterior)
                                sup_rows_com_linhas.append(
                                    (coord_nome_c, sup_row['NomeUsuario'], kpi_sup['tabela_comparativa']))
                                charts_por_sup[sup_row['NomeUsuario']] = build_chart_resumo_html(
                                    kpi_sup['fve']['chart'])
                            # grupos sem supervisor (vaga aberta) também na
                            # aba "Por Consultor" — ver comentário equivalente
                            # em _gerar_nivel_coordenador/calculo_resumo.kpis_resumo_avulso.
                            # Sem gráfico próprio (kpis_resumo_avulso não
                            # calcula chart) — o chart-switch cai de volta pro
                            # painel 'total' quando um desses grupos é
                            # filtrado por Supervisor.
                            for nome_grupo, eq_grupo in (grupos_sem_sup_c or []):
                                tabela_grupo = calculo_resumo.kpis_resumo_avulso(
                                    eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes,
                                    usr_anterior=self._usr_anterior)
                                sup_rows_com_linhas.append((coord_nome_c, nome_grupo, tabela_grupo))
                        totais_sup_tab = calculo_resumo.totais_comparativa(
                            [r for _coord, linhas in coord_rows_com_linhas for r in linhas])
                        totais_cons_tab = calculo_resumo.totais_comparativa(
                            [r for _coord, _sup, linhas in sup_rows_com_linhas for r in linhas])
                        saldo_sup_html = build_saldo_card_html(totais_sup_tab)
                        saldo_cons_html = build_saldo_card_html(totais_cons_tab)
                        aba_supervisores = render_interativo.monta_aba_supervisores(
                            'supervisores', 'Por Supervisor', coord_rows_com_linhas, build_rows_comparativa_html,
                            render_interativo.thead_resumo_agregado(kpi),
                            banner_html=saldo_sup_html + render_interativo.monta_chart_switch(
                                'supervisores', chart_total_html, charts_por_coord=charts_por_coord),
                            linha_total_html=build_row_totais_html(totais_sup_tab))
                        aba_consultores = render_interativo.monta_aba_consultores(
                            'consultores', 'Por Consultor', sup_rows_com_linhas, build_rows_comparativa_html,
                            render_interativo.thead_resumo(kpi)[0], filtro_coordenador=True,
                            banner_html=saldo_cons_html + render_interativo.monta_chart_switch(
                                'consultores', chart_total_html, charts_por_coord=charts_por_coord,
                                charts_por_sup=charts_por_sup),
                            linha_total_html=build_row_totais_html(totais_cons_tab))
                        abas = [aba_supervisores, aba_consultores]
                    else:
                        kpis_sup_bloco = [
                            (sup_row, calculo_resumo.kpis_resumo_supervisor(
                                sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=self._usr_anterior))
                            for _coord_nome, sup_row in sup_rows_por_bloco[nome_bloco]
                        ]
                        sup_rows_com_linhas = [
                            (None, sup_row['NomeUsuario'], kpi_sup['tabela_comparativa'])
                            for sup_row, kpi_sup in kpis_sup_bloco
                        ]
                        charts_por_sup = {
                            sup_row['NomeUsuario']: build_chart_resumo_html(kpi_sup['fve']['chart'])
                            for sup_row, kpi_sup in kpis_sup_bloco
                        }
                        totais_cons_tab = calculo_resumo.totais_comparativa(
                            [r for _coord, _sup, linhas in sup_rows_com_linhas for r in linhas])
                        saldo_cons_html = build_saldo_card_html(totais_cons_tab)
                        aba_consultores = render_interativo.monta_aba_consultores(
                            'consultores', 'Por Consultor', sup_rows_com_linhas, build_rows_comparativa_html,
                            render_interativo.thead_resumo(kpi)[0], filtro_coordenador=False,
                            banner_html=saldo_cons_html + render_interativo.monta_chart_switch(
                                'consultores', chart_total_html, charts_por_sup=charts_por_sup),
                            linha_total_html=build_row_totais_html(totais_cons_tab))
                        abas = [aba_consultores]
                    html_str = render_interativo.render_html_dashboard(
                        'Comparativo', kpi, render_html_resumo, ano, mes, abas)
                    arquivo = f"Comparativo_{mes_nome}_{ano}_Empresa_{nome_bloco}.html"
                elif modelo == 'resumo_v2':
                    html_str = self._html_empresa_resumo_v2(
                        nome_bloco, grupos, coordenadores_presencial, sup_rows_por_bloco[nome_bloco],
                        prod, usr, fve_ak, fve_jgk, ano, mes)
                    arquivo = f"ComparativoV2_{mes_nome}_{ano}_Empresa_{nome_bloco}.html"
                elif modelo == 'gatilho':
                    kpi = calculo_gatilho.kpis_gatilho_empresa(nome_bloco, nome_bloco, grupos, prod, usr,
                                                                self._quadrante,
                                                                historico_anterior=historico_anterior)
                    # selo Gatilho em Experiência sempre na granularidade de
                    # supervisor de verdade — no bloco Presencial `grupos`
                    # já vem agregado por coordenador, então recalcula a
                    # partir de sup_rows_por_bloco (mesma ideia do selo Conta
                    # Aberta do Zerados, ver kpi['selo_resumo'] mais abaixo).
                    equipes_por_sup_bloco = [
                        (sup_row, calculo.monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr))
                        for _coord_nome, sup_row in sup_rows_por_bloco[nome_bloco]
                    ]
                    kpi['selo_gatilho_resumo'] = calculo_gatilho.selo_resumo_gatilho_equipes(
                        equipes_por_sup_bloco, prod, usr, self._quadrante)
                    kpis_sup_fn = lambda sup_row: calculo_gatilho.kpis_gatilho_supervisor(
                        sup_row, prod, usr, self._quadrante, historico_anterior=historico_anterior)
                    html_str = render_interativo.render_html_interativo(
                        'Gatilho', render_html_gatilho, kpis_sup_fn, kpi, sup_rows_por_bloco[nome_bloco], ano, mes,
                        tabelas_consultor=[('tabela', build_rows_gatilho_html)],
                        thead_consultor_fn=render_interativo.thead_gatilho,
                        filtro_coordenador=(nome_bloco == 'Presencial'),
                        mostrar_aba_consultor=False, filtro_classificacao=True)
                    arquivo = f"Gatilho_{mes_nome}_{ano}_Empresa_{nome_bloco}.html"
                    snapshot_hoje.extend({
                        'matricula': r['matricula'], 'nome': r['nome'], 'supervisor': r['supervisor'],
                        'status': r['status'], 'classificacao': r['classificacao'],
                        'pontos_conta': r['pontos_conta'], 'pontos_cred': r['pontos_cred'],
                    } for r in kpi['linhas_todas'])
                elif modelo == 'zerados':
                    kpi = calculo_zerados.kpis_zerados_empresa(nome_bloco, nome_bloco, grupos, prod, usr,
                                                                fve_ak, fve_jgk, ano, mes)
                    banner_consultores = render_interativo.banner_zerados_html(
                        'Consultores', 'Indicações FVE · Almeida Kruger')
                    if nome_bloco == 'Presencial':
                        # aqui a aba Geral só desce até coordenador — por
                        # isso entra também a aba "Por Supervisor" (que a
                        # Empresa/Remoto e o Coordenador não precisam, já
                        # que a Geral deles já é por supervisor).
                        coord_rows_com_linhas = []
                        sup_rows_com_linhas = []
                        equipes_por_sup_flat = []
                        for coord_nome_c, coord_row_c, equipes_por_sup_c, equipe_total_c, grupos_sem_sup_c \
                                in coordenadores_presencial:
                            kpi_coord = calculo_zerados.kpis_zerados_coordenador(
                                coord_row_c, equipes_por_sup_c, equipe_total_c, prod, usr,
                                fve_ak, fve_jgk, ano, mes, grupos_sem_sup_c)
                            self._registra_zero_zerados('coordenador', coord_row_c['NomeUsuario'], kpi_coord['resumo'])
                            coord_rows_com_linhas.append((coord_nome_c, kpi_coord['tabela']))
                            equipes_por_sup_flat.extend(equipes_por_sup_c)
                            for sup_row, eq in equipes_por_sup_c:
                                kpi_sup = calculo_zerados.kpis_zerados_supervisor(
                                    sup_row, prod, usr, fve_ak, fve_jgk, ano, mes)
                                self._registra_zero_zerados('supervisor', sup_row['NomeUsuario'], kpi_sup['resumo'])
                                sup_rows_com_linhas.append((coord_nome_c, sup_row['NomeUsuario'],
                                                            _com_supervisor(kpi_sup['tabela'], sup_row['NomeUsuario'])))
                            # grupos sem supervisor (vaga aberta) também na
                            # aba "Por Consultor" — ver comentário equivalente
                            # em _gerar_nivel_coordenador.
                            for nome_grupo, eq_grupo in (grupos_sem_sup_c or []):
                                tabela_grupo = calculo_zerados.kpis_zerados_avulso(
                                    eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes)
                                sup_rows_com_linhas.append((coord_nome_c, nome_grupo,
                                                            _com_supervisor(tabela_grupo, None)))
                        # selo "Conta Aberta" sempre na granularidade de
                        # supervisor, mesmo aqui onde a aba Geral agrega por
                        # coordenador — grupos sem supervisor não entram.
                        kpi['selo_resumo'] = calculo_zerados.selo_resumo_equipes(
                            equipes_por_sup_flat, prod, usr, fve_ak, fve_jgk, ano, mes)
                        aba_supervisores = render_interativo.monta_aba_supervisores(
                            'supervisores', 'Por Supervisor', coord_rows_com_linhas, build_rows_zerados_agregado_html,
                            render_interativo.thead_zerados_agregado(kpi),
                            banner_html=render_interativo.banner_zerados_html(
                                'Supervisores', 'Indicações FVE · Almeida Kruger'))
                        aba_consultores = render_interativo.monta_aba_consultores(
                            'consultores', 'Por Consultor', sup_rows_com_linhas, build_rows_zerados_html,
                            render_interativo.thead_zerados(kpi)[0], filtro_coordenador=True,
                            banner_html=banner_consultores)
                        abas = [aba_supervisores, aba_consultores]
                    else:
                        kpis_sup_bloco = [
                            (sup_row, calculo_zerados.kpis_zerados_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes))
                            for _coord_nome, sup_row in sup_rows_por_bloco[nome_bloco]
                        ]
                        for sup_row, kpi_sup in kpis_sup_bloco:
                            self._registra_zero_zerados('supervisor', sup_row['NomeUsuario'], kpi_sup['resumo'])
                        sup_rows_com_linhas = [
                            (None, sup_row['NomeUsuario'], _com_supervisor(kpi_sup['tabela'], sup_row['NomeUsuario']))
                            for sup_row, kpi_sup in kpis_sup_bloco
                        ]
                        equipes_por_sup_bloco = [
                            (sup_row, calculo.monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr))
                            for _coord_nome, sup_row in sup_rows_por_bloco[nome_bloco]
                        ]
                        kpi['selo_resumo'] = calculo_zerados.selo_resumo_equipes(
                            equipes_por_sup_bloco, prod, usr, fve_ak, fve_jgk, ano, mes)
                        aba_consultores = render_interativo.monta_aba_consultores(
                            'consultores', 'Por Consultor', sup_rows_com_linhas, build_rows_zerados_html,
                            render_interativo.thead_zerados(kpi)[0], filtro_coordenador=False,
                            banner_html=banner_consultores)
                        abas = [aba_consultores]
                    html_str = render_interativo.render_html_dashboard(
                        'Zerados', kpi, render_html_zerados, ano, mes, abas)
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Zerados_{mes_ref_nome}_{kpi['ano_ref']}_Empresa_{nome_bloco}.html"
                elif modelo == 'pontos':
                    kpi = calculo_pontos.kpis_pontos_empresa(nome_bloco, nome_bloco, grupos, prod, usr,
                                                              fve_ak, fve_jgk, ano, mes)
                    banner_consultores_fve = render_interativo.banner_pontos_fve_html(
                        'Consultores', 'Indicações FVE · Almeida Kruger')
                    banner_consultores_pts = render_interativo.banner_pontos_pts_html(
                        'Consultores', 'Pontos M0/M1 · Almeida Kruger')
                    if nome_bloco == 'Presencial':
                        # mesma ideia do Zerados: a aba Geral só desce até
                        # coordenador, então entram também as abas "Por
                        # Supervisor" (Remoto/Coordenador não precisam, já
                        # que a Geral deles já é por supervisor) — só que
                        # aqui são 2 tabelas por nível (Indicações + Pontos).
                        coord_rows_com_linhas_fve = []
                        coord_rows_com_linhas_pts = []
                        sup_rows_com_linhas_fve = []
                        sup_rows_com_linhas_pts = []
                        for coord_nome_c, coord_row_c, equipes_por_sup_c, equipe_total_c, grupos_sem_sup_c \
                                in coordenadores_presencial:
                            kpi_coord = calculo_pontos.kpis_pontos_coordenador(
                                coord_row_c, equipes_por_sup_c, equipe_total_c, prod, usr,
                                fve_ak, fve_jgk, ano, mes, grupos_sem_sup_c)
                            coord_rows_com_linhas_fve.append((coord_nome_c, kpi_coord['tabela_fve']))
                            coord_rows_com_linhas_pts.append((coord_nome_c, kpi_coord['tabela_pontos']))
                            for sup_row, _eq in equipes_por_sup_c:
                                kpi_sup = calculo_pontos.kpis_pontos_supervisor(
                                    sup_row, prod, usr, fve_ak, fve_jgk, ano, mes)
                                sup_rows_com_linhas_fve.append(
                                    (coord_nome_c, sup_row['NomeUsuario'], kpi_sup['tabela_fve']))
                                sup_rows_com_linhas_pts.append(
                                    (coord_nome_c, sup_row['NomeUsuario'], kpi_sup['tabela_pontos']))
                            # grupos sem supervisor (vaga aberta) também na
                            # aba "Por Consultor" — ver comentário equivalente
                            # em _gerar_nivel_coordenador.
                            for nome_grupo, eq_grupo in (grupos_sem_sup_c or []):
                                tab_fve_g, tab_pts_g = calculo_pontos.kpis_pontos_avulso(
                                    eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes)
                                sup_rows_com_linhas_fve.append((coord_nome_c, nome_grupo, tab_fve_g))
                                sup_rows_com_linhas_pts.append((coord_nome_c, nome_grupo, tab_pts_g))
                        aba_supervisores_fve = render_interativo.monta_aba_supervisores(
                            'supervisores_fve', 'Por Supervisor · Indicações', coord_rows_com_linhas_fve,
                            build_rows_pontos_fve_agregado_html, render_interativo.thead_pontos_fve_agregado(kpi),
                            banner_html=render_interativo.banner_pontos_fve_html(
                                'Supervisores', 'Indicações FVE · Almeida Kruger'))
                        aba_supervisores_pts = render_interativo.monta_aba_supervisores(
                            'supervisores_pontos', 'Por Supervisor · Pontos', coord_rows_com_linhas_pts,
                            build_rows_pontos_pts_agregado_html, render_interativo.thead_pontos_pts_agregado(kpi),
                            banner_html=render_interativo.banner_pontos_pts_html(
                                'Supervisores', 'Pontos M0/M1 · Almeida Kruger'))
                        aba_consultores_fve = render_interativo.monta_aba_consultores(
                            'consultores_fve', 'Por Consultor · Indicações', sup_rows_com_linhas_fve,
                            build_rows_pontos_fve_html, render_interativo.thead_pontos_fve(kpi), filtro_coordenador=True,
                            banner_html=banner_consultores_fve, linha_total_html=build_linha_total_dash_fve_html(),
                            filtro_faixa=True, chave_ordenacao='data-dias-sem-indicar')
                        aba_consultores_pts = render_interativo.monta_aba_consultores(
                            'consultores_pontos', 'Por Consultor · Pontos', sup_rows_com_linhas_pts,
                            build_rows_pontos_pts_html, render_interativo.thead_pontos_pts(kpi), filtro_coordenador=True,
                            banner_html=banner_consultores_pts, linha_total_html=build_linha_total_dash_pts_html(),
                            filtro_faixa=True, chave_ordenacao='data-pontos-total')
                        abas = [aba_supervisores_fve, aba_supervisores_pts, aba_consultores_fve, aba_consultores_pts]
                    else:
                        kpis_por_sup = [
                            (sup_row, calculo_pontos.kpis_pontos_supervisor(
                                sup_row, prod, usr, fve_ak, fve_jgk, ano, mes))
                            for _coord_nome, sup_row in sup_rows_por_bloco[nome_bloco]
                        ]
                        sup_rows_com_linhas_fve = [
                            (None, sup_row['NomeUsuario'], kpi_sup['tabela_fve']) for sup_row, kpi_sup in kpis_por_sup]
                        sup_rows_com_linhas_pts = [
                            (None, sup_row['NomeUsuario'], kpi_sup['tabela_pontos']) for sup_row, kpi_sup in kpis_por_sup]
                        aba_consultores_fve = render_interativo.monta_aba_consultores(
                            'consultores_fve', 'Por Consultor · Indicações', sup_rows_com_linhas_fve,
                            build_rows_pontos_fve_html, render_interativo.thead_pontos_fve(kpi), filtro_coordenador=False,
                            banner_html=banner_consultores_fve, linha_total_html=build_linha_total_dash_fve_html(),
                            filtro_faixa=True, chave_ordenacao='data-dias-sem-indicar')
                        aba_consultores_pts = render_interativo.monta_aba_consultores(
                            'consultores_pontos', 'Por Consultor · Pontos', sup_rows_com_linhas_pts,
                            build_rows_pontos_pts_html, render_interativo.thead_pontos_pts(kpi), filtro_coordenador=False,
                            banner_html=banner_consultores_pts, linha_total_html=build_linha_total_dash_pts_html(),
                            filtro_faixa=True, chave_ordenacao='data-pontos-total')
                        abas = [aba_consultores_fve, aba_consultores_pts]
                    html_str = render_interativo.render_html_dashboard(
                        'Pontos', kpi, render_html_pontos, ano, mes, abas, sincroniza_supervisor=True)
                    mes_ref_nome = MESES[kpi['mes_ref']]
                    arquivo = f"Pontos_{mes_ref_nome}_{kpi['ano_ref']}_Empresa_{nome_bloco}.html"
                elif modelo == 'producao':
                    kpi = calculo_producao.kpis_producao_empresa(
                        nome_bloco, sup_rows_por_bloco[nome_bloco], prod, usr, fve_ak, fve_jgk, ano, mes,
                        historico_anterior=hist_producao_anterior)
                    html_str = render_html_producao(kpi, ano, mes, data_ultimo_snapshot=data_snapshot_producao)
                    arquivo = f"ProducaoParceiroSantander_{mes_nome}_{ano}_Empresa_{nome_bloco}.html"
                    snapshot_producao_hoje.extend(kpi.get('snapshot_hoje', []))
                else:
                    kpi = calculo.kpis_empresa(nome_bloco, nome_bloco, grupos, prod, usr, fve_ak, fve_jgk)
                    kpis_sup_fn = lambda sup_row: calculo.kpis_supervisor(sup_row, prod, usr, fve_ak, fve_jgk)
                    html_str = render_interativo.render_html_interativo(
                        'Completo', render_html, kpis_sup_fn, kpi, sup_rows_por_bloco[nome_bloco], ano, mes,
                        tabelas_consultor=[('tabela_pts', build_rows_pts_html, 'Pontuação'),
                                           ('tabela_qtd', build_rows_qtd_html, 'Quantidade')],
                        thead_consultor_fn=render_interativo.thead_completo,
                        filtro_coordenador=(nome_bloco == 'Presencial'))
                    arquivo = f"Boletim_{mes_nome}_{ano}_Empresa_{nome_bloco}.html"
                caminho = os.path.join(PASTA_SAIDA, arquivo)
                if modelo in MODELOS_INTERATIVOS:
                    with open(caminho, 'w', encoding='utf-8') as f:
                        f.write(html_str)
                else:
                    html_to_pdf(html_str, caminho)

                destinatarios_ok = []
                for nome_dest in DESTINATARIOS_EMPRESA.get(nome_bloco, []):
                    pessoa = calculo.busca_pessoa_valida(usr, nome_dest)
                    email_dest = _email_valido(pessoa.get('Email')) if pessoa is not None else None
                    if not email_dest:
                        self._log(f"     !  {nome_dest}: sem cadastro/e-mail valido "
                                  f"para Empresa {nome_bloco}", 'aviso')
                        continue
                    self._boletins.append({'nome': pessoa['NomeUsuario'], 'email': email_dest, 'pdf': caminho,
                                            'bloco': nome_bloco})
                    destinatarios_ok.append(pessoa['NomeUsuario'])

                destinos_txt = ', '.join(destinatarios_ok) if destinatarios_ok else 'nenhum destinatario valido'
                self._log(f"  ✓  Empresa {nome_bloco} -> {destinos_txt}", 'ok')
                ok += 1
            except Exception as e:
                self._log(f"  ✗  Empresa {nome_bloco}", 'erro')
                self._log(f"     {e}", 'erro')
                falhas.append((nome_bloco, str(e)))

        if modelo == 'gatilho' and snapshot_hoje:
            historico_gatilho.salva_hoje(PASTA_HISTORICO_GATILHO, snapshot_hoje)
            self._log(f"Histórico do gatilho atualizado ({len(snapshot_hoje)} consultor(es)).", 'info')

        if modelo == 'producao' and snapshot_producao_hoje and not self._cancel:
            historico_producao.salva_hoje(PASTA_HISTORICO_PRODUCAO, snapshot_producao_hoje)
            self._log(f"Histórico de produção atualizado ({len(snapshot_producao_hoje)} CNPJ(s)).", 'info')

        self._fim_geracao(ok, falhas, total, cancelado=self._cancel)

    def _html_empresa_resumo_v2(self, nome_bloco, grupos, coordenadores_presencial, sup_rows_bloco,
                                prod, usr, fve_ak, fve_jgk, ano, mes):
        """Dashboard Empresa do Comparativo v2 — mesmo cálculo e mesmas abas do
        ramo 'resumo' de _gerar_nivel_empresa (ver lá os porquês), só que com o
        render v2 (linhas/Total/cabeçalho/hero de render_resumo_v2 e o shell
        comparativo_v2/shell_dashboard.html)."""
        uant = self._usr_anterior
        kpi = calculo_resumo.kpis_resumo_empresa(nome_bloco, nome_bloco, grupos, prod, usr, fve_ak, fve_jgk,
                                                  ano, mes, usr_anterior=uant)
        mes_ant, mes_atual = _meses_v2(kpi)
        base = calculo_resumo.base_projecao(kpi['periodo_contas'])

        def build(linhas):
            return linhas_v2_html(ordena_linhas_v2(linhas), mes_ant, mes_atual)

        def hero(totais):
            return hero_aba_html(totais, base, mes_atual, mes_ant.lower())

        chart_total_html = build_chart_resumo_html(kpi['fve']['chart'])
        if nome_bloco == 'Presencial':
            coord_rows_com_linhas, sup_rows_com_linhas = [], []
            charts_por_coord, charts_por_sup = {}, {}
            for coord_nome_c, coord_row_c, equipes_por_sup_c, equipe_total_c, grupos_sem_sup_c \
                    in coordenadores_presencial:
                kpi_coord = calculo_resumo.kpis_resumo_coordenador(
                    coord_row_c, equipes_por_sup_c, equipe_total_c, prod, usr,
                    fve_ak, fve_jgk, ano, mes, grupos_sem_sup_c, usr_anterior=uant)
                coord_rows_com_linhas.append((coord_nome_c, kpi_coord['tabela_comparativa']))
                charts_por_coord[coord_nome_c] = build_chart_resumo_html(kpi_coord['fve']['chart'])
                for sup_row, _eq in equipes_por_sup_c:
                    kpi_sup = calculo_resumo.kpis_resumo_supervisor(
                        sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=uant)
                    sup_rows_com_linhas.append(
                        (coord_nome_c, sup_row['NomeUsuario'], kpi_sup['tabela_comparativa']))
                    charts_por_sup[sup_row['NomeUsuario']] = build_chart_resumo_html(kpi_sup['fve']['chart'])
                # grupos sem supervisor (vaga aberta): só na aba Por Consultor, sem gráfico próprio
                for nome_grupo, eq_grupo in (grupos_sem_sup_c or []):
                    tabela_grupo = calculo_resumo.kpis_resumo_avulso(
                        eq_grupo, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=uant)
                    sup_rows_com_linhas.append((coord_nome_c, nome_grupo, tabela_grupo))
            totais_sup_tab = calculo_resumo.totais_comparativa(
                [r for _coord, linhas in coord_rows_com_linhas for r in linhas])
            totais_cons_tab = calculo_resumo.totais_comparativa(
                [r for _coord, _sup, linhas in sup_rows_com_linhas for r in linhas])
            aba_supervisores = render_interativo.monta_aba_supervisores(
                'supervisores', 'Por Supervisor', coord_rows_com_linhas, build, thead_v2(kpi, 'Supervisor'),
                banner_html=hero(totais_sup_tab) + render_interativo.monta_chart_switch(
                    'supervisores', chart_total_html, charts_por_coord=charts_por_coord),
                linha_total_html=total_v2_html(totais_sup_tab, mes_ant, mes_atual))
            aba_supervisores['rotulo_plural'] = 'supervisores'
            aba_consultores = render_interativo.monta_aba_consultores(
                'consultores', 'Por Consultor', sup_rows_com_linhas, build, thead_v2(kpi, 'Consultor'),
                filtro_coordenador=True,
                banner_html=hero(totais_cons_tab) + render_interativo.monta_chart_switch(
                    'consultores', chart_total_html, charts_por_coord=charts_por_coord,
                    charts_por_sup=charts_por_sup),
                linha_total_html=total_v2_html(totais_cons_tab, mes_ant, mes_atual))
            aba_consultores['rotulo_plural'] = 'consultores'
            abas = [aba_supervisores, aba_consultores]
        else:
            kpis_sup_bloco = [
                (sup_row, calculo_resumo.kpis_resumo_supervisor(
                    sup_row, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=uant))
                for _coord_nome, sup_row in sup_rows_bloco
            ]
            sup_rows_com_linhas = [(None, sup_row['NomeUsuario'], kpi_sup['tabela_comparativa'])
                                   for sup_row, kpi_sup in kpis_sup_bloco]
            charts_por_sup = {sup_row['NomeUsuario']: build_chart_resumo_html(kpi_sup['fve']['chart'])
                              for sup_row, kpi_sup in kpis_sup_bloco}
            totais_cons_tab = calculo_resumo.totais_comparativa(
                [r for _coord, _sup, linhas in sup_rows_com_linhas for r in linhas])
            aba_consultores = render_interativo.monta_aba_consultores(
                'consultores', 'Por Consultor', sup_rows_com_linhas, build, thead_v2(kpi, 'Consultor'),
                filtro_coordenador=False,
                banner_html=hero(totais_cons_tab) + render_interativo.monta_chart_switch(
                    'consultores', chart_total_html, charts_por_sup=charts_por_sup),
                linha_total_html=total_v2_html(totais_cons_tab, mes_ant, mes_atual))
            aba_consultores['rotulo_plural'] = 'consultores'
            abas = [aba_consultores]
        return render_interativo.render_html_dashboard(
            'Comparativo', kpi, render_html_resumo_v2, ano, mes, abas,
            shell_template='comparativo_v2/shell_dashboard.html')

    def _fim_geracao(self, ok, falhas, total, cancelado=False):
        self._running = False
        self._cancel = False
        self.root.after(0, self._restaurar_btn_gerar)
        if cancelado:
            excluidos = self._excluir_pdfs(
                [b['pdf'] for b in self._boletins], motivo="geracao cancelada")
            self._boletins = []
            lbl = f"Cancelado — {ok} boletim(ns) gerado(s) e excluido(s)" if excluidos else "Cancelado"
            self.root.after(0, lambda: self._prog(0, lbl))
            self.root.after(0, lambda: self._status(lbl))
        else:
            self.root.after(0, lambda: self._prog(100, f"{ok} de {total} boletins gerados"))
            self.root.after(0, lambda: self._status(f"{ok} PDF(s) em {PASTA_SAIDA}"))
        if ok > 0 and not cancelado:
            self.root.after(0, lambda: self._btn_enviar.enable())
            self.root.after(0, lambda: self._btn_excluir.enable())
        if falhas:
            self._log(f"\n{len(falhas)} pulado(s)/falho(s):", 'aviso')
            for nome, erro in falhas:
                self._log(f"  · {nome}: {erro}", 'erro')
        if not cancelado:
            self._log(f"\nConcluido — {ok} boletim(ns) em {PASTA_SAIDA}", 'ok')

    def _excluir_pdfs(self, caminhos, motivo=""):
        """Remove os PDFs indicados da máquina local. Retorna quantos foram excluídos."""
        excluidos = 0
        for caminho in caminhos:
            try:
                if caminho and os.path.exists(caminho):
                    os.remove(caminho)
                    excluidos += 1
            except Exception as e:
                self._log(f"  !  Falha ao excluir {os.path.basename(caminho)}: {e}", 'aviso')
        if excluidos:
            sufixo = f" ({motivo})" if motivo else ""
            self._log(f"{excluidos} arquivo(s) local(is) excluido(s){sufixo}.", 'info')
        return excluidos

    def _atualizar_btn_enviar(self):
        if self._boletins:
            self._btn_enviar.enable()
            self._btn_excluir.enable()
        else:
            self._btn_enviar.disable()
            self._btn_excluir.disable()

    # ── Envio ─────────────────────────────────────────────

    def _mostrar_opcoes_envio(self):
        if self._running or not self._boletins:
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Envio de Boletins")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        pad = tk.Frame(dlg, bg=BG)
        pad.pack(padx=24, pady=20)

        mes_nome = MESES.get(self._mes, '?')
        total = len({b['pdf'] for b in self._boletins})
        nivel_label = {'supervisor': 'supervisor(es)', 'coordenador': 'coordenador(es)',
                       'empresa': 'empresa'}.get(self._nivel_gerado, '')
        tk.Label(pad, text="Opcoes de Envio", font=F_TITLE,
                 bg=BG, fg=TEXT).pack(anchor='w')
        tk.Label(pad, text=f"{total} boletim(ns) · nivel {nivel_label} · {mes_nome} {self._ano}",
                 font=F_SUB, bg=BG, fg=MUTED).pack(anchor='w', pady=(0, 16))

        tk.Frame(pad, bg=BORDER, height=1).pack(fill='x', pady=(0, 16))

        # Blocos (Presencial/Remoto) realmente presentes no lote gerado —
        # no nível Empresa são sempre até 2 (Presencial/Remoto compartilhando
        # destinatários); no Supervisor podem ser os 2 juntos (se gerou
        # "Todos") ou só 1 (se filtrou por coordenação, que é sempre
        # Presencial); no Coordenador é sempre só Presencial (Remoto não tem
        # essa camada — ver NIVEIS). Os botões de envio separado só aparecem
        # quando há de fato mais de 1 bloco pra separar.
        blocos_presentes = sorted({b.get('bloco') for b in self._boletins if b.get('bloco')})

        destino_txt_padrao = {
            'supervisor': "Enviar para os supervisores",
            'coordenador': "Enviar para os coordenadores",
            'empresa': "Enviar para os destinatarios da empresa",
        }.get(self._nivel_gerado, "Enviar para os destinatarios")
        destino_txt = "Enviar tudo (Presencial + Remoto)" if len(blocos_presentes) > 1 else destino_txt_padrao

        FlatButton(pad, destino_txt,
                   bg=ACCENT, bg_hover=ACCENT_H,
                   command=lambda: self._fechar_e_enviar(dlg, 'todos')
                   ).pack(fill='x', pady=(0, 16 if len(blocos_presentes) <= 1 else 8))

        if len(blocos_presentes) > 1:
            if 'Presencial' in blocos_presentes:
                FlatButton(pad, "Enviar só Presencial",
                           bg=CARD, bg_hover=BORDER,
                           command=lambda: self._fechar_e_enviar(dlg, 'presencial')
                           ).pack(fill='x', pady=(0, 8))
            if 'Remoto' in blocos_presentes:
                FlatButton(pad, "Enviar só Remoto",
                           bg=CARD, bg_hover=BORDER,
                           command=lambda: self._fechar_e_enviar(dlg, 'remoto')
                           ).pack(fill='x', pady=(0, 16))

        dlg.update_idletasks()
        x = self.root.winfo_x() + (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - dlg.winfo_reqheight()) // 2
        dlg.geometry(f"+{x}+{y}")

    def _fechar_e_enviar(self, dlg, modo):
        dlg.destroy()
        if modo == 'todos':
            self._iniciar_envio_lista(self._boletins)
        elif modo in ('presencial', 'remoto'):
            bloco = 'Presencial' if modo == 'presencial' else 'Remoto'
            lista = [b for b in self._boletins if b.get('bloco') == bloco]
            self._iniciar_envio_lista(lista)

    def _iniciar_envio_lista(self, lista):
        if self._running:
            return
        self._running = True
        self._cancel = False
        self._btn_enviar.disable()
        self._btn_excluir.disable()
        self._bar.reset()
        self._status("Enviando e-mails...")
        self._mostrar_cancelar()
        threading.Thread(target=self._enviar_lista, args=(lista,), daemon=True).start()

    def _enviar_lista(self, lista):
        try:
            mes_nome = MESES.get(self._mes, '?')
            nivel = self._nivel_gerado

            # agrupa por e-mail — no nivel Empresa, os 2 blocos vao pra voce
            # no mesmo e-mail, como 2 anexos, em vez de 2 e-mails separados
            agrupado = {}
            ordem = []
            sem_email = []
            for b in lista:
                if not b['email']:
                    sem_email.append(b['nome'])
                    continue
                if b['email'] not in agrupado:
                    agrupado[b['email']] = {'nome': b['nome'], 'pdfs': [], 'selo': False}
                    ordem.append(b['email'])
                agrupado[b['email']]['pdfs'].append(b['pdf'])
                if b.get('selo_conquistado'):
                    agrupado[b['email']]['selo'] = True

            # Trava final, independente de como o e-mail foi resolvido lá na
            # geração (Nome_Coordenador desatualizado, hierarquia errada,
            # etc.): consultor nunca pode receber boletim, ponto final. Todo
            # envio passa por aqui, então é o último lugar onde isso ainda
            # pode ser pego antes de sair pelo SMTP.
            cargo_por_email = {}
            if self._usr is not None and 'Email' in self._usr.columns and 'Cargo' in self._usr.columns:
                for _, r in self._usr[['Email', 'Cargo']].dropna(subset=['Email']).iterrows():
                    cargo_por_email[str(r['Email']).strip().lower()] = str(r['Cargo']).upper().strip()

            total = len(ordem)
            self._log(f"\nEnviando para {total} destinatario(s)...", 'info')
            ok, falhas = 0, []
            pdfs_enviados = []
            enviados_info = []
            selos_conquistados = []
            for nome in sem_email:
                self._log(f"  -  {nome}: sem e-mail cadastrado", 'aviso')
                falhas.append((nome, 'sem e-mail'))

            for i, email in enumerate(ordem):
                if self._cancel:
                    self._log(f"\nCancelado apos {ok} envio(s).", 'aviso')
                    break

                info = agrupado[email]
                pct = int((i + 1) / total * 100) if total else 100

                try:
                    if cargo_por_email.get(email.strip().lower()) == 'CONSULTOR':
                        raise ValueError(f"'{email}' é CONSULTOR na base atual — bloqueado, "
                                          "consultor nunca pode receber boletim.")
                    eh_html = any(p.lower().endswith('.html') for p in info['pdfs'])
                    assunto, corpo = _texto_email(nivel, info['nome'], mes_nome, self._ano, eh_html,
                                                   modelo=self._modelo_gerado)
                    enviar_email(destinatario=email, assunto=assunto, corpo=corpo, anexos=info['pdfs'])
                    self._log(f"  ✓  {info['nome']} -> {email} ({len(info['pdfs'])} anexo(s))", 'ok')
                    ok += 1
                    pdfs_enviados.extend(info['pdfs'])
                    enviados_info.append((info['nome'], email))
                    if info['selo']:
                        selos_conquistados.append(info['nome'])
                except Exception as e:
                    self._log(f"  ✗  {info['nome']}: {e}", 'erro')
                    falhas.append((info['nome'], str(e)))

                self.root.after(0, lambda p=pct, idx=i, t=total:
                    self._prog(p, f"Enviando... ({idx + 1}/{t})"))

            # boletins enviados com sucesso sao excluidos da maquina local
            if pdfs_enviados:
                self._excluir_pdfs(pdfs_enviados, motivo="enviado")
                enviados_set = set(pdfs_enviados)
                self._boletins = [b for b in self._boletins if b['pdf'] not in enviados_set]

            cancelado = self._cancel
            if cancelado:
                lbl = f"Cancelado — {ok} e-mail(s) enviado(s)" if ok else "Cancelado"
                self.root.after(0, lambda: self._prog(0, lbl))
            else:
                self.root.after(0, lambda: self._prog(100, f"{ok} de {total} e-mail(s) enviado(s)"))
                self._log(f"\nConcluido — {ok} e-mail(s) enviado(s)", 'ok')
            if falhas:
                self._log(f"{len(falhas)} falha(s):", 'aviso')
                for n, e in falhas:
                    self._log(f"  · {n}: {e}", 'erro')

            self._enviar_resumo_disparo(nivel, mes_nome, total, ok, falhas, cancelado, enviados_info,
                                         selos_conquistados, modelo=self._modelo_gerado)

            self.root.after(0, lambda: self._status(
                "Cancelado" if cancelado else f"{ok} e-mail(s) enviado(s)"))
        except Exception as e:
            self._log(f"Erro: {e}", 'erro')
            self.root.after(0, lambda: self._status("Falha no envio."))
        finally:
            self._running = False
            self._cancel = False
            self.root.after(0, self._restaurar_btn_gerar)
            self.root.after(0, self._atualizar_btn_enviar)

    def _enviar_resumo_disparo(self, nivel, mes_nome, total, ok, falhas, cancelado, enviados=None,
                                selos_conquistados=None, modelo='completo'):
        """Envia um e-mail de resumo do disparo (supervisor/coordenador/empresa) pro Mateus e pra Andressa."""
        assunto, corpo = _texto_resumo_envio(nivel, mes_nome, self._ano, total, ok, falhas, cancelado, enviados,
                                              self._pulados_geracao, selos_conquistados, modelo=modelo,
                                              zero_zerados=self._zero_zerados_resultado)
        for nome_resumo in ('MATEUS JERONIMO FERREIRA', ANDRESSA_NOME):
            try:
                email_resumo = buscar_email(self._usr, nome_resumo)
                enviar_email(destinatario=email_resumo, assunto=assunto, corpo=corpo)
            except Exception as e:
                self._log(f"  !  Falha ao enviar resumo do disparo para {nome_resumo}: {e}", 'aviso')


# ─── Helpers ──────────────────────────────────────────────

def _slug(texto):
    nfkd = unicodedata.normalize('NFKD', texto)
    sem  = ''.join(c for c in nfkd if not unicodedata.combining(c))
    return '_'.join(sem.title().split())


def _supervisores_ativos(usr):
    mask_cargo = usr['Cargo'].astype(str).str.upper() == 'SUPERVISOR'
    mask_ativo = usr['DataDesligamento'].isna() if 'DataDesligamento' in usr.columns else True
    return usr[mask_cargo & mask_ativo].copy()


def _supervisores_para_hierarquia(usr):
    """Pra montar a equipe nos níveis Coordenador/Empresa, além dos
    supervisores ativos, inclui supervisores DESLIGADOS que ainda têm
    consultor ativo apontando pra eles (Matricula_Supervisor) — a
    reatribuição pra um novo supervisor no cadastro pode demorar a acontecer,
    e enquanto isso a equipe dela continua ativa e precisa aparecer com nome
    próprio na tabela (Progresso Próprio de verdade, não o grupo genérico
    'órfão' que monta_equipe_coordenador sintetiza batendo só pelo texto de
    NomeSupervisor na Producao). O nível Supervisor (boletim individual, com
    e-mail) continua só ativos — não faz sentido gerar/enviar boletim pra
    quem já saiu."""
    ativos = _supervisores_ativos(usr)
    mask_sup = usr['Cargo'].astype(str).str.upper() == 'SUPERVISOR'
    desligados = usr[mask_sup & usr['DataDesligamento'].notna()]
    if desligados.empty:
        return ativos
    mask_consultor_ativo = (usr['Cargo'].astype(str).str.upper() == 'CONSULTOR') & usr['DataDesligamento'].isna()
    matrs_com_time_ativo = set(usr.loc[mask_consultor_ativo, 'Matricula_Supervisor'].dropna())
    desligados_com_time = desligados[desligados['Matricula'].isin(matrs_com_time_ativo)]
    if desligados_com_time.empty:
        return ativos
    return pd.concat([ativos, desligados_com_time.copy()], ignore_index=True)


def _email_valido(valor):
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto or texto.lower() == 'nan':
        return None
    return texto


EMAIL_CONTATO = "analisedados.ak@almeidakruger.com.br"

AVISO_CONTATO = (f"Encontrou algo errado, ficou com duvida ou tem sugestao de melhoria? "
                 f"Responda este e-mail ou escreva para {EMAIL_CONTATO}.")


INSTRUCAO_HTML = (
    "Um detalhe: esse boletim veio num arquivo HTML, nao PDF — e so baixar o anexo "
    "e abrir com 2 cliques (abre direto no navegador, tipo Chrome ou Edge, sem precisar de internet). "
    "La dentro tem abas pra navegar entre a visao geral e o detalhe por equipe/consultor, "
    "com filtro pra focar numa equipe especifica."
)

# Nível Supervisor (sem abas — 1 boletim só, com filtro por consultor no topo).
INSTRUCAO_HTML_SUPERVISOR = (
    "Um detalhe: esse boletim veio num arquivo HTML, nao PDF — e so baixar o anexo "
    "e abrir com 2 cliques (abre direto no navegador, tipo Chrome ou Edge, ou no celular, "
    "sem precisar de internet). No topo tem um filtro pra ver um consultor especifico da sua "
    "equipe, e da pra ordenar as tabelas clicando no nome da coluna."
)


_MODELO_EMAIL_LABEL = {
    'completo': 'Boletim Completo',
    'resumo': 'Comparativo',
    'resumo_v2': 'Comparativo v2',
    'gatilho': 'Gatilho',
    'zerados': 'Acompanhamento Zerados',
    'pontos': 'Pontos',
    'producao': 'Produção Parceiro Santander',
}


def _meses_v2(kpi):
    """(mês anterior, mês atual) por extenso, como o render_html_resumo_v2 calcula."""
    periodo = kpi['periodo']
    return MESES[periodo['anterior'][0].month], MESES[periodo['atual'][0].month]


def _com_supervisor(linhas, sup_nome):
    """Cópia das linhas por consultor com 'supervisor' = primeiro + último
    nome do supervisor (ex.: 'Oseas Santos') — pra aba Por Consultor do
    Zerados (Coordenador/Empresa), onde a equipe toda aparece misturada.
    `sup_nome=None` = grupo sem supervisor ativo (vaga 'TBA...' ou supervisor
    que saiu sem reposição) → 'sem supervisor'."""
    partes = str(sup_nome or '').split()
    if partes:
        nome = (partes[0] if len(partes) == 1 else f'{partes[0]} {partes[-1]}').title()
    else:
        nome = 'sem supervisor'
    return [dict(r, supervisor=nome) for r in linhas]


def _texto_email(nivel, nome, mes_nome, ano, eh_html=False, modelo='completo'):
    primeiro = nome.strip().title().split()[0] if nome and nome.strip() else ''
    label = _MODELO_EMAIL_LABEL.get(modelo, 'Boletim')
    if nivel == 'empresa':
        assunto = f"{label} Geral {mes_nome} {ano} — Almeida Kruger"
        corpo = (f"Oi, {primeiro}!\n\n"
                 f"Segue em anexo o {label} geral da empresa de {mes_nome}/{ano}.")
        if eh_html:
            corpo += f"\n\n{INSTRUCAO_HTML}"
        corpo += f"\n\n{AVISO_CONTATO}\n\nAbraco,\nAnalise de Dados AK"
    elif nivel == 'coordenador':
        assunto = f"{label} {mes_nome} {ano} — Almeida Kruger"
        corpo = (f"Oi, {primeiro}!\n\n"
                 f"Segue em anexo o {label} consolidado da sua coordenacao em {mes_nome}/{ano}.")
        if eh_html:
            corpo += f"\n\n{INSTRUCAO_HTML}"
        corpo += f"\n\n{AVISO_CONTATO}\n\nAbraco,\nAnalise de Dados AK"
    else:
        assunto = f"{label} {mes_nome} {ano} — Almeida Kruger"
        corpo = f"Oi, {primeiro}!\n\nSegue em anexo o seu {label} de {mes_nome}/{ano}."
        if eh_html:
            corpo += f"\n\n{INSTRUCAO_HTML_SUPERVISOR}"
        corpo += f"\n\n{AVISO_CONTATO}\n\nAbraco,\nAnalise de Dados AK"
    return assunto, corpo


def _texto_resumo_envio(nivel, mes_nome, ano, total, ok, falhas, cancelado=False, enviados=None, pulados=None,
                         selos_conquistados=None, modelo='completo', zero_zerados=None):
    nivel_label = {'supervisor': 'Supervisor', 'coordenador': 'Coordenador',
                   'empresa': 'Empresa'}.get(nivel, nivel.title())
    modelo_label = _MODELO_EMAIL_LABEL.get(modelo, 'Boletim')
    assunto = f"Resumo do disparo — {modelo_label} · {nivel_label} — {mes_nome}/{ano}"

    linhas = [
        "Disparo de boletins cancelado antes de concluir." if cancelado
        else "Disparo de boletins finalizado.",
        "",
        f"Periodo: {mes_nome}/{ano}",
        f"Modelo: {modelo_label}",
        f"Nivel: {nivel_label}",
        "",
        f"Total de destinatarios: {total}",
        f"Enviados com sucesso: {ok}",
        f"Falhas: {len(falhas)}",
        f"Pulados na geracao (sem PDF/e-mail): {len(pulados) if pulados else 0}",
    ]
    if selos_conquistados:
        linhas.append("")
        linhas.append(f"Selo Conta Aberta conquistado ({len(selos_conquistados)}):")
        for nome in selos_conquistados:
            linhas.append(f"  - {nome}")
    if zero_zerados and zero_zerados.get('zero_indicacao'):
        itens = zero_zerados['zero_indicacao']
        linhas.append("")
        linhas.append(f"Equipes sem nenhum zerado de indicacao ({len(itens)}):")
        for item in itens:
            linhas.append(f"  - {item['nivel'].capitalize()}: {item['nome']}")
    if zero_zerados and zero_zerados.get('zero_indicacao_e_aberta'):
        itens = zero_zerados['zero_indicacao_e_aberta']
        linhas.append("")
        linhas.append(f"Equipes com indicacao e conta aberta em 100% da equipe ({len(itens)}):")
        for item in itens:
            linhas.append(f"  - {item['nivel'].capitalize()}: {item['nome']}")
    if enviados and nivel in ('coordenador', 'empresa'):
        linhas.append("")
        linhas.append("Enviado para:")
        for nome, email in enviados:
            linhas.append(f"  - {nome} <{email}>")
    if falhas:
        linhas.append("")
        linhas.append("Detalhes das falhas:")
        for nome, motivo in falhas:
            linhas.append(f"  - {nome}: {motivo}")
    if pulados:
        linhas.append("")
        linhas.append("Pulados na geracao — motivo (nao geraram PDF nem entraram na fila de envio):")
        for p in pulados:
            linhas.append(f"  - {p['nome']} ({p['detalhe']}): {p['motivo']}")
    linhas += ["", "--", "Envio automatico apos o disparo."]

    corpo = "\n".join(linhas)
    return assunto, corpo


# ─── Entry point ──────────────────────────────────────────

if __name__ == '__main__':
    root = tk.Tk()

    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Vertical.TScrollbar',
                    troughcolor=SURFACE, background=BORDER,
                    darkcolor=BORDER, lightcolor=BORDER,
                    arrowcolor=MUTED, bordercolor=SURFACE)

    app = BoletimApp(root)
    root.mainloop()
