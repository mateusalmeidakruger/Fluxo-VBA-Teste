"""Renderiza o boletim de um supervisor (HTML a partir do template Jinja2) e converte em PDF."""
import base64
import os
import re
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

MESES = {
    1: 'Janeiro', 2: 'Fevereiro', 3: 'Março', 4: 'Abril', 5: 'Maio', 6: 'Junho',
    7: 'Julho', 8: 'Agosto', 9: 'Setembro', 10: 'Outubro', 11: 'Novembro', 12: 'Dezembro',
}

STATUS_COM_CLASSE = {'FERIAS', 'AFASTAMENTO', 'GESTANTE', 'DESLIGADO'}

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')
FONTS_DIR = os.path.join(TEMPLATES_DIR, 'fonts')


# ─── Fontes locais embutidas (base64) ──────────────────────
# Usar os arquivos .ttf locais em vez do link do Google Fonts evita que o
# Chromium exporte o texto como fontes Type3 (glifo desenhado como vetor
# individual por tamanho/peso) no PDF final — isso deixava o arquivo mais
# pesado e a rolagem lenta, especialmente no celular.
def _build_font_faces_css():
    pesos = (400, 500, 600, 700, 800, 900)
    blocos = []
    for peso in pesos:
        caminho = os.path.join(FONTS_DIR, f'Inter-{peso}.ttf')
        with open(caminho, 'rb') as f:
            b64 = base64.b64encode(f.read()).decode('ascii')
        blocos.append(
            f"@font-face{{font-family:'Inter';font-style:normal;font-weight:{peso};"
            f"src:url(data:font/ttf;base64,{b64}) format('truetype');}}"
        )
    return ''.join(blocos)


_FONT_FACES_CSS = _build_font_faces_css()


# ─── Logo do parceiro Applause, embutida inline no SVG do selo — o
# html_to_pdf usa page.set_content() sem base URL, então um <img
# src="dados/...svg"> não resolveria; embutir o markup direto no HTML evita
# depender de asset externo. Remove os width/height fixos do arquivo pra
# quem controla o tamanho ser o CSS (.selo-marca svg), não o SVG em si.
# Compartilhada entre os boletins que têm selo de conquista (Zerados,
# Gatilho) — é o mesmo logo da mesma parceira nos dois, não duplica.
_APPLAUSE_LOGO_PATH = os.path.join(TEMPLATES_DIR, 'logo-applause.svg')


def _load_applause_logo_svg():
    with open(_APPLAUSE_LOGO_PATH, 'r', encoding='utf-8') as f:
        svg = f.read()
    svg = re.sub(r'\swidth="\d+"', '', svg, count=1)
    svg = re.sub(r'\sheight="\d+"', '', svg, count=1)
    return svg


APPLAUSE_LOGO_SVG = _load_applause_logo_svg()


# ─── Helpers de formatação ─────────────────────────────────
def fmt_br(valor, decimais=1):
    """Formata número no padrão BR (vírgula decimal)."""
    s = f"{valor:,.{decimais}f}"
    s = s.replace(',', '§').replace('.', ',').replace('§', '.')
    return s


def fmt_int(valor):
    return f"{int(round(valor)):,}".replace(',', '.')


def status_class(status):
    s = (status or '').strip().upper()
    return s.lower() if s in STATUS_COM_CLASSE else ''


def mes_anterior(ano, mes, n=2):
    m = mes - n
    a = ano
    while m <= 0:
        m += 12
        a -= 1
    return a, m


# ─── Bloco do gráfico de indicações FVE ────────────────────
def build_chart_html(chart_data):
    if not chart_data:
        return ''
    ordem = [('aberta', '--c-aberta'), ('banco', '--c-banco'), ('ak', '--c-ak'),
             ('web', '--c-web'), ('negada', '--c-negada')]
    totais = [sum(d.get(k, 0) for k, _ in ordem) for d in chart_data]
    max_total = max(totais) if totais else 1
    max_total = max_total or 1

    partes = []
    for d, total_dia in zip(chart_data, totais):
        altura_col = (total_dia / max_total * 100) if max_total else 0
        segs = []
        for chave, var in ordem:
            qtd = d.get(chave, 0)
            if qtd > 0 and total_dia > 0:
                altura_seg = qtd / total_dia * 100
                segs.append(f'<div class="bar-seg" style="background:var({var});height:{altura_seg:.1f}%"></div>')
        segs_html = ''.join(segs)
        partes.append(f'''
      <div class="bar-col">
        <span class="top-n num">{total_dia}</span>
        <div class="bar-stack" style="height:{altura_col:.1f}%">
          {segs_html}
        </div>
        <span class="day num">{d['dia']}</span>
      </div>''')
    return ''.join(partes)


# ─── Tabela 1: pontos por consultor ────────────────────────
def build_rows_pts_html(linhas):
    if not linhas:
        return ''
    max_total = max((r['total'] for r in linhas), default=0) or 1
    partes = []
    for r in linhas:
        cls = status_class(r['status'])
        largura = r['total'] / max_total * 100
        m01_cls = 'dim' if r['m01'] == 0 else ''
        opp_conta_txt = '—' if r['opp_conta'] == 0 else f"+{fmt_int(r['opp_conta'])}"
        opp_conta_cls = 'zero' if r['opp_conta'] == 0 else ''
        opp_cred_txt = '—' if r['opp_cred'] == 0 else f"+{fmt_int(r['opp_cred'])}"
        opp_cred_cls = 'zero' if r['opp_cred'] == 0 else ''
        partes.append(f'''
            <tr>
              <td class="l">
                <div class="nm">
                  <div class="av {cls}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome']}</span>
                    <span class="st {cls}">{r['status']}</span>
                  </div>
                </div>
              </td>
              <td>
                <span class="with-bar">
                  <span class="big num ">{fmt_int(r['total'])}</span>
                  <span class="bar-w"><span class="bar-f" style="width:{largura:.1f}%"></span></span>
                </span>
              </td>
              <td><span class="mid num {m01_cls}">{fmt_int(r['m01'])}</span></td>
              <td><span class="opp-c num {opp_conta_cls}">{opp_conta_txt}</span></td>
              <td><span class="opp-c num {opp_cred_cls}">{opp_cred_txt}</span></td>
            </tr>''')
    return ''.join(partes)


# ─── Tabela 2: contas/credenciamento por consultor ─────────
def build_rows_qtd_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls = status_class(r['status'])

        def campo(valor, classe_base, classe_zero='dim'):
            if valor == 0:
                return f'<span class="{classe_base} num {classe_zero}">—</span>'
            return f'<span class="{classe_base} num ">{fmt_int(valor)}</span>'

        indic_html = campo(r['indic'], 'mid')
        cabertas_html = campo(r['cabertas'], 'conta-c')
        cpend_html = campo(r['cpend'], 'pend-c', classe_zero='zero')
        cativas_html = campo(r['cativas'], 'conta-c')
        cred_html = campo(r['cred'], 'get-c')
        cred_ativos_html = campo(r['cred_ativos'], 'get-c')

        partes.append(f'''
            <tr>
              <td class="l">
                <div class="nm">
                  <div class="av {cls}">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome']}</span>
                    <span class="st {cls}">{r['status']}</span>
                  </div>
                </div>
              </td>
              <td>{indic_html}</td>
              <td>{cabertas_html}</td>
              <td>{cpend_html}</td>
              <td>{cativas_html}</td>
              <td>{cred_html}</td>
              <td>{cred_ativos_html}</td>
            </tr>''')
    return ''.join(partes)


PAPEL_POR_NIVEL = {'supervisor': 'Supervisão', 'coordenador': 'Coordenação', 'empresa': 'Visão'}


# ─── Render principal ──────────────────────────────────────
def render_html(kpi, ano, mes):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_template.html')

    ano_m2, mes_m2 = mes_anterior(ano, mes, 2)
    titular = kpi['titular']
    nivel = titular['nivel']

    if nivel == 'empresa':
        # não é uma pessoa — usa um título de seção em vez de nome próprio
        titular_primeiro_nome = 'Visão'
        titular_resto_nome = f"{titular['projeto']} · Empresa"
    else:
        nome_titular = titular['nome'].title()
        partes_nome = nome_titular.split()
        titular_primeiro_nome = partes_nome[0] if partes_nome else nome_titular
        titular_resto_nome = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

    linha_singular, linha_plural = kpi['linha_label']

    ctx = dict(kpi)
    ctx.update({
        'font_faces_css': _FONT_FACES_CSS,
        'ano': ano,
        'mes_nome': MESES[mes],
        'mes_nome_lower': MESES[mes].lower(),
        'mes_m2_nome_lower': MESES[mes_m2].lower(),
        'titular_primeiro_nome': titular_primeiro_nome,
        'titular_resto_nome': titular_resto_nome,
        'coordenador': str(titular.get('coordenador') or '').title(),
        'projeto': titular['projeto'],
        'papel_label': PAPEL_POR_NIVEL[nivel],
        'equipe_pronome': 'Sua equipe' if nivel in ('supervisor', 'coordenador') else 'A equipe',
        'secao_equipe_titulo': 'Sua Equipe' if nivel in ('supervisor', 'coordenador') else f"Visão {titular['projeto']}",
        'mostrar_upline': bool(titular.get('coordenador')),
        'mostrar_dias_pessoais': titular.get('dias_trab') is not None,
        'dias_trab': titular.get('dias_trab'),
        'dias_proj': titular.get('dias_proj'),
        'linha_singular': linha_singular,
        'linha_plural': linha_plural,
        'linha_total': len(kpi['tabela_pts']),
        'data_geracao': f"{datetime.now().day:02d} de {MESES[datetime.now().month].lower()} de {datetime.now().year}",
        'chart_html': build_chart_html(kpi['fve']['chart']),
        'rows_pts_html': build_rows_pts_html(kpi['tabela_pts']),
        'rows_qtd_html': build_rows_qtd_html(kpi['tabela_qtd']),
        'fmt_br': fmt_br,
        'fmt_int': fmt_int,
    })
    return template.render(**ctx)


def verificar_gerador_pdf():
    """Confere se o Playwright + Chromium estão prontos NESTE Python antes de
    gerar o lote. Retorna None se estiver tudo ok; senão, uma mensagem dizendo
    o que instalar. Sem essa checagem, cada boletim falha sozinho com um erro
    pouco claro e a pasta dashboards fica vazia."""
    import sys
    py = f'"{sys.executable}"'
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return (f"O pacote 'playwright' não está instalado no Python que está rodando o programa "
                f"({sys.executable}). Rode no terminal:  {py} -m pip install playwright   "
                f"e depois:  {py} -m playwright install chromium")
    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
    except Exception as e:
        detalhe = (str(e).strip().splitlines() or [''])[0]
        return (f"O navegador usado para gerar os PDFs não abriu ({type(e).__name__}: {detalhe}). "
                f"Rode no terminal:  {py} -m playwright install chromium")
    return None


def html_to_pdf(html_str, output_path, width='1140px', height='1600px'):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': int(width.rstrip('px')), 'height': 800})
        page.set_content(html_str, wait_until='networkidle')
        # emula o modo impressão antes de medir: as regras @media print do
        # template (margens extra entre seções) só valem nesse modo, então
        # medir em modo tela subestima a altura e sobra um resto de conteúdo
        # (ex.: o rodapé) numa segunda página quase vazia.
        page.emulate_media(media='print')
        # páginas de tamanho fixo (proporção A4 pra largura de 1140px do
        # layout) — o conteúdo flui e quebra entre seções/linhas de tabela.
        # Isso substitui a página única e contínua: no celular ela rolava
        # bem, mas no visualizador de PDF do Chrome/Edge no desktop uma
        # página gigante deixava a rolagem lenta/travada. As quebras reais
        # ficam seguras pelas regras break-inside/break-after do CSS
        # (nenhuma seção, tabela ou linha é cortada no meio).
        #
        # `height` é só um ALVO, não o valor final: com altura fixa, um
        # conteúdo que passa um pouco da altura-alvo (ex.: só o rodapé não
        # cabe mais) empurra aquele resto inteiro pra uma página nova por
        # causa do break-inside:avoid — sobra uma página quase inteira em
        # branco (só aquele resto pequeno visível lá em cima). Em vez disso,
        # mede a altura real do conteúdo e escolhe o Nº de páginas mais
        # próximo (arredondando, não sempre pra cima) — a altura de cada
        # página é o conteúdo dividido por esse Nº, então a sobra final
        # nunca fica isolada numa página praticamente vazia.
        # margem entra por fora da área útil de cada página (16px em cima +
        # 16px embaixo) — tem que sair da altura-alvo antes de calcular a
        # proporção, senão a conta erra por 32px por página e o mesmo
        # problema (resto isolado numa página nova) se repete numa escala
        # menor.
        margem_v = 32
        altura_alvo = int(height.rstrip('px'))
        altura_conteudo = page.evaluate('document.documentElement.scrollHeight')
        n_paginas = max(1, round(altura_conteudo / (altura_alvo - margem_v)))
        altura_util_pagina = -(-altura_conteudo // n_paginas)  # ceil
        altura_pagina = altura_util_pagina + margem_v
        page.pdf(
            path=output_path,
            print_background=True,
            width=width,
            height=f'{altura_pagina}px',
            prefer_css_page_size=False,
            margin={'top': '16px', 'bottom': '16px', 'left': '0px', 'right': '0px'},
        )
        browser.close()
