import re
import unittest

from render.render import fmt_int
from render.render_resumo import _attrs_totais, build_rows_comparativa_html
from render.render_resumo_v2 import render_html_resumo_v2
from tests.util_v2 import abre_pagina, carrega_fixture, fecha, tem_rolagem_lateral

FX = carrega_fixture()
NIVEIS = ('kpi_supervisor', 'kpi_coordenador', 'kpi_empresa')
_ATTR = re.compile(r'(data-[a-z-]+)="([^"]*)"')


def _pagina(chave):
    return render_html_resumo_v2(FX[chave], FX['ano'], FX['mes'])


class PaginaV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = {k: _pagina(k) for k in NIVEIS}

    def test_paridade_numeros(self):
        for k in NIVEIS:
            kpi, h = FX[k], self.html[k]
            v1 = build_rows_comparativa_html(kpi['tabela_comparativa'])
            linhas_v1 = re.findall(r'<tr ([^>]*)>', v1)
            self.assertEqual(len(linhas_v1), len(kpi['tabela_comparativa']))
            linhas_v2 = re.findall(r'<tr ([^>]*)>', h)
            for attrs in linhas_v1:
                esperado = dict(_ATTR.findall(attrs))
                achou = [a for a in linhas_v2 if all(f'{n}="{v}"' in a for n, v in esperado.items())]
                self.assertEqual(len(achou), 1, f'{k}: linha v1 sem par no v2: {esperado}')
            # totais: cada valor de _attrs_totais aparece no Total (data-card) com o mesmo valor
            t = kpi['tabela_totais']
            for nome, valor in _ATTR.findall(_attrs_totais(t)):
                _, m, campo = nome.split('-')
                chave = {'ant': 'ant', 'atual': 'atual', 'proj': 'proj', 'cheio': 'cheio'}[campo]
                self.assertIn(f'data-card="{m}-{chave}">{fmt_int(round(float(valor)))}<', h,
                              f'{k}: total {nome}={valor}')

    def test_ordem_blocos(self):
        for k in NIVEIS:
            h = self.html[k]
            idx = [h.index(s) for s in ('Fechamento projetado', 'Ritmo nos mesmos dias úteis',
                                        'Indicações no FVE', 'Equipe', 'Como ler este boletim')]
            self.assertEqual(idx, sorted(idx), k)
            singular = FX[k]['linha_label'][0].lower()
            self.assertIn(f'por {singular}', h)
            self.assertIn('href="#como-ler"', h)
            self.assertIn('id="como-ler"', h)
        self.assertIn('Visão', self.html['kpi_empresa'])
        self.assertIn('Presencial · Empresa', self.html['kpi_empresa'])

    def test_total_e_ordenacao(self):
        h = self.html['kpi_empresa']
        self.assertEqual(h.count('linha-total-dash'), 1)
        nomes = re.findall(r'data-nome="([^"]*)"', h)
        from render.render_resumo_v2 import ordena_linhas
        self.assertEqual(nomes, [r['nome'] for r in ordena_linhas(FX['kpi_empresa']['tabela_comparativa'])])

    def test_um_style_um_body(self):
        for k in NIVEIS:
            h = self.html[k]
            self.assertEqual(h.count('<style'), 1, k)
            self.assertEqual(h.count('<body'), 1, k)
            self.assertEqual(h.count('</body>'), 1, k)
            self.assertNotIn('http', h, k)
            self.assertIsNone(re.search(r'\bNaN\b|\bnan\b', h), k)

    def test_sem_rolagem_lateral(self):
        maior = max((r['nome'] for r in FX['kpi_empresa']['tabela_comparativa']), key=len)
        for k in ('kpi_supervisor', 'kpi_empresa'):
            for largura in (390, 768, 1280):
                browser, page = abre_pagina(self.html[k], largura)
                try:
                    self.assertFalse(tem_rolagem_lateral(page), f'{k} {largura}px')
                    if k == 'kpi_empresa' and largura == 390:
                        el = page.locator('.v2-n', has_text=maior).first
                        self.assertTrue(el.is_visible())
                        ok = el.evaluate('e => e.scrollWidth <= e.clientWidth + 1 && e.clientWidth > 0')
                        self.assertTrue(ok, 'nome longo cortado')
                finally:
                    fecha(browser)

    def test_cor_de_direcao_sempre_com_seta(self):
        """Todo elemento pintado de verde/vermelho tem seta SVG e sinal/texto."""
        js = '''() => {
          const cores = ['rgb(6, 118, 71)', 'rgb(180, 35, 24)'];
          const ruins = [];
          for (const el of document.querySelectorAll('.v2-diff, .v2-var')) {
            if (!cores.includes(getComputedStyle(el).color)) continue;
            if (!el.querySelector('svg') || !/[+−]|novo/.test(el.textContent)) ruins.push(el.outerHTML.slice(0, 120));
          }
          return ruins;
        }'''
        for k in ('kpi_supervisor', 'kpi_empresa'):
            for largura in (390, 1280):
                browser, page = abre_pagina(self.html[k], largura)
                try:
                    self.assertEqual(page.evaluate(js), [], f'{k} {largura}px')
                    n = page.evaluate("document.querySelectorAll('.v2-ritmo .v2-diff svg').length")
                    self.assertEqual(n, 3)
                finally:
                    fecha(browser)

    def test_tooltip_toque(self):
        browser, page = abre_pagina(self.html['kpi_supervisor'], 390)
        try:
            q = page.locator('.v2-q').first
            tip = page.locator('#' + q.get_attribute('aria-controls'))
            self.assertFalse(tip.is_visible())
            q.click()
            self.assertTrue(tip.is_visible())
            self.assertEqual(q.get_attribute('aria-expanded'), 'true')
            caixa = tip.bounding_box()
            self.assertGreaterEqual(caixa['x'], 0)
            self.assertLessEqual(caixa['x'] + caixa['width'], 390)
            self.assertFalse(tem_rolagem_lateral(page))
            page.keyboard.press('Escape')
            self.assertFalse(tip.is_visible())
            self.assertEqual(q.get_attribute('aria-expanded'), 'false')
            # segundo toque fecha; toque fora fecha
            q.click(); q.click()
            self.assertFalse(tip.is_visible())
            q.click(); page.mouse.click(5, 880)
            self.assertFalse(tip.is_visible())
            # alvo de toque >= 44px
            bb = q.bounding_box()
            self.assertGreaterEqual(min(bb['width'], bb['height']), 44)
        finally:
            fecha(browser)

class PaginaV2PolimentoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = {k: _pagina(k) for k in NIVEIS}

    def test_total_tem_falta_alem_no_servidor(self):
        for k in NIVEIS:
            h = self.html[k]
            total = h.split('<tr class="v2-total')[1].split('</tr>')[0]
            self.assertEqual(len(re.findall(r'class="v2-diff (?:falta|alem|igual)"', total)), 3, k)

    def test_forma_unica_falta_alem(self):
        from render.render_resumo_v2 import _diff_seta, _diff_tag
        self.assertIn('−1.234 · falta', _diff_tag(-1234))
        self.assertIn('+6 · além', _diff_tag(6))
        self.assertIn('0 · igualou', _diff_tag(0))
        self.assertIn('−1.234 · falta', _diff_seta(-1234))
        for h in self.html.values():
            self.assertNotRegex(h, r'−[\d.]+ para igualar')

    def test_js_mesma_forma(self):
        browser, page = abre_pagina(self.html['kpi_supervisor'], 390)
        try:
            tot = page.evaluate("""() => { const t = document.querySelector('tr.v2-total');
              V2.recalculaTotal(t, []); return Array.from(t.querySelectorAll('.v2-diff')).map(e => e.textContent); }""")
            self.assertEqual(tot, ['0 · igualou'] * 3)
            txt = page.evaluate("""() => { const t = document.querySelector('tr.v2-total');
              const tr = document.querySelector('tbody tr[data-contas-ant]').cloneNode(true);
              tr.setAttribute('data-contas-ant', '2000'); tr.setAttribute('data-contas-atual', '500');
              V2.recalculaTotal(t, [tr]); return t.querySelector('.v2-diff').textContent; }""")
            self.assertEqual(txt, '−1.500 · falta')
        finally:
            fecha(browser)

    def test_grafico_dica_so_com_overflow_e_rolado_ao_fim(self):
        browser, page = abre_pagina(self.html['kpi_supervisor'], 390)
        try:
            est = page.evaluate("""() => { const g = document.querySelector('.v2-grafico');
              const d = g.parentNode.querySelector('.v2-grafico-dica');
              return {over: g.scrollWidth > g.clientWidth + 1, fim: Math.abs(g.scrollLeft + g.clientWidth - g.scrollWidth) <= 2,
                      dica: !d.hidden}; }""")
            self.assertTrue(est['over'])
            self.assertTrue(est['fim'])
            self.assertTrue(est['dica'])
            page.set_viewport_size({'width': 3000, 'height': 900})
            page.evaluate("window.dispatchEvent(new Event('resize'))")
            dica = page.evaluate("!document.querySelector('.v2-grafico-dica').hidden")
            sobra = page.evaluate("(g => g.scrollWidth > g.clientWidth + 1)(document.querySelector('.v2-grafico'))")
            self.assertEqual(dica, sobra)
        finally:
            fecha(browser)

    def test_tooltip_fecha_ao_sair_com_tab(self):
        browser, page = abre_pagina(self.html['kpi_supervisor'], 390)
        try:
            q = page.locator('.v2-q').first
            tip = page.locator('#' + q.get_attribute('aria-controls'))
            q.focus()
            q.click()
            self.assertTrue(tip.is_visible())
            page.keyboard.press('Tab')
            self.assertFalse(tip.is_visible())
            self.assertEqual(q.get_attribute('aria-expanded'), 'false')
        finally:
            fecha(browser)

    def test_glossario_textos(self):
        h = self.html['kpi_supervisor']
        self.assertNotIn('Relatório Diária', h)
        self.assertIn('feriados nacionais', h)
        self.assertRegex(h, r'foram [\d.]+ contas abertas')
        self.assertIn('na lista', h)


if __name__ == '__main__':
    unittest.main()
