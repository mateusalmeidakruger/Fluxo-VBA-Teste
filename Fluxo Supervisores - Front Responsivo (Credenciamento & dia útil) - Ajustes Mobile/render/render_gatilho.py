"""Renderiza o boletim Gatilho — independente do Completo/Comparativo."""
import math
import os
from datetime import datetime
from jinja2 import Environment, FileSystemLoader

import pandas as pd

from .render import MESES, _FONT_FACES_CSS, fmt_br, fmt_int, APPLAUSE_LOGO_SVG

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

CLASSIFICACAO_BADGE = {'Verde': 'verde', 'Amarelo': 'amarelo', 'Vermelho': 'vermelho', 'Plano de Ação': 'plano'}
STATUS_BADGE = {
    'Atingiu': 'atingiu', 'Alcançável': 'alcancavel', 'Foco em Conta': 'foco-conta',
    'Foco em GET': 'foco-get', 'Crítico': 'critico', 'Zerado de Pontos': 'zerado',
}

# comparação com o snapshot salvo no dia anterior de geração (ver
# calculo_gatilho._evolucao / historico_gatilho.py) — 'Novo' cobre quem não
# tinha snapshot anterior (entrou na equipe, ou é a 1ª geração do gatilho)
EVOLUCAO_BADGE = {'Subiu': 'subiu', 'Manteve': 'manteve', 'Caiu': 'caiu', 'Novo': 'novo'}
_SVG_EVO_UP = '<svg viewBox="0 0 10 10" width="8" height="8"><path d="M5 1.2 9 7.6H1Z" fill="currentColor"/></svg>'
_SVG_EVO_DOWN = '<svg viewBox="0 0 10 10" width="8" height="8"><path d="M5 8.8 1 2.4h8Z" fill="currentColor"/></svg>'
_SVG_EVO_FLAT = '<svg viewBox="0 0 10 10" width="8" height="8"><rect x="1" y="4.3" width="8" height="1.4" rx="0.7" fill="currentColor"/></svg>'
EVOLUCAO_ICONE = {'Subiu': _SVG_EVO_UP, 'Caiu': _SVG_EVO_DOWN, 'Manteve': _SVG_EVO_FLAT, 'Novo': ''}

# ordem + classe CSS + rótulo de cada segmento das barras de resumo
CLASSIFICACAO_ORDEM = [
    ('Verde', 'verde', 'Verde'), ('Amarelo', 'amarelo', 'Amarelo'),
    ('Vermelho', 'vermelho', 'Vermelho'), ('Plano de Ação', 'plano', 'Plano de Ação'),
    ('Em Experiência', 'experiencia', 'Em Experiência'),
]
STATUS_ORDEM = [
    ('Atingiu', 'atingiu', 'Atingiu'), ('Alcançável', 'alcancavel', 'Alcançável'),
    ('Foco em Conta', 'foco-conta', 'Foco em Conta'), ('Foco em GET', 'foco-get', 'Foco em GET'),
    ('Crítico', 'critico', 'Crítico'), ('Zerado de Pontos', 'zerado', 'Zerado de Pontos'),
]


def _badge_classe(valor, mapa):
    return mapa.get(valor, 'neutro')


def _fmt_tempo_casa(tempo):
    if not tempo:
        return '—'
    anos, meses = tempo['anos'], tempo['meses']
    partes = []
    if anos:
        partes.append(f"{anos} ano" if anos == 1 else f"{anos} anos")
    if meses or not anos:
        partes.append(f"{meses} mês" if meses == 1 else f"{meses} meses")
    return ' e '.join(partes)


def _fmt_data(data):
    if pd.isna(data):
        return '—'
    return pd.Timestamp(data).strftime('%d/%m/%Y')


def _fmt_num(valor):
    """A oportunidade prevista pode vir com meio ponto (0,5), e a produtividade
    do Coordenador (pontos ÷ funcionário equivalente) é sempre fracionária —
    int() truncaria os dois casos e esconderia o valor real. Usa fmt_int/
    fmt_br (com separador de milhar) em vez de montar a string na mão, pra
    não deixar um valor de 4+ dígitos sem ponto de milhar."""
    if valor == int(valor):
        return fmt_int(valor)
    return fmt_br(valor, 1)


def _prog_html(label_cls, label_txt, pontos, meta):
    """Valor mostra pontos/meta (a meta real do gatilho, não só o bruto) —
    a oportunidade não entra mais aqui, tem coluna própria (ver _opp_html),
    pra manter cada linha da tabela compacta (2 barras empilhadas)."""
    pct_fill = min(pontos / meta * 100, 100) if meta else 0
    return f'''
        <div class="prog-block">
          <div class="prog-top">
            <span class="lbl {label_cls}">{label_txt}</span>
            <span class="val">{_fmt_num(pontos)}<span class="val-meta">/{_fmt_num(meta)}</span></span>
          </div>
          <div class="prog-track">
            <div class="prog-fill {label_cls}" style="width:{pct_fill:.1f}%"></div>
          </div>
        </div>'''


def _opp_html(valor):
    """Célula das colunas 'Oportunidade de Conta/GET' — o '+' na frente do
    valor já basta pra marcar que é oportunidade (pendência que ainda pode
    virar ponto), sem precisar repetir a palavra em cada linha. Mostra '0'
    (não '—') quando zerada, pra não parecer que o dado não veio."""
    if not valor:
        return '<span class="opp-c zero">0</span>'
    return f'<span class="opp-c">+{_fmt_num(valor)}</span>'



def _banner_prog_html(label_cls, label_txt, pontos, meta):
    """Barra de progresso compacta pro totem 'Gatilho do Supervisor/
    Coordenador' no banner — mesma ideia da _prog_html da tabela (pontos
    contra a meta, com preenchimento), mas com classes próprias porque o
    totem tem fundo escuro (a tabela é clara)."""
    pct_fill = min(pontos / meta * 100, 100) if meta else 0
    return f'''
        <div class="bprog">
          <div class="bprog-top">
            <span class="bprog-lbl {label_cls}">{label_txt}</span>
            <span class="bprog-val">{_fmt_num(pontos)}<span class="bprog-meta">/{_fmt_num(meta)}</span></span>
          </div>
          <div class="bprog-track">
            <div class="bprog-fill {label_cls}" style="width:{pct_fill:.1f}%"></div>
          </div>
        </div>'''


def _mini_barra_html(contagem, ordem):
    """Versão compacta de build_resumo_barra pra caber dentro de uma célula de
    tabela — usada nas linhas agregadas (Coordenador/Empresa) pra resumir a
    classificação/status de toda a equipe daquela linha (supervisor ou
    coordenador). A barra é alta o bastante pra mostrar a contagem de cada
    categoria dentro do próprio segmento colorido (só quando ele for largo o
    bastante pra caber o número sem apertar) — sem legenda por extenso embaixo,
    que com muitas categorias ao mesmo tempo ficava comprida e poluída."""
    total = sum(contagem.values()) or 1
    segmentos = []
    for chave, classe, _label in ordem:
        qtd = contagem.get(chave, 0)
        if qtd <= 0:
            continue
        pct = qtd / total * 100
        numero = f'<span class="mini-seg-n">{qtd}</span>' if pct >= 12 else ''
        segmentos.append(f'<span class="resumo-seg mini-seg {classe}" style="width:{pct:.1f}%">{numero}</span>')
    return f'<div class="mini-bar-wrap"><div class="mini-bar">{"".join(segmentos)}</div></div>'


def _evolucao_html(evolucao):
    classe = _badge_classe(evolucao, EVOLUCAO_BADGE)
    icone = EVOLUCAO_ICONE.get(evolucao, '')
    return f'<span class="evo {classe}">{icone}<span>{evolucao}</span></span>'


def _evolucao_equipe_html(contagem):
    """Célula 'Evolução da Equipe' das linhas agregadas (Coordenador/
    Empresa) — não é a evolução de 1 pessoa, é quantos executivos daquele
    time subiram/caíram de status desde a última geração. 'Manteve' e 'Novo'
    não aparecem em destaque (sem novidade pra reportar); se não há Subiu
    nem Caiu, mostra um estado neutro em vez de nada."""
    subiu, caiu = contagem.get('Subiu', 0), contagem.get('Caiu', 0)
    sem_historico = subiu == 0 and caiu == 0 and contagem.get('Manteve', 0) == 0
    if sem_historico:
        return '<span class="evo-eq neutro">— sem histórico</span>'
    if subiu == 0 and caiu == 0:
        return '<span class="evo-eq neutro">Estável</span>'
    partes = []
    if subiu:
        partes.append(f'<span class="evo-eq-item subiu">{_SVG_EVO_UP}{subiu}</span>')
    if caiu:
        partes.append(f'<span class="evo-eq-item caiu">{_SVG_EVO_DOWN}{caiu}</span>')
    return f'<div class="evo-eq">{"".join(partes)}</div>'


# rótulo + explicação de cada valor possível da coluna Evolução, pra seção
# "Como Interpretar" — usa o mesmo ícone/classe da tabela (_evolucao_html),
# então fica visualmente idêntico ao badge que aparece em cada linha
_EVOLUCAO_EXPLICACAO = [
    ('Subiu', 'O Status melhorou desde a última geração (ex.: de Crítico pra Alcançável).'),
    ('Manteve', 'O Status é o mesmo de quando o gatilho foi gerado da última vez.'),
    ('Caiu', 'O Status piorou desde a última geração (ex.: de Alcançável pra Crítico).'),
    ('Novo', 'Não havia registro dessa pessoa na última geração — entrou na equipe agora ou é a 1ª vez que o gatilho foi gerado.'),
]


def build_legenda_evolucao_html():
    return ''.join(f'''
        <div class="regra-item">
          {_evolucao_html(evolucao)}
          <div class="txt">{texto}</div>
        </div>''' for evolucao, texto in _EVOLUCAO_EXPLICACAO)


def build_rows_gatilho_html(linhas):
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        cls_status = _badge_classe(r['status'], STATUS_BADGE)
        cls_class = _badge_classe(r['classificacao'], CLASSIFICACAO_BADGE)
        tempo_txt = _fmt_tempo_casa(r['tempo_casa'])
        admissao_txt = _fmt_data(r['data_admissao'])
        evolucao_html = _evolucao_html(r.get('evolucao', 'Novo'))

        barras = (
            _prog_html('conta', 'Conta', r['pontos_conta'], r['meta_conta'])
            + _prog_html('get', 'GET', r['pontos_cred'], r['meta_cred'])
        )
        pontos_conta_txt = _fmt_num(r['pontos_conta'])
        pontos_cred_txt = _fmt_num(r['pontos_cred'])

        partes.append(f'''
            <tr data-classificacao="{r['classificacao']}" data-pontos-conta="{r['pontos_conta']}" data-pontos-cred="{r['pontos_cred']}">
              <td class="l">
                <div class="nm">
                  <div class="av">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st tempo-casa"><b>{tempo_txt}</b> · adm. {admissao_txt}</span>
                  </div>
                </div>
              </td>
              <td><span class="badge {cls_class}">{r['classificacao']}</span></td>
              <td>{barras}</td>
              <td><span class="conta-c">{pontos_conta_txt}</span></td>
              <td><span class="get-c">{pontos_cred_txt}</span></td>
              <td>{_opp_html(r['opp_conta'])}</td>
              <td>{_opp_html(r['opp_cred'])}</td>
              <td><span class="badge {cls_status}">{r['status']}</span></td>
              <td>{evolucao_html}</td>
            </tr>''')
    return ''.join(partes)


def build_linha_total_html(totais):
    """Linha de total dentro do <tbody> (não <tfoot>) — um <tfoot> repete em
    toda página quando a tabela quebra entre páginas no PDF, e o total só
    deve aparecer uma vez, no fim de fato da lista."""
    return f'''
            <tr class="linha-total">
              <td class="l" colspan="3">Total da equipe</td>
              <td class="conta-c">{_fmt_num(totais['conta'])}</td>
              <td class="get-c">{_fmt_num(totais['cred'])}</td>
              <td>—</td>
              <td>—</td>
              <td>—</td>
              <td>—</td>
            </tr>'''


def build_rows_gatilho_agregado_html(linhas):
    """Linhas agregadas dos boletins de Coordenador (1 por supervisor) e
    Empresa (1 por coordenador ou supervisor, conforme o bloco) — cada linha
    resume a equipe de executivos daquele supervisor/coordenador (barras de
    Classificação/Status) e mostra o progresso do PRÓPRIO supervisor/
    coordenador em relação à meta dele (barra preenchendo ≥100% já comunica
    'bateu', sem precisar de um badge de texto à parte)."""
    if not linhas:
        return ''
    partes = []
    for r in linhas:
        classificacao_html = _mini_barra_html(r['resumo_classificacao'], CLASSIFICACAO_ORDEM)
        status_html = _mini_barra_html(r['resumo_status'], STATUS_ORDEM)
        evolucao_equipe_html = _evolucao_equipe_html(r.get('evolucao_equipe', {}))
        barras = (
            _prog_html('conta', 'Conta', r['pontos_conta'], r['meta_conta'])
            + _prog_html('get', 'GET', r['pontos_cred'], r['meta_cred'])
        )
        ativos_txt = f"{r['ativos']} ativo" if r['ativos'] == 1 else f"{r['ativos']} ativos"
        pontos_conta_txt = _fmt_num(r['pontos_conta'])
        pontos_cred_txt = _fmt_num(r['pontos_cred'])

        partes.append(f'''
            <tr>
              <td class="l">
                <div class="nm">
                  <div class="av">{r['ini']}</div>
                  <div class="nm-i">
                    <span class="n">{r['nome'].title()}</span>
                    <span class="st ativos">{ativos_txt}</span>
                  </div>
                </div>
              </td>
              <td>{classificacao_html}</td>
              <td>{status_html}</td>
              <td>{evolucao_equipe_html}</td>
              <td><div class="prog-compacto">{barras}</div></td>
              <td><span class="conta-c">{pontos_conta_txt}</span></td>
              <td><span class="get-c">{pontos_cred_txt}</span></td>
              <td>{_opp_html(r['opp_conta'])}</td>
              <td>{_opp_html(r['opp_cred'])}</td>
            </tr>''')
    return ''.join(partes)


def build_linha_total_agregado_html(totais, rotulo_total):
    """`rotulo_total` já vem formatado pelo chamador (ex.: 'Total dos
    Supervisores', 'Total dos Coordenadores') — evita ter que adivinhar
    gênero/concordância aqui."""
    return f'''
            <tr class="linha-total">
              <td class="l" colspan="5">{rotulo_total}</td>
              <td class="conta-c">{_fmt_num(totais['conta'])}</td>
              <td class="get-c">{_fmt_num(totais['cred'])}</td>
              <td>—</td>
              <td>—</td>
            </tr>'''


def build_regua_rows(regua):
    """Régua de metas (calculo.py) formatada pra seção 'Como funciona o
    Gatilho' — as 3 faixas valem igual, cada uma pro tempo de casa
    correspondente (nenhuma é "a" regra, por isso nenhuma vem destacada)."""
    return [
        {'tier': tier, 'desc': desc, 'meta_conta': meta_conta, 'meta_cred': meta_cred}
        for tier, desc, meta_conta, meta_cred in regua
    ]


def build_resumo_barra(contagem, ordem):
    """Barra horizontal segmentada + legenda pro resumo acima da tabela —
    só entram segmentos com gente de verdade (contagem > 0)."""
    total = sum(contagem.values())
    base = total or 1
    segmentos = [
        {'label': label, 'classe': classe, 'qtd': contagem.get(chave, 0), 'pct': contagem.get(chave, 0) / base * 100}
        for chave, classe, label in ordem
        if contagem.get(chave, 0) > 0
    ]
    return {'total': total, 'segmentos': segmentos}


def _frase_pessoas(nomes):
    """'Fulano' / 'Fulano e Ciclano' / 'Fulano, Ciclano e Beltrano'."""
    if not nomes:
        return ''
    if len(nomes) == 1:
        return nomes[0]
    return ', '.join(nomes[:-1]) + f' e {nomes[-1]}'


# ─── Selo "Gatilho em Experiência" — normaliza calculo_gatilho.
# _selo_gatilho_de_linhas (nível supervisor, 1 pessoa por unidade) e
# selo_resumo_gatilho_equipes (coordenador/empresa, 1 supervisor por unidade)
# num único formato pro template. Mesma ideia de
# render_zerados._monta_ctx_selo, mas com uma régua diferente (ver
# calculo_gatilho._selo_gatilho_de_linhas): não é tudo-ou-nada — o selo já é
# conquistado no 1º que bate (`conquistado`), e cada um a mais sobe de nível
# (`nivel`, que é o próprio `ok`); `completo` marca o bônus de quando TODOS
# já bateram, pra uma comemoração maior sem virar um estado visual à parte.
# Também não tem cutoff/dentro_do_prazo/encerrado — o selo Gatilho não tem
# prazo dentro do mês, só 2 estados (conquistado / ninguém bateu ainda).
#
# As frases NÃO são geradas com um "unidade_plural" genérico igual ao
# selo Conta Aberta — no nível Coordenador/Empresa a unidade é "supervisor",
# mas quem está "em experiência" continua sendo o CONSULTOR dele, não o
# supervisor; um texto genérico ("X de Y supervisores em experiência...")
# ficaria errado. Por isso as duas frases (nível 1 vs. agregado) são
# escritas por extenso, cada uma com o sujeito certo.
def _monta_ctx_selo_gatilho(kpi, nivel):
    agregado = nivel != 'supervisor'
    if not agregado:
        bruto = kpi.get('selo_gatilho')
        if not bruto:
            return None
        total = bruto['total']
        if total == 0:
            return None
        ok = bruto['bateram']
        faltam_nomes = bruto['faltam_nomes']
        unidade_plural = 'consultores'
    else:
        bruto = kpi.get('selo_gatilho_resumo')
        if not bruto:
            return None
        total = bruto['supervisores_total']
        if total == 0:
            return None
        ok = bruto['supervisores_com_selo']
        faltam_nomes = []
        unidade_plural = 'supervisores'

    conquistado = ok >= 1
    completo = total > 0 and ok == total
    pct = round(ok / total * 100) if total else 0

    # anel de progresso da medalha "ninguém bateu ainda" (ok == 0 — r=72, ver
    # .selo-medalha no template; dashoffset 0 = anel cheio, circunferência =
    # vazio) — só existe pra mostrar o caminho até o 1º; a partir dele o selo
    # já é conquistado (sem "conquistado parcial" visual, só o nível no texto).
    aro_r = 72
    aro_circunferencia = 2 * math.pi * aro_r
    theta = math.radians(pct * 3.6)
    dot_x = round(100 + aro_r * math.sin(theta), 1)
    dot_y = round(100 - aro_r * math.cos(theta), 1)

    if not agregado:
        if completo:
            sub_conquistado = (f'Missão completa! Todos os {total} consultores em experiência já bateram o '
                                f'próprio gatilho este mês. Sem prazo: vale o que foi batido em qualquer dia do mês.')
            chip_conquistado = f'🏆 Equipe completa — nível máximo ({ok}/{total})'
        else:
            chip_conquistado = f'📈 Nível {ok} — cada consultor a mais sobe mais um nível'
            if faltam_nomes:
                verbo = 'falta' if len(faltam_nomes) == 1 else 'faltam'
                sub_conquistado = (f'{ok} de {total} consultores em experiência já bateram o próprio gatilho este '
                                    f'mês — a equipe já está no <b>Nível {ok}</b>. Ainda {verbo} '
                                    f'{_frase_pessoas(faltam_nomes)} pra chegar ao nível máximo.')
            else:
                sub_conquistado = (f'{ok} de {total} consultores em experiência já bateram o próprio gatilho este '
                                    f'mês — a equipe já está no <b>Nível {ok}</b>. Cada novo consultor que bater '
                                    f'sobe mais um nível.')
        titulo_andamento = 'Selo Gatilho em Experiência — ninguém bateu ainda'
        sub_andamento = (f'Nenhum consultor em experiência bateu o próprio gatilho este mês ainda (de {total} no '
                          f'total). Sem prazo: <b>o 1º que bater já libera o selo</b> pra equipe, e cada um a mais '
                          f'sobe de nível.')
        chip_andamento = '🚀 O 1º que bater já libera o selo da equipe'
    else:
        if completo:
            sub_conquistado = (f'Missão completa! Todos os {total} supervisores já têm pelo menos 1 consultor em '
                                f'experiência que bateu o próprio gatilho este mês.')
            chip_conquistado = f'🏆 Todos os supervisores — nível máximo ({ok}/{total})'
        else:
            chip_conquistado = f'📈 Nível {ok} — cada supervisor a mais sobe mais um nível'
            sub_conquistado = (f'{ok} de {total} supervisores já têm pelo menos 1 consultor em experiência que '
                                f'bateu o próprio gatilho este mês — já está no <b>Nível {ok}</b>. Cada supervisor '
                                f'a mais que destravar o próprio selo sobe mais um nível aqui.')
        titulo_andamento = 'Selo Gatilho em Experiência — nenhum supervisor destravou ainda'
        sub_andamento = (f'Nenhum supervisor tem consultor em experiência que já bateu o próprio gatilho este mês '
                          f'ainda (de {total} supervisores com gente em experiência). Sem prazo: <b>o 1º supervisor '
                          f'que destravar já libera o selo aqui</b>, e cada um a mais sobe de nível.')
        chip_andamento = '🚀 O 1º supervisor que destravar já libera o selo aqui'

    return {
        'agregado': agregado,
        'unidade_plural': unidade_plural,
        'total': total,
        'ok': ok,
        'nivel': ok,
        'faltam': total - ok,
        'faltam_nomes': faltam_nomes,
        'conquistado': conquistado,
        'completo': completo,
        'pct': pct,
        'aro_dashoffset': round(aro_circunferencia * (1 - pct / 100), 1),
        'aro_circunferencia': round(aro_circunferencia, 1),
        'dot_x': dot_x,
        'dot_y': dot_y,
        'sub_conquistado': sub_conquistado,
        'chip_conquistado': chip_conquistado,
        'titulo_andamento': titulo_andamento,
        'sub_andamento': sub_andamento,
        'chip_andamento': chip_andamento,
        'nota_elegibilidade': ('<b>Só entra na conta quem está em experiência</b> (ainda sem classificação na '
                                'Quadrante) — quem já é maduro (Verde/Amarelo/Vermelho/Plano de Ação) não conta '
                                'pra esse selo, mesmo tendo batido o próprio gatilho. Reseta do zero todo mês.'),
    }


def render_html_gatilho(kpi, ano, mes):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
    template = env.get_template('boletim_gatilho_template.html')

    titular = kpi['titular']
    nivel = titular['nivel']
    projeto = titular['projeto']

    if nivel == 'empresa':
        titular_primeiro_nome = 'Visão'
        titular_resto_nome = f"{projeto} · Empresa"
    else:
        nome_titular = titular['nome'].title()
        partes_nome = nome_titular.split()
        titular_primeiro_nome = partes_nome[0] if partes_nome else nome_titular
        titular_resto_nome = ' '.join(partes_nome[1:]) if len(partes_nome) > 1 else ''

    papel_por_nivel = {'supervisor': 'Supervisão', 'coordenador': 'Coordenação', 'empresa': 'Visão'}

    gatilho_proprio = kpi.get('gatilho_proprio')
    gatilho_proprio_barras_html = ''
    if gatilho_proprio:
        gatilho_proprio_barras_html = (
            _banner_prog_html('conta', 'Conta', gatilho_proprio['pontos_conta'], gatilho_proprio['meta_conta'])
            + _banner_prog_html('get', 'GET', gatilho_proprio['pontos_cred'], gatilho_proprio['meta_cred']))

    # ─── Linhas da tabela: executivo (Supervisor, com Evolução) ou agregada
    # (Coordenador/Empresa — 1 linha por supervisor ou coordenador/supervisor,
    # sem Evolução, que é exclusiva do nível Supervisor).
    if nivel == 'supervisor':
        linha_label = 'Consultor'
        rows_gatilho_html = build_rows_gatilho_html(kpi['tabela']) + build_linha_total_html(kpi['tabela_totais'])
    elif nivel == 'coordenador':
        linha_label = 'Supervisor'
        rows_gatilho_html = (build_rows_gatilho_agregado_html(kpi['tabela'])
                              + build_linha_total_agregado_html(kpi['tabela_totais'], 'Total dos Supervisores'))
    else:  # empresa
        if projeto == 'Presencial':
            linha_label, rotulo_total = 'Coordenador', 'Total dos Coordenadores'
        else:
            linha_label, rotulo_total = 'Supervisor', 'Total dos Supervisores'
        rows_gatilho_html = (build_rows_gatilho_agregado_html(kpi['tabela'])
                              + build_linha_total_agregado_html(kpi['tabela_totais'], rotulo_total))

    ctx = {
        'font_faces_css': _FONT_FACES_CSS,
        'ano': ano,
        'mes_nome': MESES[mes],
        'mes_nome_lower': MESES[mes].lower(),
        'nivel': nivel,
        'titular_primeiro_nome': titular_primeiro_nome,
        'titular_resto_nome': titular_resto_nome,
        'coordenador': str(titular.get('coordenador') or '').title(),
        'projeto': projeto,
        'papel_label': papel_por_nivel[nivel],
        'linha_label': linha_label,
        'mostrar_upline': bool(titular.get('coordenador')),
        'gatilho': kpi['gatilho'],
        'gatilho_proprio': gatilho_proprio,
        'gatilho_proprio_barras_html': gatilho_proprio_barras_html,
        'gatilho_supervisores': kpi.get('gatilho_supervisores'),
        'gatilho_coordenadores': kpi.get('gatilho_coordenadores'),
        'pontuacao': kpi['pontuacao'],
        'regua': build_regua_rows(kpi['regua']),
        'resumo_classificacao': build_resumo_barra(kpi['resumo_classificacao'], CLASSIFICACAO_ORDEM),
        'resumo_status': build_resumo_barra(kpi['resumo_status'], STATUS_ORDEM),
        'linha_total': len(kpi['tabela']),
        'data_geracao': f"{datetime.now().day:02d} de {MESES[datetime.now().month].lower()} de {datetime.now().year}",
        'rows_gatilho_html': rows_gatilho_html,
        'legenda_evolucao_html': build_legenda_evolucao_html(),
        'selo_gatilho': _monta_ctx_selo_gatilho(kpi, nivel),
        'applause_logo_svg': APPLAUSE_LOGO_SVG,
        'fmt_br': fmt_br,
        'fmt_num': _fmt_num,
    }
    return template.render(**ctx)
