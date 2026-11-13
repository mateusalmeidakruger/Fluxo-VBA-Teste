"""dev/comparar_v1_v2.py: pareia arquivos e acusa qualquer número diferente (rápido, sem dados reais)."""
import os
import shutil
import tempfile
import unittest

from dev.comparar_v1_v2 import compara_pastas
from render.render_resumo import build_row_totais_html, build_rows_comparativa_html
from render.render_resumo_v2 import linhas_html, total_html
from tests.util_v2 import carrega_fixture

FX = carrega_fixture()


class CompararV1V2Test(unittest.TestCase):
    def setUp(self):
        self.v1, self.v2 = tempfile.mkdtemp(), tempfile.mkdtemp()
        k = FX['kpi_supervisor']
        self.linhas, self.totais = k['tabela_comparativa'], k['tabela_totais']
        self._grava(self.v1, 'Comparativo_X.html',
                    build_rows_comparativa_html(self.linhas) + build_row_totais_html(self.totais))

    def tearDown(self):
        shutil.rmtree(self.v1, ignore_errors=True)
        shutil.rmtree(self.v2, ignore_errors=True)

    @staticmethod
    def _grava(pasta, nome, html):
        with open(os.path.join(pasta, nome), 'w', encoding='utf-8') as f:
            f.write(f'<table><tbody>{html}</tbody></table>')

    def _v2(self, linhas, totais):
        self._grava(self.v2, 'ComparativoV2_X.html', linhas_html(list(reversed(linhas))) + total_html(totais))

    def test_iguais_bate(self):
        self._v2(self.linhas, self.totais)
        self.assertEqual(compara_pastas(self.v1, self.v2, saida=lambda *_: None), 0)

    def test_numero_diferente_acusa(self):
        mexida = [dict(r) for r in self.linhas]
        mexida[0]['contas_atual'] += 1
        self._v2(mexida, self.totais)
        self.assertGreater(compara_pastas(self.v1, self.v2, saida=lambda *_: None), 0)

    def test_total_diferente_acusa(self):
        tot = dict(self.totais, cred_anterior=self.totais['cred_anterior'] + 1)
        self._v2(self.linhas, tot)
        self.assertGreater(compara_pastas(self.v1, self.v2, saida=lambda *_: None), 0)

    def test_arquivo_sem_par_acusa(self):
        self.assertGreater(compara_pastas(self.v1, self.v2, saida=lambda *_: None), 0)


if __name__ == '__main__':
    unittest.main()
