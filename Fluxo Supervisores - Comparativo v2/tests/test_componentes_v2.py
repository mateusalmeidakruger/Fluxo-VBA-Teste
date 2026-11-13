import unittest
from datetime import date

from render.render import fmt_int
from render import render_resumo_v2 as v2
from tests.util_v2 import carrega_fixture

FX = carrega_fixture()


def _periodos(kpi):
    return {'indic': kpi['periodo'], 'contas': kpi['periodo_contas'], 'cred': kpi['periodo_cred']}


def _base(kpi):
    from calculo.calculo_resumo import base_projecao
    return base_projecao(kpi['periodo_contas'])


class TestComponentesV2(unittest.TestCase):
    def test_seta_variacao_formatos(self):
        s = v2.seta_variacao(1.1)
        self.assertIn('+1,1%', s); self.assertIn('up', s)
        s = v2.seta_variacao(-0.1)
        self.assertIn('0,1%', s); self.assertIn('down', s)
        s = v2.seta_variacao(0)
        self.assertIn('0,0%', s); self.assertIn('flat', s)
        self.assertIn('novo', v2.seta_variacao(None, novo=True))

    def test_frase_empate_tres_formas(self):
        d = (date(2026, 11, 1), date(2026, 11, 30))
        f = v2.frase_empate((10, 19, 21, d), 'Novembro', 'outubro')
        self.assertIn('+10,5%', f); self.assertIn('para empatar', f)
        self.assertIn('abaixo', v2.frase_empate((10, 22, 21, d), 'Novembro', 'outubro'))
        self.assertIn('ritmo igual fecha igual', v2.frase_empate((10, 21, 21, d), 'Novembro', 'outubro'))

    def test_hero_ordem_e_valores(self):
        kpi = FX['kpi_supervisor']; t = kpi['tabela_totais']
        h = v2.hero_html(t, _base(kpi), 'Outubro', 'setembro')
        self.assertLess(h.index('Contas abertas'), h.index('Credenciamento'))
        self.assertLess(h.index('Credenciamento'), h.index('Indicações'))
        self.assertIn(fmt_int(round(t['contas_proj'])), h)
        self.assertIn(fmt_int(t['contas_cheio']), h)
        self.assertIn('v2-card--principal', h)
        self.assertIn('data-v2="contas-proj"', h)

    def test_linhas_atributos(self):
        linhas = FX['kpi_empresa']['tabela_comparativa']
        h = v2.linhas_html(linhas, 'setembro', 'Outubro')
        self.assertEqual(h.count('<tr '), len(linhas))
        self.assertEqual(h.count('data-contas-proj'), len(linhas))
        self.assertEqual(h.count('data-contas-pv'), len(linhas))
        self.assertIn('data-grupo="Contas abertas"', h)

    def test_cheio_zero_vira_novo(self):
        base = dict(FX['kpi_empresa']['tabela_comparativa'][0])
        base.update(nome='NOVO', contas_cheio=0, contas_proj=5.0, contas_anterior=0)
        outras = [dict(r) for r in FX['kpi_empresa']['tabela_comparativa'][:3]]
        h = v2.linhas_html([base], 'setembro', 'Outubro')
        self.assertIn('novo', h); self.assertIn('data-contas-pv="-9999"', h)
        ordem = v2.ordena_linhas([base] + outras)
        self.assertEqual(ordem[-1]['nome'], 'NOVO')

    def test_ritmo_periodo_fallback(self):
        kpi = FX['kpi_supervisor']
        p = _periodos(kpi); p['cred'] = p['indic']
        h = v2.ritmo_html(kpi['tabela_totais'], p)
        ini, fim = p['indic']['atual']
        self.assertIn(f'{ini.day:02d}/{ini.month:02d} a {fim.day:02d}/{fim.month:02d}', h)

    def test_sem_url_externa(self):
        kpi = FX['kpi_empresa']; t = kpi['tabela_totais']
        saidas = [
            v2.seta_variacao(1.0), v2.frase_empate(_base(kpi), 'Outubro', 'setembro'),
            v2.hero_html(t, _base(kpi), 'Outubro', 'setembro'),
            v2.ritmo_html(t, _periodos(kpi)),
            v2.barra_fve_html(kpi['fve']['totais'], kpi['fve']['pct']),
            v2.grafico_html(kpi['fve']['chart']),
            v2.linhas_html(kpi['tabela_comparativa'], 'setembro', 'Outubro'),
            v2.total_html(t, 'setembro', 'Outubro'),
        ]
        for s in saidas:
            self.assertNotIn('http', s)
        self.assertEqual(v2.total_html(t, 'setembro', 'Outubro').count('<tr '), 1)
        self.assertEqual(v2.barra_fve_html(kpi['fve']['totais'], kpi['fve']['pct']).count('v2-seg '), 5)


if __name__ == '__main__':
    unittest.main()


class TestRevisaoTask4(unittest.TestCase):
    def test_ritmo_diff_tem_seta_e_sinal(self):
        import re
        kpi = FX['kpi_supervisor']
        per = _periodos(kpi)
        for diff, cls, sinal in ((-6, 'falta', '−6'), (6, 'alem', '+6'), (0, 'igual', '0')):
            t = dict(kpi['tabela_totais'], contas_diff=diff, cred_diff=diff, indic_diff=diff)
            h = v2.ritmo_html(t, per)
            tags = re.findall(r'<span class="v2-diff [^"]*">(.*?)</span></span>', h)
            self.assertEqual(len(tags), 3, h)
            for tag in tags:
                self.assertIn('<svg', tag)
                self.assertIn(sinal, tag)

    def test_hero_botao_por_metrica(self):
        kpi = FX['kpi_supervisor']
        h = v2.hero_html(kpi['tabela_totais'], _base(kpi), 'Outubro', 'setembro',
                         botao=lambda k: f'[[{k}]]')
        for m, termo in (('contas', 'contas'), ('cred', 'cred'), ('indic', 'indicacoes')):
            card = h.split(f'data-v2-card="{m}"')[1].split('</article>')[0]
            topo = card.split('</header>')[0]
            self.assertIn(f'[[{termo}]]', topo)
            self.assertNotIn('[[proj]]', topo)
            self.assertIn('[[proj]]', card)
