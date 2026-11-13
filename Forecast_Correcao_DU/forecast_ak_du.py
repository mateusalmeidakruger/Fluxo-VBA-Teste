#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MODELO DE FORECAST — Almeida Kruger
====================================
Previsão estatística de contas abertas e credenciamento usando modelo
híbrido de 5 componentes calibrado por backtesting.

Importa configuração e dados de comparativo_core.py (fonte única de verdade).
Execução:  python forecast_ak.py        (na pasta Codigo/)
Saída:     forecast_results.json         (na mesma pasta, lido por gerar_dashboard.py)
"""

# CÓPIA DE TESTE — correção do componente "Produção Restante" para meses com
# quantidade diferente de dias úteis. O original continua em
# Relatório Diária Atualizado\Comparativo\Codigo\forecast_ak.py (não alterado).
# Lê comparativo_core direto da pasta do Comparativo (somente leitura).
import sys as _sys0
_sys0.path.insert(0, r"C:\Users\mateus.ferreira\Documents\Relatório Diária Atualizado\Comparativo\Codigo")

import comparativo_core as C
import pandas as pd
import numpy as np
import json
import os
from datetime import date
from scipy.optimize import minimize

# ---------------------------------------------------------------------------
# Terminal do Windows em cp1252/cp1250 não aceita acento: sem isso um simples
# print("Consistência...") derruba o script inteiro com UnicodeEncodeError,
# depois de todo o trabalho pesado já ter sido feito. Força UTF-8 na saída.
# ---------------------------------------------------------------------------
import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

# ============================================================================
# 0. CONFIG (herdada de comparativo_core — atualizar lá, não aqui)
# ============================================================================
ANO = C.ANO
MES_ATUAL = C.MES_ATUAL
CORTE_CONTAS = C.CORTE_CONTAS
CORTE_CRED = C.CORTE_CRED

# Meses completos para treino: janeiro até o mês anterior ao atual
MESES_COMPLETOS = list(range(1, MES_ATUAL))

# Dados já carregados por comparativo_core
PROD = C.PROD

CA_BASE = PROD[
    (PROD['Produto'] == 'CONTA_CORRENTE_PJ') &
    (PROD['Status'].isin(C.STATUS_PROD)) &
    (PROD['Substatus'].isin(C.SUBSTATUS_CONTA_ABERTA))
].copy()

CR_BASE = PROD[
    (PROD['Produto'] == 'CREDENCIAMENTO') &
    (PROD['Status'].isin(C.STATUS_PROD))
].copy()

print(f"  Contas abertas base: {len(CA_BASE):,} registros")
print(f"  Credenciamento base: {len(CR_BASE):,} registros")

# Path de saída: mesma pasta do script (Codigo/)
_BASE = os.path.dirname(os.path.abspath(__file__))
RESULTS_PATH = os.path.join(_BASE, 'forecast_results_du.json')   # nunca sobrescreve o do Comparativo


# ============================================================================
# 1. BASE HISTÓRICA NORMALIZADA
# ============================================================================
def build_historico(df, date_col, cnpj_col, meses_completos):
    """
    Constrói tabela normalizada por dia útil:
    mes, du_idx (1-based), du_total, du_frac, producao_dia, acumulado, total_mes, pct_realizado
    """
    rows = []
    for mes in meses_completos:
        du_list = C.du_mes_cheio(ANO, mes)
        du_total = len(du_list)

        daily = []
        for d in du_list:
            n = df[df[date_col] == d][cnpj_col].nunique()
            daily.append(n)

        total_mes = sum(daily)

        acum = 0
        for i, n in enumerate(daily):
            acum += n
            pct = acum / total_mes if total_mes > 0 else 0
            rows.append({
                'mes': mes,
                'du_idx': i + 1,
                'du_total': du_total,
                'du_frac': (i + 1) / du_total,
                'producao_dia': n,
                'acumulado': acum,
                'total_mes': total_mes,
                'pct_realizado': pct,
            })

    return pd.DataFrame(rows)


# ============================================================================
# 2. CURVA HISTÓRICA
# ============================================================================
def curva_historica(hist_df, meses_treino):
    sub = hist_df[hist_df['mes'].isin(meses_treino)].copy()
    curves = {}
    for mes in meses_treino:
        m = sub[sub['mes'] == mes]
        curves[mes] = {
            'fracs': m['du_frac'].values,
            'pcts': m['pct_realizado'].values,
        }
    return curves


def pct_historico(curves, frac_alvo):
    pcts = []
    for mes, c in curves.items():
        pct = np.interp(frac_alvo, c['fracs'], c['pcts'])
        pcts.append(pct)
    return np.median(pcts), np.array(pcts)


# ============================================================================
# 3. OS 5 MODELOS DE FORECAST
# ============================================================================

def modelo_run_rate(acumulado, du_decorridos, du_total):
    """A: Run Rate simples (projeção linear)."""
    if du_decorridos == 0:
        return 0
    return acumulado / du_decorridos * du_total


def modelo_curva_historica(acumulado, du_idx, du_total, curves):
    """B: Forecast pela curva histórica — acumulado / pct_historico."""
    frac = du_idx / du_total
    pct_med, _ = pct_historico(curves, frac)
    if pct_med <= 0:
        return acumulado
    return acumulado / pct_med


def modelo_producao_restante(acumulado, du_idx, du_total, hist_df, meses_treino):
    """C: Acumulado + produção restante mediana dos meses históricos.

    O restante de cada mês histórico vira RITMO por dia útil e é multiplicado
    pelos dias úteis que faltam no mês atual — somar o volume absoluto
    superestima meses curtos (ex.: novembro/2026, 19 DUs) e subestima longos."""
    restantes = []
    du_rest_atual = du_total - du_idx
    for mes in meses_treino:
        m = hist_df[hist_df['mes'] == mes]
        total_mes = m['total_mes'].iloc[0]
        du_total_m = m['du_total'].iloc[0]

        frac = du_idx / du_total
        du_equiv = round(frac * du_total_m)
        du_equiv = max(1, min(du_equiv, du_total_m))

        acum_equiv = m[m['du_idx'] == du_equiv]['acumulado'].values
        if len(acum_equiv) > 0:
            du_rest_m = du_total_m - du_equiv
            if du_rest_m > 0:
                ritmo = (total_mes - acum_equiv[0]) / du_rest_m
                restantes.append(ritmo * du_rest_atual)
            else:
                restantes.append(0)

    if not restantes:
        return acumulado
    return acumulado + np.median(restantes)


def modelo_meses_semelhantes(acumulado, du_idx, du_total, hist_df, meses_treino, top_k=3):
    """D: Meses com trajetória semelhante — mediana dos forecasts."""
    frac = du_idx / du_total
    similarities = []

    for mes in meses_treino:
        m = hist_df[hist_df['mes'] == mes]
        du_total_m = m['du_total'].iloc[0]

        du_equiv = round(frac * du_total_m)
        du_equiv = max(1, min(du_equiv, du_total_m))

        row = m[m['du_idx'] == du_equiv]
        if len(row) == 0:
            continue

        pct_hist = row['pct_realizado'].values[0]
        forecast_mes = acumulado / pct_hist if pct_hist > 0 else 0

        similarities.append({
            'mes': mes,
            'forecast': forecast_mes,
        })

    if not similarities:
        return acumulado

    forecasts = [s['forecast'] for s in similarities if s['forecast'] > 0]
    if not forecasts:
        return acumulado

    return np.median(forecasts)


def modelo_tendencia_recente(acumulado, daily_series, du_idx, du_total, hist_df, meses_treino):
    """E: Tendência dos últimos 5 DUs + ritmo histórico restante."""
    if du_idx < 5:
        return modelo_run_rate(acumulado, du_idx, du_total)

    ultimos_5 = daily_series[max(0, du_idx - 5):du_idx]
    media_recente = np.mean(ultimos_5)

    du_restantes = du_total - du_idx
    frac = du_idx / du_total

    ritmos_segunda_metade = []
    for mes in meses_treino:
        m = hist_df[hist_df['mes'] == mes]
        du_total_m = m['du_total'].iloc[0]
        du_equiv = round(frac * du_total_m)
        du_equiv = max(1, min(du_equiv, du_total_m))

        prod_ate = m[m['du_idx'] == du_equiv]['acumulado'].values[0]
        total_m = m['total_mes'].iloc[0]
        prod_apos = total_m - prod_ate
        dus_apos = du_total_m - du_equiv

        if dus_apos > 0:
            ritmos_segunda_metade.append(prod_apos / dus_apos)

    if not ritmos_segunda_metade:
        return acumulado + media_recente * du_restantes

    ritmo_hist_med = np.median(ritmos_segunda_metade)
    ritmo_projetado = 0.5 * media_recente + 0.5 * ritmo_hist_med

    return acumulado + ritmo_projetado * du_restantes


# ============================================================================
# 4. MODELO HÍBRIDO
# ============================================================================
def modelo_hibrido(forecasts, pesos):
    total = 0
    for nome, valor in forecasts.items():
        total += valor * pesos.get(nome, 0)
    return total


# ============================================================================
# 5. BACKTESTING
# ============================================================================
def backtest(hist_df, meses_teste, pontos_du=None):
    """
    Para cada mês de teste × ponto DU, simula forecast usando APENAS
    dados anteriores (sem vazamento de dados futuros).
    """
    if pontos_du is None:
        pontos_du = [3, 5, 7, 10, 12, 15, 18]

    resultados = []

    for mes_teste in meses_teste:
        meses_treino = [m for m in MESES_COMPLETOS if m < mes_teste]
        if len(meses_treino) < 2:
            continue

        m_teste = hist_df[hist_df['mes'] == mes_teste]
        du_total = m_teste['du_total'].iloc[0]
        total_real = m_teste['total_mes'].iloc[0]
        daily = m_teste['producao_dia'].values

        curves = curva_historica(hist_df, meses_treino)

        for du in pontos_du:
            if du > du_total:
                continue

            acum = m_teste[m_teste['du_idx'] == du]['acumulado'].values[0]
            daily_ate = daily[:du]

            fa = modelo_run_rate(acum, du, du_total)
            fb = modelo_curva_historica(acum, du, du_total, curves)
            fc = modelo_producao_restante(acum, du, du_total, hist_df, meses_treino)
            fd = modelo_meses_semelhantes(acum, du, du_total, hist_df, meses_treino)
            fe = modelo_tendencia_recente(acum, daily_ate, du, du_total, hist_df, meses_treino)

            resultados.append({
                'mes': mes_teste,
                'du_idx': du,
                'du_total': du_total,
                'du_frac': du / du_total,
                'acumulado': acum,
                'pct_realizado': acum / total_real,
                'total_real': total_real,
                'f_run_rate': fa,
                'f_curva_hist': fb,
                'f_prod_restante': fc,
                'f_meses_simil': fd,
                'f_tendencia': fe,
            })

    df = pd.DataFrame(resultados)

    for col in ['f_run_rate', 'f_curva_hist', 'f_prod_restante', 'f_meses_simil', 'f_tendencia']:
        nome = col.replace('f_', 'e_')
        df[nome] = ((df[col] - df['total_real']) / df['total_real'] * 100)
        df[nome + '_abs'] = df[nome].abs()

    return df


# ============================================================================
# 6. OTIMIZAÇÃO DOS PESOS
# ============================================================================
def otimizar_pesos(bt_df):
    modelos = ['f_run_rate', 'f_curva_hist', 'f_prod_restante', 'f_meses_simil', 'f_tendencia']
    forecasts_matrix = bt_df[modelos].values
    reais = bt_df['total_real'].values

    def objetivo(w):
        w_norm = np.abs(w) / np.abs(w).sum()
        hibrido = forecasts_matrix @ w_norm
        mape = np.mean(np.abs(hibrido - reais) / reais) * 100
        return mape

    w0 = np.ones(5) / 5
    constraints = {'type': 'eq', 'fun': lambda w: np.sum(w) - 1}
    bounds = [(0, 1)] * 5

    result = minimize(objetivo, w0, method='SLSQP', bounds=bounds, constraints=constraints)
    pesos_otim = result.x / result.x.sum()
    nomes = ['run_rate', 'curva_hist', 'prod_restante', 'meses_simil', 'tendencia']

    return dict(zip(nomes, pesos_otim)), result.fun


def aplicar_hibrido(bt_df, pesos):
    mapa = {
        'run_rate': 'f_run_rate',
        'curva_hist': 'f_curva_hist',
        'prod_restante': 'f_prod_restante',
        'meses_simil': 'f_meses_simil',
        'tendencia': 'f_tendencia',
    }
    bt_df = bt_df.copy()
    bt_df['f_hibrido'] = sum(bt_df[mapa[k]] * v for k, v in pesos.items())
    bt_df['e_hibrido'] = (bt_df['f_hibrido'] - bt_df['total_real']) / bt_df['total_real'] * 100
    bt_df['e_hibrido_abs'] = bt_df['e_hibrido'].abs()
    return bt_df


# ============================================================================
# 7. FORECAST DO MÊS CORRENTE
# ============================================================================
def forecast_mes_atual(hist_df, pesos, metrica='contas'):
    """
    Gera o forecast do mês atual usando todos os meses completos como treino.
    """
    meses_treino = MESES_COMPLETOS

    if metrica == 'contas':
        df_base = CA_BASE
        date_col = 'DataAberturaConta'
        corte = CORTE_CONTAS
    else:
        df_base = CR_BASE
        date_col = 'DataCredenciamento'
        corte = CORTE_CRED

    du_mes = C.du_mes_cheio(ANO, MES_ATUAL)
    du_total = len(du_mes)

    du_ate_corte = [d for d in du_mes if d <= corte]
    du_idx = len(du_ate_corte)

    # Produção diária até o corte
    daily = []
    for d in du_ate_corte:
        n = df_base[df_base[date_col] == d]['cnpj'].nunique()
        daily.append(n)

    acum = sum(daily)

    curves = curva_historica(hist_df, meses_treino)

    fa = modelo_run_rate(acum, du_idx, du_total)
    fb = modelo_curva_historica(acum, du_idx, du_total, curves)
    fc = modelo_producao_restante(acum, du_idx, du_total, hist_df, meses_treino)
    fd = modelo_meses_semelhantes(acum, du_idx, du_total, hist_df, meses_treino)
    fe = modelo_tendencia_recente(acum, daily, du_idx, du_total, hist_df, meses_treino)

    forecasts = {
        'run_rate': fa,
        'curva_hist': fb,
        'prod_restante': fc,
        'meses_simil': fd,
        'tendencia': fe,
    }
    fh = modelo_hibrido(forecasts, pesos)

    todos = [fa, fb, fc, fd, fe]

    return {
        'metrica': metrica,
        'du_idx': du_idx,
        'du_total': du_total,
        'du_restantes': du_total - du_idx,
        'acumulado': acum,
        'pct_realizado_estimado': acum / fh if fh > 0 else 0,
        'daily': daily,
        'forecasts': forecasts,
        'forecast_hibrido': fh,
        'forecast_min': min(todos),
        'forecast_max': max(todos),
        'forecast_p25': np.percentile(todos, 25),
        'forecast_p75': np.percentile(todos, 75),
    }


# ============================================================================
# 8. EXECUÇÃO PRINCIPAL
# ============================================================================
if __name__ == '__main__':
    print("\nConstruindo base histórica normalizada...")
    hist_contas = build_historico(CA_BASE, 'DataAberturaConta', 'cnpj', MESES_COMPLETOS)
    hist_cred = build_historico(CR_BASE, 'DataCredenciamento', 'cnpj', MESES_COMPLETOS)

    # Resumo
    resumo = hist_contas.groupby('mes').agg(
        du_total=('du_total', 'first'), total_mes=('total_mes', 'first')
    ).reset_index()
    print("\n=== Contas abertas por mês ===")
    for _, r in resumo.iterrows():
        print(f"  Mês {int(r['mes']):2d}: {int(r['du_total'])} DUs, {int(r['total_mes']):,} contas")

    resumo_cr = hist_cred.groupby('mes').agg(
        du_total=('du_total', 'first'), total_mes=('total_mes', 'first')
    ).reset_index()
    print("\n=== Credenciamento por mês ===")
    for _, r in resumo_cr.iterrows():
        print(f"  Mês {int(r['mes']):2d}: {int(r['du_total'])} DUs, {int(r['total_mes']):,} credenciamentos")

    # ── Backtesting ──
    pontos = [3, 5, 7, 10, 12, 15, 18]
    meses_teste = [m for m in MESES_COMPLETOS if m >= 3]  # precisa de >=2 meses de treino

    print("\n" + "=" * 60)
    print("  BACKTESTING — Contas Abertas")
    print("=" * 60)
    bt_contas = backtest(hist_contas, meses_teste, pontos)
    print(f"  {len(bt_contas)} cenários de teste")

    modelos_nomes = {
        'e_run_rate_abs': 'Run Rate',
        'e_curva_hist_abs': 'Curva Histórica',
        'e_prod_restante_abs': 'Produção Restante',
        'e_meses_simil_abs': 'Meses Semelhantes',
        'e_tendencia_abs': 'Tendência Recente',
    }

    print("\n  MAPE por modelo:")
    for col, nome in modelos_nomes.items():
        print(f"    {nome:22s}: {bt_contas[col].mean():.1f}%")

    pesos_contas, mape_contas = otimizar_pesos(bt_contas)
    print(f"\n  Pesos otimizados (MAPE = {mape_contas:.1f}%):")
    for nome, peso in pesos_contas.items():
        print(f"    {nome:22s}: {peso:.1%}")

    bt_contas = aplicar_hibrido(bt_contas, pesos_contas)
    print(f"  MAPE híbrido: {bt_contas['e_hibrido_abs'].mean():.1f}%")

    print("\n" + "=" * 60)
    print("  BACKTESTING — Credenciamento")
    print("=" * 60)
    bt_cred = backtest(hist_cred, meses_teste, pontos)
    print(f"  {len(bt_cred)} cenários de teste")

    print("\n  MAPE por modelo:")
    for col, nome in modelos_nomes.items():
        print(f"    {nome:22s}: {bt_cred[col].mean():.1f}%")

    pesos_cred, mape_cred = otimizar_pesos(bt_cred)
    print(f"\n  Pesos otimizados (MAPE = {mape_cred:.1f}%):")
    for nome, peso in pesos_cred.items():
        print(f"    {nome:22s}: {peso:.1%}")

    bt_cred = aplicar_hibrido(bt_cred, pesos_cred)
    print(f"  MAPE híbrido: {bt_cred['e_hibrido_abs'].mean():.1f}%")

    # ── Forecast do mês atual ──
    print("\n" + "=" * 60)
    print(f"  FORECAST — {C.MES_ATUAL:02d}/{ANO}")
    print("=" * 60)

    fc_contas = forecast_mes_atual(hist_contas, pesos_contas, 'contas')
    fc_cred = forecast_mes_atual(hist_cred, pesos_cred, 'cred')

    for fc, label in [(fc_contas, 'CONTAS ABERTAS'), (fc_cred, 'CREDENCIAMENTO')]:
        print(f"\n  === {label} ===")
        print(f"  Posição: DU {fc['du_idx']} de {fc['du_total']} ({fc['du_restantes']} restantes)")
        print(f"  Acumulado: {fc['acumulado']:,}")
        print(f"  Forecasts individuais:")
        for nome, val in fc['forecasts'].items():
            print(f"    {nome:22s}: {val:,.0f}")
        print(f"  FORECAST HÍBRIDO: {fc['forecast_hibrido']:,.0f}")
        print(f"  Intervalo: [{fc['forecast_min']:,.0f} — {fc['forecast_max']:,.0f}]")

    # ── Forecast por coordenador (usando curva da empresa) ──
    print("\n" + "=" * 60)
    print("  FORECAST POR COORDENADOR")
    print("=" * 60)

    def _coord_ativo_ou_equipe(coord):
        row = C.UA[C.UA['NomeUsuario'] == coord]
        ativo = (not row.empty) and pd.isna(row.iloc[0]['DataDesligamento'])
        tem_equipe = ((C.UA['Nome_Coordenador'] == coord) & C.UA['DataDesligamento'].isna()).any()
        return ativo or tem_equipe

    coords_pres = sorted(
        c for c in C.UA[(C.UA['Cargo'] == 'COORDENADOR/GERENTE') & (C.UA['projeto'] == 'Presencial')]['NomeUsuario'].unique()
        if _coord_ativo_ou_equipe(c)
    )

    du_mes = C.du_mes_cheio(ANO, MES_ATUAL)
    du_contas = [d for d in du_mes if d <= CORTE_CONTAS]
    du_cred = [d for d in du_mes if d <= CORTE_CRED]

    acum_emp_c = fc_contas['acumulado']
    acum_emp_r = fc_cred['acumulado']
    ratio_c = fc_contas['forecast_hibrido'] / acum_emp_c if acum_emp_c > 0 else 1
    ratio_r = fc_cred['forecast_hibrido'] / acum_emp_r if acum_emp_r > 0 else 1
    ratio_p25_c = fc_contas['forecast_p25'] / acum_emp_c if acum_emp_c > 0 else 1
    ratio_p75_c = fc_contas['forecast_p75'] / acum_emp_c if acum_emp_c > 0 else 1
    ratio_p25_r = fc_cred['forecast_p25'] / acum_emp_r if acum_emp_r > 0 else 1
    ratio_p75_r = fc_cred['forecast_p75'] / acum_emp_r if acum_emp_r > 0 else 1

    por_coord = {}
    for coord in coords_pres:
        ca_c = CA_BASE[CA_BASE['coord'] == coord]
        cr_c = CR_BASE[CR_BASE['coord'] == coord]

        ac = sum(ca_c[ca_c['DataAberturaConta'] == d]['cnpj'].nunique() for d in du_contas)
        ar = sum(cr_c[cr_c['DataCredenciamento'] == d]['cnpj'].nunique() for d in du_cred)

        por_coord[coord] = {
            'forecast_contas': {
                'acumulado': int(ac),
                'forecast_hibrido': round(ac * ratio_c),
                'forecast_p25': round(ac * ratio_p25_c),
                'forecast_p75': round(ac * ratio_p75_c),
                'du_idx': fc_contas['du_idx'],
                'du_total': fc_contas['du_total'],
            },
            'forecast_cred': {
                'acumulado': int(ar),
                'forecast_hibrido': round(ar * ratio_r),
                'forecast_p25': round(ar * ratio_p25_r),
                'forecast_p75': round(ar * ratio_p75_r),
                'du_idx': fc_cred['du_idx'],
                'du_total': fc_cred['du_total'],
            },
        }
        print(f"  {coord}: contas {ac} -> ~{round(ac * ratio_c)}, cred {ar} -> ~{round(ar * ratio_r)}")

    # ── Salvar resultados para gerar_dashboard.py ──
    vies_contas = bt_contas['e_hibrido'].mean()
    vies_cred = bt_cred['e_hibrido'].mean()

    results = {
        'meta': {
            'corte_contas': str(CORTE_CONTAS),
            'corte_cred': str(CORTE_CRED),
            'mes_atual': MES_ATUAL,
            'ano': ANO,
            'meses_treino': MESES_COMPLETOS,
        },
        'pesos_contas': pesos_contas,
        'pesos_cred': pesos_cred,
        'mape_contas': float(bt_contas['e_hibrido_abs'].mean()),
        'mape_cred': float(bt_cred['e_hibrido_abs'].mean()),
        'mape_runrate_contas': float(bt_contas['e_run_rate_abs'].mean()),
        'mape_runrate_cred': float(bt_cred['e_run_rate_abs'].mean()),
        'vies_contas': float(vies_contas),
        'vies_cred': float(vies_cred),
        'forecast_contas': {k: v for k, v in fc_contas.items() if k != 'daily'},
        'forecast_cred': {k: v for k, v in fc_cred.items() if k != 'daily'},
        'por_coordenador': por_coord,
    }

    class NpEncoder(json.JSONEncoder):
        def default(self, obj):
            if isinstance(obj, np.integer):
                return int(obj)
            if isinstance(obj, np.floating):
                return float(obj)
            if isinstance(obj, np.ndarray):
                return obj.tolist()
            return super().default(obj)

    with open(RESULTS_PATH, 'w') as f:
        json.dump(results, f, cls=NpEncoder, indent=2)

    print(f"\n  Resultados salvos em: {RESULTS_PATH}")
    print("  Pronto!")
