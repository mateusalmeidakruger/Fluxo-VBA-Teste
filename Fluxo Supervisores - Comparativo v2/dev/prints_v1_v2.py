"""Prints lado a lado v1 × v2 do Comparativo (revisão visual, spec §8 item 4).

Uso: python dev/prints_v1_v2.py <pasta_v1> <pasta_v2> <pasta_saida>

Para Supervisor (1º arquivo de supervisor encontrado), Coordenador, Empresa
Presencial e Empresa Remoto, abre o v1 e o v2 no Edge headless em 390 e 1280px, tira print da
página (corta em ALTURA_MAX px) e junta os dois lado a lado num PNG:
<saida>/<nivel>_<largura>.png (v1 à esquerda, v2 à direita).
Só lê HTML local; não gera boletim nem envia nada.
"""
import os
import sys
import tempfile

from PIL import Image, ImageDraw

LARGURAS = (390, 1280)
ALTURA_MAX = 3200
FAIXA = 28  # cabeçalho "v1" / "v2"
GAP = 24


def _acha(pasta, prefixo, trecho=None, excluir=()):
    for n in sorted(os.listdir(pasta)):
        if not n.startswith(prefixo) or not n.endswith('.html'):
            continue
        if trecho and trecho not in n:
            continue
        if any(e in n for e in excluir):
            continue
        return os.path.join(pasta, n)
    return None


def pares(pasta_v1, pasta_v2):
    out = []
    for nivel, trecho, excluir in (('supervisor', None, ('_Coordenador_', '_Empresa_')),
                                   ('coordenador', '_Coordenador_', ()),
                                   ('empresa_presencial', '_Empresa_Presencial', ()),
                                   ('empresa_remoto', '_Empresa_Remoto', ())):
        a = _acha(pasta_v1, 'Comparativo_', trecho, excluir)
        b = _acha(pasta_v2, 'ComparativoV2_', trecho, excluir)
        if a and b:
            out.append((nivel, a, b))
    return out


def _print(page, caminho, largura, destino):
    page.set_viewport_size({'width': largura, 'height': 900})
    page.goto('file:///' + os.path.abspath(caminho).replace('\\', '/'), wait_until='load')
    page.wait_for_timeout(300)
    altura = min(page.evaluate('document.documentElement.scrollHeight'), ALTURA_MAX)
    page.set_viewport_size({'width': largura, 'height': altura})
    page.wait_for_timeout(150)
    page.screenshot(path=destino, clip={'x': 0, 'y': 0, 'width': largura, 'height': altura})


def junta(img_v1, img_v2, destino):
    a, b = Image.open(img_v1).convert('RGB'), Image.open(img_v2).convert('RGB')
    w = a.width + GAP + b.width
    h = FAIXA + max(a.height, b.height)
    tela = Image.new('RGB', (w, h), (255, 255, 255))
    d = ImageDraw.Draw(tela)
    d.text((8, 8), 'v1 (Comparativo)', fill=(16, 24, 40))
    d.text((a.width + GAP + 8, 8), 'v2 (Comparativo v2)', fill=(29, 78, 216))
    tela.paste(a, (0, FAIXA))
    tela.paste(b, (a.width + GAP, FAIXA))
    tela.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(destino, optimize=True)


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    pasta_v1, pasta_v2, saida = argv[1:]
    os.makedirs(saida, exist_ok=True)
    lista = pares(pasta_v1, pasta_v2)
    if not lista:
        print('Nenhum par de arquivos encontrado.')
        return 1
    from playwright.sync_api import sync_playwright
    tmp = tempfile.mkdtemp(prefix='prints_v2_')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge', headless=True)
        page = browser.new_context(device_scale_factor=1).new_page()
        for nivel, a, b in lista:
            for largura in LARGURAS:
                pa, pb = os.path.join(tmp, 'a.png'), os.path.join(tmp, 'b.png')
                _print(page, a, largura, pa)
                _print(page, b, largura, pb)
                destino = os.path.join(saida, f'{nivel}_{largura}.png')
                junta(pa, pb, destino)
                print(destino)
        browser.close()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
