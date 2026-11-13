#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GERADOR do Dashboard Comparativo (unificado) + resumo JSON.
Importa comparativo_core (toda a regra de dados está lá) e monta o HTML.
Saída: Dashboard_Comparativo_{Mes}.html  e  Resumo_Comparativo_{Mes}.json
O resumo JSON contém todos os dados agregados para o Claude gerar os textos de e-mail.
"""
import comparativo_core as C
import pandas as pd
from datetime import date
import calendar
import re, json, os, itertools

# ---------------------------------------------------------------------------
# Terminal do Windows em cp1252/cp1250 não aceita acento: sem isso um simples
# print("Consistência...") derruba o script inteiro com UnicodeEncodeError,
# depois de todo o trabalho pesado já ter sido feito. Força UTF-8 na saída.
# ---------------------------------------------------------------------------
import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ANO = C.ANO
MES_PT = {1:'janeiro',2:'fevereiro',3:'março',4:'abril',5:'maio',6:'junho',
          7:'julho',8:'agosto',9:'setembro',10:'outubro',11:'novembro',12:'dezembro'}
MES_ATUAL_NOME = MES_PT[C.MES_ATUAL]; MES_ANT_NOME = MES_PT[C.MES_ANT]
DU_ATUAL = len(C.du_mes_cheio(ANO, C.MES_ATUAL))
DU_ANT   = len(C.du_mes_cheio(ANO, C.MES_ANT))

def _mes_nome_offset(mes_atual, offset):
    """Nome do mês `offset` meses antes de `mes_atual` (1-indexado, com virada de ano)."""
    return MES_PT[((mes_atual - offset - 1) % 12) + 1]

# Janela do gatilho (3 meses anteriores ao corrente) — mesma janela de
# classificacao_consultores()/JANELA_GAT em comparativo_core.py, só que aqui é
# texto para exibição.
GAT_M3, GAT_M2, GAT_M1 = (_mes_nome_offset(C.MES_ATUAL, o) for o in (3, 2, 1))
GAT_TXT = f"{GAT_M3}, {GAT_M2} e {GAT_M1}"

_CARGOS_ACIMA_N = set(C.CARGOS_ACIMA)
_consultores_pres = C.UA[
    C.UA['DataDesligamento'].isna()
    & (C.UA['projeto'] == 'Presencial')
    & (C.UA['Cargo'] == 'CONSULTOR')
    & (C.UA['status_calc'].isin(['Ativo', 'Ferias']))
]
COORDS_PRES = sorted(
    c for c in _consultores_pres['Nome_Coordenador'].dropna().unique()
    if str(c).strip()
)

# ----------------------------------------------------------------------------
# Carrega forecast do modelo híbrido (se disponível)
# ----------------------------------------------------------------------------
_FORECAST = None
_FORECAST_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'forecast_results.json')
if os.path.exists(_FORECAST_PATH):
    with open(_FORECAST_PATH, encoding='utf-8') as _f:
        _FORECAST = json.load(_f)
    print(f'Forecast carregado: {_FORECAST_PATH}')

# ----------------------------------------------------------------------------
# Formatação pt-BR
# ----------------------------------------------------------------------------
def nfmt(x):
    return f"{int(round(x)):,}".replace(',', '.')

def dfmt(x):           # 1 casa decimal
    return f"{x:.1f}".replace('.', ',')

def titulo(nome):      # NOME TODO MAIÚSCULO -> Nome Todo Maiúsculo
    peq = {'DE','DA','DO','DAS','DOS','E'}
    return ' '.join(w.capitalize() if w not in peq else w.lower() for w in nome.split())

def _gerar_aba_nomes(coords):
    """Nomes curtos para abas. Primeiro nome quando único, primeiro + sobrenome quando há colisão."""
    _peq = {'de', 'da', 'do', 'das', 'dos', 'e'}
    curtos = {}
    for c in coords:
        partes = titulo(c).split()
        curto = partes[0] if partes else titulo(c)
        curtos.setdefault(curto, []).append(c)
    nomes = {}
    for curto, cs in curtos.items():
        if len(cs) == 1:
            nomes[cs[0]] = curto
        else:
            for c in cs:
                partes = titulo(c).split()
                sobrenome = next((p for p in partes[1:] if p.lower() not in _peq), partes[1] if len(partes) > 1 else '')
                nomes[c] = f"{partes[0]} {sobrenome}"
    return nomes

ABA_NOME = _gerar_aba_nomes(COORDS_PRES)

# ── TEMPORÁRIO (out-nov/2026) ── remover bloco inteiro em dez/2026 ──────────
# Supervisores que mudaram de coordenação entre setembro e outubro.
# Exibe um indicador "↗" ao lado do nome na tabela de supervisões.
_MUDANCA_EQUIPE = {
    C.norm(n) for n in [
        'ANTONIO EVARISTO CHAGAS DA SILVA',    # → Leandro
        'HENRY KEISKI KASHIHABARA',            # → Leandro
        'MARCOS PAULO DA SILVA VASQUEZ',        # → Leandro
        'RAFAEL LEMOS QUINTANILHA',            # → Marcio
        'TBA SJ CAMPOS NORTE',                 # → Marcio
        'TBA LITORAL NORTE',                   # → Marcio
    ]
}
# ── FIM DO BLOCO TEMPORÁRIO ────────────────────────────────────────────────

def badge(j, a):
    # TEMPORÁRIO (out-nov/2026): mostrar "0→X" em vez de "novo" — reverter para 'novo' em dez/2026
    if j == 0:
        cls, txt = ('blue', f'0&rarr;{nfmt(a)}') if a > 0 else ('gray','0%')
    else:
        v = (a/j - 1) * 100
        if round(v) == 0:
            cls, txt = 'gray', '0%'
        else:
            cls = 'green' if v > 0 else 'red'
            txt = f"{v:+.0f}%"
    return f'<span class="bdg {cls}">{txt}</span>'

def var_num(j, a):
    return None if j == 0 else (a/j - 1) * 100

# ----------------------------------------------------------------------------
# Agregações por (coord, superv)
# ----------------------------------------------------------------------------
TEM_CRED = C.TEM_CRED

def serie_indic(ini, fim):
    return C.fve_indic_grupo(ini, fim)

def serie_contas(ini, fim):
    return C.fve_contas_grupo(ini, fim)

def serie_cred(ini, fim):
    m = (C.PROD['Produto']=='CREDENCIAMENTO') & (C.PROD['Status'].isin(['DIGITADO','REPESCAGEM','VALIDADO'])) \
        & (C.PROD['DataCredenciamento']>=ini) & (C.PROD['DataCredenciamento']<=fim)
    return C.PROD[m].groupby(['coord','superv'])['cnpj'].nunique()

# janelas — indicações e contas do FVE, credenciamento da Produção (quando disponível)
IA_I,FA_I,JA_I,FJ_I,N_I = C.janela_par(C.CORTE_INDIC)
IA_C,FA_C,JA_C,FJ_C,N_C = C.janela_par(C.CORTE_CONTAS_FVE)
INDIC_J, INDIC_A = serie_indic(JA_I,FJ_I), serie_indic(IA_I,FA_I)
CONTAS_J, CONTAS_A = serie_contas(JA_C,FJ_C), serie_contas(IA_C,FA_C)
if TEM_CRED:
    IA_R,FA_R,JA_R,FJ_R,N_R = C.janela_par(C.CORTE_CRED)
    CRED_J, CRED_A = serie_cred(JA_R,FJ_R), serie_cred(IA_R,FA_R)
else:
    IA_R=FA_R=JA_R=FJ_R=None; N_R=0
    CRED_J = CRED_A = pd.Series(dtype=int)
AT_ATUAL, _ = C.atuando(C.UA)
# Resolvido (não atuando() cru): time do mês anterior sob a hierarquia ATUAL,
# senão um coordenador que assumiu a equipe de outro (ex.: Aragon/Maísa) fica
# com "time ativo mês anterior" = 0 e a produtividade não fecha — ver
# atuando_resolvido() em comparativo_core.py.
AT_ANT,   _ = C.atuando_resolvido(C.UJ, fim_janela=FJ_C)
CLASSIF = C.classificacao_consultores()

# ----------------------------------------------------------------------------
# Projeção do mês — regra única (decisão de out/2026):
#   média por dia útil da janela × dias úteis do mês atual,
#   comparada com o mês anterior FECHADO (mês cheio).
# A "Variação" continua sendo o ritmo nos mesmos N dias úteis; a projeção é
# o que responde "vamos fechar acima ou abaixo do mês passado?".
# ----------------------------------------------------------------------------
INI_ANT = date(ANO, C.MES_ANT, 1)
FIM_ANT = date(ANO, C.MES_ANT, calendar.monthrange(ANO, C.MES_ANT)[1])
INDIC_CHEIO = serie_indic(INI_ANT, FIM_ANT)
CONTAS_CHEIO = serie_contas(INI_ANT, FIM_ANT)
CRED_CHEIO = serie_cred(INI_ANT, FIM_ANT) if TEM_CRED else pd.Series(dtype=int)
# Margem de empate: quanto o ritmo diário do mês atual precisa ficar acima da
# média por dia útil do mês anterior para fechar igual (19 x 21 DUs -> +10,5%).
MARGEM_EMPATE = (DU_ANT / DU_ATUAL - 1) * 100 if DU_ATUAL else 0.0

def projeta_mes(atual, n_du):
    """Projeção de fechamento: (acumulado ÷ dias úteis decorridos) × dias úteis do mês."""
    return round(atual / n_du * DU_ATUAL) if n_du else 0

def frase_margem():
    if DU_ATUAL < DU_ANT:
        return (f'{MES_ATUAL_NOME.capitalize()} tem {DU_ATUAL} dias úteis contra {DU_ANT} de {MES_ANT_NOME}: '
                f'para empatar, o ritmo diário precisa ficar <b>{pfmt(MARGEM_EMPATE)}</b> acima da média de {MES_ANT_NOME}.')
    if DU_ATUAL > DU_ANT:
        return (f'{MES_ATUAL_NOME.capitalize()} tem {DU_ATUAL} dias úteis contra {DU_ANT} de {MES_ANT_NOME}: '
                f'empata mesmo com ritmo diário até <b>{pfmt(-MARGEM_EMPATE)}</b> abaixo da média de {MES_ANT_NOME}.')
    return (f'{MES_ATUAL_NOME.capitalize()} e {MES_ANT_NOME} têm os mesmos {DU_ATUAL} dias úteis: '
            f'ritmo igual ao de {MES_ANT_NOME} fecha igual.')

def pfmt(v):
    """+10,5% com vírgula decimal."""
    return f'{v:+.1f}%'.replace('.', ',')

def nota_projecao():
    return ('<p class="kc-note"><b>Var. ritmo</b> compara os mesmos dias úteis nos dois meses. '
            f'<b>Proj. mês</b> é a média por dia útil de {MES_ATUAL_NOME} &times; os {DU_ATUAL} dias úteis do mês, '
            f'comparada com {MES_ANT_NOME} <b>fechado</b>. {frase_margem()}</p>')

# full-month (ritmo)
def full(df, datecol, mes, extra=None):
    ini=date(ANO,mes,1); fim=date(ANO,mes,calendar.monthrange(ANO,mes)[1])
    return C.total_unico(df,datecol,ini,fim,extra)

def s(series, coord=None, superv=None):
    """soma segura de uma Series MultiIndex (coord,superv)."""
    if coord is None:
        return int(series.sum())
    if coord not in series.index.get_level_values(0):
        return 0
    sub = series.xs(coord, level=0)
    if superv is None: return int(sub.sum())
    return int(sub.get(superv, 0))

def atuando_coord(series, coord, superv=None):
    if coord not in series.index.get_level_values(0): return 0
    sub = series.xs(coord, level=0)
    if superv is None: return int(sub.sum())
    return int(sub.get(superv, 0))

# ----------------------------------------------------------------------------
# Quem entra no detalhamento por supervisão — só quem ainda está em pé.
#
# Espelha a mesma regra do Comparativo FVE (setembro/2026): supervisor
# desligado (ou vaga em aberto) sem nenhum consultor ativo abaixo dele sai da
# tabela por supervisão e dos pontos de atenção — não há equipe para cobrar.
# Se o supervisor está desligado mas ainda tem consultor ativo, ele CONTINUA
# aparecendo, porque aquele time ainda existe e precisa de dono.
#
# Os números dele NUNCA saem dos cards do topo: eles sempre trazem o
# resultado inteiro da coordenação, com desligado e tudo.
# ----------------------------------------------------------------------------
_ATIVOS_NOMES = {C.norm(n) for n in C.UA.loc[C.UA['DataDesligamento'].isna(), 'NomeUsuario'].dropna()}
_COORDENACAO = C.norm('Coordenação')

def supervisor_ativo(nome):
    """True quando o supervisor consta em Usuarios_Atual sem data de desligamento
    (ou quando o balde é a própria 'Coordenação', que sempre fica)."""
    n = C.norm(nome)
    if not n or n == _COORDENACAO:
        return True
    return n in _ATIVOS_NOMES

def filtra_supervisoes(dados):
    """dados: lista de dicts com 'nome' e 'atv'. -> (visiveis, ocultas)."""
    visiveis, ocultas = [], []
    for d in dados:
        fora = (not supervisor_ativo(d['nome'])) and d['atv'] == 0
        (ocultas if fora else visiveis).append(d)
    return visiveis, ocultas

NOTA_DETALHAMENTO = (
    "<b>Quem aparece no detalhamento:</b> a tabela mostra apenas as supervisões que ainda "
    "estão em pé. Supervisão sem responsável ativo (desligado ou vaga em aberto) e sem "
    "nenhum consultor ativo sai da lista; se ainda tiver equipe embaixo, continua aparecendo. "
    "O total desta tabela é a soma só do que está listado aqui. O resultado completo, com "
    "desligado e tudo, está nos cards do topo da aba.")

def aviso_ocultas(ocultas, cj_d, ca_d, cj_tot, ca_tot):
    """Aviso em vermelho quando alguma supervisão saiu do detalhamento."""
    if not ocultas:
        return ''
    itens = ', '.join(
        f'{titulo(d["nome"])} ({nfmt(d["cj"])}&rarr;{nfmt(d["ca"])} contas abertas)'
        for d in ocultas)
    plural = 'supervisão' if len(ocultas) == 1 else 'supervisões'
    ficou = 'ficou' if len(ocultas) == 1 else 'ficaram'
    return (f'<div class="warn"><b>O resultado de quem está desligado não entra nesta tabela.</b> '
            f'{len(ocultas)} {plural} sem responsável ativo e sem consultor ativo {ficou} de fora: '
            f'{itens}. Por isso o total desta tabela (contas abertas {nfmt(cj_d)}&rarr;{nfmt(ca_d)}) '
            f'pode ficar abaixo dos cards do topo (contas abertas {nfmt(cj_tot)}&rarr;{nfmt(ca_tot)}), '
            f'que trazem o resultado inteiro.</div>')

# ----------------------------------------------------------------------------
# Blocos HTML
# ----------------------------------------------------------------------------
def _kcard(titulo_k, cor, jul, ago, n_du=None, corte=None, cheio_ant=None):
    """Card compacto: título colorido + badge, 2 barras (mês atual/anterior), ritmo/dia
    e, com `cheio_ant`, a projeção do mês contra o mês anterior fechado."""
    maxv=max(jul,ago,1)
    w_a=ago/maxv*100; w_j=jul/maxv*100
    if n_du:
        sub=f'{n_du} dias úteis · até {corte.strftime("%d/%m")}'
        ritmo=(f'<div class="kc-ritmo"><span class="kc-rl">Ritmo por dia útil</span>'
               f'<span class="kc-rv"><b>{dfmt(ago/n_du)}</b> {MES_ATUAL_NOME}</span>'
               f'<span class="kc-rsep">·</span>'
               f'<span class="kc-rv mut">{dfmt(jul/n_du)} {MES_ANT_NOME}</span></div>')
        if cheio_ant is not None:
            proj = projeta_mes(ago, n_du)
            ritmo += (f'<div class="kc-proj"><span class="kc-rl">Projeção do mês</span>'
                      f'<span class="kc-rv"><b>{nfmt(proj)}</b> {MES_ATUAL_NOME}</span>'
                      f'<span class="kc-rsep">·</span>'
                      f'<span class="kc-rv mut">{nfmt(cheio_ant)} {MES_ANT_NOME} fechado</span>'
                      f'{badge(cheio_ant, proj)}</div>')
    else:
        sub='Consultores ativos'; ritmo=''
    def bar(lbl,val,w,estilo):
        return (f'<div class="kc-bar"><span class="kc-m">{lbl}</span>'
                f'<div class="kc-track"><div class="kc-fill" style="width:{w:.1f}%;{estilo}"></div></div>'
                f'<span class="kc-v">{nfmt(val)}</span></div>')
    return (f'<div class="kcard" style="border-top-color:{cor}">'
            f'<div class="kc-head"><span class="kc-t" style="color:{cor}">{titulo_k}</span>{badge(jul,ago)}</div>'
            f'<div class="kc-sub">{sub}</div>'
            f'<div class="kc-bars">'
            + bar(MES_ATUAL_NOME.capitalize(),ago,w_a,f'background:{cor}')
            + bar(MES_ANT_NOME.capitalize(),jul,w_j,'background:#c4ccd6')
            + f'</div>{ritmo}</div>')

def _kcard_prod(contas_j,contas_a,cred_j,cred_a,at_j,at_a):
    """Card de produtividade: barras visuais (mesmo layout dos outros cards)
    comparando a produtividade do mês corrente com a do mês anterior."""
    cor='#6b46c1'
    def bloco(rotulo, pj, pa):
        if pa is None and pj is None:
            return ''
        pa_v = pa if pa is not None else 0
        pj_v = pj if pj is not None else 0
        maxv = max(pa_v, pj_v, 0.01)
        w_a = pa_v/maxv*100; w_j = pj_v/maxv*100
        def bar(lbl, val, w, estilo):
            txt = dfmt(val) if val is not None else '&mdash;'
            return (f'<div class="kc-bar"><span class="kc-m">{lbl}</span>'
                    f'<div class="kc-track"><div class="kc-fill" style="width:{w:.1f}%;{estilo}"></div></div>'
                    f'<span class="kc-v">{txt}</span></div>')
        bdg = badge(pj_v, pa_v) if pj is not None and pa is not None else ''
        return (f'<div class="kp-bloco">'
                f'<div class="kp-l2">{rotulo} {bdg}</div>'
                f'<div class="kc-bars">'
                + bar(MES_ATUAL_NOME.capitalize(), pa, w_a, f'background:{cor}')
                + bar(MES_ANT_NOME.capitalize(), pj, w_j, 'background:#c4ccd6')
                + f'</div></div>')
    pc_a = contas_a/at_a if at_a else None; pc_j = contas_j/at_j if at_j else None
    content = bloco('Contas abertas', pc_j, pc_a)
    if TEM_CRED:
        pr_a = cred_a/at_a if at_a else None; pr_j = cred_j/at_j if at_j else None
        content += bloco('Credenciamento', pr_j, pr_a)
    if not content:
        content = '<div class="kp-row"><span class="kp-v">&mdash;</span></div>'
    return (f'<div class="kcard" style="border-top-color:{cor}">'
            f'<div class="kc-head"><span class="kc-t" style="color:{cor}">Produtividade</span></div>'
            f'<div class="kc-sub">Por consultor ativo, nos mesmos dias úteis</div>'
            f'<div class="kp-rows">{content}</div></div>')

def kpi_block(indic_j,indic_a,contas_j,contas_a,cred_j,cred_a,at_j,at_a, cheios=None):
    """cheios: (indicações, contas, credenciamento) do mês anterior FECHADO —
    liga a linha "Projeção do mês" em cada card."""
    ci, cc, cr = cheios if cheios else (None, None, None)
    var = _v(at_j,at_a)
    nota=(f'<p class="kc-note"><b>Time ativo:</b> {nfmt(at_a)} consultores trabalhando em {MES_ATUAL_NOME} '
          f'(contra {nfmt(at_j)} em {MES_ANT_NOME}, {var}). '
          f'Não entram desligados, afastados nem quem está de férias.</p>')
    if cheios:
        nota = nota_projecao() + nota
    cards = _kcard('Indicações','#2b6cb0',indic_j,indic_a,N_I,FA_I,ci)
    cards += _kcard('Contas abertas','#1a7f4b',contas_j,contas_a,N_C,FA_C,cc)
    if TEM_CRED:
        cards += _kcard('Credenciamento','#c0392b',cred_j,cred_a,N_R,FA_R,cr)
    cards += _kcard_prod(contas_j,contas_a,cred_j,cred_a,at_j,at_a)
    ncards = 4 if TEM_CRED else 3
    return (f'<div class="kgrid{ncards}">{cards}</div>' + nota)

# ----------------------------------------------------------------------------
# Histórico do ano — gráfico de linha mês a mês (janeiro até o mês corrente)
# ----------------------------------------------------------------------------
HISTORICO_CAMPOS = [('contas','Contas abertas','#1a7f4b')]
if TEM_CRED:
    HISTORICO_CAMPOS.append(('cred','Credenciamento','#c0392b'))

_HG_W, _HG_H = 880, 250
_HG_PAD_X = 40
_HG_Y_TOP, _HG_Y_BASE = 60, 190
_HG_ID = itertools.count()

def _curva_suave(pontos, tensao=1/6):
    """Segmentos de Bézier cúbica (Catmull-Rom) que passam exatamente por
    `pontos`, arredondando as quinas. Devolve só os comandos "C ..." — quem
    chama prefixa o "M" inicial (a linha e a área reaproveitam os mesmos
    segmentos, cada uma com seu próprio ponto de partida)."""
    if len(pontos) < 2:
        return []
    pts = [pontos[0]] + list(pontos) + [pontos[-1]]
    segs = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[i+1], pts[i+2]
        c1x, c1y = p1[0] + (p2[0]-p0[0])*tensao, p1[1] + (p2[1]-p0[1])*tensao
        c2x, c2y = p2[0] - (p3[0]-p1[0])*tensao, p2[1] - (p3[1]-p1[1])*tensao
        segs.append(f'C{c1x:.1f},{c1y:.1f} {c2x:.1f},{c2y:.1f} {p2[0]:.1f},{p2[1]:.1f}')
    return segs

def _grafico_linha(titulo_g, cor, serie):
    """serie: lista [(mes, valor), ...] ordenada de janeiro até o mês corrente."""
    n = len(serie)
    valores = [v for _, v in serie]
    maxv = max(valores) if valores and max(valores) > 0 else 1
    plot_h = _HG_Y_BASE - _HG_Y_TOP
    step = (_HG_W - 2*_HG_PAD_X) / (n - 1) if n > 1 else 0

    def xy(i, v):
        x = _HG_PAD_X + i*step
        y = _HG_Y_BASE - (v/maxv)*plot_h
        return x, y

    pontos = [xy(i, v) for i, (_, v) in enumerate(serie)]
    grad_id = f'hgGrad{next(_HG_ID)}'
    grid = ''.join(
        f'<line x1="{_HG_PAD_X}" y1="{_HG_Y_BASE-frac*plot_h:.1f}" x2="{_HG_W-_HG_PAD_X}" y2="{_HG_Y_BASE-frac*plot_h:.1f}" class="hg-grid"/>'
        for frac in (0, 0.5, 1.0))
    segs = ' '.join(_curva_suave(pontos))
    linha_path = f'M{pontos[0][0]:.1f},{pontos[0][1]:.1f} {segs}'
    area_path = (f'M{pontos[0][0]:.1f},{_HG_Y_BASE} L{pontos[0][0]:.1f},{pontos[0][1]:.1f} {segs}'
                 f' L{pontos[-1][0]:.1f},{_HG_Y_BASE} Z')
    marcas = []
    ultimo = len(pontos) - 1
    for i, ((mes, v), (x, y)) in enumerate(zip(serie, pontos)):
        pct_svg = ''
        if i > 0:
            prev = serie[i-1][1]
            if prev == 0:
                if v > 0:
                    pct_svg = f'<text x="{x:.1f}" y="{y-30:.1f}" class="hg-pct green" text-anchor="middle">novo</text>'
            else:
                pct = (v/prev - 1) * 100
                cls = 'green' if pct > 0.5 else ('red' if pct < -0.5 else 'gray')
                pct_svg = f'<text x="{x:.1f}" y="{y-30:.1f}" class="hg-pct {cls}" text-anchor="middle">{pct:+.0f}%</text>'
        halo = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="{cor}" opacity="0.14"/>' if i == ultimo else ''
        raio = '5.5' if i == ultimo else '4.5'
        marcas.append(
            f'{halo}'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{raio}" fill="{cor}" stroke="#fff" stroke-width="2"/>'
            f'<text x="{x:.1f}" y="{y-14:.1f}" class="hg-val" text-anchor="middle">{nfmt(v)}</text>'
            f'{pct_svg}'
            f'<text x="{x:.1f}" y="{_HG_Y_BASE+22:.1f}" class="hg-mes" text-anchor="middle">{MES_PT[mes].capitalize()}</text>')
    svg = (f'<svg viewBox="0 0 {_HG_W} {_HG_H}" class="hist-svg">'
           f'<defs><linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0%" stop-color="{cor}" stop-opacity="0.22"/>'
           f'<stop offset="100%" stop-color="{cor}" stop-opacity="0.02"/></linearGradient></defs>'
           f'{grid}'
           f'<path d="{area_path}" fill="url(#{grad_id})" stroke="none"/>'
           f'<path d="{linha_path}" fill="none" stroke="{cor}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" class="hg-line"/>'
           f'{"".join(marcas)}'
           f'</svg>')
    return f'<div class="hist-chart"><div class="hist-title" style="color:{cor}">{titulo_g}</div>{svg}</div>'

def _primeiro_mes_real(dados, campo):
    """Primeiro mês com volume real para uma métrica.

    Compara cada mês com 15% da média dos últimos 3 meses do campo dado.
    Contas abertas (FVE) costuma ter meses residuais; credenciamento (Produção)
    geralmente cobre o ano inteiro e o corte fica em janeiro."""
    if len(dados) <= 2:
        return dados[0]['mes'] if dados else 1
    ultimos = dados[-3:]
    media = sum(d[campo] for d in ultimos) / len(ultimos)
    if media <= 0:
        return dados[0]['mes']
    for d in dados:
        if d[campo] >= media * 0.15:
            return d['mes']
    return dados[0]['mes']

def bloco_historico(dados):
    """dados: lista de dicts {mes, contas, cred} de historico_mensal()."""
    partes, notas = [], []
    for k, t, c in HISTORICO_CAMPOS:
        inicio = _primeiro_mes_real(dados, k)
        dados_k = [d for d in dados if d['mes'] >= inicio]
        partes.append(_grafico_linha(t, c, [(d['mes'], d[k]) for d in dados_k]))
        if inicio > 1:
            nome_ini = MES_PT[inicio].capitalize()
            notas.append(
                f'<b>{t}:</b> início em {nome_ini} — meses anteriores têm volume '
                f'residual porque a fonte de dados não cobre o ano inteiro.')
    graficos = ''.join(partes)
    nota_html = ''
    if notas:
        nota_html = '<p class="kc-note">' + ' '.join(notas) + '</p>'
    return (f'<div class="sec"><h2>Histórico do ano</h2>'
            f'<p class="sh">Sempre os primeiros dias úteis de cada mês na mesma quantidade de {MES_ATUAL_NOME} até o corte — mês fechado não é comparado com mês em andamento</p>'
            f'<div class="hist-stack">{graficos}</div>{nota_html}</div>')

def celula_proj(cheio_ant, atual, n_du):
    """Célula "Proj. mês": badge da projeção contra o mês anterior fechado + o número projetado."""
    proj = projeta_mes(atual, n_du)
    return (f'<td class="proj" title="Projeção {nfmt(proj)} x {nfmt(cheio_ant)} em {MES_ANT_NOME} fechado">'
            f'{badge(cheio_ant, proj)}<span class="pj-n">{nfmt(proj)} x {nfmt(cheio_ant)}</span></td>')

def linha_tabela(nome, ij, ia, cj, ca, rj, ra, atv, tot=False, cheios=(0, 0, 0)):
    """cheios: (indicações, contas, credenciamento) do mês anterior fechado da linha."""
    # TEMPORÁRIO (out-nov/2026): indicador de mudança de equipe — remover em dez/2026
    marca = (' <span class="tag-mud">nova equipe</span>'
             if C.norm(nome) in _MUDANCA_EQUIPE else '')
    fi, fc, fr = cheios
    prod_c = dfmt(ca/atv) if atv else '&mdash;'
    cls = ' class="tot"' if tot else ''
    html = (f'<tr{cls}><td class="nm">{nome}{marca}</td><td class="atv">{nfmt(atv)}</td>'
            f'<td class="sep">{nfmt(ij)}</td><td>{nfmt(ia)}</td><td>{badge(ij,ia)}</td>{celula_proj(fi,ia,N_I)}'
            f'<td class="sep">{nfmt(cj)}</td><td>{nfmt(ca)}</td><td>{badge(cj,ca)}</td>{celula_proj(fc,ca,N_C)}<td class="prod">{prod_c}</td>')
    if TEM_CRED:
        prod_r = dfmt(ra/atv) if atv else '&mdash;'
        html += (f'<td class="sep">{nfmt(rj)}</td><td>{nfmt(ra)}</td><td>{badge(rj,ra)}</td>{celula_proj(fr,ra,N_R)}<td class="prod">{prod_r}</td>')
    return html + '</tr>'

def tabela(rows, primeira_col, total_row):
    cap_ant = MES_ANT_NOME.capitalize()
    cap_atu = MES_ATUAL_NOME.capitalize()
    row1 = (f'<tr class="th-grp">'
            f'<th rowspan="2" class="th-nome">{primeira_col}</th>'
            f'<th rowspan="2" class="th-atv">Atuando</th>'
            f'<th colspan="4" class="grp grp-ind">Indicações</th>'
            f'<th colspan="5" class="grp grp-ca">Contas abertas</th>')
    if TEM_CRED:
        row1 += f'<th colspan="5" class="grp grp-cr">Credenciamento</th>'
    row1 += '</tr>'
    row2 = (f'<tr class="th-sub">'
            f'<th class="grp-ind">{cap_ant}</th><th class="grp-ind">{cap_atu}</th><th class="grp-ind">Var. ritmo</th>'
            f'<th class="grp-ind projh">Proj. mês</th>'
            f'<th class="grp-ca gsep">{cap_ant}</th><th class="grp-ca">{cap_atu}</th><th class="grp-ca">Var. ritmo</th>'
            f'<th class="grp-ca projh">Proj. mês</th>'
            f'<th class="grp-ca prodh">Produtividade</th>')
    if TEM_CRED:
        row2 += (f'<th class="grp-cr gsep">{cap_ant}</th><th class="grp-cr">{cap_atu}</th><th class="grp-cr">Var. ritmo</th>'
                 f'<th class="grp-cr projh">Proj. mês</th>'
                 f'<th class="grp-cr prodh">Produtividade</th>')
    row2 += '</tr>'
    head = f'<table><thead>{row1}{row2}</thead><tbody>'
    return head + ''.join(rows) + total_row + '</tbody></table>' + nota_projecao()

BAND_META = [('Verde','Alta performance','SEGURA O TOPO','#1a7f4b','Entregam resultado todo mês'),
             ('Amarelo','Quase sempre entregam','OSCILA','#d99404','Batem o gatilho em 2 dos 3 meses'),
             ('Vermelho','Baixa performance','PUXA PARA BAIXO','#c0392b','Bateram só 1 dos 3 meses'),
             ('Plano de Ação','Em plano de ação','AÇÃO IMEDIATA','#6b7280','Não bateram nenhum dos 3 meses')]

def bands_block(faixas_df):
    out=[]
    for classif,titulo_b,tag,cor,desc in BAND_META:
        r=faixas_df.loc[classif]
        metrics = (f'<div class="bm"><div class="bm-l">Contas abertas</div>'
                   f'<div class="bm-v">{nfmt(r["ca_j"])} <span class="arw">&rarr;</span> {nfmt(r["ca_a"])} {badge(r["ca_j"],r["ca_a"])}</div></div>')
        if TEM_CRED:
            metrics += (f'<div class="bm"><div class="bm-l">Credenciamento</div>'
                        f'<div class="bm-v">{nfmt(r["cr_j"])} <span class="arw">&rarr;</span> {nfmt(r["cr_a"])} {badge(r["cr_j"],r["cr_a"])}</div></div>')
        out.append(
            f'<div class="band" style="border-left-color:{cor}"><div class="band-left">'
            f'<div class="band-n" style="color:{cor}">{titulo_b}<span class="tag" style="background:{cor}">{tag}</span></div>'
            f'<div class="band-sub">{desc} · {int(r["n"])} consultores</div></div>'
            f'<div class="band-metrics">{metrics}</div></div>')
    return ''.join(out)

def ritmo_bar(titulo_g, media_jul, nec_ago, ritmo_ago):
    vals=[media_jul,nec_ago,ritmo_ago,1]
    maxv=max(vals)*1.12
    cor = 'green' if ritmo_ago>=nec_ago else 'red'
    def bar(lbl,val,c):
        return (f'<div class="bar-line"><div class="bar-lbl">{lbl}</div>'
                f'<div class="bar-track"><div class="bar-fill {c}" style="width:{val/maxv*100:.1f}%"></div>'
                f'<span class="bar-val">{dfmt(val)}</span></div></div>')
    return ('<div class="rc"><div class="rc-t">'+titulo_g+'</div>'
        + bar(f'Média de {MES_ANT_NOME} por dia útil',media_jul,'gray')
        + bar(f'Necessário em {MES_ATUAL_NOME} por dia útil',nec_ago,'amber')
        + bar(f'Ritmo atual de {MES_ATUAL_NOME}',ritmo_ago,cor)
        + '</div>')

def ritmo_block(jt_indic,jt_contas,jt_cred, aw_indic,aw_contas,aw_cred):
    howto=(f'<div class="howto"><b>Como ler os gráficos:</b> a <b>barra cinza</b> é a média que {MES_ANT_NOME} '
        f'fez por dia útil. A <b>barra laranja</b> é quanto {MES_ATUAL_NOME} precisa fazer por dia para igualar '
        f'o total de {MES_ANT_NOME}. '
        + (f'Ela é maior porque {MES_ATUAL_NOME} tem menos dias úteis ({DU_ATUAL} contra {DU_ANT}). ' if DU_ATUAL < DU_ANT else
           f'Ela é menor porque {MES_ATUAL_NOME} tem mais dias úteis ({DU_ATUAL} contra {DU_ANT}). ' if DU_ATUAL > DU_ANT else
           f'Ela é igual à cinza porque os dois meses têm {DU_ATUAL} dias úteis. ') +
        f''
        f'A <b>barra colorida</b> é o ritmo real de {MES_ATUAL_NOME}: <b>verde</b> quando já passou do necessário, '
        f'<b>vermelha</b> quando ainda está abaixo.</div>')
    ncols = 3 if TEM_CRED else 2
    grid = f'<div class="rgrid{"" if ncols==3 else "2"}">'
    grid += ritmo_bar('Indicações por dia útil', jt_indic/DU_ANT, jt_indic/DU_ATUAL, aw_indic/N_I)
    grid += ritmo_bar('Contas abertas por dia útil', jt_contas/DU_ANT, jt_contas/DU_ATUAL, aw_contas/N_C)
    if TEM_CRED:
        grid += ritmo_bar('Credenciamento por dia útil', jt_cred/DU_ANT, jt_cred/DU_ATUAL, aw_cred/N_R)
    grid += '</div>'
    return howto+grid

# ----------------------------------------------------------------------------
# Projeção de fechamento (mês anterior fechado × projeção do mês corrente no ritmo atual)
# ----------------------------------------------------------------------------
def _projeta(jul_cheio, aw, n_du_janela):
    """Projeção linear simples (fallback para abas de coordenação)."""
    pace = aw/n_du_janela if n_du_janela else 0
    proj = round(pace*DU_ATUAL)
    faltam = DU_ATUAL - n_du_janela
    return pace, proj, faltam

def _frase_falta(nome, jul_cheio, pace, faltam):
    """Quanto falta para igualar o mês anterior fechado e quanto isso dá por dia útil restante."""
    if jul_cheio<=0 or faltam<=0:
        return ''
    acum = round(pace*(DU_ATUAL-faltam))
    falta = jul_cheio - acum
    if falta<=0:
        return f" {MES_ATUAL_NOME.capitalize()} já passou {MES_ANT_NOME} fechado em {nfmt(-falta)} {nome}."
    nec = falta/faltam
    sobe = f", {pfmt((nec/pace-1)*100)} sobre o ritmo atual" if pace>0 else ''
    return (f" Para igualar {MES_ANT_NOME} faltam <b>{nfmt(falta)}</b> {nome}: "
            f"<b>{dfmt(nec)} por dia útil</b> nos {faltam} dias úteis restantes{sobe}.")

def _frase_proj(nome, jul_cheio, pace, proj, faltam):
    if jul_cheio>0:
        v=(proj/jul_cheio-1)*100
        rel = (f"cerca de {abs(v):.0f}% acima de {MES_ANT_NOME}" if v>=3 else
               f"cerca de {abs(v):.0f}% abaixo de {MES_ANT_NOME}" if v<=-3 else f"praticamente em linha com {MES_ANT_NOME}")
    else:
        rel=f"sem base de {MES_ANT_NOME} para comparar"
    return (f"{MES_ANT_NOME.capitalize()} fechou com {nfmt(jul_cheio)} {nome}. No ritmo atual de {dfmt(pace)} por dia útil, "
            f"{MES_ATUAL_NOME} caminha para <b>cerca de {nfmt(proj)}</b>, {rel}. "
            f"{'Faltam '+str(faltam)+' dias úteis para o fechamento.' if faltam>0 else 'O mês já está praticamente fechado.'}"
            f"{_frase_falta(nome, jul_cheio, pace, faltam)}")

def _projecao_modelo_block(jt_c, jt_r, coord=None):
    """Projeção usando modelo híbrido. coord=None -> empresa; coord=nome -> coordenador."""
    if coord:
        pc = _FORECAST.get('por_coordenador', {}).get(coord)
        if not pc:
            return None
        fc = pc['forecast_contas']
        fr_data = pc.get('forecast_cred')
    else:
        fc = _FORECAST['forecast_contas']
        fr_data = _FORECAST.get('forecast_cred')
    mape_c = _FORECAST['mape_contas']
    def card(nome, jul_cheio, fc_data):
        proj = round(fc_data['forecast_hibrido'])
        acum = int(fc_data['acumulado'])
        du_i = fc_data['du_idx']; du_t = fc_data['du_total']
        faltam = du_t - du_i
        bd = badge(jul_cheio, proj)
        p25 = round(fc_data['forecast_p25']); p75 = round(fc_data['forecast_p75'])
        if jul_cheio > 0:
            v = (proj / jul_cheio - 1) * 100
            rel = (f"cerca de {abs(v):.0f}% acima de {MES_ANT_NOME}" if v >= 3 else
                   f"cerca de {abs(v):.0f}% abaixo de {MES_ANT_NOME}" if v <= -3 else f"praticamente em linha com {MES_ANT_NOME}")
        else:
            rel = f"sem base de {MES_ANT_NOME}"
        desc = (f"Acumulado real: {nfmt(acum)} em {du_i} de {du_t} dias úteis. "
                f"Projeção: <b>{nfmt(proj)}</b>, {rel}. "
                f"Intervalo: {nfmt(p25)} a {nfmt(p75)}."
                + (f" Faltam {faltam} dias úteis." if faltam > 0 else ""))
        return (f'<div class="projcard"><div class="proj-t">{nome}</div>'
                f'<div class="proj-cmp"><div class="proj-col"><span class="proj-lbl">{MES_ANT_NOME.capitalize()} fechado</span>'
                f'<span class="proj-num">{nfmt(jul_cheio)}</span></div>'
                f'<span class="proj-arw">&rarr;</span>'
                f'<div class="proj-col"><span class="proj-lbl">Projeção {MES_ATUAL_NOME}</span>'
                f'<span class="proj-num big">{nfmt(proj)}</span></div>'
                f'<div class="proj-bd">{bd}</div></div>'
                f'<div class="proj-desc">{desc}</div></div>')
    cards_html = card('Contas abertas', jt_c, fc)
    nota_parts = [f'Erro médio: {mape_c:.1f}% contas']
    if TEM_CRED and fr_data and fr_data.get('acumulado', 0) > 0:
        mape_r = _FORECAST['mape_cred']
        cards_html += card('Credenciamento', jt_r, fr_data)
        nota_parts.append(f'{mape_r:.1f}% credenciamento')
    if coord:
        subtit = f'Proporcional ao modelo da empresa, {titulo(coord)}'
        nota = (f'<p class="kc-note" style="margin-top:14px">'
                f'Projeção proporcional ao modelo híbrido da empresa (5 componentes calibrados por backtesting). '
                f'{", ".join(nota_parts).capitalize()}.</p>')
    else:
        subtit = 'Modelo estatístico calibrado por backtesting, empresa inteira'
        nota = (f'<p class="kc-note" style="margin-top:14px">'
                f'<b>Modelo híbrido</b> combina 5 componentes (run rate, curva histórica, produção restante, '
                f'meses semelhantes, tendência recente) com pesos calibrados por backtesting de janeiro a {MES_ANT_NOME}. '
                f'{", ".join(nota_parts).capitalize()}.</p>')
    return (f'<div class="sec"><h2>Projeção de fechamento de {MES_ATUAL_NOME}</h2>'
            f'<p class="sh">{subtit}</p>'
            f'<div class="projgrid">{cards_html}</div>{nota}</div>')

def projecao_block(jt_c, jt_r, aw_c, aw_r, usar_modelo=False, coord=None):
    """Se usar_modelo=True e forecast disponível, usa o modelo híbrido. Senão, linear."""
    if usar_modelo and _FORECAST:
        result = _projecao_modelo_block(jt_c, jt_r, coord=coord)
        if result is not None:
            return result
    pc,prc,fc=_projeta(jt_c,aw_c,N_C)
    def card(nome, jul_cheio, pace, proj, faltam):
        bd=badge(jul_cheio,proj)
        return (f'<div class="projcard"><div class="proj-t">{nome}</div>'
                f'<div class="proj-cmp"><div class="proj-col"><span class="proj-lbl">{MES_ANT_NOME.capitalize()} fechado</span>'
                f'<span class="proj-num">{nfmt(jul_cheio)}</span></div>'
                f'<span class="proj-arw">&rarr;</span>'
                f'<div class="proj-col"><span class="proj-lbl">Projeção {MES_ATUAL_NOME}</span>'
                f'<span class="proj-num big">{nfmt(proj)}</span></div>'
                f'<div class="proj-bd">{bd}</div></div>'
                f'<div class="proj-desc">{_frase_proj(nome.lower(),jul_cheio,pace,proj,faltam)}</div></div>')
    cards_html = card('Contas abertas',jt_c,pc,prc,fc)
    if TEM_CRED:
        pr,prr,fr=_projeta(jt_r,aw_r,N_R)
        cards_html += card('Credenciamento',jt_r,pr,prr,fr)
    return (f'<div class="sec"><h2>Projeção de fechamento de {MES_ATUAL_NOME}</h2>'
            f'<p class="sh">Média por dia útil &times; {DU_ATUAL} dias úteis de {MES_ATUAL_NOME}, contra {MES_ANT_NOME} fechado</p>'
            f'<div class="projgrid">{cards_html}</div>'
            f'<p class="kc-note" style="margin-top:14px">{frase_margem()}</p></div>')

# ----------------------------------------------------------------------------
# Montagem de uma aba de coordenador
# ----------------------------------------------------------------------------
def supervisores_do_coord(coord):
    keys=set()
    all_series = [INDIC_A,INDIC_J,CONTAS_A,CONTAS_J]
    if TEM_CRED: all_series += [CRED_A,CRED_J]
    for serie in all_series:
        if coord in serie.index.get_level_values(0):
            keys.update(serie.xs(coord,level=0).index)
    if coord in AT_ATUAL.index.get_level_values(0):
        keys.update(AT_ATUAL.xs(coord,level=0).index)
    return sorted(keys)

def alerta_consultores_perdidos(coord):
    """HTML do alerta de consultores que produziram no mês anterior mas saíram."""
    cp = C.consultores_perdidos(JA_C, FJ_C)
    if cp.empty:
        return ''
    cp_coord = cp[cp['Nome_Coordenador'].map(C.norm) == C.norm(coord)]
    if cp_coord.empty:
        return ''
    grupos = {}
    for _, r in cp_coord.iterrows():
        sup = r['Nome_Supervisor']
        if sup not in grupos:
            grupos[sup] = []
        grupos[sup].append(r)
    ncols = 5 if TEM_CRED else 4
    parts = []
    for sup, lista in grupos.items():
        itens_html = []
        for c in lista:
            nome_c = titulo(c['NomeUsuario'])
            motivo = c['motivo']
            ic = int(c['indic_ant'])
            ca = int(c['contas_ant'])
            cells = (f'<tr><td class="nm">{nome_c}</td><td>{motivo}</td>'
                     f'<td style="text-align:center">{ic}</td>'
                     f'<td style="text-align:center">{ca}</td>')
            if TEM_CRED:
                cr = int(c['cred_ant'])
                cells += f'<td style="text-align:center">{cr}</td>'
            itens_html.append(cells + '</tr>')
        parts.append(
            f'<tr class="sub-header"><td colspan="{ncols}"><b>Supervisão {titulo(sup)}</b></td></tr>'
            + ''.join(itens_html))
    linhas_html = ''.join(parts)
    n = len(cp_coord)
    plural = 'consultor' if n == 1 else 'consultores'
    verbo = 'produziu' if n == 1 else 'produziram'
    th_cred = f'<th>Credenciamento<br>{MES_ANT_NOME}</th>' if TEM_CRED else ''
    return (f'<div class="sec alert-mov">'
        f'<h2>⚠ Movimentação de equipe <span class="cap-r">Consultores que saíram do time ativo</span></h2>'
        f'<p class="sh">{n} {plural} que {verbo} no mês anterior ({MES_ANT_NOME.capitalize()}) '
        f'{"não está" if n == 1 else "não estão"} mais {"ativo" if n == 1 else "ativos"} neste mês. '
        f'Isso pode explicar variações nos números por supervisão.</p>'
        f'<table><thead><tr>'
        f'<th style="text-align:left">Consultor</th><th>Motivo</th>'
        f'<th>Indicações<br>{MES_ANT_NOME}</th><th>Contas abertas<br>{MES_ANT_NOME}</th>'
        f'{th_cred}'
        f'</tr></thead><tbody>'
        f'{linhas_html}'
        f'</tbody></table></div>')

def aba_coord(coord, idx):
    sups=supervisores_do_coord(coord)
    dados=[]
    for sup in sups:
        # Produção pessoal do próprio coordenador (bucket 'Coordenação', ver
        # comparativo_core.bucket) — já soma nos totais do topo da aba; como
        # linha na tabela "Resultado por Supervisão" só confunde (não é uma
        # supervisão de verdade), por isso fica fora daqui.
        if sup == 'Coordenação': continue
        ij=s(INDIC_J,coord,sup); ia=s(INDIC_A,coord,sup)
        cj=s(CONTAS_J,coord,sup); ca=s(CONTAS_A,coord,sup)
        rj=s(CRED_J,coord,sup); ra=s(CRED_A,coord,sup)
        atv=atuando_coord(AT_ATUAL,coord,sup)
        if ij==0 and ia==0 and cj==0 and ca==0 and rj==0 and ra==0 and atv==0: continue
        dados.append({'nome':sup,'ij':ij,'ia':ia,'cj':cj,'ca':ca,'rj':rj,'ra':ra,'atv':atv})
    visiveis, ocultas = filtra_supervisoes(dados)
    rows=[]
    def cheios_sup(sup):
        return (s(INDIC_CHEIO,coord,sup), s(CONTAS_CHEIO,coord,sup), s(CRED_CHEIO,coord,sup))
    for d in visiveis:
        rows.append((var_num(d['cj'],d['ca']) if d['cj'] else 999,
                     linha_tabela(titulo(d['nome']),d['ij'],d['ia'],d['cj'],d['ca'],d['rj'],d['ra'],d['atv'],
                                  cheios=cheios_sup(d['nome']))))
    rows.sort(key=lambda t:(t[0] if t[0] is not None else 999))
    rows_html=[r for _,r in rows]
    ij=s(INDIC_J,coord); ia=s(INDIC_A,coord)
    cj=s(CONTAS_J,coord); ca=s(CONTAS_A,coord); rj=s(CRED_J,coord); ra=s(CRED_A,coord)
    atv=atuando_coord(AT_ATUAL,coord)
    at_j=atuando_coord(AT_ANT,coord)
    if ocultas:
        nomes_vis=[d['nome'] for d in visiveis]
        m_fve=(C.FVE['coord']==coord)&(C.FVE['superv'].isin(nomes_vis))
        ij_d=C.FVE[m_fve&(C.FVE['dt_indic']>=JA_I)&(C.FVE['dt_indic']<=FJ_I)]['cnpj'].nunique()
        ia_d=C.FVE[m_fve&(C.FVE['dt_indic']>=IA_I)&(C.FVE['dt_indic']<=FA_I)]['cnpj'].nunique()
        cj_d=C.FVE[m_fve&C.FVE['conta_aberta']&(C.FVE['dt_atu']>=JA_C)&(C.FVE['dt_atu']<=FJ_C)]['cnpj'].nunique()
        ca_d=C.FVE[m_fve&C.FVE['conta_aberta']&(C.FVE['dt_atu']>=IA_C)&(C.FVE['dt_atu']<=FA_C)]['cnpj'].nunique()
        rj_d=ra_d=0
        if TEM_CRED:
            m_base_p=(C.PROD['coord']==coord)&(C.PROD['superv'].isin(nomes_vis))
            m_cred=m_base_p&(C.PROD['Produto']=='CREDENCIAMENTO')&(C.PROD['Status'].isin(C.STATUS_PROD))
            rj_d=C.PROD[m_cred&(C.PROD['DataCredenciamento']>=JA_R)&(C.PROD['DataCredenciamento']<=FJ_R)]['cnpj'].nunique()
            ra_d=C.PROD[m_cred&(C.PROD['DataCredenciamento']>=IA_R)&(C.PROD['DataCredenciamento']<=FA_R)]['cnpj'].nunique()
        rotulo_tot='Total das supervisões ativas'
        cheios_tot=tuple(sum(cheios_sup(n)[k] for n in nomes_vis) for k in range(3))
    else:
        ij_d,ia_d,cj_d,ca_d,rj_d,ra_d=ij,ia,cj,ca,rj,ra
        rotulo_tot=f'Total {titulo(coord)}'
        cheios_tot=(s(INDIC_CHEIO,coord), s(CONTAS_CHEIO,coord), s(CRED_CHEIO,coord))
    tot=linha_tabela(rotulo_tot,ij_d,ia_d,cj_d,ca_d,rj_d,ra_d,atv,tot=True,cheios=cheios_tot)
    aviso=aviso_ocultas(ocultas,cj_d,ca_d,cj,ca)
    jt_i=full_coord_indic(coord,C.MES_ANT); jt_c=full_coord_contas(coord,C.MES_ANT)
    jt_r=full_coord_cred(coord,C.MES_ANT) if TEM_CRED else 0
    fa=C.faixas(CLASSIF,coord)
    manch=leitura(coord,ij,ia,cj,ca,rj,ra)
    sups_vis=[d['nome'] for d in visiveis]
    pontos=pontos_atencao(coord,sups_vis,ij,ia,cj,ca,rj,ra,fa)
    pill_du = f'Indicações até {FA_I.strftime("%d/%m")} · Contas até {FA_C.strftime("%d/%m")}'
    if TEM_CRED: pill_du += f' · Credenciamento até {FA_R.strftime("%d/%m")}'
    tab_desc = f'indicações, contas abertas{" e credenciamento" if TEM_CRED else ""} de {MES_ANT_NOME} para {MES_ATUAL_NOME}'
    html=(f'<div class="tabc" id="tab{idx}" style="display:none"><div class="head"><h1>{titulo(coord)} · Presencial</h1>'
        f'<p class="p"><span class="pill">{MES_ATUAL_NOME.capitalize()} e {MES_ANT_NOME.capitalize()} · {ANO}</span>'
        f'<span class="pill du">{pill_du}</span>'
        f'</p></div>'
        f'<div class="manch"><span class="manch-k">Leitura do mês</span>{manch}</div>'
        f'<div class="sec"><h2>O mês em números</h2><p class="sh">Comparação da mesma quantidade de dias úteis em cada mês, lado a lado</p>'
        f'{kpi_block(ij,ia,cj,ca,rj,ra,at_j,atv,cheios=(jt_i,jt_c,jt_r))}</div>'
        f'{bloco_historico(C.historico_mensal(ANO, C.MES_ATUAL, projeto="Presencial", coord=coord))}'
        f'<div class="sec"><h2>Resultado por supervisão <span class="cap-r">Da maior queda ao maior crescimento em contas abertas</span></h2>'
        f'<p class="sh">Cada supervisão ativa da coordenação, {tab_desc}</p>'
        f'{aviso}'
        f'{tabela(rows_html,"Supervisão",tot)}'
        f'<p class="kc-note">{NOTA_DETALHAMENTO}</p></div>'
        f'{alerta_consultores_perdidos(coord)}'
        f'<div class="sec"><h2>Performance por nível de entrega</h2>'
        f'<p class="sh">Time dividido pela classificação de gatilho dos últimos 3 meses ({GAT_TXT})</p>'
        f'{bands_block(fa)}</div>'
        f'<div class="sec"><h2>Ritmo diário e necessidade de {MES_ATUAL_NOME}</h2>'
        f'{ritmo_block(jt_i,jt_c,jt_r, ia,ca,ra)}</div>'
        f'{projecao_block(jt_c,jt_r,ca,ra)}'
        f'<div class="sec"><h2>Pontos de atenção</h2><p class="sh">Leitura acionável da coordenação</p>{pontos}</div>'
        f'</div>')
    return html

# full month por coord
def _full_coord(series_builder, coord, mes):
    ini=date(ANO,mes,1); fim=date(ANO,mes,calendar.monthrange(ANO,mes)[1])
    ser=series_builder(ini,fim)
    return s(ser,coord)
def full_coord_indic(coord,mes): return _full_coord(serie_indic,coord,mes)
def full_coord_contas(coord,mes): return _full_coord(serie_contas,coord,mes)
def full_coord_cred(coord,mes):  return _full_coord(serie_cred,coord,mes)

# ----------------------------------------------------------------------------
# Narrativa
# ----------------------------------------------------------------------------
def _v(j,a):
    if j==0: return "novo"
    return f"{(a/j-1)*100:+.0f}%"

def leitura(coord,ij,ia,cj,ca,rj,ra):
    partes=[]
    partes.append(f"Indicações {_v(ij,ia)} ({nfmt(ij)}&rarr;{nfmt(ia)}), contas abertas {_v(cj,ca)} ({nfmt(cj)}&rarr;{nfmt(ca)})")
    if TEM_CRED:
        partes[0] += f" e credenciamento {_v(rj,ra)} ({nfmt(rj)}&rarr;{nfmt(ra)})"
    partes[0] += " no comparativo de mesmos dias úteis."
    if TEM_CRED and var_num(rj,ra) is not None and var_num(rj,ra)<0:
        partes.append("O credenciamento é o ponto de atenção do mês.")
    return ' '.join(partes)

def pontos_atencao(coord,sups,ij,ia,cj,ca,rj,ra,fa):
    dados=[]
    for sup in sups:
        if sup=='Coordenação': continue
        scj=s(CONTAS_J,coord,sup); sca=s(CONTAS_A,coord,sup)
        if scj==0 and sca==0: continue
        dados.append((titulo(sup),scj,sca,var_num(scj,sca)))
    subiu=[d for d in dados if d[3] is not None and d[3]>0]
    caiu=[d for d in dados if d[3] is not None and d[3]<0]
    zerados=[d for d in dados if d[2]==0]
    subiu.sort(key=lambda d:-d[3]); caiu.sort(key=lambda d:d[3])
    cards=[]

    cor1='#1a7f4b' if (var_num(cj,ca) or 0)>=0 else '#c0392b'
    txt_abertura = f"Indicações {_v(ij,ia)} ({nfmt(ij)} para {nfmt(ia)}), contas abertas {_v(cj,ca)} ({nfmt(cj)} para {nfmt(ca)})"
    if TEM_CRED:
        txt_abertura += f" e credenciamento {_v(rj,ra)} ({nfmt(rj)} para {nfmt(ra)})"
    cards.append((cor1,'Como a coordenação abriu o mês', txt_abertura + "."))

    if len(subiu)==len(dados) and len(dados)>1:
        cards.append(('#1a7f4b','Crescimento em todas as supervisões',
            f"Todas as {len(dados)} supervisões cresceram em contas abertas na janela. Crescimento distribuído."))
    else:
        if subiu:
            txt="; ".join(f"{d[0]} ({_v(d[1],d[2])}, {nfmt(d[1])}&rarr;{nfmt(d[2])})" for d in subiu[:3])
            cards.append(('#1a7f4b','Quem puxou o crescimento',f"Destaque para {txt}."))

    if caiu:
        txt="; ".join(f"{d[0]} ({_v(d[1],d[2])})" for d in caiu[:3])
        extra=""
        caiu_forte=[d for d in caiu if d[3] is not None and d[3]<-30]
        if caiu_forte:
            extra=f" Queda acima de 30%: {', '.join(d[0] for d in caiu_forte)}."
        cards.append(('#c0392b','Onde ficar de olho',f"Recuo em contas abertas: {txt}. Vale entender o que mudou nessas supervisões.{extra}"))
    elif TEM_CRED and var_num(rj,ra) is not None and var_num(rj,ra)<0:
        cards.append(('#c0392b','O ponto de ação é o credenciamento',f"O credenciamento recuou {_v(rj,ra)} enquanto as contas cresceram; a máquina não está acompanhando a abertura."))
    else:
        cards.append(('#1a7f4b','Mês sem recuos relevantes',"Nenhuma supervisão recuou em contas abertas na janela. Foco em manter o ritmo até o fim do mês."))

    if zerados:
        nomes_z=', '.join(d[0] for d in zerados)
        novo_zero=[d for d in zerados if d[1]>0]
        txt=f"{nomes_z} — nenhuma conta aberta na janela de {MES_ATUAL_NOME}."
        if novo_zero:
            txt+=f" Atenção: {', '.join(d[0] for d in novo_zero)} tinha(m) produção em {MES_ANT_NOME} e zerou(aram)."
        cards.append(('#d99404','Supervisões zeradas em contas abertas',txt))

    if TEM_CRED:
        v_ca=var_num(cj,ca); v_cr=var_num(rj,ra)
        if v_ca is not None and v_cr is not None:
            if v_ca>5 and v_cr<-5:
                cards.append(('#d99404','Contas crescem, credenciamento recua',
                    f"Contas abertas {_v(cj,ca)} mas credenciamento {_v(rj,ra)}. A abertura de contas está acontecendo, mas o credenciamento não acompanha."))
            elif v_cr>5 and v_ca<-5:
                cards.append(('#2b6cb0','Credenciamento cresce, contas recuam',
                    f"Credenciamento {_v(rj,ra)} enquanto contas {_v(cj,ca)}. O pipeline de credenciamento absorve contas de períodos anteriores, mas a abertura nova está fraca."))

    v_ia=var_num(ij,ia); v_ca_n=var_num(cj,ca)
    if v_ia is not None and v_ca_n is not None:
        if v_ia>10 and v_ca_n<-5:
            cards.append(('#d99404','Indicações crescem, contas recuam',
                f"Indicações {_v(ij,ia)} mas contas abertas {_v(cj,ca)}. As indicações estão entrando, mas não convertem em contas abertas na mesma velocidade."))

    verde=int(fa.loc['Verde','n']); pa=int(fa.loc['Plano de Ação','n']); verm=int(fa.loc['Vermelho','n']); amar=int(fa.loc['Amarelo','n'])
    cards.append(('#42506b','Leitura por nível de entrega',
        f"{verde} consultores de alta performance seguram o topo; {amar} oscilam (amarelo); {verm} em baixa performance e {pa} em plano de ação puxam para baixo — é onde o gatilho pede acompanhamento próximo."))

    if ca>0 and len(dados)>=3:
        top_d=max(dados, key=lambda d: d[2])
        share=top_d[2]/ca*100
        if share>40:
            cards.append(('#2b6cb0','Resultado concentrado',
                f"{top_d[0]} responde por {share:.0f}% das contas abertas da coordenação. Se essa supervisão desacelerar, o total cai junto."))

    html='<div class="cards2">'
    for cor,h,p in cards[:6]:
        html+=f'<div class="pa" style="border-left-color:{cor}"><h3>{h}</h3><p>{p}</p></div>'
    return html+'</div>'

# ----------------------------------------------------------------------------
# Aba Visão Geral (Presencial consolidado)
# ----------------------------------------------------------------------------
def aba_visao_geral():
    rows=[]
    for coord in COORDS_PRES:
        ij_c=s(INDIC_J,coord); ia_c=s(INDIC_A,coord)
        cj_c=s(CONTAS_J,coord); ca_c=s(CONTAS_A,coord); rj_c=s(CRED_J,coord); ra_c=s(CRED_A,coord)
        atv=atuando_coord(AT_ATUAL,coord)
        cheios_c=(s(INDIC_CHEIO,coord), s(CONTAS_CHEIO,coord), s(CRED_CHEIO,coord))
        rows.append((var_num(cj_c,ca_c) if cj_c else 999,
                     linha_tabela(titulo(coord),ij_c,ia_c,cj_c,ca_c,rj_c,ra_c,atv,cheios=cheios_c)))
    rows.sort(key=lambda t:(t[0] if t[0] is not None else 999))
    rows_html=[r for _,r in rows]
    pres=lambda ser: sum(s(ser,c) for c in COORDS_PRES)
    ij=C.fve_indic_total(JA_I,FJ_I,proj='Presencial'); ia=C.fve_indic_total(IA_I,FA_I,proj='Presencial')
    cj=C.fve_contas_total(JA_C,FJ_C,proj='Presencial'); ca=C.fve_contas_total(IA_C,FA_C,proj='Presencial')
    rj,ra=pres(CRED_J),pres(CRED_A)
    at_a=sum(atuando_coord(AT_ATUAL,c) for c in COORDS_PRES)
    at_j=sum(atuando_coord(AT_ANT,c) for c in COORDS_PRES)
    # mês anterior fechado na mesma contagem do total (CNPJ único no presencial inteiro)
    cheios_pres=(C.fve_indic_total(INI_ANT,FIM_ANT,proj='Presencial'),
                 C.fve_contas_total(INI_ANT,FIM_ANT,proj='Presencial'),
                 pres(CRED_CHEIO))
    tot=linha_tabela('Total presencial',ij,ia,cj,ca,rj,ra,at_a,tot=True,cheios=cheios_pres)
    fa=C.faixas(CLASSIF[CLASSIF['proj']=='Presencial'])
    jt_i=sum(full_coord_indic(c,C.MES_ANT) for c in COORDS_PRES)
    jt_c=sum(full_coord_contas(c,C.MES_ANT) for c in COORDS_PRES)
    jt_r=sum(full_coord_cred(c,C.MES_ANT) for c in COORDS_PRES) if TEM_CRED else 0
    manch = f"{MES_ATUAL_NOME.capitalize()} vem com indicações {_v(ij,ia)}, contas abertas {_v(cj,ca)}"
    if TEM_CRED:
        manch += f" e credenciamento {_v(rj,ra)}"
    manch += " no comparativo de mesmos dias úteis"
    if TEM_CRED and (var_num(rj,ra) or 0)<0:
        manch += "; o credenciamento é o ponto de atenção."
    else:
        manch += "."
    proj_c = projeta_mes(ca, N_C)
    manch += (f" Na projeção do mês, contas abertas caminham para {nfmt(proj_c)}, "
              f"{_v(cheios_pres[1], proj_c)} contra {MES_ANT_NOME} fechado ({nfmt(cheios_pres[1])}).")
    pontos=pontos_visao(ij,ia,cj,ca,rj,ra,at_j,at_a,fa)
    pill_du = f'Indicações até {FA_I.strftime("%d/%m")} · Contas até {FA_C.strftime("%d/%m")}'
    if TEM_CRED: pill_du += f' · Credenciamento até {FA_R.strftime("%d/%m")}'
    tab_desc = f'indicações, contas abertas{" e credenciamento" if TEM_CRED else ""} de {MES_ANT_NOME} para {MES_ATUAL_NOME}'
    html=(f'<div class="tabc" id="tab0" style="display:block"><div class="head"><h1>Visão geral da empresa · Presencial</h1>'
        f'<p class="p"><span class="pill">{MES_ATUAL_NOME.capitalize()} e {MES_ANT_NOME.capitalize()} · {ANO}</span>'
        f'<span class="pill du">{pill_du}</span> '
        f'Consolidado das cinco coordenações presenciais.</p></div>'
        f'<div class="manch"><span class="manch-k">Leitura do mês</span>{manch}</div>'
        f'<div class="sec"><h2>O mês em números</h2><p class="sh">Mesma quantidade de dias úteis em cada mês, lado a lado</p>'
        f'{kpi_block(ij,ia,cj,ca,rj,ra,at_j,at_a,cheios=cheios_pres)}</div>'
        f'{bloco_historico(C.historico_mensal(ANO, C.MES_ATUAL, projeto="Presencial"))}'
        f'<div class="sec"><h2>Resultado por coordenação <span class="cap-r">Da maior queda ao maior crescimento em contas abertas</span></h2>'
        f'<p class="sh">Cada coordenação presencial, {tab_desc}</p>'
        f'{tabela(rows_html,"Coordenação",tot)}</div>'
        f'<div class="sec"><h2>Performance por nível de entrega</h2>'
        f'<p class="sh">Time presencial dividido pela classificação de gatilho dos últimos 3 meses ({GAT_TXT})</p>'
        f'{bands_block(fa)}</div>'
        f'<div class="sec"><h2>Ritmo diário e necessidade de {MES_ATUAL_NOME}</h2>'
        f'{ritmo_block(jt_i,jt_c,jt_r, ia,ca,ra)}</div>'
        f'{projecao_block(cheios_pres[1],cheios_pres[2],ca,ra)}'
        f'<div class="sec"><h2>Pontos de atenção</h2><p class="sh">Leitura acionável da empresa</p>{pontos}</div>'
        f'</div>')
    return html

def pontos_visao(ij,ia,cj,ca,rj,ra,at_j,at_a,fa):
    cards=[]

    cor1='#1a7f4b' if (var_num(cj,ca) or 0)>=0 else '#c0392b'
    txt_abertura = f"Indicações {_v(ij,ia)} ({nfmt(ij)} para {nfmt(ia)}), contas abertas {_v(cj,ca)} ({nfmt(cj)} para {nfmt(ca)})"
    if TEM_CRED:
        txt_abertura += f" e credenciamento {_v(rj,ra)} ({nfmt(rj)} para {nfmt(ra)})"
    txt_abertura += f", no comparativo de mesmos dias úteis. O time ativo foi de {nfmt(at_j)} para {nfmt(at_a)}."
    cards.append((cor1,'Como a empresa abriu o mês', txt_abertura))

    dd=[]
    for c in COORDS_PRES:
        scj=s(CONTAS_J,c); sca=s(CONTAS_A,c); dd.append((titulo(c),scj,sca,var_num(scj,sca)))
    dd.sort(key=lambda d:-(d[3] or -999))
    cresceram=[d for d in dd if d[3] is not None and d[3]>0]
    cairam=[d for d in dd if d[3] is not None and d[3]<0]

    if len(cresceram)==len(dd) and len(dd)>1:
        cards.append(('#1a7f4b','Todas as coordenações cresceram',
            f"As {len(dd)} coordenações presenciais cresceram em contas abertas. Maior: {dd[0][0]} ({_v(dd[0][1],dd[0][2])}). Menor crescimento: {dd[-1][0]} ({_v(dd[-1][1],dd[-1][2])})."))
    else:
        cards.append(('#1a7f4b','Quem puxou',f"Maior crescimento em contas abertas: {dd[0][0]} ({_v(dd[0][1],dd[0][2])}). Menor: {dd[-1][0]} ({_v(dd[-1][1],dd[-1][2])})."))
        if cairam:
            nomes_c='; '.join(f"{d[0]} ({_v(d[1],d[2])})" for d in cairam)
            cards.append(('#c0392b','Coordenações em recuo',f"Recuaram em contas abertas: {nomes_c}. Verificar nas abas individuais o que está puxando para baixo."))

    if TEM_CRED:
        v_ca=var_num(cj,ca); v_cr=var_num(rj,ra)
        if v_cr is not None and v_cr<0:
            if v_ca is not None and v_ca>0:
                cards.append(('#c0392b','O ponto de ação é o credenciamento',
                    f"As contas abertas crescem ({_v(cj,ca)}) mas o credenciamento recua ({_v(rj,ra)}). A abertura está acontecendo, mas a máquina de credenciamento não acompanha."))
            else:
                cards.append(('#c0392b','Credenciamento em queda',
                    f"O credenciamento recuou {_v(rj,ra)}. Acompanhar se é atraso de processamento ou queda real de volume."))
        elif v_ca is not None and v_ca>=0 and v_cr is not None and v_cr>=0:
            cards.append(('#1a7f4b','Contas e credenciamento alinhados',
                "Contas abertas e credenciamento crescem juntos; foco em sustentar o ritmo diário até o fechamento."))

    v_ia=var_num(ij,ia); v_ca_n=var_num(cj,ca)
    if v_ia is not None and v_ca_n is not None:
        if v_ia>10 and v_ca_n<-5:
            cards.append(('#d99404','Indicações crescem, contas recuam',
                f"Indicações {_v(ij,ia)} mas contas abertas {_v(cj,ca)}. As indicações estão entrando, mas não convertem em contas abertas na mesma velocidade."))

    if at_j>0:
        var_ta=(at_a/at_j-1)*100
        if abs(var_ta)>8:
            cor_eq='#d99404' if var_ta<0 else '#2b6cb0'
            sentido='reduziu' if var_ta<0 else 'cresceu'
            cards.append((cor_eq,f'Time ativo {sentido}',
                f"O time ativo foi de {nfmt(at_j)} para {nfmt(at_a)} consultores ({var_ta:+.0f}%). "
                + ("Uma equipe menor precisa de mais produtividade individual para manter o volume." if var_ta<0
                   else "Mais gente em campo; acompanhar se o volume acompanha proporcionalmente.")))

    verde=int(fa.loc['Verde','n']); pa=int(fa.loc['Plano de Ação','n']); verm=int(fa.loc['Vermelho','n']); amar=int(fa.loc['Amarelo','n'])
    cards.append(('#42506b','Leitura por nível de entrega',
        f"{verde} consultores de alta performance seguram o topo; {amar} oscilam; {verm} em baixa performance e {pa} em plano de ação — foco do gatilho no acompanhamento próximo."))

    if ca>0 and len(dd)>=3:
        top_d=max(dd, key=lambda d: d[2])
        share=top_d[2]/ca*100
        if share>35:
            cards.append(('#2b6cb0','Resultado concentrado',
                f"{top_d[0]} responde por {share:.0f}% de todas as contas abertas presenciais. Resultado dependente de uma coordenação."))

    if TEM_CRED:
        v_ca2=var_num(cj,ca); v_cr2=var_num(rj,ra)
        if (v_ca2 is not None and v_ca2<0) and (v_cr2 is not None and v_cr2<0):
            cards.append(('#c0392b','Dupla queda: contas e credenciamento',
                f"As duas frentes recuaram: contas {_v(cj,ca)} e credenciamento {_v(rj,ra)}. Atenção redobrada ao volume e ao processo."))

    html='<div class="cards2">'
    for cor,h,p in cards[:6]:
        html+=f'<div class="pa" style="border-left-color:{cor}"><h3>{h}</h3><p>{p}</p></div>'
    return html+'</div>'

# ----------------------------------------------------------------------------
# CSS + montagem final
# ----------------------------------------------------------------------------
CSS = """:root{--ink:#1f2733;--mut:#6b7684;--line:#e6e9ef;--bg:#f4f6f9;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1240px;margin:0 auto;padding:20px 20px 60px}
.tabbar{display:flex;gap:8px;flex-wrap:wrap;position:sticky;top:0;background:var(--bg);padding:12px 0;z-index:10;border-bottom:1px solid var(--line);margin-bottom:8px}
.tabbtn{border:1px solid var(--line);background:#fff;color:#42506b;font-weight:700;font-size:14px;padding:9px 18px;border-radius:10px;cursor:pointer}
.tabbtn.active{background:#1f2733;color:#fff;border-color:#1f2733}
.tabc{display:none}
.head h1{font-size:24px;margin:14px 0 6px;letter-spacing:-.4px}
.head .p{color:var(--mut);font-size:14px;line-height:1.55;margin:0}
.pill{display:inline-block;background:#eef2f7;color:#42506b;font-size:12px;font-weight:600;padding:3px 10px;border-radius:20px;margin-right:6px}
.pill.du{background:#fbecea;color:#9a2b1e;font-weight:700}
.manch{background:#1f2733;color:#fff;border-radius:14px;padding:16px 20px;margin:14px 0 4px;font-size:15px;line-height:1.55;font-weight:500}
.manch-k{display:block;font-size:11px;font-weight:800;letter-spacing:1px;text-transform:uppercase;color:#8ea0c4;margin-bottom:6px}
.sec{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px 24px;margin:16px 0;box-shadow:0 1px 2px rgba(20,30,50,.03)}
.sec h2{font-size:18px;margin:0 0 4px;letter-spacing:-.2px}
.sec .sh{color:var(--mut);font-size:13px;margin:0 0 18px}
.kgrid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.kgrid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.kc-note{font-size:12.5px;color:var(--mut);margin:12px 2px 0}
.kc-note b{color:var(--ink)}
.arw{color:#aeb7c4}
.kcard{border:1px solid var(--line);border-top:3px solid #ccc;border-radius:12px;padding:13px 15px;background:#fff;display:flex;flex-direction:column}
.kc-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.kc-t{font-size:12.5px;font-weight:800;text-transform:uppercase;letter-spacing:.4px}
.kc-sub{font-size:11px;color:#9aa4b1;margin:2px 0 10px}
.kc-bars{display:flex;flex-direction:column;gap:6px}
.kc-bar{display:grid;grid-template-columns:52px 1fr auto;align-items:center;gap:8px}
.kc-m{font-size:11px;color:var(--mut);font-weight:600}
.kc-track{background:#eef1f5;border-radius:5px;height:14px;overflow:hidden}
.kc-fill{height:100%;border-radius:5px}
.kc-v{font-size:14px;font-weight:800;letter-spacing:-.3px;min-width:38px;text-align:right}
.kc-ritmo{margin-top:10px;padding-top:9px;border-top:1px solid var(--line);display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;font-size:11.5px;color:var(--mut)}
.kc-rl{font-weight:700;text-transform:uppercase;letter-spacing:.3px;font-size:10px;width:100%;color:#9aa4b1}
.kc-rv{font-size:13px;color:var(--ink)} .kc-rv b{font-size:16px} .kc-rv.mut{color:#9aa4b1} .kc-rv.mut b{color:#6b7684}
.kc-rsep{color:#c4ccd6}
.kp-rows{display:flex;flex-direction:column;gap:14px;flex:1;justify-content:center;padding-bottom:6px}
.kp-bloco{display:flex;flex-direction:column;gap:6px}
.kp-l2{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.3px;color:#9aa4b1;display:flex;align-items:center;gap:6px}
.kp-row{display:grid;grid-template-columns:1fr auto;align-items:center;gap:8px;row-gap:2px}
.kp-l{grid-column:1/-1;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.3px;color:#9aa4b1}
.kp-v{font-size:12.5px;color:var(--ink)} .kp-v b{font-size:19px;font-weight:800;letter-spacing:-.4px}
.kp-v .mut{color:#9aa4b1}
.tag-mud{display:inline-block;background:#ebf4ff;color:#2b6cb0;font-size:9px;font-weight:700;padding:2px 7px;border-radius:10px;margin-left:6px;vertical-align:middle;letter-spacing:.2px;text-transform:uppercase}
.bdg{display:inline-block;font-size:11px;font-weight:700;padding:3px 7px;border-radius:20px;min-width:28px;text-align:center}
.bdg.green{background:#e6f4ec;color:#1a7f4b}.bdg.red{background:#fbecea;color:#c0392b}.bdg.gray{background:#eef1f5;color:#6b7684}.bdg.blue{background:#ebf4ff;color:#2b6cb0}
.rgrid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:18px}
.rgrid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.rc-t{font-weight:700;font-size:14px;text-align:center;margin-bottom:12px}
.bar-line{margin:10px 0} .bar-lbl{font-size:12px;color:var(--mut);margin-bottom:4px}
.bar-track{position:relative;background:#f0f2f6;border-radius:6px;height:26px;display:flex;align-items:center}
.bar-fill{height:100%;border-radius:6px}
.bar-fill.gray{background:#9aa4b1}.bar-fill.amber{background:#d99404}.bar-fill.green{background:#1a7f4b}.bar-fill.red{background:#c0392b}

.bar-val{position:absolute;right:8px;font-size:12.5px;font-weight:700}
.hist-stack{display:flex;flex-direction:column}
.hist-chart{padding:18px 0}
.hist-chart+.hist-chart{border-top:1px solid var(--line)}
.hist-title{font-weight:700;font-size:14px;margin-bottom:2px}
.hist-svg{width:100%;height:auto;display:block;overflow:visible}
.hg-line{filter:drop-shadow(0 3px 4px rgba(20,30,50,.10))}
.hg-grid{stroke:#eef1f5;stroke-width:1}
.hg-val{fill:var(--ink);font-size:12px;font-weight:800}
.hg-pct{font-size:10.5px;font-weight:700}
.hg-pct.green{fill:#1a7f4b}.hg-pct.red{fill:#c0392b}.hg-pct.gray{fill:#9aa4b1}
.hg-mes{fill:var(--mut);font-size:11px;font-weight:600}
.howto{background:#eef2f7;border-radius:10px;padding:12px 16px;font-size:13px;line-height:1.55;margin-bottom:16px;color:#3b4655}
.warn{background:#fdecea;border:1px solid #f3b9b1;border-left:4px solid #c0392b;border-radius:10px;padding:12px 16px;font-size:13px;line-height:1.55;margin:0 0 16px;color:#8e2a1c}
.warn b{color:#c0392b}
.band{display:flex;align-items:center;gap:20px;border:1px solid var(--line);border-left:5px solid;border-radius:12px;padding:16px 22px;margin-bottom:12px;background:#fff}
.band-left{flex:0 0 320px} .band-n{font-weight:800;font-size:16px;display:flex;align-items:center;gap:8px}
.band-sub{font-size:12.5px;color:var(--mut);margin-top:3px}
.tag{color:#fff;font-size:9px;font-weight:700;padding:3px 7px;border-radius:5px;letter-spacing:.4px}
.band-metrics{display:flex;gap:40px;flex:1} .bm-l{font-size:12px;color:var(--mut);font-weight:600;text-transform:uppercase;letter-spacing:.3px;margin-bottom:4px}
.bm-v{font-size:20px;font-weight:800;display:flex;align-items:center;gap:9px;letter-spacing:-.3px}
.cards2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.pa{border:1px solid var(--line);border-left:4px solid;border-radius:12px;padding:14px 16px} .pa h3{margin:0 0 6px;font-size:15px} .pa p{margin:0;font-size:13px;color:#4b5563;line-height:1.55}
table{width:100%;border-collapse:collapse;font-size:12.5px}
thead th{background:#eef1f7;color:#42506b;font-weight:700;text-align:center;padding:7px 5px;font-size:11px;vertical-align:middle;line-height:1.3}
thead th:first-child{text-align:left;border-radius:8px 0 0 8px} thead th:last-child{border-radius:0 8px 8px 0}
.th-grp .th-nome{vertical-align:bottom;border-radius:8px 0 0 8px;padding:8px 7px}
.th-grp .th-atv{vertical-align:bottom;white-space:nowrap;font-size:10px}
.th-grp .grp{font-weight:800;letter-spacing:.3px;text-transform:uppercase;font-size:11.5px}
.th-grp th:last-child{border-radius:0 8px 0 0}
.th-sub th{font-size:10.5px;font-weight:600}
.th-sub th:first-child{text-align:center;border-radius:0}
.th-sub th:last-child{border-radius:0 0 8px 0}
.grp-ind{background:#dbeafe;color:#1e40af}
.grp-ca{background:#dcfce7;color:#166534}
.grp-cr{background:#fee2e2;color:#991b1b}
.th-sub .grp-ind{background:#eff6ff}
.th-sub .grp-ca{background:#f0fdf4}
.th-sub .grp-cr{background:#fef2f2}
.th-sub .prodh{font-style:italic}
.gsep{border-left:2px solid var(--bg)}
td.atv{font-weight:700;color:var(--mut)}
tbody td{text-align:center;padding:8px 5px;border-bottom:1px solid var(--line)}
tbody td.nm{text-align:left;font-weight:600} td.sep{border-left:1px solid var(--line)} td.prod{background:#f2f6fc;font-weight:700}
tr.tot td{border-top:2px solid #cfd6e2;border-bottom:none;font-weight:800;padding-top:14px} tr.tot td.prod{background:#e3ebf5}
.cap-r{font-size:11px;color:var(--mut);float:right;font-weight:600}
.projgrid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.projcard{border:1px solid var(--line);border-radius:14px;padding:18px 20px;background:linear-gradient(180deg,#fff,#f7fafc)}
.proj-t{font-size:13px;color:var(--mut);font-weight:700;text-transform:uppercase;letter-spacing:.4px;margin-bottom:12px}
.proj-cmp{display:flex;align-items:center;gap:16px;margin-bottom:12px}
.proj-col{display:flex;flex-direction:column} .proj-lbl{font-size:11px;color:var(--mut);font-weight:600;text-transform:uppercase;letter-spacing:.3px}
.proj-num{font-size:26px;font-weight:800;letter-spacing:-.5px;color:#42506b} .proj-num.big{font-size:34px;color:var(--ink)}
.proj-arw{font-size:22px;color:#aeb7c4} .proj-bd{margin-left:auto}
.proj-desc{font-size:13px;line-height:1.55;color:#4b5563;border-top:1px solid var(--line);padding-top:12px}
.alert-mov{border-left:4px solid #d99404;border-color:#f5e6c8}
.alert-mov h2{color:#92610e}
.alert-mov .sh{color:#92610e}
.sub-header td{background:#f9f3e8;font-size:12.5px;padding:8px 7px;border-bottom:1px solid #f0e6d4}

.kc-proj{margin-top:8px;padding-top:8px;border-top:1px dashed var(--line);display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:11.5px;color:var(--mut)}
td.proj{background:#fbf7ee;white-space:nowrap}td.proj .pj-n{display:block;font-size:10px;color:var(--mut);margin-top:2px}
.projh{background:#f6eedb!important}"""

JS = """function showTab(n){var t=document.querySelectorAll('.tabc');for(var i=0;i<t.length;i++)t[i].style.display='none';document.getElementById('tab'+n).style.display='block';var b=document.querySelectorAll('.tabbtn');for(var i=0;i<b.length;i++)b[i].classList.remove('active');b[n].classList.add('active');window.scrollTo(0,0);}
"""

def gerar_html(incluir_remoto=True):
    tabs_labels=['Visão geral']+[ABA_NOME.get(c, titulo(c)) for c in COORDS_PRES]
    if incluir_remoto: tabs_labels.append('Remoto')
    tabbar='<div class="tabbar">'+''.join(
        f'<button class="tabbtn{" active" if i==0 else ""}" onclick="showTab({i})">{lbl}</button>'
        for i,lbl in enumerate(tabs_labels))+'</div>'
    conteudo=aba_visao_geral()
    for i,coord in enumerate(COORDS_PRES,start=1):
        conteudo+=aba_coord(coord,i)
    if incluir_remoto:
        conteudo+=aba_remoto(len(COORDS_PRES)+1)
    return (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>Comparativo · {MES_ATUAL_NOME.capitalize()} e {MES_ANT_NOME.capitalize()} {ANO}</title>'
        f'<style>{CSS}</style></head><body><div class="wrap">{tabbar}{conteudo}</div>'
        f'<script>{JS}</script></body></html>')

# aba remoto (Mariana) — projeto separado, agora com FVE
def aba_remoto(idx):
    rem = C.FVE['proj'] == 'Remoto'
    def fve_sup(datecol, ini, fim, extra=None):
        m = rem & (C.FVE[datecol] >= ini) & (C.FVE[datecol] <= fim)
        if extra is not None: m = m & extra
        return C.FVE[m].groupby('superv')['cnpj'].nunique()
    iJ = fve_sup('dt_indic', JA_I, FJ_I)
    iA = fve_sup('dt_indic', IA_I, FA_I)
    cJ = fve_sup('dt_atu', JA_C, FJ_C, C.FVE['conta_aberta'])
    cA = fve_sup('dt_atu', IA_C, FA_C, C.FVE['conta_aberta'])
    if TEM_CRED:
        def cred_sup(ini, fim):
            m = (C.PROD['proj']=='Remoto')&(C.PROD['Produto']=='CREDENCIAMENTO')&(C.PROD['Status'].isin(C.STATUS_PROD))&(C.PROD['DataCredenciamento']>=ini)&(C.PROD['DataCredenciamento']<=fim)
            return C.PROD[m].groupby('superv')['cnpj'].nunique()
        rJ = cred_sup(JA_R, FJ_R)
        rA = cred_sup(IA_R, FA_R)
        rF = cred_sup(INI_ANT, FIM_ANT)
    else:
        rJ = rA = rF = pd.Series(dtype=int)
    # mês anterior fechado, por supervisão (base da projeção)
    iF = fve_sup('dt_indic', INI_ANT, FIM_ANT)
    cF = fve_sup('dt_atu', INI_ANT, FIM_ANT, C.FVE['conta_aberta'])
    def cheios_sup(sup):
        return (int(iF.get(sup,0)), int(cF.get(sup,0)), int(rF.get(sup,0)))
    remA=C.UA[(C.UA['Cargo']=='CONSULTOR')&(C.UA['projeto']=='Remoto')&(C.UA['DataDesligamento'].isna())&C._sem_afastamento(C.UA)]
    atA=remA.groupby('Nome_Supervisor').size()
    ujr=C.UJ[(C.UJ['Cargo']=='CONSULTOR')&(C.UJ['projeto']=='Remoto')]
    ujr=ujr[(ujr['DataAdmissao'].dt.normalize()<=pd.Timestamp(FJ_C)) & (ujr['DataDesligamento'].isna() | (ujr['DataDesligamento'].dt.normalize()>pd.Timestamp(FJ_C))) & C._sem_afastamento(ujr)]
    ATA_J=int(len(ujr))
    all_idx = set(iJ.index)|set(iA.index)|set(cJ.index)|set(cA.index)|set(atA.index)
    if TEM_CRED: all_idx |= set(rJ.index)|set(rA.index)
    sups=sorted(all_idx)
    dados=[]
    for sup in sups:
        ij_v=int(iJ.get(sup,0)); ia_v=int(iA.get(sup,0))
        cj=int(cJ.get(sup,0)); ca=int(cA.get(sup,0))
        rj=int(rJ.get(sup,0)); ra=int(rA.get(sup,0))
        atv=int(atA.get(sup,0))
        if ij_v==0 and ia_v==0 and cj==0 and ca==0 and rj==0 and ra==0 and atv==0: continue
        dados.append({'nome':sup,'ij':ij_v,'ia':ia_v,'cj':cj,'ca':ca,'rj':rj,'ra':ra,'atv':atv})
    visiveis, ocultas = filtra_supervisoes(dados)
    rows=[]
    for d in visiveis:
        nome='Coordenação' if d['nome']=='Coordenação' else titulo(d['nome'])
        rows.append((var_num(d['cj'],d['ca']) if d['cj'] else 999,
                     linha_tabela(nome,d['ij'],d['ia'],d['cj'],d['ca'],d['rj'],d['ra'],d['atv'],
                                  cheios=cheios_sup(d['nome']))))
    rows.sort(key=lambda t:t[0] if t[0] is not None else 999)
    rows_html=[r for _,r in rows]
    IJ=C.fve_indic_total(JA_I,FJ_I,proj='Remoto'); IA=C.fve_indic_total(IA_I,FA_I,proj='Remoto')
    CJ=C.fve_contas_total(JA_C,FJ_C,proj='Remoto'); CA=C.fve_contas_total(IA_C,FA_C,proj='Remoto')
    RJ,RA=int(rJ.sum()),int(rA.sum())
    ATA=int(atA.sum())
    if ocultas:
        nomes_vis=[d['nome'] for d in visiveis]
        m_fve=rem&(C.FVE['superv'].isin(nomes_vis))
        IJ_d=C.FVE[m_fve&(C.FVE['dt_indic']>=JA_I)&(C.FVE['dt_indic']<=FJ_I)]['cnpj'].nunique()
        IA_d=C.FVE[m_fve&(C.FVE['dt_indic']>=IA_I)&(C.FVE['dt_indic']<=FA_I)]['cnpj'].nunique()
        CJ_d=C.FVE[m_fve&C.FVE['conta_aberta']&(C.FVE['dt_atu']>=JA_C)&(C.FVE['dt_atu']<=FJ_C)]['cnpj'].nunique()
        CA_d=C.FVE[m_fve&C.FVE['conta_aberta']&(C.FVE['dt_atu']>=IA_C)&(C.FVE['dt_atu']<=FA_C)]['cnpj'].nunique()
        RJ_d=RA_d=0
        if TEM_CRED:
            m_base_p=(C.PROD['proj']=='Remoto')&(C.PROD['superv'].isin(nomes_vis))
            m_cred_p=m_base_p&(C.PROD['Produto']=='CREDENCIAMENTO')&(C.PROD['Status'].isin(C.STATUS_PROD))
            RJ_d=C.PROD[m_cred_p&(C.PROD['DataCredenciamento']>=JA_R)&(C.PROD['DataCredenciamento']<=FJ_R)]['cnpj'].nunique()
            RA_d=C.PROD[m_cred_p&(C.PROD['DataCredenciamento']>=IA_R)&(C.PROD['DataCredenciamento']<=FA_R)]['cnpj'].nunique()
    ini_ant=date(ANO,C.MES_ANT,1); fim_ant=date(ANO,C.MES_ANT,calendar.monthrange(ANO,C.MES_ANT)[1])
    jt_i=C.FVE[rem&(C.FVE['dt_indic']>=ini_ant)&(C.FVE['dt_indic']<=fim_ant)]['cnpj'].nunique()
    jt_c=C.FVE[rem&C.FVE['conta_aberta']&(C.FVE['dt_atu']>=ini_ant)&(C.FVE['dt_atu']<=fim_ant)]['cnpj'].nunique()
    if TEM_CRED:
        jt_r=C.PROD[(C.PROD['proj']=='Remoto')&(C.PROD['Produto']=='CREDENCIAMENTO')&(C.PROD['Status'].isin(C.STATUS_PROD))&(C.PROD['DataCredenciamento']>=ini_ant)&(C.PROD['DataCredenciamento']<=fim_ant)]['cnpj'].nunique()
    else:
        jt_r=0
    if ocultas:
        rotulo_tot='Total das supervisões ativas'
        cheios_tot=tuple(sum(cheios_sup(n)[k] for n in nomes_vis) for k in range(3))
    else:
        IJ_d,IA_d,CJ_d,CA_d,RJ_d,RA_d=IJ,IA,CJ,CA,RJ,RA
        rotulo_tot='Total remoto'
        cheios_tot=(jt_i,jt_c,jt_r)
    tot=linha_tabela(rotulo_tot,IJ_d,IA_d,CJ_d,CA_d,RJ_d,RA_d,ATA,tot=True,cheios=cheios_tot)
    aviso=aviso_ocultas(ocultas,CJ_d,CA_d,CJ,CA)
    fa=C.faixas(CLASSIF[CLASSIF['proj']=='Remoto'])
    manch = f"Projeto Remoto (Mariana Kruger), sempre lido separado do presencial. Indicações {_v(IJ,IA)}, contas abertas {_v(CJ,CA)}"
    if TEM_CRED: manch += f" e credenciamento {_v(RJ,RA)}"
    manch += " no comparativo de mesmos dias úteis."
    pill_du = f'Indicações até {FA_I.strftime("%d/%m")} · Contas até {FA_C.strftime("%d/%m")}'
    if TEM_CRED: pill_du += f' · Credenciamento até {FA_R.strftime("%d/%m")}'
    tab_desc = f'indicações, contas abertas{" e credenciamento" if TEM_CRED else ""} de {MES_ANT_NOME} para {MES_ATUAL_NOME}'
    html=(f'<div class="tabc" id="tab{idx}" style="display:none"><div class="head"><h1>Coordenação Remoto · Mariana Kruger</h1>'
        f'<p class="p"><span class="pill">{MES_ATUAL_NOME.capitalize()} e {MES_ANT_NOME.capitalize()} · {ANO}</span>'
        f'<span class="pill du">{pill_du}</span> Projeto separado do presencial.</p></div>'
        f'<div class="manch"><span class="manch-k">Leitura do mês</span>{manch}</div>'
        f'<div class="sec"><h2>O mês em números</h2><p class="sh">Mesma quantidade de dias úteis em cada mês, lado a lado</p>'
        f'{kpi_block(IJ,IA,CJ,CA,RJ,RA,ATA_J,ATA,cheios=(jt_i,jt_c,jt_r))}</div>'
        f'{bloco_historico(C.historico_mensal(ANO, C.MES_ATUAL, projeto="Remoto"))}'
        f'<div class="sec"><h2>Resultado por supervisão <span class="cap-r">Da maior queda ao maior crescimento em contas abertas</span></h2>'
        f'<p class="sh">Cada supervisão ativa do remoto, {tab_desc}</p>'
        f'{aviso}'
        f'{tabela(rows_html,"Supervisão",tot)}'
        f'<p class="kc-note">{NOTA_DETALHAMENTO}</p></div>'
        f'<div class="sec"><h2>Performance por nível de entrega</h2>'
        f'<p class="sh">Time remoto dividido pela classificação de gatilho dos últimos 3 meses ({GAT_TXT})</p>'
        f'{bands_block(fa)}</div>'
        f'<div class="sec"><h2>Ritmo diário e necessidade de {MES_ATUAL_NOME}</h2>'
        f'{ritmo_block(jt_i,jt_c,jt_r, IA,CA,RA)}</div>'
        f'{projecao_block(jt_c,jt_r,CA,RA)}'
        f'</div>')
    return html

# ============================================================================
# RESUMO JSON (para o Claude gerar textos sem ler dados brutos)
# ============================================================================
def _pct_safe(ant, atual):
    if ant == 0:
        return None
    return round((atual / ant - 1) * 100, 1)

def _metrica_dict(ant, atual):
    return {'anterior': ant, 'atual': atual, 'variacao_pct': _pct_safe(ant, atual)}

def _metrica3_dict(ant, atual, cheio_ant, du_ant, du_atual, n_du):
    """Métrica com ritmo: anterior, atual, variação, + bloco de ritmo."""
    d = _metrica_dict(ant, atual)
    d['ritmo'] = {
        'media_ant_por_du': round(cheio_ant / du_ant, 2) if du_ant else 0,
        'necessario_atual_por_du': round(cheio_ant / du_atual, 2) if du_atual else 0,
        'ritmo_atual_por_du': round(atual / n_du, 2) if n_du else 0,
    }
    proj = round(atual / n_du * du_atual) if n_du else 0
    d['projecao_mes'] = {
        'projecao': proj,
        'anterior_fechado': cheio_ant,
        'variacao_pct': _pct_safe(cheio_ant, proj),
        'margem_empate_pct': round((du_ant / du_atual - 1) * 100, 1) if du_atual else None,
    }
    return d

def _faixa_dict(fa, classif):
    """Extrai uma faixa do DataFrame de classificação."""
    r = fa.loc[classif]
    d = {
        'consultores': int(r['n']),
        'contas_abertas': _metrica_dict(int(r['ca_j']), int(r['ca_a'])),
    }
    if TEM_CRED:
        d['credenciamento'] = _metrica_dict(int(r['cr_j']), int(r['cr_a']))
    return d

def _gatilho_dict(fa):
    """Monta bloco completo de gatilho/classificação."""
    return {
        'verde': _faixa_dict(fa, 'Verde'),
        'amarelo': _faixa_dict(fa, 'Amarelo'),
        'vermelho': _faixa_dict(fa, 'Vermelho'),
        'plano_de_acao': _faixa_dict(fa, 'Plano de Ação'),
    }

def _sup_dict(coord, sup):
    """Dados de uma supervisão para o resumo."""
    ij = s(INDIC_J, coord, sup); ia = s(INDIC_A, coord, sup)
    cj = s(CONTAS_J, coord, sup); ca = s(CONTAS_A, coord, sup)
    rj = s(CRED_J, coord, sup);   ra = s(CRED_A, coord, sup)
    atv = atuando_coord(AT_ATUAL, coord, sup)
    atv_j = atuando_coord(AT_ANT, coord, sup)
    nome = 'Coordenação' if sup == 'Coordenação' else titulo(sup)
    d = {
        'nome': nome,
        'indicacoes': _metrica_dict(ij, ia),
        'contas_abertas': _metrica_dict(cj, ca),
        'time_ativo': {'anterior': atv_j, 'atual': atv},
        'produtividade_contas': round(ca / atv, 3) if atv else None,
    }
    if TEM_CRED:
        d['credenciamento'] = _metrica_dict(rj, ra)
        d['produtividade_cred'] = round(ra / atv, 3) if atv else None
    return d

def _forecast_dict():
    """Inclui dados do forecast se disponível."""
    if not _FORECAST:
        return None
    fc = _FORECAST.get('forecast_contas', {})
    d = {
        'contas': {
            'forecast_hibrido': round(fc.get('forecast_hibrido', 0)),
            'acumulado': int(fc.get('acumulado', 0)),
            'du_idx': fc.get('du_idx'),
            'du_total': fc.get('du_total'),
            'forecast_p25': round(fc.get('forecast_p25', 0)),
            'forecast_p75': round(fc.get('forecast_p75', 0)),
        },
        'mape_contas': _FORECAST.get('mape_contas'),
    }
    if TEM_CRED:
        fr = _FORECAST.get('forecast_cred', {})
        d['credenciamento'] = {
            'forecast_hibrido': round(fr.get('forecast_hibrido', 0)),
            'acumulado': int(fr.get('acumulado', 0)),
            'du_idx': fr.get('du_idx'),
            'du_total': fr.get('du_total'),
            'forecast_p25': round(fr.get('forecast_p25', 0)),
            'forecast_p75': round(fr.get('forecast_p75', 0)),
        }
        d['mape_cred'] = _FORECAST.get('mape_cred')
    return d

def gerar_resumo_comparativo():
    """Gera dict completo para o Claude montar os textos de e-mail do Comparativo."""
    pres = lambda ser: sum(s(ser, c) for c in COORDS_PRES)

    resumo = {
        'tipo': 'comparativo',
        'gerado_em': date.today().isoformat(),
        'mes_atual': MES_ATUAL_NOME,
        'mes_anterior': MES_ANT_NOME,
        'ano': ANO,
        'tem_credenciamento': TEM_CRED,
        'janela': {
            'indicacoes': {
                'dias_uteis': N_I,
                'atual': {'inicio': f'{IA_I:%d/%m}', 'fim': f'{FA_I:%d/%m}'},
                'anterior': {'inicio': f'{JA_I:%d/%m}', 'fim': f'{FJ_I:%d/%m}'},
            },
            'contas': {
                'dias_uteis': N_C,
                'atual': {'inicio': f'{IA_C:%d/%m}', 'fim': f'{FA_C:%d/%m}'},
                'anterior': {'inicio': f'{JA_C:%d/%m}', 'fim': f'{FJ_C:%d/%m}'},
            },
        },
        'dias_uteis_mes_cheio': {
            'atual': DU_ATUAL,
            'anterior': DU_ANT,
        },
        'dias_uteis_iguais': DU_ATUAL == DU_ANT,
    }
    if TEM_CRED:
        resumo['janela']['credenciamento'] = {
            'dias_uteis': N_R,
            'atual': {'inicio': f'{IA_R:%d/%m}', 'fim': f'{FA_R:%d/%m}'},
            'anterior': {'inicio': f'{JA_R:%d/%m}', 'fim': f'{FJ_R:%d/%m}'},
        }

    # ---- Geral Presencial ----
    ij = C.fve_indic_total(JA_I, FJ_I, proj='Presencial'); ia = C.fve_indic_total(IA_I, FA_I, proj='Presencial')
    cj = C.fve_contas_total(JA_C, FJ_C, proj='Presencial'); ca = C.fve_contas_total(IA_C, FA_C, proj='Presencial')
    rj, ra = pres(CRED_J), pres(CRED_A)
    at_a = sum(atuando_coord(AT_ATUAL, c) for c in COORDS_PRES)
    at_j = sum(atuando_coord(AT_ANT, c) for c in COORDS_PRES)
    jt_i = sum(full_coord_indic(c, C.MES_ANT) for c in COORDS_PRES)
    jt_c = sum(full_coord_contas(c, C.MES_ANT) for c in COORDS_PRES)
    jt_r = sum(full_coord_cred(c, C.MES_ANT) for c in COORDS_PRES) if TEM_CRED else 0
    fa_pres = C.faixas(CLASSIF[CLASSIF['proj'] == 'Presencial'])

    geral = {
        'indicacoes': _metrica3_dict(ij, ia, jt_i, DU_ANT, DU_ATUAL, N_I),
        'contas_abertas': _metrica3_dict(cj, ca, jt_c, DU_ANT, DU_ATUAL, N_C),
        'time_ativo': {'anterior': at_j, 'atual': at_a},
        'produtividade': {
            'contas_por_consultor': {
                'anterior': round(cj / at_j, 3) if at_j else None,
                'atual': round(ca / at_a, 3) if at_a else None,
            },
        },
        'gatilho': _gatilho_dict(fa_pres),
        'coordenacoes': [],
    }
    if TEM_CRED:
        geral['credenciamento'] = _metrica3_dict(rj, ra, jt_r, DU_ANT, DU_ATUAL, N_R)
        geral['produtividade']['cred_por_consultor'] = {
            'anterior': round(rj / at_j, 3) if at_j else None,
            'atual': round(ra / at_a, 3) if at_a else None,
        }
    resumo['geral_presencial'] = geral

    for coord in COORDS_PRES:
        c_ij = s(INDIC_J, coord); c_ia = s(INDIC_A, coord)
        c_cj = s(CONTAS_J, coord); c_ca = s(CONTAS_A, coord)
        c_rj = s(CRED_J, coord);   c_ra = s(CRED_A, coord)
        c_at = atuando_coord(AT_ATUAL, coord)
        d = {
            'nome': titulo(coord),
            'indicacoes': _metrica_dict(c_ij, c_ia),
            'contas_abertas': _metrica_dict(c_cj, c_ca),
            'time_ativo': c_at,
        }
        if TEM_CRED:
            d['credenciamento'] = _metrica_dict(c_rj, c_ra)
        resumo['geral_presencial']['coordenacoes'].append(d)

    # ---- Consultores perdidos ----
    cp_all = C.consultores_perdidos(JA_C, FJ_C)

    def _perdidos_coord(coord_nome):
        if cp_all.empty:
            return []
        sub = cp_all[cp_all['Nome_Coordenador'].map(C.norm) == C.norm(coord_nome)]
        out = []
        for _, r in sub.iterrows():
            d = {
                'nome': titulo(r['NomeUsuario']),
                'supervisao': titulo(r['Nome_Supervisor']),
                'motivo': r['motivo'],
                'indicacoes_anterior': int(r['indic_ant']),
                'contas_abertas_anterior': int(r['contas_ant']),
            }
            if TEM_CRED:
                d['credenciamento_anterior'] = int(r['cred_ant'])
            out.append(d)
        return out

    # ---- Por coordenação (com supervisores, gatilho, ritmo) ----
    resumo['por_coordenacao'] = []
    for coord in COORDS_PRES:
        sups = supervisores_do_coord(coord)
        c_ij = s(INDIC_J, coord); c_ia = s(INDIC_A, coord)
        c_cj = s(CONTAS_J, coord); c_ca = s(CONTAS_A, coord)
        c_rj = s(CRED_J, coord);   c_ra = s(CRED_A, coord)
        c_at_a = atuando_coord(AT_ATUAL, coord)
        c_at_j = atuando_coord(AT_ANT, coord)
        c_jt_i = full_coord_indic(coord, C.MES_ANT)
        c_jt_c = full_coord_contas(coord, C.MES_ANT)
        c_jt_r = full_coord_cred(coord, C.MES_ANT) if TEM_CRED else 0
        c_fa = C.faixas(CLASSIF, coord)

        sups_list = []
        ocultos_list = []
        sups_visiveis_raw = []
        for sup in sups:
            sd = _sup_dict(coord, sup)
            has_prod = sd['contas_abertas']['anterior'] != 0 or sd['contas_abertas']['atual'] != 0 \
                       or sd['indicacoes']['anterior'] != 0 or sd['indicacoes']['atual'] != 0
            if TEM_CRED:
                has_prod = has_prod or sd.get('credenciamento',{}).get('anterior',0) != 0 or sd.get('credenciamento',{}).get('atual',0) != 0
            if not has_prod and sd['time_ativo']['atual'] == 0:
                continue
            if (not supervisor_ativo(sup)) and sd['time_ativo']['atual'] == 0:
                ocultos_list.append(sd)
            else:
                sups_list.append(sd)
                sups_visiveis_raw.append(sup)

        if ocultos_list:
            m_fve = (C.FVE['coord'] == coord) & (C.FVE['superv'].isin(sups_visiveis_raw))
            cj_det = C.FVE[m_fve & C.FVE['conta_aberta'] & (C.FVE['dt_atu'] >= JA_C) & (C.FVE['dt_atu'] <= FJ_C)]['cnpj'].nunique()
            ca_det = C.FVE[m_fve & C.FVE['conta_aberta'] & (C.FVE['dt_atu'] >= IA_C) & (C.FVE['dt_atu'] <= FA_C)]['cnpj'].nunique()
            rj_det = ra_det = 0
            if TEM_CRED:
                m_base_p = (C.PROD['coord'] == coord) & (C.PROD['superv'].isin(sups_visiveis_raw))
                m_cred = m_base_p & (C.PROD['Produto'] == 'CREDENCIAMENTO') & (C.PROD['Status'].isin(C.STATUS_PROD))
                rj_det = C.PROD[m_cred & (C.PROD['DataCredenciamento'] >= JA_R) & (C.PROD['DataCredenciamento'] <= FJ_R)]['cnpj'].nunique()
                ra_det = C.PROD[m_cred & (C.PROD['DataCredenciamento'] >= IA_R) & (C.PROD['DataCredenciamento'] <= FA_R)]['cnpj'].nunique()
        else:
            cj_det, ca_det, rj_det, ra_det = c_cj, c_ca, c_rj, c_ra

        bloco = {
            'nome': titulo(coord),
            'nome_aba': ABA_NOME.get(coord, titulo(coord)),
            'indicacoes': _metrica3_dict(c_ij, c_ia, c_jt_i, DU_ANT, DU_ATUAL, N_I),
            'contas_abertas': _metrica3_dict(c_cj, c_ca, c_jt_c, DU_ANT, DU_ATUAL, N_C),
            'time_ativo': {'anterior': c_at_j, 'atual': c_at_a},
            'produtividade': {
                'contas_por_consultor': {
                    'anterior': round(c_cj / c_at_j, 3) if c_at_j else None,
                    'atual': round(c_ca / c_at_a, 3) if c_at_a else None,
                },
            },
            'gatilho': _gatilho_dict(c_fa),
            'projecao_linear': {
                'contas': round(c_ca / N_C * DU_ATUAL) if N_C else 0,
                'cheio_anterior_contas': c_jt_c,
            },
            'supervisores': sups_list,
            'supervisores_ocultos': ocultos_list,
            'total_detalhamento': {
                'contas_abertas': _metrica_dict(cj_det, ca_det),
                'difere_do_total': bool(ocultos_list),
            },
            'consultores_perdidos': _perdidos_coord(coord),
        }
        if TEM_CRED:
            bloco['credenciamento'] = _metrica3_dict(c_rj, c_ra, c_jt_r, DU_ANT, DU_ATUAL, N_R)
            bloco['produtividade']['cred_por_consultor'] = {
                'anterior': round(c_rj / c_at_j, 3) if c_at_j else None,
                'atual': round(c_ra / c_at_a, 3) if c_at_a else None,
            }
            bloco['projecao_linear']['credenciamento'] = round(c_ra / N_R * DU_ATUAL) if N_R else 0
            bloco['projecao_linear']['cheio_anterior_cred'] = c_jt_r
            bloco['total_detalhamento']['credenciamento'] = _metrica_dict(rj_det, ra_det)
        resumo['por_coordenacao'].append(bloco)

    # ---- Remoto (Mariana) ----
    mk = 'MARIANA FREIRE KRUGER'
    r_ij = C.fve_indic_total(JA_I, FJ_I, proj='Remoto')
    r_ia = C.fve_indic_total(IA_I, FA_I, proj='Remoto')
    r_cj = C.fve_contas_total(JA_C, FJ_C, proj='Remoto')
    r_ca = C.fve_contas_total(IA_C, FA_C, proj='Remoto')

    rem_dict = {
        'nome': 'Mariana Kruger',
        'indicacoes': _metrica_dict(r_ij, r_ia),
        'contas_abertas': _metrica_dict(r_cj, r_ca),
        'gatilho': _gatilho_dict(C.faixas(CLASSIF[CLASSIF['proj'] == 'Remoto'])),
    }
    if TEM_CRED:
        r_rj = s(CRED_J, mk) if mk in CRED_J.index.get_level_values(0) else 0
        r_ra = s(CRED_A, mk) if mk in CRED_A.index.get_level_values(0) else 0
        rem_dict['credenciamento'] = _metrica_dict(r_rj, r_ra)
    resumo['remoto'] = rem_dict

    # ---- Forecast (modelo híbrido) ----
    resumo['forecast'] = _forecast_dict()

    # ---- Regra do detalhamento por supervisão ----
    resumo['regra_detalhamento'] = {
        'criterio': ('Supervisão sem responsável ativo em Usuarios_Atual (desligado ou vaga em '
                     'aberto) e sem nenhum consultor ativo abaixo dela não entra na tabela por '
                     'supervisão nem nos pontos de atenção. Se ainda tiver consultor ativo, '
                     'continua aparecendo.'),
        'nos_numeros': ('Os cards do topo, o ritmo e a projeção usam contas_abertas/credenciamento '
                         'do bloco: resultado INTEIRO da coordenação, inclusive o de supervisão '
                         'desligada. A tabela por supervisão usa total_detalhamento: soma apenas '
                         'das supervisões listadas em supervisores. Quando difere_do_total é true, '
                         'os dois números não batem e isso está certo.'),
        'no_texto': ('Nunca citar supervisor desligado como ponto de atenção, destaque ou zerado. '
                     'Quando difere_do_total for true, avisar que o total do detalhamento por '
                     'supervisão não inclui desligado e por isso fica abaixo do número geral da '
                     'coordenação.'),
    }

    # ---- Regra do ritmo nos textos ----
    resumo['regra_texto'] = {
        'incluir_ritmo': DU_ATUAL != DU_ANT,
        'motivo': ('Os dois meses têm a mesma quantidade de dias úteis, então o gráfico '
                   'de ritmo aparece no dashboard mas NÃO deve ser mencionado no texto.')
                   if DU_ATUAL == DU_ANT else
                   (f'{MES_ATUAL_NOME.capitalize()} tem {DU_ATUAL} dias úteis e {MES_ANT_NOME} teve {DU_ANT}. '
                    f'O ritmo diário é relevante e deve entrar no texto.'),
    }

    # ---- Regra do histórico de contas abertas ----
    dados_hist_pres = C.historico_mensal(ANO, C.MES_ATUAL, projeto='Presencial')
    pmc = _primeiro_mes_real(dados_hist_pres, 'contas')
    resumo['regra_historico'] = {
        'primeiro_mes_real_contas': pmc,
        'nome_primeiro_mes': MES_PT[pmc],
        'meses_descartados': [MES_PT[m] for m in range(1, pmc)],
        'deteccao': ('Dinâmica: o corte NÃO é fixo. A cada geração, o sistema '
                     'compara cada mês com 15% da média dos últimos 3 meses de '
                     'contas abertas. Conforme o FVE passa a cobrir meses mais '
                     'antigos, o corte recua automaticamente.'),
        'motivo': (f'Nesta geração, o FVE cobre dados reais de contas abertas a '
                   f'partir de {MES_PT[pmc]}. Meses anteriores têm volume residual '
                   f'(resquícios de registros cujo dt_atu caiu naquele período, '
                   f'não o volume real do mês) e foram suprimidos do gráfico.'),
        'no_texto': (f'NÃO mencionar crescimento, queda ou comparação com meses '
                     f'antes de {MES_PT[pmc]}. Os números desses meses são '
                     f'residuais e qualquer variação percentual é enganosa. '
                     f'Este corte vale para ESTA geração; em rodadas futuras o '
                     f'primeiro mês real pode ser diferente.'),
    }

    return resumo

def salvar_resumo(resumo, destino):
    with open(destino, 'w', encoding='utf-8') as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)
    print("Resumo JSON:", os.path.abspath(destino))

# ----------------------------------------------------------------------------
# Guarda de consistência: tabela x gráfico "Histórico do ano"
#
# O total do mês corrente que aparece na TABELA (janela janela_par) tem de ser
# exatamente o último ponto do GRÁFICO de histórico (janela primeiros_n_du) da
# mesma aba. Se divergir, a janela das duas rotinas saiu de sincronia (foi o
# que acontecia quando janela_par terminava no `corte` cru em vez do N-ésimo
# dia útil) — ou alguma soma de série agrupada está contando um CNPJ duas vezes.
# Roda a cada geração e avisa no terminal.
# ----------------------------------------------------------------------------
def checar_consistencia():
    div = []
    def cmp(aba, metrica, tabela_v, grafico_v):
        if int(tabela_v) != int(grafico_v):
            div.append(f'  · {aba} / {metrica}: tabela {int(tabela_v)} x gráfico {int(grafico_v)}')

    h_pres = C.historico_mensal(ANO, C.MES_ATUAL, projeto='Presencial')[-1]
    cmp('Visão geral', 'contas abertas',
        C.fve_contas_total(IA_C, FA_C, proj='Presencial'), h_pres['contas'])
    if TEM_CRED:
        cmp('Visão geral', 'credenciamento',
            sum(s(CRED_A, c) for c in COORDS_PRES), h_pres['cred'])

    for coord in COORDS_PRES:
        h = C.historico_mensal(ANO, C.MES_ATUAL, projeto='Presencial', coord=coord)[-1]
        cmp(titulo(coord), 'contas abertas', s(CONTAS_A, coord), h['contas'])
        if TEM_CRED:
            cmp(titulo(coord), 'credenciamento', s(CRED_A, coord), h['cred'])

    h_rem = C.historico_mensal(ANO, C.MES_ATUAL, projeto='Remoto')[-1]
    cmp('Remoto', 'contas abertas',
        C.fve_contas_total(IA_C, FA_C, proj='Remoto'), h_rem['contas'])
    if TEM_CRED:
        m_rem = ((C.PROD['proj'] == 'Remoto') & (C.PROD['Produto'] == 'CREDENCIAMENTO')
                 & (C.PROD['Status'].isin(C.STATUS_PROD))
                 & (C.PROD['DataCredenciamento'] >= IA_R) & (C.PROD['DataCredenciamento'] <= FA_R))
        cmp('Remoto', 'credenciamento', C.PROD[m_rem]['cnpj'].nunique(), h_rem['cred'])

    if div:
        print('ATENÇÃO — tabela e gráfico divergem:')
        print('\n'.join(div))
    else:
        print('Consistência tabela x gráfico: OK (todas as abas).')
    return div

if __name__=='__main__':
    import subprocess, sys
    _fc_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'forecast_ak.py')
    if os.path.exists(_fc_script):
        print("Atualizando forecast...")
        _mtime_antes = os.path.getmtime(_FORECAST_PATH) if os.path.exists(_FORECAST_PATH) else 0
        _proc = subprocess.run([sys.executable, _fc_script], cwd=os.path.dirname(_fc_script))
        if os.path.exists(_FORECAST_PATH):
            with open(_FORECAST_PATH, encoding='utf-8') as _f:
                _FORECAST = json.load(_f)
            # Só é "recarregado" se o arquivo REALMENTE foi reescrito agora. Se o
            # forecast_ak.py morreu no meio (retorno != 0), o json continua o
            # antigo e o dashboard sairia com projeção velha sem avisar ninguém.
            if _proc.returncode == 0 and os.path.getmtime(_FORECAST_PATH) > _mtime_antes:
                print('Forecast recarregado.')
            else:
                print(f'ATENÇÃO: forecast_ak.py falhou (código {_proc.returncode}). '
                      f'O dashboard vai usar a projeção antiga de {_FORECAST_PATH}.')
        else:
            print('ATENÇÃO: forecast_ak.py falhou e não há forecast salvo — projeção indisponível.')
    SAIDA = C.SAIDA
    os.makedirs(SAIDA, exist_ok=True)
    html=gerar_html(incluir_remoto=True)
    arq_html = os.path.join(SAIDA, f"Dashboard_Comparativo_{MES_ATUAL_NOME.capitalize()}.html")
    with open(arq_html, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("Dashboard gerado:", os.path.abspath(arq_html))

    # Gera o resumo JSON para o Claude usar na geração dos textos
    resumo = gerar_resumo_comparativo()
    resumo_dest = os.path.join(SAIDA, f"Resumo_Comparativo_{MES_ATUAL_NOME.capitalize()}.json")
    salvar_resumo(resumo, resumo_dest)

    # Conferência por último e blindada: é um diagnóstico, nunca pode derrubar
    # uma geração que já deu certo.
    try:
        checar_consistencia()
    except Exception as e:
        print('Não foi possível conferir tabela x gráfico:', e)
