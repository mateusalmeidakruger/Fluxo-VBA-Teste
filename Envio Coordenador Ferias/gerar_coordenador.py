"""Gera o nível Coordenador (Comparativo, Zerados, Produção Santander) de UM
coordenador, mesmo de férias, reaproveitando o Fluxo Supervisores só para
leitura (rodar com python -B). Não grava histórico nem nada na pasta do Fluxo.

Uso: python -B gerar_coordenador.py "MARCIO SCKIO"
"""
import os
import sys
from datetime import date

FLUXO = r"C:\Users\mateus.ferreira\Documents\Fluxo Supervisores"
sys.path.insert(0, FLUXO)
os.chdir(FLUXO)

import interface as itf  # noqa: E402
from interface import (calculo, calculo_resumo, calculo_zerados, calculo_producao, historico_producao,
                       render_interativo, render_html_resumo, build_rows_comparativa_html,
                       render_html_zerados, build_rows_zerados_html, render_html_producao,
                       MESES, PASTA_DADOS, PASTA_HISTORICO_PRODUCAO, _slug, _com_supervisor,
                       _supervisores_para_hierarquia)

COORD = sys.argv[1] if len(sys.argv) > 1 else 'MARCIO SCKIO'
SAIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'saida', date.today().isoformat())
os.makedirs(SAIDA, exist_ok=True)

prod, usr, fve_ak, fve_jgk = calculo.carrega(PASTA_DADOS)
usr_anterior = calculo.carrega_usuarios_anterior(PASTA_DADOS)
ano, mes = calculo.detecta_mes_ano(prod)
sups_hier = _supervisores_para_hierarquia(usr)

projeto_por_sup = {}
for _, s in sups_hier.iterrows():
    eq = calculo.monta_equipe_supervisor(s['Matricula'], s['NomeUsuario'], prod, usr)
    core = calculo.kpis_time(eq, prod, usr, fve_ak, fve_jgk,
                             projeto_forcado=calculo.determina_projeto(s.get('Nome_Coordenador')))
    projeto_por_sup[s['Matricula']] = core['projeto']
sups_pres = sups_hier[sups_hier['Matricula'].isin({m for m, p in projeto_por_sup.items() if p == 'Presencial'})]
grupo_sups = sups_pres[sups_pres['Nome_Coordenador'].fillna('') == COORD]
if grupo_sups.empty:
    sys.exit(f"Coordenador {COORD} sem supervisores no Presencial.")

coord_row = calculo.busca_pessoa_valida(usr, COORD)
print(f"Coordenador: {COORD} ({calculo.status_pessoa(coord_row)}) | supervisores: {', '.join(grupo_sups['NomeUsuario'])}")
print(f"Usuarios DataRef: {usr['DataRef'].iloc[0]}")

gerados = []

# Comparativo (resumo)
mes_nome = MESES[mes]
eq_sup, eq_total, sem_sup = calculo.monta_equipe_coordenador(COORD, grupo_sups, prod, usr, usr_anterior=usr_anterior)
kpi = calculo_resumo.kpis_resumo_coordenador(coord_row, eq_sup, eq_total, prod, usr, fve_ak, fve_jgk, ano, mes,
                                             sem_sup, usr_anterior=usr_anterior)
sup_rows = [(None, sr) for sr, _e in eq_sup]
html = render_interativo.render_html_interativo(
    'Comparativo', render_html_resumo,
    lambda sr: calculo_resumo.kpis_resumo_supervisor(sr, prod, usr, fve_ak, fve_jgk, ano, mes, usr_anterior=usr_anterior),
    kpi, sup_rows, ano, mes, tabelas_consultor=[('tabela_comparativa', build_rows_comparativa_html)],
    thead_consultor_fn=render_interativo.thead_resumo, mostrar_aba_consultor=False)
gerados.append(('resumo', f"Comparativo_{mes_nome}_{ano}_Coordenador_{_slug(COORD)}.html", html))

# Produção Parceiro Santander (histórico só lido, não gravado)
eq_sup, eq_total, sem_sup = calculo.monta_equipe_coordenador(COORD, grupo_sups, prod, usr)
kpi = calculo_producao.kpis_producao_coordenador(
    coord_row, eq_sup, eq_total, prod, usr, fve_ak, fve_jgk, ano, mes, sem_sup,
    historico_anterior=historico_producao.carrega_ultimo(PASTA_HISTORICO_PRODUCAO))
html = render_html_producao(kpi, ano, mes,
                            data_ultimo_snapshot=historico_producao.data_ultimo_snapshot(PASTA_HISTORICO_PRODUCAO))
gerados.append(('producao', f"ProducaoParceiroSantander_{mes_nome}_{ano}_Coordenador_{_slug(COORD)}.html", html))

# Zerados (mês detectado pelo FVE)
ano_z, mes_z = calculo_zerados.detecta_mes_ano_fve(fve_ak, fve_jgk)
kpi = calculo_zerados.kpis_zerados_coordenador(coord_row, eq_sup, eq_total, prod, usr, fve_ak, fve_jgk,
                                               ano_z, mes_z, sem_sup)
kpi['selo_resumo'] = calculo_zerados.selo_resumo_equipes(eq_sup, prod, usr, fve_ak, fve_jgk, ano_z, mes_z)
linhas = [(None, sr['NomeUsuario'], _com_supervisor(calculo_zerados.kpis_zerados_supervisor(
    sr, prod, usr, fve_ak, fve_jgk, ano_z, mes_z)['tabela'], sr['NomeUsuario'])) for sr, _e in eq_sup]
for nome_g, eq_g in (sem_sup or []):
    linhas.append((None, nome_g, _com_supervisor(
        calculo_zerados.kpis_zerados_avulso(eq_g, prod, usr, fve_ak, fve_jgk, ano_z, mes_z), None)))
aba = render_interativo.monta_aba_consultores(
    'consultores', 'Por Consultor', linhas, build_rows_zerados_html,
    render_interativo.thead_zerados(kpi)[0], filtro_coordenador=False,
    banner_html=render_interativo.banner_zerados_html('Consultores', 'Indicações FVE · Almeida Kruger'))
html = render_interativo.render_html_dashboard('Zerados', kpi, render_html_zerados, ano_z, mes_z, [aba])
gerados.append(('zerados', f"Zerados_{MESES[kpi['mes_ref']]}_{kpi['ano_ref']}_Coordenador_{_slug(COORD)}.html", html))

for modelo, nome, html in gerados:
    caminho = os.path.join(SAIDA, nome)
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"OK {modelo}: {caminho}")
