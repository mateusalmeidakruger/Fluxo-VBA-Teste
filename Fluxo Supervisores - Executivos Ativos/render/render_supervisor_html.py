"""Boletim do nível Supervisor em HTML (em vez de PDF) — 2026-10-21.

Recebe o MESMO HTML que antes ia pro `html_to_pdf` (saída de
render_html_resumo / _gatilho / _zerados / _pontos, sem mudança nenhuma
neles) e só embrulha num shell com:
  - filtro por consultor (templates/supervisor_shell.html);
  - ordenação por coluna (templates/_ordenacao_tabelas.html, o mesmo dos
    dashboards de Coordenador/Empresa);
  - camada responsiva pra celular (templates/_responsivo.html).

Reaproveita o fatiador de render_interativo (`_extrai_css`/`_miolo_body`),
que já parte do esqueleto <style>…</style> + <body>…</body> comum aos 4
templates de boletim.
"""
import os
from jinja2 import Environment, FileSystemLoader

from .render_interativo import _extrai_css, _miolo_body

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')


def render_html_supervisor(html_boletim, titulo):
    """html_boletim: HTML completo de um render_html_X (o que virava PDF).
    titulo: texto do <title> (ex.: 'Gatilho · Outubro/2026 · Fulano')."""
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('supervisor_shell.html')
    return template.render(
        titulo=titulo,
        css_boletim=_extrai_css(html_boletim),
        boletim_html=_miolo_body(html_boletim),
    )


def salvar_html_supervisor(html_boletim, titulo, caminho):
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write(render_html_supervisor(html_boletim, titulo))
