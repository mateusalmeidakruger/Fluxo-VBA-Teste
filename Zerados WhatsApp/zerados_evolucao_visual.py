"""Versão visual (Excel) da evolução dos Zerados sexta x hoje, em duas métricas:
  - Indicação: zerado = nenhuma indicação no mês (DATA INDICACAO);
  - Conta aberta: sem conta = nenhuma conta aberta no mês (DATA ULTIMA ATUALIZACAO).
Lê as fotos do zerados_evolucao.py (saida\\<data>\\_foto_antes.csv e _foto_depois.csv). Totais e tabelas em
fórmula. Abas: Painel (sem experiência), Novatos (em experiência), Por supervisor, Consultores.

Uso: python -B zerados_evolucao_visual.py [pasta_saida]
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.formatting.rule import DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

PASTA = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / 'saida' / date.today().isoformat()
ARQ = PASTA / f'Zerados_evolucao_visual_{date.today():%d-%m}.xlsx'

# paleta (referência do skill dataviz): mesma matiz azul, claro = sexta (antes), forte = hoje
AZUL_CLARO, AZUL = '86B6EF', '2A78D6'
BOM, CRITICO = '0CA30C', 'D03B3B'
BOM_TXT, CRITICO_TXT = '006300', '9E2A2A'
BOM_BG, CRITICO_BG, NEUTRO_BG = 'E3F4E3', 'FBE6E6', 'F0EFEC'
TINTA, TINTA2, MUDA, GRADE, SUPERF = '0B0B0B', '52514E', '898781', 'E1E0D9', 'FCFCFB'
FONTE = 'Arial'
LINHA = Border(bottom=Side(style='thin', color=GRADE))
CAB = Border(bottom=Side(style='medium', color='C3C2B7'))
TOPO = Border(top=Side(style='medium', color='C3C2B7'))
SEM_ZERO = '0;-0;;'

# rótulos de evolução (ordem = ordem de exibição; vermelho = precisa agir, verde = melhorou)
IND_RUIM = ['Continua zerado', 'Zerado (entrou depois de sexta)', 'Entrou nos zerados']
IND_BOM = ['Saiu dos zerados', 'Indicou (entrou depois de sexta)']
IND_NEUTRO = ['Seguiu indicando']
CTA_RUIM = ['Continua sem conta', 'Sem conta (entrou depois de sexta)', 'Voltou a zero']
CTA_BOM = ['Abriu 1ª conta', 'Abriu conta (entrou depois de sexta)']
CTA_NEUTRO = ['Já tinha conta']
ORDEM = {t: i for i, t in enumerate(IND_RUIM + IND_BOM + IND_NEUTRO)}


def f(size=10, bold=False, color=TINTA, italic=False):
    return Font(name=FONTE, size=size, bold=bold, color=color, italic=italic)


def fill(c):
    return PatternFill('solid', fgColor=c)


def nome_curto(n):
    p = str(n).title().split()
    return f'{p[0]} {p[-1]}' if len(p) > 1 else p[0]


def evolucao(antes, hoje, na_base, rotulos):
    """rotulos = (saiu, continua, entrou, novo_zero, novo_ok, seguiu)."""
    saiu, continua, entrou, novo_zero, novo_ok, seguiu = rotulos
    if not na_base:
        return novo_zero if hoje == 0 else novo_ok
    if antes == 0:
        return continua if hoje == 0 else saiu
    return entrou if hoje == 0 else seguiu


def preparar(m):
    m = m.copy()
    m['Na base sexta'] = m['Indicacoes sexta'].notna()
    m['Indicacoes sexta'] = m['Indicacoes sexta'].fillna(0).astype(int)
    m['Contas abertas sexta'] = m['Contas abertas sexta'].fillna(0).astype(int)
    m['EvoInd'] = [evolucao(a, h, b, ('Saiu dos zerados', 'Continua zerado', 'Entrou nos zerados',
                                      'Zerado (entrou depois de sexta)', 'Indicou (entrou depois de sexta)',
                                      'Seguiu indicando'))
                   for a, h, b in zip(m['Indicacoes sexta'], m['Indicacoes'], m['Na base sexta'])]
    m['EvoCta'] = [evolucao(a, h, b, ('Abriu 1ª conta', 'Continua sem conta', 'Voltou a zero',
                                      'Sem conta (entrou depois de sexta)', 'Abriu conta (entrou depois de sexta)',
                                      'Já tinha conta'))
                   for a, h, b in zip(m['Contas abertas sexta'], m['Contas abertas'], m['Na base sexta'])]
    m['Coordenador'] = m['Coordenador'].fillna('(sem coordenador)').str.title()
    m['Supervisor'] = m['Supervisor'].str.title()
    m['Consultor'] = m['Consultor'].str.title()
    m['Situacao'] = m['Situacao'].str.capitalize()
    m['_o1'] = m['EvoInd'].map(ORDEM)
    m['_o2'] = m['EvoCta'].map({t: i for i, t in enumerate(CTA_RUIM + CTA_BOM + CTA_NEUTRO)})
    return m.sort_values(['Coordenador', 'Supervisor', '_o1', '_o2', 'Consultor'])


def pinta_evolucao(ws, col, r1, r2, ruins, bons, neutros):
    faixa = f'{col}{r1}:{col}{r2}'
    for t in ruins:
        ws.conditional_formatting.add(faixa, FormulaRule(formula=[f'${col}{r1}="{t}"'], fill=fill(CRITICO_BG),
                                                         font=Font(name=FONTE, bold=True, color=CRITICO_TXT)))
    for t in bons:
        ws.conditional_formatting.add(faixa, FormulaRule(formula=[f'${col}{r1}="{t}"'], fill=fill(BOM_BG),
                                                         font=Font(name=FONTE, bold=True, color=BOM_TXT)))
    for t in neutros:
        ws.conditional_formatting.add(faixa, FormulaRule(formula=[f'${col}{r1}="{t}"'], font=Font(name=FONTE, color=MUDA)))


def cabecalho(ws, linha, col_ini, titulos, esquerda=()):
    for i, t in enumerate(titulos):
        c = ws.cell(linha, col_ini + i, t)
        c.font = f(9, True, TINTA2)
        c.border = CAB
        c.alignment = Alignment(horizontal='left' if i in esquerda else 'center', vertical='bottom', wrap_text=True)
    ws.row_dimensions[linha].height = 30


def linha_dados(ws, linha, col_ini, col_fim, centro_de):
    for i in range(col_ini, col_fim + 1):
        c = ws.cell(linha, i)
        c.font = f(10)
        c.border = LINHA
        if i >= centro_de:
            c.alignment = Alignment(horizontal='center')


def cartao(ws, c1, c2, linha, rotulo, formula, cor, bg, fmt=None):
    if c1 != c2:
        ws.merge_cells(f'{c1}{linha}:{c2}{linha}')
        ws.merge_cells(f'{c1}{linha + 1}:{c2}{linha + 1}')
    ws[f'{c1}{linha}'] = rotulo
    ws[f'{c1}{linha}'].font = f(9, True, TINTA2)
    ws[f'{c1}{linha + 1}'] = formula
    ws[f'{c1}{linha + 1}'].font = f(26, True, cor)
    ws[f'{c1}{linha + 1}'].alignment = Alignment(horizontal='left', vertical='center')
    if fmt:
        ws[f'{c1}{linha + 1}'].number_format = fmt
    for col in range(ord(c1) - 64, ord(c2) - 64 + 1):
        for rr in (linha, linha + 1):
            ws.cell(rr, col).fill = fill(bg)
    ws.row_dimensions[linha + 1].height = 40


def grafico_barras(ws_dados, col_val1, col_cat, lin_cab, lin_fim, cores, tipo, altura, largura, empilhado=False):
    g = BarChart()
    g.type = tipo
    g.grouping = 'stacked' if empilhado else 'clustered'
    if empilhado:
        g.overlap = 100
    else:
        g.overlap = -8
    g.title = None
    g.add_data(Reference(ws_dados, min_col=col_val1, max_col=col_val1 + 1, min_row=lin_cab, max_row=lin_fim),
               titles_from_data=True)
    g.set_categories(Reference(ws_dados, min_col=col_cat, min_row=lin_cab + 1, max_row=lin_fim))
    for s, cor in zip(g.series, cores):
        s.graphicalProperties.solidFill = cor
        s.graphicalProperties.line.solidFill = SUPERF
        s.dLbls = DataLabelList()
        s.dLbls.showVal = True
        s.dLbls.showSerName = s.dLbls.showCatName = s.dLbls.showLegendKey = False
    g.gapWidth = 40 if empilhado else 60
    g.legend.position = 'b' if empilhado else 't'
    g.y_axis.delete = True
    g.y_axis.majorGridlines = None
    g.x_axis.delete = False
    if tipo == 'bar':
        g.x_axis.scaling.orientation = 'maxMin'
    g.height, g.width = altura, largura
    return g


def titulo(ws, cel, texto, tam=12):
    ws[cel] = texto
    ws[cel].font = f(tam, True)


# ─── dados ────────────────────────────────────────────────────────────
a = pd.read_csv(PASTA / '_foto_antes.csv')
d = pd.read_csv(PASTA / '_foto_depois.csv')
tudo = d.merge(a[['Matricula', 'Indicacoes', 'Contas abertas']], on='Matricula', how='left', suffixes=('', ' sexta'))
m = preparar(tudo[tudo['Situacao'] != 'EM EXPERIÊNCIA'])
nov = preparar(tudo[tudo['Situacao'] == 'EM EXPERIÊNCIA'])

wb = Workbook()
pn = wb.active
pn.title = 'Painel'
nv = wb.create_sheet('Novatos')
sp = wb.create_sheet('Por supervisor')
cs = wb.create_sheet('Consultores')
aux = wb.create_sheet('Base grafico')
aux.sheet_state = 'hidden'
for ws in (pn, nv, sp, cs):
    ws.sheet_view.showGridLines = False
pn.sheet_properties.tabColor = AZUL
nv.sheet_properties.tabColor = 'EDA100'

# ─── Consultores (base do Painel e do Por supervisor) ─────────────────
ccols = [('Coordenador', 24), ('Supervisor', 32), ('Consultor', 38), ('Situação', 11), ('Tempo de casa', 15),
         ('Evolução indicação', 24), ('Indicações sexta', 10), ('Indicações hoje', 10),
         ('Evolução conta aberta', 24), ('Contas abertas sexta', 10), ('Contas abertas hoje', 10)]
titulo(cs, 'A1', 'Consultores: evolução de indicação e conta aberta, sexta (06/11) x hoje', 14)
cs['A2'] = 'Sem quem está em experiência (ver aba Novatos). Fonte: FVE AK + JGK.'
cs['A2'].font = f(9, color=MUDA, italic=True)
cabecalho(cs, 4, 1, [t for t, _ in ccols], esquerda=(0, 1, 2, 3, 4, 5, 8))
for i, (_, w) in enumerate(ccols, 1):
    cs.column_dimensions[L(i)].width = w
r = 5
for _, x in m.iterrows():
    vals = [x['Coordenador'], x['Supervisor'], x['Consultor'], x['Situacao'], x['Tempo de casa'],
            x['EvoInd'], int(x['Indicacoes sexta']), int(x['Indicacoes']),
            x['EvoCta'], int(x['Contas abertas sexta']), int(x['Contas abertas'])]
    for i, v in enumerate(vals, 1):
        cs.cell(r, i, v)
    linha_dados(cs, r, 1, 11, 99)
    for i in (7, 8, 10, 11):
        cs.cell(r, i).alignment = Alignment(horizontal='center')
    r += 1
ULT = r - 1
cs.freeze_panes = 'D5'
cs.auto_filter.ref = f'A4:K{ULT}'
pinta_evolucao(cs, 'F', 5, ULT, IND_RUIM, IND_BOM, IND_NEUTRO)
pinta_evolucao(cs, 'I', 5, ULT, CTA_RUIM, CTA_BOM, CTA_NEUTRO)


def rng(col):
    return f"Consultores!${col}$5:${col}${ULT}"


# ─── Por supervisor ───────────────────────────────────────────────────
sups = m.groupby(['Coordenador', 'Supervisor']).size().reset_index()[['Coordenador', 'Supervisor']]
scols = [('Coordenador', 24), ('Supervisor', 32), ('Consultores', 11),
         ('Zerados indicação sexta', 12), ('Zerados indicação hoje', 12), ('Saíram', 9), ('Redução', 9),
         ('Sem conta aberta sexta', 12), ('Sem conta aberta hoje', 12), ('Abriram 1ª conta', 10), ('Redução', 9),
         ('Indicações sexta', 11), ('Indicações hoje', 11)]
titulo(sp, 'A1', 'Por supervisor: indicação e conta aberta, sexta (06/11) x hoje', 14)
sp['A2'] = ('Barras vermelhas = quantos seguem zerados hoje. Redução = quanto caiu desde sexta. '
            'Sem consultores em experiência.')
sp['A2'].font = f(9, color=MUDA, italic=True)
sp['D3'] = 'INDICAÇÃO'
sp['H3'] = 'CONTA ABERTA'
for c in ('D3', 'H3'):
    sp[c].font = f(9, True, AZUL)
cabecalho(sp, 4, 1, [t for t, _ in scols], esquerda=(0, 1))
for i, (_, w) in enumerate(scols, 1):
    sp.column_dimensions[L(i)].width = w
for k, (_, s) in enumerate(sups.iterrows(), start=5):
    sp.cell(k, 1, s['Coordenador'])
    sp.cell(k, 2, s['Supervisor'])
    cond = f'{rng("B")},$B{k}'
    sp.cell(k, 3, f'=COUNTIFS({cond})')
    sp.cell(k, 4, f'=COUNTIFS({cond},{rng("G")},0)')
    sp.cell(k, 5, f'=COUNTIFS({cond},{rng("H")},0)')
    sp.cell(k, 6, f'=COUNTIFS({cond},{rng("F")},"Saiu dos zerados")')
    sp.cell(k, 7, f'=IF(D{k}=0,"",(D{k}-E{k})/D{k})')
    sp.cell(k, 8, f'=COUNTIFS({cond},{rng("J")},0)')
    sp.cell(k, 9, f'=COUNTIFS({cond},{rng("K")},0)')
    sp.cell(k, 10, f'=COUNTIFS({cond},{rng("I")},"Abriu 1ª conta")')
    sp.cell(k, 11, f'=IF(H{k}=0,"",(H{k}-I{k})/H{k})')
    sp.cell(k, 12, f'=SUMIFS({rng("G")},{cond})')
    sp.cell(k, 13, f'=SUMIFS({rng("H")},{cond})')
    linha_dados(sp, k, 1, 13, 3)
    for c in (7, 11):
        sp.cell(k, c).number_format = '0%'
    for c in (6, 10):
        sp.cell(k, c).font = f(10, True, BOM_TXT)
SULT = 4 + len(sups)
tot = SULT + 1
sp.cell(tot, 2, 'Total')
for i in (3, 4, 5, 6, 8, 9, 10, 12, 13):
    sp.cell(tot, i, f'=SUM({L(i)}5:{L(i)}{SULT})')
sp.cell(tot, 7, f'=IF(D{tot}=0,"",(D{tot}-E{tot})/D{tot})')
sp.cell(tot, 11, f'=IF(H{tot}=0,"",(H{tot}-I{tot})/H{tot})')
for i in range(1, 14):
    c = sp.cell(tot, i)
    c.font = f(10, True)
    c.border = TOPO
    if i >= 3:
        c.alignment = Alignment(horizontal='center')
for c in (7, 11):
    sp.cell(tot, c).number_format = '0%'
for col in ('E', 'I'):
    sp.conditional_formatting.add(f'{col}5:{col}{SULT}', DataBarRule(start_type='num', start_value=0, end_type='max',
                                                                      color=CRITICO, showValue=True))
    sp.conditional_formatting.add(f'{col}5:{col}{SULT}', FormulaRule(formula=[f'${col}5=0'], font=Font(name=FONTE, color=MUDA)))
sp.freeze_panes = 'C5'
SPC = "'Por supervisor'"

# ─── Painel ───────────────────────────────────────────────────────────
pn.column_dimensions['A'].width = 2
for c, w in zip('BCDEFGHIJ', (32, 11, 11, 11, 11, 11, 11, 11, 3)):
    pn.column_dimensions[c].width = w
for c in 'KLMNOP':
    pn.column_dimensions[c].width = 12
titulo(pn, 'B2', 'Zerados: evolução de sexta para hoje (indicação e conta aberta)', 18)
pn['B3'] = ('Sexta = FVE de 06/11 (07:31) · Hoje = FVE de 09/11 (08:47) · Novembro/2026 · '
            'sem consultores em experiência (ver aba Novatos) · fonte: FVE AK + JGK')
pn['B3'].font = f(9, color=MUDA, italic=True)

pn['B5'] = 'INDICAÇÃO: consultores sem nenhuma indicação no mês'
pn['B5'].font = f(9, True, AZUL)
cartao(pn, 'B', 'B', 6, 'Zerados na sexta', f'={SPC}!D{tot}', TINTA, NEUTRO_BG)
cartao(pn, 'C', 'D', 6, 'Zerados hoje', f'={SPC}!E{tot}', CRITICO_TXT, CRITICO_BG)
cartao(pn, 'E', 'F', 6, 'Saíram dos zerados', f'={SPC}!F{tot}', BOM_TXT, BOM_BG)
cartao(pn, 'G', 'H', 6, 'Redução desde sexta', f'={SPC}!G{tot}', BOM_TXT, BOM_BG, '0%')

pn['B9'] = 'CONTA ABERTA: consultores sem nenhuma conta aberta no mês'
pn['B9'].font = f(9, True, AZUL)
cartao(pn, 'B', 'B', 10, 'Sem conta na sexta', f'={SPC}!H{tot}', TINTA, NEUTRO_BG)
cartao(pn, 'C', 'D', 10, 'Sem conta hoje', f'={SPC}!I{tot}', CRITICO_TXT, CRITICO_BG)
cartao(pn, 'E', 'F', 10, 'Abriram a 1ª conta', f'={SPC}!J{tot}', BOM_TXT, BOM_BG)
cartao(pn, 'G', 'H', 10, 'Redução desde sexta', f'={SPC}!K{tot}', BOM_TXT, BOM_BG, '0%')

pn['B12'] = (f'={SPC}!F{tot}&" voltaram a indicar e "&{SPC}!J{tot}&" abriram a 1ª conta desde sexta. "&'
             f'IF(COUNTIF({rng("F")},"Entrou nos zerados")+COUNTIF({rng("I")},"Voltou a zero")=0,'
             f'"Ninguém novo entrou nas listas.",'
             f'COUNTIF({rng("F")},"Entrou nos zerados")+COUNTIF({rng("I")},"Voltou a zero")&" entraram nas listas.")')
pn['B12'].font = f(10, color=TINTA2)

titulo(pn, 'B14', 'Por coordenador')
cabecalho(pn, 15, 2, ['Coordenador', 'Zerados ind. sexta', 'Zerados ind. hoje', 'Saíram',
                      'Sem conta sexta', 'Sem conta hoje', 'Abriram 1ª conta'], esquerda=(0,))
coords = sorted(m['Coordenador'].unique(), key=lambda c: -int((m[m['Coordenador'] == c]['Indicacoes sexta'] == 0).sum()))
for k, co in enumerate(coords, start=16):
    pn.cell(k, 2, co)
    for col, src in zip(range(3, 9), 'DEFHIJ'):
        pn.cell(k, col, f'=SUMIFS({SPC}!${src}$5:${src}${SULT},{SPC}!$A$5:$A${SULT},$B{k})')
    linha_dados(pn, k, 2, 8, 3)
    for c in (5, 8):
        pn.cell(k, c).font = f(10, True, BOM_TXT)
CULT = 15 + len(coords)
# base dos gráficos por coordenador (aba oculta): sexta x hoje
aux['A1'] = 'Coordenador'
aux['B1'], aux['C1'] = 'Zerados sexta', 'Zerados hoje'
aux['E1'] = 'Coordenador'
aux['F1'], aux['G1'] = 'Sem conta sexta', 'Sem conta hoje'
for k, co in enumerate(coords, start=2):
    aux.cell(k, 1, nome_curto(co))
    aux.cell(k, 2, f'=Painel!C{14 + k}')
    aux.cell(k, 3, f'=Painel!D{14 + k}')
    aux.cell(k, 5, nome_curto(co))
    aux.cell(k, 6, f'=Painel!F{14 + k}')
    aux.cell(k, 7, f'=Painel!G{14 + k}')
AC = 1 + len(coords)
titulo(pn, f'B{CULT + 2}', 'Zerados de indicação por coordenador: sexta x hoje')
pn.add_chart(grafico_barras(aux, 2, 1, 1, AC, (AZUL_CLARO, AZUL), 'col', 7, 16), f'B{CULT + 3}')
titulo(pn, f'B{CULT + 18}', 'Sem conta aberta por coordenador: sexta x hoje')
pn.add_chart(grafico_barras(aux, 6, 5, 1, AC, (AZUL_CLARO, AZUL), 'col', 7, 16), f'B{CULT + 19}')

# por supervisor: quem estava zerado na sexta, continua x saiu (indicação e conta)
for base_col, nome_lista, coluna_evo, (t_cont, t_saiu), (r_cont, r_saiu) in (
        (10, 'ind', 'F', ('Continua zerado', 'Saiu dos zerados'), ('Continuam zerados', 'Saíram')),
        (14, 'cta', 'I', ('Continua sem conta', 'Abriu 1ª conta'), ('Continuam sem conta', 'Abriram 1ª conta'))):
    serie = 'Indicacoes sexta' if nome_lista == 'ind' else 'Contas abertas sexta'
    lst = m[m[serie] == 0].groupby('Supervisor').size().sort_values(ascending=False).index.tolist()
    aux.cell(1, base_col, 'Supervisor')
    aux.cell(1, base_col + 1, r_cont)
    aux.cell(1, base_col + 2, r_saiu)
    for k, s in enumerate(lst, start=2):
        aux.cell(k, base_col, nome_curto(s))
        aux.cell(k, base_col + 1, f'=COUNTIFS({rng("B")},"{s}",{rng(coluna_evo)},"{t_cont}")')
        aux.cell(k, base_col + 2, f'=COUNTIFS({rng("B")},"{s}",{rng(coluna_evo)},"{t_saiu}")')
        for cc in (base_col + 1, base_col + 2):
            aux.cell(k, cc).number_format = SEM_ZERO
    fim = 1 + len(lst)
    alt = max(7.0, 0.5 * len(lst) + 1.5)
    if nome_lista == 'ind':
        titulo(pn, 'K5', 'Indicação: quem estava zerado na sexta, por supervisor')
        pn.add_chart(grafico_barras(aux, base_col + 1, base_col, 1, fim, (CRITICO, BOM), 'bar', alt, 15, True), 'K6')
        prox = 6 + int(alt / 0.62) + 1
    else:
        titulo(pn, f'K{prox}', 'Conta aberta: quem estava sem conta na sexta, por supervisor')
        pn.add_chart(grafico_barras(aux, base_col + 1, base_col, 1, fim, (CRITICO, BOM), 'bar', alt, 15, True), f'K{prox + 1}')
pn[f'B{CULT + 34}'] = ('Como ler: "Saíram" = estavam sem nenhuma indicação no mês na sexta e indicaram até hoje; '
                       '"Abriram 1ª conta" = estavam sem conta aberta no mês na sexta e abriram até hoje.')
pn[f'B{CULT + 34}'].font = f(9, color=MUDA, italic=True)

# ─── Novatos (em experiência) ─────────────────────────────────────────
titulo(nv, 'B2', 'Novatos em experiência: indicação e conta aberta, sexta x hoje', 18)
nv['B3'] = ('Em experiência = até 90 dias de casa até o fim do mês (mesma régua do boletim). '
            'Quem foi admitido depois de sexta aparece como "entrou depois de sexta" e não entra nas colunas de sexta.')
nv['B3'].font = f(9, color=MUDA, italic=True)
nv.column_dimensions['A'].width = 2
for c, w in zip('BCDEFGHIJKL', (34, 36, 14, 30, 11, 11, 32, 11, 11, 28, 3)):
    nv.column_dimensions[c].width = w

sup_nov = (nov.assign(z=(nov['Indicacoes'] == 0) | (nov['Contas abertas'] == 0))
           .groupby('Supervisor')['z'].sum().sort_values(ascending=False))
sup_nov = sup_nov[sup_nov > 0].index.tolist()
PS = 18
LI = PS + len(sup_nov) + 4
ncols = ['Supervisor', 'Consultor', 'Tempo de casa', 'Evolução indicação', 'Indicações sexta', 'Indicações hoje',
         'Evolução conta aberta', 'Contas abertas sexta', 'Contas abertas hoje', 'Coordenador']
titulo(nv, f'B{LI - 1}', 'Todos os novatos (zerados primeiro)')
cabecalho(nv, LI, 2, ncols, esquerda=(0, 1, 2, 3, 6, 9))
r = LI + 1
for _, x in nov.iterrows():
    nb = x['Na base sexta']
    vals = [x['Supervisor'], x['Consultor'], x['Tempo de casa'], x['EvoInd'],
            int(x['Indicacoes sexta']) if nb else '-', int(x['Indicacoes']), x['EvoCta'],
            int(x['Contas abertas sexta']) if nb else '-', int(x['Contas abertas']), x['Coordenador']]
    for i, v in enumerate(vals, start=2):
        nv.cell(r, i, v)
    linha_dados(nv, r, 2, 11, 99)
    for i in (6, 7, 9, 10):
        nv.cell(r, i).alignment = Alignment(horizontal='center')
    r += 1
NULT = r - 1
nv.auto_filter.ref = f'B{LI}:K{NULT}'
pinta_evolucao(nv, 'E', LI + 1, NULT, IND_RUIM, IND_BOM, IND_NEUTRO)
pinta_evolucao(nv, 'H', LI + 1, NULT, CTA_RUIM, CTA_BOM, CTA_NEUTRO)


def nr(col):
    return f'${col}${LI + 1}:${col}${NULT}'


nv['B5'] = 'INDICAÇÃO'
nv['B5'].font = f(9, True, AZUL)
cartao(nv, 'B', 'B', 6, 'Novatos em experiência', f'=COUNTA({nr("E")})', TINTA, NEUTRO_BG)
cartao(nv, 'C', 'C', 6, 'Zerados na sexta', f'=COUNTIF({nr("F")},0)', TINTA, NEUTRO_BG)
cartao(nv, 'D', 'E', 6, 'Zerados hoje', f'=COUNTIF({nr("G")},0)', CRITICO_TXT, CRITICO_BG)
cartao(nv, 'F', 'G', 6, 'Saíram dos zerados', f'=COUNTIF({nr("E")},"Saiu dos zerados")', BOM_TXT, BOM_BG)
nv['B9'] = 'CONTA ABERTA'
nv['B9'].font = f(9, True, AZUL)
cartao(nv, 'B', 'B', 10, 'Admitidos depois de sexta',
       f'=COUNTIF({nr("E")},"Zerado (entrou depois de sexta)")+COUNTIF({nr("E")},"Indicou (entrou depois de sexta)")',
       TINTA, NEUTRO_BG)
cartao(nv, 'C', 'C', 10, 'Sem conta na sexta', f'=COUNTIF({nr("I")},0)', TINTA, NEUTRO_BG)
cartao(nv, 'D', 'E', 10, 'Sem conta hoje', f'=COUNTIF({nr("J")},0)', CRITICO_TXT, CRITICO_BG)
cartao(nv, 'F', 'G', 10, 'Abriram a 1ª conta', f'=COUNTIF({nr("H")},"Abriu 1ª conta")', BOM_TXT, BOM_BG)
nv['B13'] = (f'="Dos zerados de hoje, "&COUNTIF({nr("E")},"Zerado (entrou depois de sexta)")&'
             f'" foram admitidos depois de sexta. Sem eles, os zerados de indicação ficariam em "&'
             f'(D7-COUNTIF({nr("E")},"Zerado (entrou depois de sexta)"))&" e os sem conta em "&'
             f'(D11-COUNTIF({nr("H")},"Sem conta (entrou depois de sexta)"))&"."')
nv['B13'].font = f(10, color=TINTA2)

titulo(nv, 'B15', 'Por supervisor (com novato zerado em indicação ou conta)')
nv['D16'] = 'INDICAÇÃO'
nv['G16'] = 'CONTA ABERTA'
for c in ('D16', 'G16'):
    nv[c].font = f(9, True, AZUL)
cabecalho(nv, PS - 1, 2, ['Supervisor', 'Novatos', 'Zerados sexta', 'Zerados hoje', 'Saíram',
                          'Sem conta sexta', 'Sem conta hoje', 'Abriram 1ª conta'], esquerda=(0,))
SU, EVI, EVC = nr('B'), nr('E'), nr('H')
for k, s in enumerate(sup_nov, start=PS):
    nv.cell(k, 2, s)
    nv.cell(k, 3, f'=COUNTIF({SU},$B{k})')
    nv.cell(k, 4, f'=COUNTIFS({SU},$B{k},{nr("F")},0)')
    nv.cell(k, 5, f'=COUNTIFS({SU},$B{k},{nr("G")},0)')
    nv.cell(k, 6, f'=COUNTIFS({SU},$B{k},{EVI},"Saiu dos zerados")')
    nv.cell(k, 7, f'=COUNTIFS({SU},$B{k},{nr("I")},0)')
    nv.cell(k, 8, f'=COUNTIFS({SU},$B{k},{nr("J")},0)')
    nv.cell(k, 9, f'=COUNTIFS({SU},$B{k},{EVC},"Abriu 1ª conta")')
    linha_dados(nv, k, 2, 9, 3)
    for c in (5, 8):
        nv.cell(k, c).font = f(10, True, CRITICO_TXT)
    for c in (6, 9):
        nv.cell(k, c).font = f(10, True, BOM_TXT)
PSU = PS + len(sup_nov) - 1
# gráficos dos novatos (aba oculta)
for base_col, cols_val in ((20, ('E', 'F')), (24, ('H', 'I'))):
    aux.cell(1, base_col, 'Supervisor')
    aux.cell(1, base_col + 1, 'Zerados hoje' if base_col == 20 else 'Sem conta hoje')
    aux.cell(1, base_col + 2, 'Saíram' if base_col == 20 else 'Abriram 1ª conta')
    for k, s in enumerate(sup_nov, start=2):
        aux.cell(k, base_col, nome_curto(s))
        aux.cell(k, base_col + 1, f'=Novatos!{cols_val[0]}{PS + k - 2}')
        aux.cell(k, base_col + 2, f'=Novatos!{cols_val[1]}{PS + k - 2}')
        for cc in (base_col + 1, base_col + 2):
            aux.cell(k, cc).number_format = SEM_ZERO
AN = 1 + len(sup_nov)
alt_n = max(6.0, (LI - PS) * 0.5 / 2)
titulo(nv, 'K5', 'Indicação: novatos zerados hoje x que saíram')
nv.add_chart(grafico_barras(aux, 21, 20, 1, AN, (CRITICO, BOM), 'bar', 0.42 * len(sup_nov) + 1.5, 14, True), 'K6')
lin2 = 6 + int((0.42 * len(sup_nov) + 1.5) / 0.5) + 2
titulo(nv, f'K{lin2}', 'Conta aberta: novatos sem conta hoje x que abriram')
nv.add_chart(grafico_barras(aux, 25, 24, 1, AN, (CRITICO, BOM), 'bar', 0.42 * len(sup_nov) + 1.5, 14, True), f'K{lin2 + 1}')

wb.active = 0
try:
    wb.save(ARQ)
except PermissionError:  # aberto no Excel: salva ao lado em vez de fechar o arquivo
    ARQ = ARQ.with_name(ARQ.stem + '_conta_aberta.xlsx')
    wb.save(ARQ)
print(ARQ)
