import unittest

from render.glossario_v2 import TERMOS, glossario_botao, secao_glossario_html

EXEMPLO = {'mes_atual': 'novembro', 'mes_ant': 'outubro', 'du_mes': 19, 'du_ant': 21,
           'atual': 800, 'n': 10, 'proj': 1520, 'cheio': 1600}


class GlossarioV2Test(unittest.TestCase):
    def test_dez_termos(self):
        self.assertEqual(len(TERMOS), 10)
        self.assertEqual(set(TERMOS), {'proj', 'ritmo', 'empate', 'falta', 'dias_uteis',
                                       'indicacoes', 'contas', 'cred', 'status_fve', 'totais'})

    def test_botao_acessivel(self):
        a, b = glossario_botao('proj'), glossario_botao('proj')
        for h in (a, b):
            self.assertIn('aria-expanded="false"', h)
            self.assertIn('aria-controls', h)
            self.assertIn('role="tooltip"', h)
            self.assertIn('hidden', h)
            self.assertIn('class="v2-q"', h)
        self.assertNotEqual(a, b)

        def ids(h):
            return h.split('id="')[1].split('"')[0]
        self.assertNotEqual(ids(a), ids(b))

    def test_secao_tem_todos(self):
        h = secao_glossario_html(EXEMPLO)
        self.assertIn('id="como-ler"', h)
        self.assertIn('Como ler este boletim', h)
        for titulo, _ in TERMOS.values():
            self.assertIn(titulo, h)
        self.assertIn('1.520', h)
        self.assertIn('1.600', h)
        self.assertNotIn('http', h)
