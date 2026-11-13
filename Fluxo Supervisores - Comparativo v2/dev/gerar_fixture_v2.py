"""Gera tests/fixtures/kpis_v2.pkl com kpis reais do `calculo_resumo` (Comparativo v2).

Carrega os dados como `app_web.app_headless.BoletimAppHeadless` e calcula, com os
mesmos argumentos de `interface.py`, os kpis de um supervisor, um coordenador e
o bloco Empresa Presencial. Nao gera HTML e nao envia nada.
Uso (na raiz do repo): python dev/gerar_fixture_v2.py
"""
import os
import pickle
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)

from calculo import calculo  # noqa: E402
from calculo import calculo_resumo  # noqa: E402
from app_web.app_headless import BoletimAppHeadless  # noqa: E402

SUP_ALVO = 'RAFAEL LEMOS QUINTANILHA'
COORD_ALVO = 'MARCIO SCKIO'
SAIDA = os.path.join(RAIZ, 'tests', 'fixtures', 'kpis_v2.pkl')


def main():
    app = BoletimAppHeadless()
    t0 = time.time()
    while not app._dados_prontos:
        if app._dados_erro:
            raise SystemExit(f"Erro ao carregar dados: {app._dados_erro}")
        if time.time() - t0 > 900:
            raise SystemExit("Timeout carregando dados")
        time.sleep(1)

    prod, usr, fve_ak, fve_jgk = app._prod, app._usr, app._fve_ak, app._fve_jgk
    ano, mes, usr_ant = app._ano, app._mes, app._usr_anterior
    hier = app._sups_hierarquia
    presencial = {m for m, p in app._projeto_por_sup.items() if p == 'Presencial'}
    sups_presencial = hier[hier['Matricula'].isin(presencial)]

    # supervisor
    linha = hier[hier['NomeUsuario'] == SUP_ALVO]
    sup_row = linha.iloc[0] if len(linha) else None
    if sup_row is None or calculo.status_pessoa(sup_row) != 'ATIVO' \
            or len(calculo.monta_equipe_supervisor(sup_row['Matricula'], sup_row['NomeUsuario'], prod, usr)) == 0:
        sup_row = None
        for _, r in hier.iterrows():
            if calculo.status_pessoa(r) == 'ATIVO' and \
                    len(calculo.monta_equipe_supervisor(r['Matricula'], r['NomeUsuario'], prod, usr)) > 0:
                sup_row = r
                break
        print(f"AVISO: {SUP_ALVO} indisponivel; usando {sup_row['NomeUsuario']}")
    kpi_sup = calculo_resumo.kpis_resumo_supervisor(sup_row, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                    usr_anterior=usr_ant)

    # coordenador e grupos do bloco Presencial
    chave = sups_presencial['Nome_Coordenador'].fillna('(sem coordenador)')
    grupos_presencial, coordenadores, sup_kpis, kpi_coord = [], [], [], None
    for coord_nome, grupo in sups_presencial.groupby(chave):
        equipes_por_sup, equipe_total, sem_sup = calculo.monta_equipe_coordenador(
            coord_nome, grupo, prod, usr, usr_anterior=usr_ant)
        coord_row = calculo.busca_coordenador_para_hierarquia(usr, coord_nome, equipe_total)
        if coord_row is None:
            continue
        grupos_presencial.append((coord_nome, calculo.status_pessoa(coord_row), equipe_total))
        kc = calculo_resumo.kpis_resumo_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr,
                                                    fve_ak, fve_jgk, ano, mes, sem_sup, usr_anterior=usr_ant)
        if coord_nome == COORD_ALVO:
            kpi_coord = kc
        for s_row, _eq in equipes_por_sup:
            ks = calculo_resumo.kpis_resumo_supervisor(s_row, prod, usr, fve_ak, fve_jgk, ano, mes,
                                                       usr_anterior=usr_ant)
            sup_kpis.append((coord_nome, s_row['NomeUsuario'], ks))
    if kpi_coord is None:
        raise SystemExit(f"Coordenador {COORD_ALVO} nao encontrado no bloco Presencial")

    kpi_emp = calculo_resumo.kpis_resumo_empresa('Presencial', 'Presencial', grupos_presencial,
                                                 prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=usr_ant)

    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, 'wb') as f:
        pickle.dump({'ano': ano, 'mes': mes, 'kpi_supervisor': kpi_sup, 'kpi_coordenador': kpi_coord,
                     'kpi_empresa': kpi_emp, 'sup_kpis': sup_kpis}, f)

    for rot, k in (('supervisor', kpi_sup), ('coordenador', kpi_coord), ('empresa', kpi_emp)):
        print(f"{rot}: titular={k.get('titular')!r} linhas tabela_comparativa={len(k['tabela_comparativa'])}")
    print(f"sup_kpis: {len(sup_kpis)} supervisores; gravado em {SAIDA}")


if __name__ == '__main__':
    main()
