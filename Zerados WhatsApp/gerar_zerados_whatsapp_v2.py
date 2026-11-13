"""Zerados para WhatsApp — v2: texto no estilo conversa (nome do coordenador,
Visão geral corrida, Pontos de atenção e Onde agir com nomes de consultores).

Reaproveita do gerar_zerados_whatsapp.py (sem alterá-lo) a leitura da base,
a separação por coordenação e a imagem. Nada é gravado no Fluxo, nada é enviado.
Saída: saida\\AAAA-MM-DD\\v2\\<Coordenador>.png e .txt

Uso:  python -B gerar_zerados_whatsapp_v2.py            (todos os coordenadores)
      python -B gerar_zerados_whatsapp_v2.py ARAGON     (filtra pelo nome)
"""
import os
import sys
import calendar
from datetime import date

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

import gerar_zerados_whatsapp as G         # noqa: E402  (dados + imagem, só leitura)

Z, calculo, pct, MESES = G.Z, G.calculo, G.pct, G.MESES
DIAS_SEMANA = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
PARTICULAS = {'de', 'da', 'do', 'das', 'dos', 'e'}
ATIVO, EXPERIENCIA, FERIAS = 'ATIVO', 'EM EXPERIÊNCIA', 'FÉRIAS'


def lista(nomes):
    nomes = list(nomes)
    if len(nomes) <= 1:
        return ''.join(nomes)
    return ', '.join(nomes[:-1]) + ' e ' + nomes[-1]


def palavras(nome):
    return [p for p in str(nome).title().split() if p.lower() not in PARTICULAS]


# ───────────────────────── dados ─────────────────────────

def analisa_coordenacao(coord, projeto, equipes, prod, usr, fa, fj, ano, mes):
    """Igual ao G.analisa_coordenacao, mas guarda a tabela pessoa a pessoa."""
    sups = []
    for sup_row, _eq in equipes:
        k = Z.kpis_zerados_supervisor(sup_row, prod, usr, fa, fj, ano, mes)
        r, selo = k['resumo'], k['selo_conta_aberta']
        if r['total'] == 0:
            continue
        sups.append({
            'nome_completo': sup_row['NomeUsuario'], 'nome': G.nome_curto(sup_row['NomeUsuario']),
            'consultores': r['total'], 'zerados': r['zerados'], 'sem_conta': r['zerados_aberta'],
            'aberta': r['total_aberta'], 'web': r['total_web'], 'ak': r['total_ak'],
            'banco': r['total_banco'], 'indicacoes': r['total_indicacoes'],
            'selo_falta': selo['zerados_total'], 'selo_base': selo['total'], 'selo_ok': selo['conquistado'],
            'mes_gat': k['mes_gatilho_ant'], 'tabela': k['tabela'],
        })
    sups.sort(key=lambda s: (-s['aberta'], s['zerados'], s['nome']))
    tot = {c: sum(s[c] for s in sups) for c in
           ('consultores', 'zerados', 'sem_conta', 'aberta', 'web', 'ak', 'banco', 'indicacoes')}
    tot['indicaram'] = tot['consultores'] - tot['zerados']
    pessoas = []
    for s in sups:
        for t_ in s['tabela']:
            t_['sup'] = s
            pessoas.append(t_)
    zer = [p for p in pessoas if p['indicacoes'] == 0]
    perfil = {
        'ativo': sum(p['status'] == ATIVO for p in zer),
        'experiencia': sum(p['status'] == EXPERIENCIA for p in zer),
        'ferias': sum(p['status'] == FERIAS for p in zer),
        'bateu_out': sum(bool(p['gatilho_ant']) for p in zer),
        'semab_web': sum(p['aberta'] == 0 and p['web'] > 0 for p in pessoas),
        'semab_ak': sum(p['aberta'] == 0 and p['ak'] > 0 for p in pessoas),
    }
    a = {'coord': coord, 'projeto': projeto, 'sups': sups, 'vazios': [], 'tot': tot,
         'perfil': perfil, 'pessoas': pessoas}
    da_nomes(a)
    return a


def da_nomes(a):
    """Apelidos: primeiro nome; se repetir dentro da coordenação (consultores e
    supervisores), primeiro + segundo nome. Supervisor: primeiro nome, ou o
    nome curto quando dois supervisores têm o mesmo primeiro nome."""
    prim_sup = [palavras(s['nome_completo'])[0] for s in a['sups']]
    for s, pn in zip(a['sups'], prim_sup):
        s['apelido'] = pn if prim_sup.count(pn) == 1 and len(pn) > 3 else s['nome']
    prim = [palavras(p['nome'])[0] for p in a['pessoas']]
    for p, pn in zip(a['pessoas'], prim):
        w = palavras(p['nome'])
        repetido = prim.count(pn) > 1 or pn in prim_sup or len(pn) <= 3
        p['apelido'] = ' '.join(w[:2]) if repetido and len(w) > 1 else pn


def taxas(a):
    t = a['tot']
    ind = max(t['indicacoes'], 1)
    return {'zer': pct(t['zerados'], t['consultores']), 'conv': pct(t['aberta'], ind),
            'web': pct(t['web'], ind), 'ak': pct(t['ak'], ind)}


def extremos(analises, projeto):
    """{métrica: (valor máximo, valor mínimo)} entre as coordenações do projeto."""
    tx = [taxas(a) for a in analises if a['projeto'] == projeto]
    return {m: (max(x[m] for x in tx), min(x[m] for x in tx)) for m in tx[0]} if tx else {}


# ───────────────────────── frases ─────────────────────────

def frase_pipeline(p, curta=False):
    partes = [(p['web'], 'em abertura web'), (p['ak'], 'com pendência AK'), (p['banco'], 'no banco')]
    partes = [(n, txt) for n, txt in partes if n]
    if curta:
        so_um = len(partes) == 1 and partes[0][0] == 1
        miolo = partes[0][1].replace('em ', '').replace('com ', '') if so_um else \
            lista(f"{n} {txt}" for n, txt in partes)
        return f"{p['apelido']} ({miolo})"
    if len(partes) == 1:
        n, txt = partes[0]
        return f"{p['apelido']} tem " + (f"cliente {txt}" if n == 1 else f"{n} clientes {txt}")
    return f"{p['apelido']} tem " + lista(f"{n} {txt}" for n, txt in partes)


def tem_pipeline(p):
    return p['web'] + p['ak'] + p['banco'] > 0


def descreve_faltantes(falt, mes_gat):
    """Quem ainda não abriu conta, agrupado pelo que dá pra fazer com cada um."""
    pipe = [p for p in falt if tem_pipeline(p)]
    gat0 = [p for p in falt if p['indicacoes'] == 0 and p['gatilho_ant']]
    zero = [p for p in falt if p['indicacoes'] == 0 and not p['gatilho_ant']]
    if pipe and len(pipe) == len(falt) and len(falt) > 1:
        return ('e todos já têm cliente andando: ' if len(falt) > 2 else 'e os dois já têm cliente andando: ') \
            + lista(frase_pipeline(p, curta=True) for p in pipe)
    pedacos = [frase_pipeline(p) for p in pipe]
    if gat0:
        nomes = lista(p['apelido'] for p in gat0)
        pedacos.append(f"{nomes} bateu o gatilho em {mes_gat} e ainda não indicou" if len(gat0) == 1 else
                       f"{nomes} bateram o gatilho em {mes_gat} e ainda não indicaram")
    if zero:
        nomes = lista(p['apelido'] for p in zero)
        pedacos.append(f"{nomes} ainda não indicou" if len(zero) == 1 else f"{nomes} ainda não indicaram")
    return '; '.join(pedacos)


def faltantes(s):
    """Consultores que contam pro selo (100% ativos) e ainda estão sem conta."""
    return [t for t in s['tabela'] if t['status'] == ATIVO and t['aberta'] == 0]


def motivo_fora(zer):
    st = {x['status'] for x in zer}
    if st == {EXPERIENCIA}:
        return 'em experiência'
    if st == {FERIAS}:
        return 'de férias'
    return 'em experiência ou de férias'


def nota_selo(com_selo):
    """Equipe com selo e zerado ao mesmo tempo: o zerado está em experiência
    ou férias, que não contam para o selo. Explica isso no texto."""
    com_zer = [(s, [x for x in s['tabela'] if x['indicacoes'] == 0]) for s in com_selo]
    com_zer = [(s, z) for s, z in com_zer if z]
    if not com_zer:
        return ''
    if len(com_zer) == 1:
        s, z = com_zer[0]
        quem = (f"o único zerado da equipe, {z[0]['apelido']}, está" if len(z) == 1 else
                f"os {len(z)} zerados da equipe estão")
        return f"{quem} {motivo_fora(z)} e não {'conta' if len(z) == 1 else 'contam'} para o selo"
    todos = [x for _, z in com_zer for x in z]
    nums = lista(f"{len(z)} de {s['apelido']}" for s, z in com_zer)
    return f"os zerados dessas equipes ({nums}) estão {motivo_fora(todos)} e não contam para o selo"


def equipe_nova(s):
    return s['selo_base'] == 0 and s['consultores'] >= 3 and s['indicacoes'] == 0


# ───────────────────────── texto ─────────────────────────

def texto_whatsapp(a, ctx, ext):
    t, p, sups = a['tot'], a['perfil'], a['sups']
    tx = taxas(a)
    proj = a['projeto']
    comparar = ctx['n_coord'][proj] > 1
    media = ctx['media'][proj]
    mes_gat = MESES[sups[0]['mes_gat']].lower()
    ja ={'gatilho_total': False, 'sem_conta': False, 'selo': False, 'sups': set(), 'pessoas': set()}

    def eh_max(m):
        return comparar and tx[m] == ext[m][0]

    def eh_min(m):
        return comparar and tx[m] == ext[m][1]

    # ── Visão geral
    v = []
    if t['zerados'] == 0:
        v.append(f"todos os {t['consultores']} consultores já indicaram no mês.")
    elif p['experiencia'] == t['zerados']:
        v.append(f"{t['zerados']} dos {t['consultores']} consultores estão zerados ({tx['zer']}%), "
                 f"todos em experiência. Entre os ativos, todo mundo indicou.")
    else:
        if eh_max('zer'):
            comp = f", a maior taxa do {proj} (média {media}%)"
        elif eh_min('zer'):
            comp = f", a menor taxa do {proj} (média {media}%)"
        elif comparar:
            comp = f", {'acima' if tx['zer'] > media else 'abaixo'} da média do {proj} ({media}%)"
        else:
            comp = ''
        v.append(f"{t['zerados']} dos {t['consultores']} consultores ainda não indicaram ({tx['zer']}%){comp}.")
        novas = [s for s in sups if equipe_nova(s)]
        if novas and comparar and tx['zer'] > media:
            s = novas[0]
            resto_c = t['consultores'] - s['consultores']
            resto_z = t['zerados'] - s['zerados']
            v.append(f"Parte disso é a equipe nova de {s['apelido']}: os {s['consultores']} estão em "
                     f"experiência e nenhum indicou ainda. Sem eles, a taxa cai para {pct(resto_z, resto_c)}%.")
            ja['sups'].add(s['nome'])
        elif p['experiencia'] / t['zerados'] >= 0.6:
            v.append(f"E {p['experiencia']} desses {t['zerados']} estão em experiência: entre os ativos, "
                     f"só {p['ativo']} {'está zerado' if p['ativo'] == 1 else 'estão zerados'}.")
        elif p['bateu_out'] / t['zerados'] >= 0.5:
            v.append(f"O ponto é o perfil: {p['ativo']} dos {t['zerados']} são ativos e {p['bateu_out']} "
                     f"bateram o gatilho em {mes_gat}. Não é equipe nova travando, é gente que produz "
                     f"e ainda não começou o mês.")
            ja['gatilho_total'] = True
    pct_semconta = pct(t['sem_conta'], t['consultores'])
    if t['indicacoes']:
        if eh_max('conv'):
            v.append(f"Por outro lado, {tx['conv']}% das {t['indicacoes']} indicações já viraram conta, "
                     f"o melhor aproveitamento do {proj}.")
        elif tx['conv'] < 50 and pct_semconta >= 45:
            v.append(f"O problema está depois da indicação: {t['sem_conta']} consultores ({pct_semconta}%) "
                     f"seguem sem conta no mês e só {tx['conv']}% das {t['indicacoes']} indicações viraram conta.")
            ja['sem_conta'] = True
        elif tx['conv'] < 50:
            frase = (f"O gargalo é a conversão: das {t['indicacoes']} indicações, "
                     f"só {t['aberta']} viraram conta ({tx['conv']}%)" if not comparar else
                     f"O gargalo é a conversão: das {t['indicacoes']} indicações, só {tx['conv']}% viraram conta")
            if eh_max('web'):
                frase += (f" e {tx['web']}% estão paradas em abertura web, a maior fatia do {proj}. "
                          f"O cliente recebeu o link e não concluiu.")
            else:
                frase += '.'
            v.append(frase)
    com_selo = [s for s in sups if s['selo_ok']]
    if com_selo and len(com_selo) < len(sups) and len(com_selo) > 1:
        nota = nota_selo(com_selo)
        v.append(f"{lista(s['apelido'] for s in com_selo)} já garantiram o selo Conta Aberta"
                 + (f": {nota}." if nota else '.'))
        ja['selo'] = True

    # ── Pontos de atenção
    pa = []
    criticos = sorted([s for s in sups if not equipe_nova(s) and not s['selo_ok'] and s['zerados'] >= 3
                       and pct(s['zerados'], s['consultores']) >= 50],
                      key=lambda s: -pct(s['zerados'], s['consultores']))[:2]
    for i, s in enumerate(criticos):
        zer_s = [x for x in s['tabela'] if x['indicacoes'] == 0]
        exp_s = sum(x['status'] == EXPERIENCIA for x in zer_s)
        falt = faltantes(s)
        if exp_s * 2 >= len(zer_s) and s['selo_falta'] <= 2:
            continue
        if exp_s * 2 >= len(zer_s) and falt:
            nomes = lista(x['apelido'] for x in falt) if len(falt) <= 5 else f"{len(falt)} consultores"
            pa.append(f"{s['apelido']} tem {s['zerados']} de {s['consultores']} zerados, mas {exp_s} "
                      f"{'é' if exp_s == 1 else 'são'} de experiência. Quem conta para o selo e ainda "
                      f"não abriu conta: {nomes}.")
        else:
            abre = f"{s['apelido']} concentra o problema:" if len(criticos) == 1 else f"{s['apelido']}:"
            frase = (f"{abre} {s['zerados']} de {s['consultores']} zerados, "
                     f"{'só ' if s['aberta'] <= 5 else ''}{G.plural(s['aberta'], 'conta', 'contas')} no mês.")
            if s['selo_base'] and s['selo_falta'] * 2 >= s['selo_base'] and not s['selo_ok']:
                frase += (f" Dos {s['selo_base']} que contam para o selo, {s['selo_falta']} "
                          f"ainda não {'abriu' if s['selo_falta'] == 1 else 'abriram'} conta.")
            pa.append(frase)
        ja['sups'].add(s['nome'])

    def zer_gat(s):
        return [x for x in s['tabela'] if x['indicacoes'] == 0 and x['gatilho_ant'] and x['status'] == ATIVO]
    gat_sups = sorted([s for s in sups if s['nome'] not in ja['sups'] and len(zer_gat(s)) >= 3],
                      key=lambda s: -len(zer_gat(s)))[:2]
    for i, s in enumerate(gat_sups):
        zg = zer_gat(s)
        pa.append(f"{s['apelido']} tem {s['zerados']} zerados e {len(zg)} bateram o gatilho em {mes_gat}: "
                  f"{lista(x['apelido'] for x in zg)}."
                  + (" É gente que sabe vender e ainda não começou o mês." if i == 0 else ''))
        ja['sups'].add(s['nome'])
        ja['pessoas'].update(x['nome'] for x in zg)

    if t['ak'] and eh_max('ak') and tx['ak'] >= 10:
        pa.append(f"{t['ak']} indicações ({tx['ak']}%) estão com pendência AK, a maior fatia do {proj}. "
                  f"Essas dependem da gente, não do cliente.")

    resto = [s for s in sups if s['nome'] not in ja['sups'] and s['zerados'] >= 5 and not equipe_nova(s)]
    if resto:
        s = max(resto, key=lambda s: s['zerados'])
        if s['zerados'] == max(x['zerados'] for x in sups):
            zg = zer_gat(s)
            frase = f"{s['apelido']} tem {s['zerados']} zerados, o maior número da coordenação"
            frase += (f", e {len(zg)} deles bateram o gatilho em {mes_gat}: {lista(x['apelido'] for x in zg)}."
                      if zg else '.')
            pa.append(frase)
            ja['sups'].add(s['nome'])

    if not ja['gatilho_total'] and p['bateu_out'] >= 3 and len(pa) < 4:
        pa.append(f"No total, {p['bateu_out']} dos {t['zerados']} zerados bateram o gatilho em {mes_gat}. "
                  f"São os primeiros a acionar.")

    if not com_selo and len(sups) > 1:
        frase = f"Nenhum dos {len(sups)} supervisores tem o selo Conta Aberta ainda"
        if not ja['sem_conta']:
            frase += f", e {t['sem_conta']} consultores ({pct_semconta}%) seguem sem conta no mês"
        pa.append(frase + '.')

    if not comparar and t['web'] + t['ak'] >= 5:
        pa.append(f"{t['web'] + t['ak']} indicações seguem no caminho: {t['web']} em abertura web "
                  f"e {t['ak']} com pendência AK.")
    pa = pa[:4]

    # ── Onde agir
    oa = []
    cutoff, hoje = ctx['cutoff'], ctx['data']
    if hoje <= cutoff:
        quando = 'hoje (último dia do selo)' if hoje == cutoff else \
            f"até {DIAS_SEMANA[cutoff.weekday()]} ({cutoff:%d/%m}, prazo do selo)"
        if p['semab_web'] + p['semab_ak'] >= 10:
            oa.append(f"{p['semab_web']} consultores sem conta têm cliente em abertura web e {p['semab_ak']} "
                      f"têm pendência AK. Destravar esses casos resolve boa parte do selo sem indicação nova.")
        pend = [s for s in sups if not s['selo_ok'] and s['selo_base'] > 0 and 0 < s['selo_falta'] <= 4]
        pend.sort(key=lambda s: (s['selo_falta'], -sum(tem_pipeline(x) for x in faltantes(s))))
        pend = [s for s in pend if s['nome'] not in ja['sups'] or s['selo_falta'] <= 2][:3]
        for i, s in enumerate(pend):
            falt = faltantes(s)
            desc = descreve_faltantes(falt, mes_gat)
            ligacao = ' ' if desc.startswith('e ') else ': '
            if len(sups) == 1:
                oa.append(f"Faltam {s['selo_falta']} para o selo de {s['apelido']}{ligacao}{desc}.")
            elif i == 0:
                prefixo = ''
                if len(com_selo) == 1 and not ja['selo']:
                    nota = nota_selo(com_selo)
                    prefixo = f"Só {com_selo[0]['apelido']} tem o selo" + (f": {nota}" if nota else '') + '. '
                if s['selo_falta'] == 1:
                    oa.append(f"{prefixo}{s['apelido']} está a 1 do selo: {desc}.")
                else:
                    oa.append(f"{prefixo}A mais perto é {s['apelido']}, faltam {s['selo_falta']}{ligacao}{desc}."
                              if prefixo else
                              f"{s['apelido']} está mais perto, faltam {s['selo_falta']}{ligacao}{desc}.")
            else:
                oa.append(f"{s['apelido']}, faltam {s['selo_falta']}{ligacao}{desc}.")
            ja['pessoas'].update(x['nome'] for x in falt)
        if len(sups) == 1 and not pend:
            s = sups[0]
            falt = faltantes(s)
            if falt and not s['selo_ok']:
                oa.append(f"Faltam {len(falt)} para o selo de {s['apelido']}: {descreve_faltantes(falt, mes_gat)}.")
                ja['pessoas'].update(x['nome'] for x in falt)
    else:
        quando = 'agora'
        if p['semab_web'] + p['semab_ak']:
            oa.append(f"{p['semab_web']} consultores sem conta têm cliente em abertura web e {p['semab_ak']} "
                      f"têm pendência AK. Destravar esses casos tira gente da lista sem indicação nova.")

    # clientes parados de quem ainda não foi citado
    parados = [x for x in a['pessoas'] if x['status'] == ATIVO and x['aberta'] == 0 and tem_pipeline(x)
               and x['nome'] not in ja['pessoas']]
    if parados:
        if len(parados) <= 2:
            itens = [f"{frase_pipeline(x)} ({x['sup']['apelido']})" for x in parados]
            oa.append("Clientes que viram conta sem indicação nova: " + '; '.join(itens) + '.')
        else:
            grupos = {}
            for x in parados[:9]:
                grupos.setdefault(x['sup']['apelido'], []).append(x['apelido'])
            oa.append("Clientes que viram conta sem indicação nova: "
                      + '; '.join(f"{lista(n)} ({sup})" for sup, n in grupos.items()) + '.')

    for s in sups:
        if equipe_nova(s):
            oa.append(f"{s['apelido']}: equipe toda em experiência, fora da conta do selo. "
                      f"Vale acompanhar de perto a primeira indicação de cada um.")
    oa = oa[:5]

    # ── monta
    if proj == 'Presencial':
        abertura = f"{G.primeiro_nome(a['coord'])}, um retrato dos zerados no {ctx['du']}º dia útil (base de {hoje:%d/%m}):"
    else:
        abertura = f"Um retrato dos zerados do {proj} no {ctx['du']}º dia útil (base de {hoje:%d/%m}):"
    visao = ' '.join(v)
    visao = visao[0].upper() + visao[1:]
    L = [abertura, '', 'Visão geral: ' + visao]
    if pa:
        L += ['', 'Pontos de atenção:'] + [f"- {x}" for x in pa]
    if oa:
        L += ['', f"Onde agir {quando}:"] + [f"- {x}" for x in oa]
    return '\n'.join(L) + '\n'


# ───────────────────────── imagem ─────────────────────────

def html_card(a, ctx):
    """Mesma imagem do original; troca o prazo do selo por dia da semana + data
    e tira a fatia 'Negada' da barra e da legenda."""
    original = G.SITUACOES
    G.SITUACOES = [s for s in original if s[0] != 'negada']
    try:
        h = G.html_card(a, ctx)
    finally:
        G.SITUACOES = original
    antigo = (f"prazo do selo {ctx['cutoff']:%d/%m}, faltam {ctx['du_ate_cutoff']} dias úteis"
              if ctx['du_ate_cutoff'] > 0 else f"prazo do selo encerrado em {ctx['cutoff']:%d/%m}")
    c = ctx['cutoff']
    if ctx['data'] < c:
        novo = f"prazo do selo: {DIAS_SEMANA[c.weekday()]}, {c:%d/%m}"
    elif ctx['data'] == c:
        novo = f"prazo do selo: hoje, {c:%d/%m}"
    else:
        novo = f"prazo do selo encerrado em {c:%d/%m}"
    h = h.replace(antigo, novo)
    h = h.replace("<div class='rot'>Zerados</div>", "<div class='rot'>Zerados de indicação</div>")
    h = h.replace("<th>Zerados</th>", "<th>Zerados de<br>indicação</th>")
    # título: "Zerados de indicação" em destaque, acima do nome da coordenação
    h = h.replace("<div class='eyebrow'>Zerados · ",
                  "<div class='eyebrow destaque'>Zerados de indicação · ")
    h = h.replace("</style>", ".eyebrow.destaque{font-size:28px;color:#a32020;font-weight:700;"
                  "letter-spacing:.05em}</style>", 1)
    # equipe toda em experiência/férias não concorre ao selo
    h = h.replace("<td>0 de 0</td>", "<td>fora do selo</td>")
    h = h.replace("Zerados: nenhuma indicação no mês.", "Zerados de indicação: nenhuma indicação no mês.")
    h = h.replace("Selo Conta Aberta: todo consultor ativo (fora experiência e férias)",
                  "Selo Conta Aberta: todo consultor ativo (experiência e férias não contam, "
                  "por isso uma equipe pode ter zerado e selo)")
    return h


# ───────────────────────── main ─────────────────────────

def main():
    filtro = ' '.join(sys.argv[1:]).upper().strip()
    prod, usr, fa, fj, ano, mes, data_base = G.carrega_base()
    fim_mes = date(ano, mes, calendar.monthrange(ano, mes)[1])
    cutoff = Z.cutoff_selo(ano, mes)
    ctx = {
        'ano': ano, 'mes': mes, 'data': data_base, 'cutoff': cutoff,
        'du': calculo.conta_dias_uteis_ate(ano, mes, data_base),
        'du_mes': calculo.conta_dias_uteis_ate(ano, mes, fim_mes),
        'du_ate_cutoff': G.dias_uteis_entre(data_base, cutoff),
    }
    analises = [analisa_coordenacao(c, p, eqs, prod, usr, fa, fj, ano, mes)
                for c, p, eqs in G.monta_coordenacoes(prod, usr, fa, fj, ano, mes)]
    analises = [a for a in analises if a['sups']]
    ctx['media'] = {p: G.media_projeto(analises, p) for p in ('Presencial', 'Remoto')}
    ctx['n_coord'] = {p: sum(a['projeto'] == p for a in analises) for p in ('Presencial', 'Remoto')}
    ext = {p: extremos(analises, p) for p in ('Presencial', 'Remoto')}

    pasta = os.path.join(AQUI, 'saida', data_base.isoformat(), 'v2')
    os.makedirs(pasta, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for a in analises:
            if filtro and filtro not in a['coord'].upper():
                continue
            base = os.path.join(pasta, G.nome_curto(a['coord']).replace(' ', '_'))
            G.salva_png(html_card(a, ctx), base + '.png', browser)
            with open(base + '.txt', 'w', encoding='utf-8') as f:
                f.write(texto_whatsapp(a, ctx, ext[a['projeto']]))
            print(f"OK  {a['projeto']:<10} {a['coord']}")
        browser.close()
    print(f"\nArquivos em: {pasta}")


if __name__ == '__main__':
    main()
