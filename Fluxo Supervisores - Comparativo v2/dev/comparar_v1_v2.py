"""Compara os números do Comparativo v1 com os do v2, arquivo a arquivo.

Uso: python dev/comparar_v1_v2.py <pasta_v1> <pasta_v2>

Pareia `Comparativo_<sufixo>.html` (v1) com `ComparativoV2_<sufixo>.html` (v2)
e, em cada par, compara:
  - linhas: todo `data-(indic|contas|cred)-(ant|atual|proj|cheio)` de cada <tr>,
    agrupado por (data-coord, data-sup, nome da linha);
  - linhas de Total: os `data-card="<métrica>-<campo>"` (texto exibido).
Sai com código 1 se houver qualquer diferença (ou arquivo sem par), 0 se tudo bate.
Só lê arquivos; não gera nem envia nada.
"""
import html
import os
import re
import sys
from collections import Counter

PREFIXO_V1 = 'Comparativo_'
PREFIXO_V2 = 'ComparativoV2_'
CAMPOS = [f'{m}-{c}' for m in ('indic', 'contas', 'cred') for c in ('ant', 'atual', 'proj', 'cheio')]

_RE_TR = re.compile(r'<tr\b([^>]*)>(.*?)</tr>', re.S)
_RE_ATTR = re.compile(r'([\w-]+)="([^"]*)"')
_RE_NOME_V1 = re.compile(r'<span class="n">(.*?)</span>', re.S)
_RE_NOME_V2 = re.compile(r'<span class="v2-n">(.*?)</span>', re.S)
_RE_CARD = re.compile(r'data-card="((?:indic|contas|cred)-(?:ant|atual|proj|cheio))"[^>]*>([^<]*)<')


def _num(v):
    try:
        return round(float(v), 4)
    except ValueError:
        return v.strip()


def extrai(texto):
    """-> (Counter de linhas, Counter de totais). Linha = (coord, sup, nome, valores)."""
    linhas, totais = Counter(), Counter()
    for m in _RE_TR.finditer(texto):
        attrs = dict(_RE_ATTR.findall(m.group(1)))
        corpo = m.group(2)
        if 'linha-total-dash' in attrs.get('class', '') or 'tr-total' in attrs.get('class', ''):
            cards = dict(_RE_CARD.findall(corpo))
            if cards:
                totais[tuple((k, v.strip()) for k, v in sorted(cards.items()))] += 1
            continue
        if 'data-indic-ant' not in attrs:
            continue
        nome = attrs.get('data-nome')
        if nome is None:
            achou = _RE_NOME_V2.search(corpo) or _RE_NOME_V1.search(corpo)
            nome = achou.group(1) if achou else ''
        nome = html.unescape(nome).strip()
        valores = tuple(_num(attrs.get(f'data-{k}', '')) for k in CAMPOS)
        chave = (html.unescape(attrs.get('data-coord', '')), html.unescape(attrs.get('data-sup', '')), nome)
        linhas[(chave, valores)] += 1
    return linhas, totais


def compara_arquivos(caminho_v1, caminho_v2):
    """-> lista de strings com as diferenças (vazia = bate)."""
    with open(caminho_v1, encoding='utf-8') as f:
        l1, t1 = extrai(f.read())
    with open(caminho_v2, encoding='utf-8') as f:
        l2, t2 = extrai(f.read())
    difs = []
    if not l1:
        difs.append('v1 sem nenhuma linha com data-*')
    for (chave, vals), n in sorted((l1 - l2).items(), key=str):
        difs.append(f'só no v1 (x{n}): {chave} {dict(zip(CAMPOS, vals))}')
    for (chave, vals), n in sorted((l2 - l1).items(), key=str):
        difs.append(f'só no v2 (x{n}): {chave} {dict(zip(CAMPOS, vals))}')
    # cada Total do v1 precisa ter um Total no v2 com os mesmos valores nos campos que o v1 mostra
    totais_v2 = [dict(t) for t in t2]
    for tot in t1:
        d1 = dict(tot)
        if not any(all(d2.get(k) == v for k, v in d1.items()) for d2 in totais_v2):
            difs.append(f'Total do v1 sem igual no v2: {d1}')
    return difs, sum(l1.values()), sum(t1.values())


def compara_pastas(pasta_v1, pasta_v2, saida=print):
    """-> número de problemas encontrados."""
    v1 = {n[len(PREFIXO_V1):]: n for n in os.listdir(pasta_v1)
          if n.startswith(PREFIXO_V1) and n.endswith('.html')}
    v2 = {n[len(PREFIXO_V2):]: n for n in os.listdir(pasta_v2)
          if n.startswith(PREFIXO_V2) and n.endswith('.html')}
    problemas = 0
    if not v1:
        saida(f'Nenhum {PREFIXO_V1}*.html em {pasta_v1}')
        problemas += 1
    for sufixo in sorted(set(v1) | set(v2)):
        if sufixo not in v2:
            saida(f'[FALTA v2] {v1[sufixo]}')
            problemas += 1
            continue
        if sufixo not in v1:
            saida(f'[FALTA v1] {v2[sufixo]}')
            problemas += 1
            continue
        difs, n_linhas, n_totais = compara_arquivos(os.path.join(pasta_v1, v1[sufixo]),
                                                    os.path.join(pasta_v2, v2[sufixo]))
        if difs:
            problemas += len(difs)
            saida(f'[DIFERENTE] {sufixo}: {len(difs)} diferença(s)')
            for d in difs[:50]:
                saida(f'    {d}')
        else:
            saida(f'[OK] {sufixo}: {n_linhas} linha(s), {n_totais} total(is) iguais')
    return problemas


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    problemas = compara_pastas(argv[1], argv[2])
    print('Tudo bate.' if not problemas else f'{problemas} problema(s).')
    return 1 if problemas else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
