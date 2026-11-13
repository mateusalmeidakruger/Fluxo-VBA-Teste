"""Comparativo v2 integrado ao app (Task 6) — ponta a ponta com os dados reais.

Lento (~2 min só pra carregar os dados): só roda com V2_E2E=1.
    Git Bash:   V2_E2E=1 python -m unittest tests.test_integracao_v2 -v
    cmd:        set V2_E2E=1 && python -m unittest tests.test_integracao_v2 -v
Com V2_E2E_SAIDA=<pasta>, guarda cópia dos HTML gerados (subpastas resumo/,
resumo_v2/ e base/) — entrada do dev/prints_v1_v2.py.

Gera em pastas temporárias (interface.PASTA_SAIDA trocado) e NUNCA chama envio
de e-mail. Também gera o v1 com o interface.py do commit base (antes da Task 6)
e confere que os arquivos do v1 saem byte a byte iguais.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMIT_BASE = '9a05511'  # interface.py antes do resumo_v2
FILTRO = 'MARCIO SCKIO'
LOTES = [('empresa', 'Todos'), ('coordenador', FILTRO), ('supervisor', FILTRO)]


def _interface_base():
    """Carrega o interface.py do COMMIT_BASE como módulo à parte (ou None sem git)."""
    try:
        fonte = subprocess.run(['git', 'show', f'{COMMIT_BASE}:interface.py'], cwd=RAIZ,
                               capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    pasta = tempfile.mkdtemp(prefix='v2_base_')
    caminho = os.path.join(pasta, 'interface_base.py')
    with open(caminho, 'wb') as f:
        f.write(fonte)
    spec = importlib.util.spec_from_file_location('interface_base', caminho)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.SCRIPT_DIR = RAIZ
    return mod


@unittest.skipUnless(os.environ.get('V2_E2E'), 'teste lento: defina V2_E2E=1 para rodar')
class IntegracaoV2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(RAIZ)
        if RAIZ not in sys.path:
            sys.path.insert(0, RAIZ)
        import interface
        from app_web.app_headless import BoletimAppHeadless
        cls.interface = interface
        cls.pasta_original = interface.PASTA_SAIDA
        cls.app = app = BoletimAppHeadless()
        # nunca enviar nada: qualquer _enviar* chamado por engano estoura o teste
        for nome in [n for n in dir(app) if n.startswith('_enviar')]:
            setattr(app, nome, cls._proibido(nome))
        t0 = time.time()
        while not app._dados_prontos:
            if app._dados_erro:
                raise RuntimeError(f'Erro ao carregar dados: {app._dados_erro}')
            if time.time() - t0 > 900:
                raise RuntimeError('Timeout carregando dados')
            time.sleep(1)
        cls.pastas = {}
        cls.lotes = {}
        for modelo in ('resumo', 'resumo_v2'):
            cls.pastas[modelo] = tempfile.mkdtemp(prefix=f'{modelo}_')
            for nivel, filtro in LOTES:
                cls.lotes[(modelo, nivel)] = cls._gera(interface, modelo, nivel, filtro, cls.pastas[modelo])
        cls.base = _interface_base()
        if cls.base is not None:
            cls.pastas['base'] = tempfile.mkdtemp(prefix='resumo_base_')
            classe_base = type('AppBase', (type(app),), {
                n: f for n, f in vars(cls.base.BoletimApp).items() if n.startswith('_gerar')})
            classe_atual = type(app)
            app.__class__ = classe_base
            try:
                for nivel, filtro in LOTES:
                    cls.lotes[('base', nivel)] = cls._gera(cls.base, 'resumo', nivel, filtro, cls.pastas['base'])
            finally:
                app.__class__ = classe_atual

    @staticmethod
    def _proibido(nome):
        def _f(*_a, **_kw):
            raise AssertionError(f'{nome} chamado no teste — envio de e-mail é proibido')
        return _f

    @classmethod
    def _gera(cls, modulo, modelo, nivel, filtro, pasta):
        app = cls.app
        modulo.PASTA_SAIDA = pasta
        app._boletins = []
        app._pulados_geracao = []
        app._ultima_geracao = None
        app._modelo.set(modelo)
        app._nivel.set(nivel)
        app._filtro_var.set(filtro)
        app._running = True
        try:
            app._gerar()
        finally:
            modulo.PASTA_SAIDA = cls.pasta_original if modulo is cls.interface else modulo.PASTA_SAIDA
        return app._ultima_geracao

    @classmethod
    def tearDownClass(cls):
        cls.interface.PASTA_SAIDA = cls.pasta_original
        # V2_E2E_SAIDA=<pasta>: guarda uma cópia dos HTML (ex.: pra dev/prints_v1_v2.py)
        destino = os.environ.get('V2_E2E_SAIDA')
        if destino:
            for chave, pasta in cls.pastas.items():
                shutil.copytree(pasta, os.path.join(destino, chave), dirs_exist_ok=True)
        for pasta in cls.pastas.values():
            shutil.rmtree(pasta, ignore_errors=True)

    def _arquivos(self, chave):
        return sorted(os.listdir(self.pastas[chave]))

    def test_tres_niveis_geram_e_batem(self):
        for (modelo, nivel), lote in self.lotes.items():
            with self.subTest(modelo=modelo, nivel=nivel):
                self.assertIsNotNone(lote, 'geração não terminou (_fim_geracao não chamado)')
                self.assertEqual(lote['falhas'], [])
                self.assertGreater(lote['ok'], 0)
        v1, v2 = self._arquivos('resumo'), self._arquivos('resumo_v2')
        self.assertTrue(v1 and all(n.startswith('Comparativo_') for n in v1), v1)
        self.assertTrue(v2 and all(n.startswith('ComparativoV2_') for n in v2), v2)
        self.assertEqual([n[len('Comparativo_'):] for n in v1], [n[len('ComparativoV2_'):] for n in v2])
        for parte in ('_Empresa_Presencial.html', '_Empresa_Remoto.html', '_Coordenador_'):
            self.assertTrue(any(parte in n for n in v2), f'{parte} não gerado: {v2}')
        self.assertTrue(any('_Empresa_' not in n and '_Coordenador_' not in n for n in v2), 'sem Supervisor')
        for nome in v2:
            with open(os.path.join(self.pastas['resumo_v2'], nome), encoding='utf-8') as f:
                html = f.read()
            self.assertNotIn('http://', html, nome)
            self.assertNotIn('https://', html, nome)
            self.assertIn('v2-', html, nome)
        proc = subprocess.run([sys.executable, os.path.join(RAIZ, 'dev', 'comparar_v1_v2.py'),
                               self.pastas['resumo'], self.pastas['resumo_v2']],
                              capture_output=True, text=True, encoding='utf-8', cwd=RAIZ)
        print('\n' + proc.stdout)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('[OK]', proc.stdout)

    def test_v1_igual_ao_commit_base(self):
        if self.base is None:
            self.skipTest('git indisponível para carregar o interface.py base')
        base, v1 = self._arquivos('base'), self._arquivos('resumo')
        self.assertEqual(base, v1)
        for nome in v1:
            with self.subTest(arquivo=nome):
                with open(os.path.join(self.pastas['base'], nome), 'rb') as f:
                    a = f.read()
                with open(os.path.join(self.pastas['resumo'], nome), 'rb') as f:
                    b = f.read()
                self.assertEqual(a, b, f'{nome}: v1 mudou em relação ao commit base')


if __name__ == '__main__':
    unittest.main()
