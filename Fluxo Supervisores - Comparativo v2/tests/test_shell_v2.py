"""Shells interativos do Comparativo v2 (Coordenador e Empresa) — Task 5."""
import re
import unicodedata
import unittest
from unittest import mock

from jinja2 import Environment, FileSystemLoader

from calculo.calculo_resumo import base_projecao, totais_comparativa
from render import render_interativo as ri
from render.render import MESES
from render.render_resumo import (build_chart_resumo_html, build_row_totais_html,
                                  build_rows_comparativa_html, build_saldo_card_html, render_html_resumo)
from render.render_resumo_v2 import (hero_aba_html, linhas_html, ordena_linhas, render_html_resumo_v2,
                                     thead_v2, total_html)
from tests.util_v2 import abre_pagina, carrega_fixture, fecha, tem_rolagem_lateral

FX = carrega_fixture()
SHELL_DASH = 'comparativo_v2/shell_dashboard.html'
SHELL_INTER = 'comparativo_v2/shell_interativo.html'
SEM_BASE = -9999


def _chave_nome(s):
    """Ordem alfabética sem acento/caixa (como Intl.Collator('pt-BR', base))."""
    return unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()


def _meses(kpi):
    p = kpi['periodo']
    return MESES[p['anterior'][0].month], MESES[p['atual'][0].month]


def _linha_sup(sup_nome, kpi_sup):
    """Linha de 1 supervisor (aba Por Supervisor) a partir dos totais da equipe dele."""
    t = dict(kpi_sup['tabela_totais'])
    ini = ''.join(p[0] for p in sup_nome.split()[:2])
    t.update(nome=sup_nome, ini=ini, status='ATIVO')
    return t


def monta_empresa_presencial():
    """Dashboard Empresa/Presencial do v2, montado como o v1 faz em interface.py
    (Geral + Por Supervisor + Por Consultor), a partir da fixture."""
    kpi = FX['kpi_empresa']
    ano, mes = FX['ano'], FX['mes']
    mes_ant, mes_atual = _meses(kpi)
    base = base_projecao(kpi['periodo_contas'])
    ant_min = mes_ant.lower()

    def build(linhas):
        return linhas_html(ordena_linhas(linhas), mes_ant, mes_atual)

    coord_rows, sup_rows, charts_coord, charts_sup = {}, [], {}, {}
    for coord, sup, ks in FX['sup_kpis']:
        if ks['tabela_comparativa']:  # equipe vazia: totais sem projeção
            coord_rows.setdefault(coord, []).append(_linha_sup(sup, ks))
        sup_rows.append((coord, sup, ks['tabela_comparativa']))
        charts_sup[sup] = build_chart_resumo_html(ks['fve']['chart'])
    coord_rows_l = list(coord_rows.items())
    chart_total = build_chart_resumo_html(kpi['fve']['chart'])

    t_sup = totais_comparativa([r for _c, ls in coord_rows_l for r in ls])
    t_cons = totais_comparativa([r for _c, _s, ls in sup_rows for r in ls])
    aba_sup = ri.monta_aba_supervisores(
        'supervisores', 'Por Supervisor', coord_rows_l, build, thead_v2(kpi, 'Supervisor'),
        banner_html=hero_aba_html(t_sup, base, mes_atual, ant_min)
        + ri.monta_chart_switch('supervisores', chart_total),
        linha_total_html=total_html(t_sup, mes_ant, mes_atual))
    aba_sup['rotulo_plural'] = 'supervisores'
    aba_cons = ri.monta_aba_consultores(
        'consultores', 'Por Consultor', sup_rows, build, thead_v2(kpi, 'Consultor'), filtro_coordenador=True,
        banner_html=hero_aba_html(t_cons, base, mes_atual, ant_min)
        + ri.monta_chart_switch('consultores', chart_total, charts_por_sup=charts_sup),
        linha_total_html=total_html(t_cons, mes_ant, mes_atual))
    aba_cons['rotulo_plural'] = 'consultores'
    return ri.render_html_dashboard('Comparativo', kpi, render_html_resumo_v2, ano, mes, [aba_sup, aba_cons],
                                    shell_template=SHELL_DASH)


def monta_coordenador():
    """Dashboard do Coordenador do v2 (Geral + painel por supervisor), como o v1."""
    kpi = FX['kpi_coordenador']
    coord = kpi['titular']['nome']
    kpis = {s: k for c, s, k in FX['sup_kpis'] if c == coord}
    sup_rows = [(None, {'NomeUsuario': s}) for s in kpis]
    mes_ant, mes_atual = _meses(kpi)
    return ri.render_html_interativo(
        'Comparativo', render_html_resumo_v2, lambda row: kpis[row['NomeUsuario']], kpi, sup_rows,
        FX['ano'], FX['mes'],
        tabelas_consultor=[('tabela_comparativa', lambda ls: linhas_html(ls, mes_ant, mes_atual))],
        thead_consultor_fn=lambda k: [thead_v2(k, 'Consultor')], mostrar_aba_consultor=False,
        shell_template=SHELL_INTER)


_JS_VISIVEIS = '''(aba) => Array.from(document.querySelectorAll(
    '.tabela-dashboard[data-aba="' + aba + '"] tbody tr:not(.linha-total-dash)'))
    .filter(tr => !tr.hidden)'''


class OutrosModelosInalteradosTest(unittest.TestCase):
    def test_outros_modelos_inalterados(self):
        kpi = FX['kpi_empresa']
        sup_rows = [(c, s, ks['tabela_comparativa']) for c, s, ks in FX['sup_kpis']]
        aba = ri.monta_aba_consultores(
            'consultores', 'Por Consultor', sup_rows, build_rows_comparativa_html,
            ri.thead_resumo(kpi)[0], filtro_coordenador=True,
            banner_html=build_saldo_card_html(kpi['tabela_totais']),
            linha_total_html=build_row_totais_html(kpi['tabela_totais']))
        ano, mes = FX['ano'], FX['mes']
        env = Environment(loader=FileSystemLoader(ri.TEMPLATES_DIR))
        geral = render_html_resumo(kpi, ano, mes)
        ref_dash = env.get_template('dashboard_shell.html').render(
            titulo=f"Comparativo · {kpi['titular']['nome']}", css_boletim=ri._extrai_css(geral),
            geral_html=ri._miolo_body(geral), abas=[aba], sincroniza_supervisor=False)

        usados = []
        orig = Environment.get_template

        def espia(self_env, nome, *a, **kw):
            usados.append(nome)
            return orig(self_env, nome, *a, **kw)

        with mock.patch.object(Environment, 'get_template', espia):
            out_dash = ri.render_html_dashboard('Comparativo', kpi, render_html_resumo, ano, mes, [aba])
        self.assertIn('dashboard_shell.html', usados)
        self.assertNotIn(SHELL_DASH, usados)
        self.assertEqual(out_dash, ref_dash)

        kc = FX['kpi_coordenador']
        kpis = {s: k for c, s, k in FX['sup_kpis'] if c == kc['titular']['nome']}
        args = ('Comparativo', render_html_resumo, lambda r: kpis[r['NomeUsuario']], kc,
                [(None, {'NomeUsuario': s}) for s in kpis], ano, mes)
        kw = dict(tabelas_consultor=[('tabela_comparativa', build_rows_comparativa_html)],
                  thead_consultor_fn=ri.thead_resumo, mostrar_aba_consultor=False)
        usados.clear()
        with mock.patch.object(Environment, 'get_template', espia):
            out_int = ri.render_html_interativo(*args, **kw)
        self.assertIn('interativo_shell.html', usados)
        self.assertNotIn(SHELL_INTER, usados)
        # referência: mesmo contexto renderizado direto do template padrão lido do disco
        tpl = env.get_template('interativo_shell.html')
        capt = {}

        class _Captura:
            def render(self, **ctx):
                capt.update(ctx)
                return ''

        def captura(self_env, nome, *a, **kw2):
            return _Captura() if nome == 'interativo_shell.html' else orig(self_env, nome, *a, **kw2)

        with mock.patch.object(Environment, 'get_template', captura):
            ri.render_html_interativo(*args, **kw)
        self.assertTrue(capt)
        self.assertEqual(out_int, tpl.render(**capt))
        self.assertIn('shell-topbar', out_int)
        self.assertNotIn('v2-shell', out_int)


class ShellEmpresaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = monta_empresa_presencial()
        cls.html_coord = monta_coordenador()

    def test_html_autocontido(self):
        for h in (self.html, self.html_coord):
            self.assertNotIn('http://', h)
            self.assertNotIn('https://', h)
            self.assertIsNone(re.search(r'\bNaN\b', h))
            self.assertEqual(h.count('<body'), 1)
            self.assertIn('class="v2-ordenar"', h)
        # abas = as do v1
        self.assertEqual(re.findall(r'data-tab="([^"]+)"', self.html), ['geral', 'supervisores', 'consultores'])
        self.assertEqual(re.findall(r'data-tab="([^"]+)"', self.html_coord), ['geral', 'supervisor'])

    def _abre(self, largura, aba='consultores'):
        browser, page = abre_pagina(self.html, largura)
        if aba != 'geral':
            page.click(f'.shell-tab[data-tab="{aba}"]')
        return browser, page

    def test_filtro_recalcula_total(self):
        browser, page = self._abre(1280)
        try:
            sel = page.locator('.sel-coord[data-aba="consultores"]')
            coord = sel.locator('option').nth(1).get_attribute('value')
            sel.select_option(coord)
            vis = page.evaluate(f'''() => ({_JS_VISIVEIS})('consultores')
                .map(tr => [tr.getAttribute('data-coord'), parseFloat(tr.getAttribute('data-contas-proj'))])''')
            self.assertTrue(vis)
            self.assertTrue(all(c == coord for c, _ in vis))
            esperado = round(sum(v for _, v in vis))
            painel = page.locator('.shell-panel[data-panel="consultores"]')
            total = painel.locator('tr.linha-total-dash [data-card="contas-proj"]').inner_text()
            self.assertEqual(int(total.replace('.', '')), esperado)
            hero = painel.locator('[data-v2="contas-proj"]').inner_text()
            self.assertEqual(int(hero.replace('.', '')), esperado)
            # sinal + seta v2 (regra do controlador): Total e hero
            for loc in (painel.locator('tr.linha-total-dash [data-card-proj="contas"]'),
                        painel.locator('tr.linha-total-dash [data-card-var="contas"]'),
                        painel.locator('[data-v2-var="contas-proj"]'),
                        painel.locator('[data-v2-var="contas-ritmo"]')):
                cls = loc.get_attribute('class')
                self.assertRegex(cls, r'\bv2-var (up|down|flat)\b')
                self.assertEqual(loc.locator('svg').count(), 1)
                txt = loc.inner_text().strip()
                self.assertRegex(txt, r'^(\+\d+(\.\d{3})*,\d%|−\d+(\.\d{3})*,\d%|0,0%|novo)$')
                if 'up' in cls.split():
                    self.assertTrue(txt.startswith('+') or txt == 'novo')
                if 'down' in cls.split():
                    self.assertTrue(txt.startswith('−'))
            # proj recalculada == fórmula do Python (proj−cheio)/cheio, 1 casa
            cheio = page.evaluate(f'''() => ({_JS_VISIVEIS})('consultores')
                .reduce((s, tr) => s + parseFloat(tr.getAttribute('data-contas-cheio')), 0)''')
            proj = sum(v for _, v in vis)
            pct = round((proj - cheio) / cheio * 100, 1)
            txt = painel.locator('[data-v2-var="contas-proj"]').inner_text().strip()
            sinal = '+' if pct > 0 else ('−' if pct < 0 else '')
            self.assertEqual(txt, f'{sinal}{abs(pct):.1f}%'.replace('.', ','))
            self.assertNotIn('NaN', page.content())
        finally:
            fecha(browser)

    def test_filtro_vazio_sem_nan(self):
        browser, page = self._abre(390)
        try:
            page.evaluate('''() => {
                const s = document.querySelector('.sel-sup[data-aba="consultores"]');
                const o = document.createElement('option'); o.value = 'NINGUEM INEXISTENTE'; o.textContent = 'x';
                s.appendChild(o); s.value = 'NINGUEM INEXISTENTE';
                s.dispatchEvent(new Event('change'));
            }''')
            n = page.evaluate(f'() => ({_JS_VISIVEIS})("consultores").length')
            self.assertEqual(n, 0)
            painel = page.locator('.shell-panel[data-panel="consultores"]')
            self.assertNotIn('NaN', page.inner_text('body'))
            self.assertNotIn('NaN', page.content())
            for m in ('contas', 'cred', 'indic'):
                self.assertEqual(painel.locator(f'[data-v2="{m}-proj"]').inner_text(), '0')
                v = painel.locator(f'[data-v2-var="{m}-proj"]')
                self.assertIn('flat', v.get_attribute('class'))
                self.assertEqual(v.inner_text().strip(), '0,0%')
                self.assertEqual(painel.locator(f'tr.linha-total-dash [data-card="{m}-proj"]').inner_text(), '0')
            self.assertTrue(painel.locator('.v2-vazio').is_visible())
            self.assertFalse(tem_rolagem_lateral(page))
        finally:
            fecha(browser)

    def test_ordenar_proj_contas(self):
        for largura in (390, 1280):
            browser, page = self._abre(largura)
            try:
                sel = page.locator('.shell-panel[data-panel="consultores"] select.v2-ordenar')
                self.assertTrue(sel.is_visible())
                sel.select_option('nome')
                nomes = page.evaluate(f'''() => ({_JS_VISIVEIS})('consultores').map(tr => tr.getAttribute('data-nome'))''')
                self.assertEqual(nomes, sorted(nomes, key=_chave_nome))
                sel.select_option('contas-pv')
                pvs = page.evaluate(f'''() => ({_JS_VISIVEIS})('consultores')
                    .map(tr => parseFloat(tr.getAttribute('data-contas-pv')))''')
                com_base = [p for p in pvs if p != SEM_BASE]
                self.assertEqual(com_base, sorted(com_base))
                self.assertEqual(pvs, com_base + [SEM_BASE] * (len(pvs) - len(com_base)))
                ultima = page.evaluate('''() => { const t = document.querySelector(
                    '.tabela-dashboard[data-aba="consultores"] tbody'); return t.lastElementChild.className; }''')
                self.assertIn('linha-total-dash', ultima)
                desc = page.locator('.shell-panel[data-panel="consultores"] .v2-ordem-desc').inner_text()
                self.assertIn('projeção de contas', desc)
                # filtrar mantém a ordenação escolhida
                sel.select_option('cred-pv')
                page.locator('.sel-coord[data-aba="consultores"]').select_option(index=1)
                pvs = page.evaluate(f'''() => ({_JS_VISIVEIS})('consultores')
                    .map(tr => parseFloat(tr.getAttribute('data-cred-pv')))''')
                com_base = [p for p in pvs if p != SEM_BASE]
                self.assertEqual(com_base, sorted(com_base))
            finally:
                fecha(browser)

    def test_ordenar_na_pagina_supervisor(self):
        html = render_html_resumo_v2(FX['kpi_supervisor'], FX['ano'], FX['mes'])
        self.assertEqual(html.count('<style'), 1)
        browser, page = abre_pagina(html, 390)
        try:
            desc = page.locator('.v2-ordem-desc')
            self.assertEqual(desc.inner_text(), 'pior projeção de contas primeiro')
            page.locator('select.v2-ordenar').select_option('nome')
            self.assertEqual(desc.inner_text(), 'em ordem alfabética')
            nomes = page.evaluate('''() => Array.from(document.querySelectorAll(
                '.v2-tabela tbody tr:not(.linha-total-dash)')).map(tr => tr.getAttribute('data-nome'))''')
            self.assertEqual(nomes, sorted(nomes, key=_chave_nome))
            ultima = page.evaluate("document.querySelector('.v2-tabela tbody').lastElementChild.className")
            self.assertIn('linha-total-dash', ultima)
        finally:
            fecha(browser)

    def test_cabecalho_clicavel_desktop(self):
        browser, page = self._abre(1280)
        try:
            painel = page.locator('.shell-panel[data-panel="consultores"]')
            painel.locator('button[data-ordena="nome"]').click()
            self.assertEqual(painel.locator('select.v2-ordenar').input_value(), 'nome')
            self.assertEqual(painel.locator('th[aria-sort]').first.get_attribute('aria-sort'), 'ascending')
        finally:
            fecha(browser)

    def test_sem_rolagem_lateral_shell(self):
        for largura in (390, 768, 1280):
            for aba in ('geral', 'supervisores', 'consultores'):
                browser, page = self._abre(largura, aba)
                try:
                    self.assertFalse(tem_rolagem_lateral(page), f'{aba} {largura}px')
                    abas = page.locator('.shell-tab')
                    for i in range(abas.count()):
                        bb = abas.nth(i).bounding_box()
                        self.assertGreaterEqual(bb['height'], 44)
                        self.assertLessEqual(bb['x'] + bb['width'], largura)
                finally:
                    fecha(browser)
        for largura in (390, 1280):
            browser, page = abre_pagina(self.html_coord, largura)
            try:
                self.assertFalse(tem_rolagem_lateral(page), f'coord geral {largura}px')
                page.click('.shell-tab[data-tab="supervisor"]')
                self.assertFalse(tem_rolagem_lateral(page), f'coord supervisor {largura}px')
            finally:
                fecha(browser)

    def test_filtros_largura_total_mobile(self):
        browser, page = self._abre(390)
        try:
            for s in ('.sel-coord[data-aba="consultores"]', '.sel-sup[data-aba="consultores"]',
                      '.shell-panel[data-panel="consultores"] select.v2-ordenar'):
                bb = page.locator(s).bounding_box()
                self.assertGreaterEqual(bb['width'], 390 - 2 * 16 - 2, s)
                self.assertGreaterEqual(bb['height'], 44, s)
        finally:
            fecha(browser)

    def test_tooltip_no_shell(self):
        """(?) funciona no shell e não abre 2x (script incluído uma vez só)."""
        browser, page = self._abre(390, 'consultores')
        try:
            q = page.locator('.shell-panel[data-panel="consultores"] .v2-q').first
            tip = page.locator('#' + q.get_attribute('aria-controls'))
            q.click()
            self.assertTrue(tip.is_visible())
            q.click()
            self.assertFalse(tip.is_visible())
        finally:
            fecha(browser)

    def test_coordenador_troca_supervisor(self):
        browser, page = abre_pagina(self.html_coord, 390)
        try:
            page.click('.shell-tab[data-tab="supervisor"]')
            sel = page.locator('#sel-sup-panel')
            nome = sel.locator('option').nth(1).get_attribute('value')
            sel.select_option(nome)
            vis = page.evaluate('''() => Array.from(document.querySelectorAll('.sup-panel'))
                .filter(p => !p.hidden).map(p => p.getAttribute('data-sup'))''')
            self.assertEqual(vis, [nome])
            painel = page.locator(f'.sup-panel[data-sup="{nome}"]')
            painel.locator('select.v2-ordenar').select_option('nome')
            self.assertEqual(painel.locator('.v2-ordem-desc').inner_text(), 'em ordem alfabética')
        finally:
            fecha(browser)


if __name__ == '__main__':
    unittest.main()
