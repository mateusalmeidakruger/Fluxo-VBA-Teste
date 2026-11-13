# -*- coding: utf-8 -*-
r"""Compara o forecast ATUAL (Comparativo\Codigo\forecast_ak.py) com a cópia
corrigida (forecast_ak_du.py) usando os mesmos dados. Não grava nada no Comparativo."""
import sys, os
for s in (sys.stdout, sys.stderr):
    try: s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

ORIG = r"C:\Users\mateus.ferreira\Documents\Relatório Diária Atualizado\Comparativo\Codigo"
sys.path.insert(0, ORIG)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import forecast_ak as A        # original
import forecast_ak_du as B     # corrigido
import comparativo_core as C
import pandas as pd

PONTOS = [3, 5, 7, 10, 12, 15, 18]

def rodar(M):
    out = {}
    for met, base, col in (('contas', M.CA_BASE, 'DataAberturaConta'),
                           ('cred', M.CR_BASE, 'DataCredenciamento')):
        hist = M.build_historico(base, col, 'cnpj', M.MESES_COMPLETOS)
        teste = [m for m in M.MESES_COMPLETOS if m >= 3]
        bt = M.backtest(hist, teste, PONTOS)
        pesos, _ = M.otimizar_pesos(bt)
        bt = M.aplicar_hibrido(bt, pesos)
        fc = M.forecast_mes_atual(hist, pesos, met)
        out[met] = dict(hist=hist, bt=bt, pesos=pesos, fc=fc)
    return out

ra, rb = rodar(A), rodar(B)
nome = {'contas': 'CONTAS ABERTAS', 'cred': 'CREDENCIAMENTO'}

for met in ('contas', 'cred'):
    a, b = ra[met], rb[met]
    print('\n' + '=' * 70)
    print(f"  {nome[met]} — {C.MES_ATUAL:02d}/{C.ANO}  (DU {a['fc']['du_idx']} de {a['fc']['du_total']}, acumulado {a['fc']['acumulado']:,})")
    print('=' * 70)
    print(f"  {'':24s}{'ATUAL':>10s}{'CORRIGIDO':>12s}{'DIF':>8s}")
    for k in a['fc']['forecasts']:
        va, vb = a['fc']['forecasts'][k], b['fc']['forecasts'][k]
        print(f"  {k:24s}{va:>10,.0f}{vb:>12,.0f}{vb-va:>+8,.0f}")
    print(f"  {'HÍBRIDO (Projeção)':24s}{a['fc']['forecast_hibrido']:>10,.0f}{b['fc']['forecast_hibrido']:>12,.0f}{b['fc']['forecast_hibrido']-a['fc']['forecast_hibrido']:>+8,.0f}")
    print(f"  {'Faixa p25–p75':24s}{a['fc']['forecast_p25']:>5,.0f}-{a['fc']['forecast_p75']:<5,.0f}{b['fc']['forecast_p25']:>6,.0f}-{b['fc']['forecast_p75']:<5,.0f}")
    print(f"\n  Pesos{'':19s}{'ATUAL':>10s}{'CORRIGIDO':>12s}")
    for k in a['pesos']:
        print(f"  {k:24s}{a['pesos'][k]:>10.1%}{b['pesos'][k]:>12.1%}")
    print(f"\n  MAPE backtesting (erro médio)")
    print(f"  {'Produção Restante':24s}{a['bt']['e_prod_restante_abs'].mean():>9.1f}%{b['bt']['e_prod_restante_abs'].mean():>11.1f}%")
    print(f"  {'Híbrido':24s}{a['bt']['e_hibrido_abs'].mean():>9.1f}%{b['bt']['e_hibrido_abs'].mean():>11.1f}%")
    print(f"\n  Erro médio do 'Produção Restante' por mês testado (+ = superestimou)")
    print(f"  {'mês':>5s}{'DUs':>5s}{'ATUAL':>10s}{'CORRIGIDO':>12s}")
    ga = a['bt'].groupby('mes').agg(du=('du_total', 'first'), e=('e_prod_restante', 'mean'))
    gb = b['bt'].groupby('mes')['e_prod_restante'].mean()
    for mes, r in ga.iterrows():
        print(f"  {mes:>5d}{int(r.du):>5d}{r.e:>+9.1f}%{gb[mes]:>+11.1f}%")
    ratio_a = a['fc']['forecast_hibrido'] / a['fc']['acumulado']
    ratio_b = b['fc']['forecast_hibrido'] / b['fc']['acumulado']
    print(f"\n  Fator aplicado às abas por coordenação: {ratio_a:.4f} -> {ratio_b:.4f}")

# Simulação de mês curto: mesma trajetória de outubro, mas como se o mês tivesse 19 DUs
print('\n' + '=' * 70)
print("  SIMULAÇÃO — mês de 19 DUs (como novembro), 10º DU, acumulado proporcional")
print('=' * 70)
for met in ('contas', 'cred'):
    hist = ra[met]['hist']
    med_dia = hist.groupby('mes')['producao_dia'].mean().median()
    acum = med_dia * 10
    fa = A.modelo_producao_restante(acum, 10, 19, hist, A.MESES_COMPLETOS)
    fb = B.modelo_producao_restante(acum, 10, 19, hist, B.MESES_COMPLETOS)
    rr = acum / 10 * 19
    print(f"  {nome[met]:16s} acum {acum:,.0f} | run rate {rr:,.0f} | Prod.Restante atual {fa:,.0f} ({fa/rr-1:+.1%}) | corrigido {fb:,.0f} ({fb/rr-1:+.1%})")
