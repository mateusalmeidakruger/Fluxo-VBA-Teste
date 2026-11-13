#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GERADOR do Dashboard de Zerados (Almeida Kruger).

NAO e comparativo. Nao tem mes anterior, nao tem crescimento, nao tem ritmo.
A pergunta e uma so: quantos executivos estao ZERADOS na janela do mes
corrente, e qual o PESO PROPORCIONAL desse zerado em cada equipe.

Fonte: FVE do Parceiro Santander (mesma camada de dados do comparativo,
Codigo/fve_core.py).

  - Indicacoes    -> DATA INDICACAO dentro da janela
  - Contas abertas-> STATUS "Conta Aberta" + DATA ULTIMA ATUALIZACAO na janela

Janela: dias uteis ja decorridos do mes corrente (hoje nunca entra).

Base de pessoas: TIME ATIVO (Cargo CONSULTOR, sem desligamento e Situacao
vazia). Nao entram desligados, ferias, afastamento e gestante.

Tres recortes de zerado:
  - zerado de indicacoes
  - zerado de contas abertas
  - zerado nos dois

Abas: Geral Presencial -> 5 coordenacoes presenciais -> Remoto.
Cada aba dos coordenadores tem filtro em cascata de supervisao e executivo.
"""
import os, json
from datetime import date

import pandas as pd

from fve_core import (ANO, MES_ATUAL, MES_NOME, SAIDA, FVE, UA,
                      janela, time_ativo, titulo, norm)

# ============================================================================
# 1. JANELA
# ============================================================================
DU_A, _ = janela()
IA, FA = DU_A[0], DU_A[-1]
N_DU = len(DU_A)
MES_A = MES_NOME[MES_ATUAL]
MES_A_CAP = MES_A.capitalize()
DU_LABEL = "1 dia útil" if N_DU == 1 else f"{N_DU} dias úteis"
JANELA_TXT = (f"{IA:%d/%m}" if N_DU == 1 else f"{IA:%d/%m} a {FA:%d/%m}")

# ============================================================================
# 2. BASE DE PESSOAS E CONTAGEM POR EXECUTIVO
# ============================================================================
TA = time_ativo(UA).drop_duplicates('cpf').copy()

_m_ind = (FVE['dt_indic'] >= IA) & (FVE['dt_indic'] <= FA)
_m_ca = (FVE['dt_atu'] >= IA) & (FVE['dt_atu'] <= FA) & FVE['conta_aberta']

IND_CPF = FVE[_m_ind].groupby('cpf')['cnpj'].nunique()
CA_CPF = FVE[_m_ca].groupby('cpf')['cnpj'].nunique()

TA['ind'] = TA['cpf'].map(IND_CPF).fillna(0).astype(int)
TA['ca'] = TA['cpf'].map(CA_CPF).fillna(0).astype(int)
TA['superv'] = TA['Nome_Supervisor'].fillna('SEM SUPERVISAO')
TA['coord'] = TA['Nome_Coordenador'].fillna('SEM COORDENACAO')

# CNPJ lancado por CPF que nao e do time ativo de executivos
_cpfs_ta = set(TA['cpf'])
FORA_IND = FVE[_m_ind & ~FVE['cpf'].isin(_cpfs_ta)]['cnpj'].nunique()
FORA_CA = FVE[_m_ca & ~FVE['cpf'].isin(_cpfs_ta)]['cnpj'].nunique()
TOT_IND = FVE[_m_ind]['cnpj'].nunique()
TOT_CA = FVE[_m_ca]['cnpj'].nunique()

COORD_PRESENCIAIS = sorted(
    UA[(UA['Cargo'] == 'COORDENADOR/GERENTE') & (UA['projeto'] == 'Presencial')]['NomeUsuario'].unique())
COORD_REMOTO = sorted(
    UA[(UA['Cargo'] == 'CONSULTOR') & (UA['projeto'] == 'Remoto')]['Nome_Coordenador'].dropna().unique())

# ============================================================================
# 3. AGREGACAO
# ============================================================================
def agrega(df):
    """Contagens de zerados de um conjunto de pessoas."""
    base = len(df)
    z_ind = int((df['ind'] == 0).sum())
    z_ca = int((df['ca'] == 0).sum())
    z_amb = int(((df['ind'] == 0) & (df['ca'] == 0)).sum())
    return {
        'base': base,
        'z_ind': z_ind, 'z_ca': z_ca, 'z_amb': z_amb,
        'p_ind': (z_ind / base * 100) if base else 0.0,
        'p_ca': (z_ca / base * 100) if base else 0.0,
        'p_amb': (z_amb / base * 100) if base else 0.0,
        'ind': int(df['ind'].sum()), 'ca': int(df['ca'].sum()),
    }

def grupos(df, col):
    """Uma linha por grupo, da maior para a menor proporcao de zerado de contas."""
    out = []
    for k, g in df.groupby(col):
        r = agrega(g)
        r['nome'] = k
        out.append(r)
    out.sort(key=lambda r: (-r['p_ca'], -r['p_amb'], -r['base']))
    return out

def situacao(ind, ca):
    if ind == 0 and ca == 0:
        return 'ambos'
    if ca == 0:
        return 'conta'
    if ind == 0:
        return 'indic'
    return 'ok'

_ORD_SIT = {'ambos': 0, 'conta': 1, 'indic': 2, 'ok': 3}

def pessoas_json(df):
    reg = []
    for _, r in df.iterrows():
        reg.append({
            'n': titulo(r['NomeUsuario']),
            's': titulo(r['superv']),
            'c': titulo(r['coord']),
            'i': int(r['ind']), 'a': int(r['ca']),
            'z': situacao(int(r['ind']), int(r['ca'])),
        })
    reg.sort(key=lambda p: (_ORD_SIT[p['z']], p['a'], p['i'], p['n']))
    return reg

# ============================================================================
# 4. HELPERS DE FORMATO
# ============================================================================
def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def pct(v, casas=1):
    return f"{v:.{casas}f}%".replace('.', ',')

def ppt(v):
    """Diferenca entre percentuais e sempre em pontos percentuais."""
    return f"{v:.1f}".replace('.', ',') + ' pontos percentuais'

def plural(n, sing, plu):
    return sing if n == 1 else plu

def lista_nomes(nomes, limite=5):
    nomes = [titulo(n) for n in nomes]
    if len(nomes) <= limite:
        if len(nomes) <= 1:
            return ''.join(nomes)
        return ', '.join(nomes[:-1]) + ' e ' + nomes[-1]
    return ', '.join(nomes[:limite]) + f" e mais {len(nomes)-limite}"

def cor_sev(p, media):
    """Vermelho acima da media, verde abaixo, ambar em cima da media."""
    if p == 0:
        return 'green'
    if p >= media + 5:
        return 'red'
    if p <= media - 5:
        return 'green'
    return 'amber'

# ============================================================================
# 5. COMPONENTES HTML
# ============================================================================
def head_tab(titulo_h1, subtitulo, base):
    sub = f'<p class="p" style="margin-bottom:6px;font-style:italic">{subtitulo}</p>' if subtitulo else ''
    return f"""<div class="head"><h1>{titulo_h1}</h1>{sub}<p class="p">
<span class="pill">{MES_A_CAP} de {ANO}</span>
<span class="pill fve">Fonte: FVE Parceiro Santander</span>
<span class="pill du">{DU_LABEL} &middot; {JANELA_TXT}</span>
<span class="pill dutot">Time ativo: {base} {plural(base, 'executivo', 'executivos')}</span></p></div>"""

def card_zerado(titulo_card, cor, sub, qtd, base, p, media=None):
    ref = ''
    if media is not None:
        d = p - media
        if abs(d) < 0.05:
            ref = f'<div class="kc-ref">Na média do presencial</div>'
        else:
            sinal = 'acima' if d > 0 else 'abaixo'
            cls = 'up' if d > 0 else 'down'
            ref = (f'<div class="kc-ref {cls}">{ppt(abs(d))} {sinal} da média do presencial '
                   f'({pct(media)})</div>')
    w = min(100.0, p)
    return f"""<div class="kcard" style="border-top-color:{cor}">
<div class="kc-head"><span class="kc-t" style="color:{cor}">{titulo_card}</span></div>
<div class="kc-sub">{sub}</div>
<div class="kc-big" style="color:{cor}">{pct(p)}</div>
<div class="kc-abs"><b>{qtd}</b> de {base} {plural(base, 'executivo', 'executivos')}</div>
<div class="kc-track"><div class="kc-fill" style="width:{w:.1f}%;background:{cor}"></div></div>
{ref}
</div>"""

def bloco_numeros(g, nota, media=None):
    m_ind = media['p_ind'] if media else None
    m_ca = media['p_ca'] if media else None
    m_amb = media['p_amb'] if media else None
    return f"""<div class="sec"><h2>Quadro de zerados</h2>
<p class="sh">Executivos do time ativo sem nenhum registro na janela de {DU_LABEL} de {MES_A}, de {JANELA_TXT}</p>
<div class="kgrid3">
{card_zerado('Zerados de indicações', '#2b6cb0', 'Nenhuma indicação lançada na janela', g['z_ind'], g['base'], g['p_ind'], m_ind)}
{card_zerado('Zerados de contas abertas', '#c0392b', 'Nenhuma conta aberta na janela', g['z_ca'], g['base'], g['p_ca'], m_ca)}
{card_zerado('Zerados nos dois', '#7c2d12', 'Nem indicação nem conta aberta', g['z_amb'], g['base'], g['p_amb'], m_amb)}
</div>
<p class="kc-note">{nota}</p>
<p class="kc-note"><b>Base de pessoas:</b> só executivos do time ativo, ou seja, sem desligamento e com a situação vazia na base de usuários. Não entram desligados, férias, afastamento e gestante, então o percentual mede quem estava de fato em condição de produzir.</p>
</div>"""

def barra_pct(label, p, qtd, base, escala, media, largura_lbl=None):
    w = 0 if escala <= 0 else min(100.0, p / escala * 100)
    mk = ''
    if media is not None and escala > 0:
        mp = min(100.0, media / escala * 100)
        mk = f'<span class="bar-mark" style="left:{mp:.1f}%"></span>'
    cor = cor_sev(p, media if media is not None else p)
    return (f'<div class="bar-line"><div class="bar-lbl">{esc(label)}'
            f'<span class="bar-cnt">{qtd} de {base}</span></div>\n'
            f'<div class="bar-track">{mk}<div class="bar-fill {cor}" style="width:{w:.1f}%"></div>\n'
            f'<span class="bar-val">{pct(p)}</span></div></div>')

def grafico_prop(titulo_g, rows, campo_p, campo_q, media):
    escala = max([r[campo_p] for r in rows] + [media, 10]) * 1.18
    ordenado = sorted(rows, key=lambda r: -r[campo_p])
    corpo = ''.join(barra_pct(titulo(r['nome']), r[campo_p], r[campo_q], r['base'], escala, media)
                    for r in ordenado)
    return f"""<div>
<div class="rc-t">{titulo_g}</div>
{corpo}
</div>"""

def bloco_proporcao(rows, media, rotulo_nivel):
    return f"""<div class="sec"><h2>Peso proporcional do zerado <span class="cap-r">Da maior para a menor proporção</span></h2>
<p class="sh">Percentual de executivos zerados dentro de cada {rotulo_nivel}, para comparar equipes de tamanhos diferentes</p>
<div class="howto"><b>Como ler:</b> a barra mostra o percentual de executivos zerados dentro da própria equipe, não o número absoluto. Uma equipe de 50 pessoas com 10 zeradas está em 20%, e uma de 100 com as mesmas 10 está em 10%, então a primeira é a mais frágil mesmo tendo o mesmo número. O traço vertical marca a média de referência ({pct(media['p_ca'])} em contas abertas e {pct(media['p_amb'])} nos dois). Barra vermelha está acima da média, verde abaixo, âmbar em cima dela.</div>
<div class="rgrid">
{grafico_prop('Zerados de contas abertas', rows, 'p_ca', 'z_ca', media['p_ca'])}
{grafico_prop('Zerados nos dois', rows, 'p_amb', 'z_amb', media['p_amb'])}
</div></div>"""

def tabela(rows, total, rotulo_col, rotulo_total):
    th = f"""<table><thead><tr>
<th>{rotulo_col}</th><th>Time ativo</th>
<th class="sep">Zerados de<br>indicações</th><th class="pctc">Percentual</th>
<th class="sep">Zerados de<br>contas abertas</th><th class="pctc">Percentual</th>
<th class="sep">Zerados<br>nos dois</th><th class="pctc">Percentual</th>
<th class="sep">Indicações<br>na janela</th><th>Contas abertas<br>na janela</th>
</tr></thead><tbody>"""
    corpo = []
    for r in rows:
        corpo.append(
            f'<tr><td class="nm">{esc(titulo(r["nome"]))}</td><td>{r["base"]}</td>'
            f'<td class="sep">{r["z_ind"]}</td><td class="pctc {cor_sev(r["p_ind"], total["p_ind"])}">{pct(r["p_ind"])}</td>'
            f'<td class="sep">{r["z_ca"]}</td><td class="pctc {cor_sev(r["p_ca"], total["p_ca"])}">{pct(r["p_ca"])}</td>'
            f'<td class="sep">{r["z_amb"]}</td><td class="pctc {cor_sev(r["p_amb"], total["p_amb"])}">{pct(r["p_amb"])}</td>'
            f'<td class="sep">{r["ind"]}</td><td>{r["ca"]}</td></tr>')
    corpo.append(
        f'<tr class="tot"><td class="nm">{rotulo_total}</td><td>{total["base"]}</td>'
        f'<td class="sep">{total["z_ind"]}</td><td class="pctc">{pct(total["p_ind"])}</td>'
        f'<td class="sep">{total["z_ca"]}</td><td class="pctc">{pct(total["p_ca"])}</td>'
        f'<td class="sep">{total["z_amb"]}</td><td class="pctc">{pct(total["p_amb"])}</td>'
        f'<td class="sep">{total["ind"]}</td><td>{total["ca"]}</td></tr>')
    menores = [r for r in rows if r['base'] <= 6]
    nota_peq = ''
    if menores:
        piores_peq = min(r['base'] for r in menores)
        nota_peq = (f'<p class="kc-note"><b>Equipes pequenas amplificam o percentual:</b> '
                    f'{len(menores)} {plural(len(menores), "equipe tem", "equipes têm")} 6 executivos ou menos, '
                    f'e na menor delas, com {piores_peq}, cada zerado vale '
                    f'{ppt(100 / piores_peq)}. Ler o percentual sempre junto com o tamanho do time ativo.</p>')
    return f"""<div class="sec"><h2>Zerados por {rotulo_col.lower()} <span class="cap-r">Da maior para a menor proporção de zerado de contas abertas</span></h2>
<p class="sh">Quantidade e percentual de executivos zerados, com o volume da janela ao lado para contexto</p>
{th}{''.join(corpo)}</tbody></table>
<p class="kc-note"><b>Indicações e contas abertas na janela</b> são a soma do que os executivos do time ativo registraram, contando CNPJ único por pessoa. Serve de contexto, não é o total da equipe no FVE.</p>
{nota_peq}</div>"""

def bloco_detalhe(idx, com_coord):
    sel_coord = ''
    if com_coord:
        sel_coord = (f'<div class="fg"><label>Coordenação</label>'
                     f'<select id="f{idx}c" onchange="onCoord({idx})"><option value="">Todas</option></select></div>')
    return f"""<div class="sec"><h2>Detalhamento por executivo</h2>
<p class="sh">Filtre por supervisão e por executivo. Ao escolher uma supervisão, a lista de executivos passa a mostrar só a equipe dela</p>
<div class="filtros">
{sel_coord}
<div class="fg"><label>Supervisão</label><select id="f{idx}s" onchange="onSup({idx})"><option value="">Todas</option></select></div>
<div class="fg"><label>Executivo</label><select id="f{idx}e" onchange="render({idx})"><option value="">Todos</option></select></div>
<div class="fg"><label>Situação</label><select id="f{idx}z" onchange="render({idx})">
<option value="">Todas as situações</option>
<option value="ambos">Zerado nos dois</option>
<option value="conta">Sem conta aberta</option>
<option value="indic">Sem indicação</option>
<option value="ok">Produziu nos dois</option>
</select></div>
<button class="fclear" onclick="limpar({idx})">Limpar filtros</button>
</div>
<div class="fresumo" id="r{idx}"></div>
<table class="det"><thead><tr>
<th>Executivo</th><th>Supervisão</th><th>Indicações</th><th>Contas abertas</th><th>Situação</th>
</tr></thead><tbody id="t{idx}"></tbody></table>
<p class="kc-note"><b>Sobre a atribuição:</b> o FVE liga o registro à pessoa pelo CPF do promotor. Quando o executivo lança a indicação pelo login do supervisor ou do coordenador, o registro fica no CPF de quem lançou, então esse executivo aparece zerado aqui. Na janela de {JANELA_TXT}, {FORA_IND} de {TOT_IND} {plural(TOT_IND, 'indicação', 'indicações')} e {FORA_CA} de {TOT_CA} {plural(TOT_CA, 'conta aberta', 'contas abertas')} vieram de CPFs fora do time ativo de executivos, entre supervisores, coordenadores, afastados e desligados.</p>
</div>"""

def card_pa(cor, titulo_pa, texto):
    return f'<div class="pa" style="border-left-color:{cor}"><h3>{titulo_pa}</h3><p>{texto}</p></div>'

def bloco_atencao(cards):
    return f"""<div class="sec"><h2>Pontos de atenção</h2>
<p class="sh">Leitura da fragilidade das equipes na janela</p>
<div class="cards2">{''.join(cards[:6])}</div></div>"""

# ============================================================================
# 6. PONTOS DE ATENCAO
# ============================================================================
def pontos_atencao(total, rows, rotulo_grupo, rotulo_linhas, pessoas):
    cards = []

    # 1. Leitura geral
    cards.append(card_pa('#1f2733', 'Onde a janela deixa o time',
        f"{rotulo_grupo} tem {total['base']} {plural(total['base'], 'executivo', 'executivos')} no time ativo. "
        f"Na janela de {DU_LABEL}, {total['z_ca']} não abriram nenhuma conta ({pct(total['p_ca'])}), "
        f"{total['z_ind']} não fizeram nenhuma indicação ({pct(total['p_ind'])}) e "
        f"{total['z_amb']} não registraram nada nas duas frentes ({pct(total['p_amb'])})."))

    if rows:
        por_pct = sorted(rows, key=lambda r: -r['p_ca'])
        por_abs = sorted(rows, key=lambda r: -r['z_ca'])
        pior = por_pct[0]
        melhor = por_pct[-1]

        # 2. Pior proporcao
        cards.append(card_pa('#c0392b', 'Fragilidade mais alta em proporção',
            f"{titulo(pior['nome'])} tem {pct(pior['p_ca'])} do time sem nenhuma conta aberta, "
            f"{pior['z_ca']} de {pior['base']} {plural(pior['base'], 'executivo', 'executivos')}. "
            f"É a maior proporção entre as {rotulo_linhas} e está "
            f"{ppt(abs(pior['p_ca'] - total['p_ca']))} acima da média geral "
            f"({pct(total['p_ca'])})."))

        # 3. Absoluto contra proporcional
        if por_abs[0]['nome'] != pior['nome']:
            maior = por_abs[0]
            cards.append(card_pa('#d99404', 'Volume e proporção apontam para lados diferentes',
                f"{titulo(maior['nome'])} tem o maior número absoluto de zerados de contas abertas, "
                f"{maior['z_ca']} pessoas, mas em cima de um time de {maior['base']}, o que dá "
                f"{pct(maior['p_ca'])}. {titulo(pior['nome'])} tem {pior['z_ca']} zerados em um time de "
                f"{pior['base']} e chega a {pct(pior['p_ca'])}. O esforço de recuperação em massa está em "
                f"{titulo(maior['nome'])}, mas o risco estrutural está em {titulo(pior['nome'])}."))

        # 4. Acima da media
        acima = [r for r in rows if r['p_ca'] > total['p_ca'] + 0.05]
        if acima and len(acima) < len(rows):
            cards.append(card_pa('#c0392b', f"Acima da média em contas abertas zeradas",
                f"{lista_nomes([r['nome'] for r in acima])} "
                f"{plural(len(acima), 'está', 'estão')} acima da média de {pct(total['p_ca'])} de "
                f"executivos sem conta aberta. Juntas somam {sum(r['z_ca'] for r in acima)} pessoas zeradas "
                f"em um time de {sum(r['base'] for r in acima)}."))

        # 5. Zerado nos dois concentrado
        amb = sorted([r for r in rows if r['z_amb'] > 0], key=lambda r: -r['p_amb'])
        if amb:
            top = amb[0]
            cards.append(card_pa('#7c2d12', 'Zerado nos dois é o caso mais grave',
                f"São {total['z_amb']} {plural(total['z_amb'], 'executivo', 'executivos')} sem indicação e sem "
                f"conta aberta na janela, {pct(total['p_amb'])} do time ativo. A maior concentração está em "
                f"{titulo(top['nome'])}, com {top['z_amb']} de {top['base']} ({pct(top['p_amb'])}). "
                f"Esse grupo não é problema de conversão, é ausência de entrada de funil."))

        # 6. Melhor proporcao
        if melhor['nome'] != pior['nome']:
            cards.append(card_pa('#1a7f4b', 'Melhor cobertura da janela',
                f"{titulo(melhor['nome'])} tem a menor proporção de zerado de contas abertas, "
                f"{pct(melhor['p_ca'])}, com {melhor['base'] - melhor['z_ca']} de {melhor['base']} "
                f"{plural(melhor['base'], 'executivo', 'executivos')} entregando conta na janela. "
                f"Serve de referência de rotina para as demais {rotulo_linhas}."))

    # 7. Zerado de indicacao e zerado nos dois sao o mesmo grupo
    if total['z_ind'] > 0 and total['z_ind'] == total['z_amb']:
        cards.append(card_pa('#2b6cb0', 'Quem não indicou também não abriu',
            f"Os {total['z_ind']} {plural(total['z_ind'], 'executivo', 'executivos')} sem indicação são "
            f"exatamente os mesmos que estão sem conta aberta, por isso os dois recortes têm o mesmo número. "
            f"Ninguém abriu conta na janela sem ter lançado ao menos uma indicação nela, o que mostra que o "
            f"ciclo do FVE está rápido e que conta aberta na janela depende de funil alimentado na janela."))

    # 8. Quem indicou e nao converteu
    so_conta = [p for p in pessoas if p['z'] == 'conta']
    if so_conta:
        cards.append(card_pa('#2b6cb0', 'Indicou e não converteu',
            f"{len(so_conta)} {plural(len(so_conta), 'executivo', 'executivos')} "
            f"{plural(len(so_conta), 'lançou indicação', 'lançaram indicação')} na janela mas "
            f"{plural(len(so_conta), 'não abriu', 'não abriram')} nenhuma conta. "
            f"Aqui o funil existe e o problema é conversão, o que é uma conversa diferente da que se tem "
            f"com quem está zerado nos dois."))

    return bloco_atencao(cards)

def manchete(total):
    return (f"{total['z_ca']} de {total['base']} {plural(total['base'], 'executivo', 'executivos')} do time ativo "
            f"({pct(total['p_ca'])}) não abriram nenhuma conta em {JANELA_TXT}. "
            f"Sem nenhuma indicação são {total['z_ind']} ({pct(total['p_ind'])}) e "
            f"zerados nas duas frentes são {total['z_amb']} ({pct(total['p_amb'])}).")

# ============================================================================
# 7. ABAS
# ============================================================================
def aba_geral(idx):
    df = TA[TA['projeto'] == 'Presencial']
    total = agrega(df)
    rows = [r for r in grupos(df, 'coord') if r['nome'] in COORD_PRESENCIAIS]
    outros = [r for r in grupos(df, 'coord') if r['nome'] not in COORD_PRESENCIAIS]
    nota = (f"<b>Janela:</b> {DU_LABEL} de {MES_A}, de {JANELA_TXT}. O dia de hoje não entra porque "
            f"ainda está sendo produzido.")
    if outros:
        nota += (f" {sum(r['base'] for r in outros)} executivos aparecem em coordenações fora das cinco "
                 f"presenciais e entram no total, mas não têm linha própria na tabela.")
    pessoas = pessoas_json(df)
    return (head_tab('Geral Presencial', 'Consolidado das coordenações presenciais, sem Remoto', total['base'])
            + f'<div class="manch"><span class="manch-k">Leitura da janela</span>{manchete(total)}</div>'
            + bloco_numeros(total, nota)
            + tabela(rows, total, 'Coordenação', 'Total Presencial')
            + bloco_proporcao(rows, total, 'coordenação')
            + bloco_detalhe(idx, com_coord=True)
            + pontos_atencao(total, rows, 'O presencial', 'coordenações', pessoas)), pessoas

def aba_coordenador(idx, coord, projeto, media):
    df = TA[TA['coord'] == coord]
    total = agrega(df)
    rows = grupos(df, 'superv')
    nota = (f"<b>Janela:</b> {DU_LABEL} de {MES_A}, de {JANELA_TXT}. O dia de hoje não entra porque "
            f"ainda está sendo produzido.")
    pessoas = pessoas_json(df)
    ref = media if projeto == 'Presencial' else None
    return (head_tab(f"{titulo(coord)} &middot; {projeto}", None, total['base'])
            + f'<div class="manch"><span class="manch-k">Leitura da janela</span>{manchete(total)}</div>'
            + bloco_numeros(total, nota, ref)
            + tabela(rows, total, 'Supervisão', 'Total da coordenação')
            + bloco_proporcao(rows, total, 'supervisão')
            + bloco_detalhe(idx, com_coord=False)
            + pontos_atencao(total, rows, 'A coordenação', 'supervisões', pessoas)), pessoas

# ============================================================================
# 8. CSS E JS
# ============================================================================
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
.pill.fve{background:#e0f2fe;color:#0369a1;font-weight:700}
.pill.dutot{background:#f0e6ff;color:#5b21b6;font-weight:700}
.manch{background:#1f2733;color:#fff;border-radius:14px;padding:16px 20px;margin:14px 0 4px;font-size:15px;line-height:1.55;font-weight:500}
.manch-k{display:block;font-size:11px;font-weight:800;letter-spacing:1px;text-transform:uppercase;color:#8ea0c4;margin-bottom:6px}
.sec{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px 24px;margin:16px 0;box-shadow:0 1px 2px rgba(20,30,50,.03)}
.sec h2{font-size:18px;margin:0 0 4px;letter-spacing:-.2px}
.sec .sh{color:var(--mut);font-size:13px;margin:0 0 18px}
.kgrid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.kc-note{font-size:12.5px;color:var(--mut);margin:12px 2px 0;line-height:1.6}
.kc-note b{color:var(--ink)}
.kcard{border:1px solid var(--line);border-top:3px solid #ccc;border-radius:12px;padding:14px 16px;background:#fff;display:flex;flex-direction:column}
.kc-head{display:flex;align-items:center;justify-content:space-between;gap:8px}
.kc-t{font-size:12.5px;font-weight:800;text-transform:uppercase;letter-spacing:.4px;line-height:1.3}
.kc-sub{font-size:11px;color:#9aa4b1;margin:3px 0 10px}
.kc-big{font-size:34px;font-weight:800;letter-spacing:-1.2px;line-height:1}
.kc-abs{font-size:12.5px;color:var(--mut);margin:6px 0 10px}
.kc-abs b{color:var(--ink);font-weight:800}
.kc-track{background:#eef1f5;border-radius:5px;height:10px;overflow:hidden}
.kc-fill{height:100%;border-radius:5px}
.kc-ref{font-size:11.5px;font-weight:700;margin-top:9px;color:#6b7684}
.kc-ref.up{color:#c0392b}.kc-ref.down{color:#1a7f4b}
.rgrid{display:grid;grid-template-columns:1fr 1fr;gap:26px}
.rc-t{font-weight:700;font-size:14px;text-align:center;margin-bottom:14px}
.bar-line{margin:9px 0}
.bar-lbl{font-size:12px;color:var(--mut);margin-bottom:4px;display:flex;justify-content:space-between;gap:8px}
.bar-cnt{color:#9aa4b1;font-weight:600;white-space:nowrap}
.bar-track{position:relative;background:#f0f2f6;border-radius:6px;height:24px;display:flex;align-items:center;overflow:hidden}
.bar-fill{height:100%;border-radius:6px}
.bar-fill.green{background:#1a7f4b}.bar-fill.amber{background:#d99404}.bar-fill.red{background:#c0392b}
.bar-mark{position:absolute;top:0;bottom:0;width:2px;background:#1f2733;opacity:.55;z-index:2}
.bar-val{position:absolute;right:8px;font-size:12.5px;font-weight:700;z-index:3}
.howto{background:#eef2f7;border-radius:10px;padding:12px 16px;font-size:13px;line-height:1.6;margin-bottom:18px;color:#3b4655}
.cards2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.pa{border:1px solid var(--line);border-left:4px solid;border-radius:12px;padding:14px 16px}
.pa h3{margin:0 0 6px;font-size:15px}
.pa p{margin:0;font-size:13px;color:#4b5563;line-height:1.6}
table{width:100%;border-collapse:collapse;font-size:13px}
thead th{background:#eef1f7;color:#42506b;font-weight:700;text-align:center;padding:10px 7px;font-size:11.5px;vertical-align:bottom;line-height:1.25}
thead th:first-child{text-align:left;border-radius:8px 0 0 8px}
thead th:last-child{border-radius:0 8px 8px 0}
thead th.sep{border-left:1px solid #dfe4ee}
thead th.pctc{background:#e3ebf5}
tbody td{text-align:center;padding:9px 7px;border-bottom:1px solid var(--line)}
tbody td.nm{text-align:left;font-weight:600}
td.sep{border-left:1px solid var(--line)}
td.pctc{background:#f2f6fc;font-weight:800}
td.pctc.red{color:#c0392b}td.pctc.amber{color:#a56a00}td.pctc.green{color:#1a7f4b}
tr.tot td{border-top:2px solid #cfd6e2;border-bottom:none;font-weight:800;padding-top:14px}
tr.tot td.pctc{background:#e3ebf5}
.cap-r{font-size:11px;color:var(--mut);float:right;font-weight:600}
.filtros{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end;background:#f7f9fc;border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:14px}
.fg{display:flex;flex-direction:column;gap:5px;min-width:190px;flex:1}
.fg label{font-size:10.5px;font-weight:800;text-transform:uppercase;letter-spacing:.4px;color:#6b7684}
.fg select{font-size:13px;padding:8px 10px;border:1px solid #d5dbe6;border-radius:8px;background:#fff;color:var(--ink);font-family:inherit}
.fclear{border:1px solid #d5dbe6;background:#fff;color:#42506b;font-weight:700;font-size:12.5px;padding:9px 16px;border-radius:8px;cursor:pointer;height:37px}
.fresumo{font-size:13px;color:#3b4655;background:#eef2f7;border-radius:10px;padding:11px 16px;margin-bottom:14px;line-height:1.6}
.fresumo b{color:var(--ink)}
table.det tbody td{font-size:12.5px}
table.det tbody tr:hover{background:#f7f9fc}
.sit{display:inline-block;font-size:11px;font-weight:700;padding:3px 9px;border-radius:20px}
.sit.ambos{background:#f4e2d8;color:#7c2d12}
.sit.conta{background:#fbecea;color:#c0392b}
.sit.indic{background:#e0f2fe;color:#075985}
.sit.ok{background:#e6f4ec;color:#1a7f4b}
.vazio{text-align:center;color:var(--mut);padding:22px;font-size:13px}
.footer{text-align:center;padding:20px;font-size:11px;color:var(--mut)}
@media print{.tabbar{display:none}.tabc{display:block!important;page-break-before:always}.tabc:first-of-type{page-break-before:avoid}.filtros{display:none}}
@media(max-width:900px){.kgrid3{grid-template-columns:1fr}.rgrid{grid-template-columns:1fr}.cards2{grid-template-columns:1fr}}"""

JS = """var SIT={ambos:'Zerado nos dois',conta:'Sem conta aberta',indic:'Sem indicação',ok:'Produziu'};
function showTab(i){document.querySelectorAll('.tabc').forEach(function(e,k){e.style.display=(k===i)?'block':'none'});
document.querySelectorAll('.tabbtn').forEach(function(e,k){e.classList.toggle('active',k===i)});window.scrollTo(0,0)}
function el(id){return document.getElementById(id)}
function uniq(a){return a.filter(function(v,i){return v&&a.indexOf(v)===i}).sort(function(x,y){return x.localeCompare(y,'pt-BR')})}
function fill(sel,vals,label){if(!sel)return;var atual=sel.value;
sel.innerHTML='<option value="">'+label+'</option>'+vals.map(function(v){return '<option value="'+v.replace(/"/g,'&quot;')+'">'+v+'</option>'}).join('');
if(vals.indexOf(atual)>=0)sel.value=atual}
function baseTab(i){var d=DADOS[i];var c=el('f'+i+'c');if(c&&c.value)d=d.filter(function(p){return p.c===c.value});return d}
function initSup(i){var d=baseTab(i);fill(el('f'+i+'s'),uniq(d.map(function(p){return p.s})),'Todas')}
function onCoord(i){initSup(i);el('f'+i+'s').value='';onSup(i)}
function onSup(i){var d=baseTab(i);var s=el('f'+i+'s');if(s&&s.value)d=d.filter(function(p){return p.s===s.value});
fill(el('f'+i+'e'),uniq(d.map(function(p){return p.n})),'Todos');el('f'+i+'e').value='';render(i)}
function limpar(i){var c=el('f'+i+'c');if(c)c.value='';el('f'+i+'z').value='';
if(c){onCoord(i)}else{el('f'+i+'s').value='';onSup(i)}}
function pctf(q,b){return b?((q/b*100).toFixed(1).replace('.',',')+'%'):'0,0%'}
function render(i){var d=baseTab(i);var s=el('f'+i+'s'),e=el('f'+i+'e'),z=el('f'+i+'z');
if(s&&s.value)d=d.filter(function(p){return p.s===s.value});
if(e&&e.value)d=d.filter(function(p){return p.n===e.value});
var vis=z.value?d.filter(function(p){return p.z===z.value}):d;
var zi=d.filter(function(p){return p.i===0}).length,za=d.filter(function(p){return p.a===0}).length,
zb=d.filter(function(p){return p.i===0&&p.a===0}).length,b=d.length;
el('r'+i).innerHTML='<b>'+b+'</b> '+(b===1?'executivo':'executivos')+' na seleção &middot; '+
'<b>'+zi+'</b> sem indicação ('+pctf(zi,b)+') &middot; <b>'+za+'</b> sem conta aberta ('+pctf(za,b)+') &middot; '+
'<b>'+zb+'</b> zerados nos dois ('+pctf(zb,b)+')'+(z.value?' &middot; exibindo '+vis.length+' na tabela pelo filtro de situação':'');
el('t'+i).innerHTML=vis.length?vis.map(function(p){return '<tr><td class="nm">'+p.n+'</td><td class="nm">'+p.s+
'</td><td>'+p.i+'</td><td>'+p.a+'</td><td><span class="sit '+p.z+'">'+SIT[p.z]+'</span></td></tr>'}).join('')
:'<tr><td colspan="5" class="vazio">Nenhum executivo nesta seleção.</td></tr>'}
document.addEventListener('DOMContentLoaded',function(){Object.keys(DADOS).forEach(function(k){var i=+k;
var c=el('f'+i+'c');if(c){fill(c,uniq(DADOS[i].map(function(p){return p.c})),'Todas')}
initSup(i);onSup(i)})});"""

# ============================================================================
# 9. MAIN
# ============================================================================
def rotulo_aba(nome):
    p = titulo(nome).split()
    if len(p) > 1 and norm(p[0]) in ('MARCIO',):
        return p[0] + ' ' + p[1]
    return p[0]

def main():
    abas, dados = [], {}

    html_g, pes_g = aba_geral(0)
    abas.append(('Geral', html_g))
    dados[0] = pes_g

    media = agrega(TA[TA['projeto'] == 'Presencial'])

    for c in COORD_PRESENCIAIS:
        i = len(abas)
        html_c, pes_c = aba_coordenador(i, c, 'Presencial', media)
        abas.append((rotulo_aba(c), html_c))
        dados[i] = pes_c

    for c in COORD_REMOTO:
        i = len(abas)
        html_r, pes_r = aba_coordenador(i, c, 'Remoto', None)
        abas.append(('Remoto', html_r))
        dados[i] = pes_r

    botoes = ''.join(
        f'<button class="tabbtn{" active" if i == 0 else ""}" onclick="showTab({i})">{esc(n)}</button>'
        for i, (n, _) in enumerate(abas))
    conteudo = ''.join(
        f'<div class="tabc" id="tab{i}" style="display:{"block" if i == 0 else "none"}">{h}</div>'
        for i, (_, h) in enumerate(abas))

    doc = f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Zerados de indicações e contas abertas &middot; {MES_A_CAP} {ANO}</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="tabbar">{botoes}</div>
{conteudo}
<div class="footer">Zerados de indicações e contas abertas &middot; Almeida Kruger &middot; dados do FVE Parceiro Santander &middot; janela de {DU_LABEL} ({JANELA_TXT}) &middot; base de pessoas: time ativo de executivos &middot; gerado em {date.today():%d/%m/%Y}</div>
</div><script>var DADOS={json.dumps(dados, ensure_ascii=False)};
{JS}</script></body></html>"""

    os.makedirs(SAIDA, exist_ok=True)
    destino = os.path.join(SAIDA, f"Dashboard_Zerados_{MES_A_CAP}.html")
    with open(destino, 'w', encoding='utf-8') as fh:
        fh.write(doc)
    print("Gerado:", os.path.abspath(destino))
    print(f"Janela: {N_DU} dia(s) util(eis) | {JANELA_TXT}")
    t = agrega(TA[TA['projeto'] == 'Presencial'])
    print(f"Presencial: base {t['base']} | z_ind {t['z_ind']} ({t['p_ind']:.1f}%) | "
          f"z_ca {t['z_ca']} ({t['p_ca']:.1f}%) | z_ambos {t['z_amb']} ({t['p_amb']:.1f}%)")
    for c in COORD_REMOTO:
        tr = agrega(TA[TA['coord'] == c])
        print(f"Remoto ({titulo(c)}): base {tr['base']} | z_ca {tr['z_ca']} ({tr['p_ca']:.1f}%)")
    return destino


if __name__ == '__main__':
    main()
