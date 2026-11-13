import unittest

from tests.util_v2 import carrega_fixture


class TestFixture(unittest.TestCase):
    def test_fixture_tem_projecao(self):
        fx = carrega_fixture()
        for chave in ('ano', 'mes', 'kpi_supervisor', 'kpi_coordenador', 'kpi_empresa', 'sup_kpis'):
            self.assertIn(chave, fx)
        totais = fx['kpi_supervisor']['tabela_totais']
        for campo in ('contas_proj', 'contas_cheio', 'contas_proj_variacao'):
            self.assertIn(campo, totais)
        self.assertGreaterEqual(len(fx['kpi_empresa']['tabela_comparativa']), 1)


if __name__ == '__main__':
    unittest.main()
