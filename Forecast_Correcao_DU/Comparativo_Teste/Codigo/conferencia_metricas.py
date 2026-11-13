#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CONFERÊNCIA DAS MÉTRICAS DO COMPARATIVO (independente do comparativo_core.py)

Recalcula do zero, direto dos arquivos da pasta Dados:
  - Indicações (FVE)       -> CNPJ único por DATA INDICACAO
  - Contas abertas (FVE)   -> STATUS = Conta Aberta, CNPJ único por DATA ULTIMA ATUALIZACAO
  - Credenciamento (Prod.) -> CREDENCIAMENTO, DIGITADO/REPESCAGEM/VALIDADO, CNPJ único por DataCredenciamento
  - Time ativo (Usuários)  -> CONSULTOR, sem desligamento, Situacao vazia ou FÉRIAS
  - Produtividade          -> produção ÷ time ativo do próprio mês
Separado em Presencial / Remoto e por coordenação, e compara com o
Resumo_Comparativo_<Mês>.json da pasta Saida (se existir).

Uso:  python conferencia_metricas.py            (mês automático)
      python conferencia_metricas.py --mes 10   (força o mês)
"""
import os, sys, glob, json, calendar, unicodedata
from datetime import date, timedelta
import pandas as pd
import holidays

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

try:
    import python_calamine  # noqa
    ENGINE = 'calamine'
except ImportError:
    ENGINE = 'openpyxl'

BASE = os.path.dirname(os.path.abspath(__file__))
DADOS = os.path.join(BASE, '..', 'Dados')
SAIDA = os.path.join(BASE, '..', 'Saida')
BR = holidays.Brazil()
MESES = ['', 'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho',
         'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
MARIANA = {'12958', 'REMOTO'}
COORDS_PRESENCIAIS = None   # None = todos os coordenadores encontrados

# ---------------------------------------------------------------- mês
HOJE = date.today()
if '--mes' in sys.argv:
    MES = int(sys.argv[sys.argv.index('--mes') + 1])
else:
    MES = HOJE.month if HOJE.day > 5 else ((HOJE.month - 2) % 12) + 1
ANO = HOJE.year if MES <= HOJE.month else HOJE.year - 1
MES_ANT = ((MES - 2) % 12) + 1
ANO_ANT = ANO if MES > 1 else ANO - 1
FIM_MES = date(ANO, MES, calendar.monthrange(ANO, MES)[1])
ONTEM = HOJE - timedelta(days=1)

def eh_du(d): return d.weekday() < 5 and d not in BR
def du_lista(ini, fim):
    out, d = [], ini
    while d <= fim:
        if eh_du(d): out.append(d)
        d += timedelta(days=1)
    return out
def janela(corte):
    """N dias úteis do mês atual até o corte e os mesmos N do mês anterior."""
    atual = du_lista(date(ANO, MES, 1), corte)
    n = len(atual)
    ant = du_lista(date(ANO_ANT, MES_ANT, 1),
                   date(ANO_ANT, MES_ANT, calendar.monthrange(ANO_ANT, MES_ANT)[1]))[:n]
    return n, (atual[0], atual[-1]), (ant[0], ant[-1])

def norm(s):
    s = '' if pd.isna(s) else str(s)
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().strip().upper()
def so_digitos(s): return '' if pd.isna(s) else ''.join(ch for ch in str(s).split('.')[0] if ch.isdigit())

# ---------------------------------------------------------------- usuários
pasta_usr = os.path.join(DADOS, 'Usuarios')
arqs = [a for a in glob.glob(os.path.join(pasta_usr, '*.xlsx')) if not os.path.basename(a).startswith('~$')]
usr = []
for a in arqs:
    u = pd.read_excel(a, engine=ENGINE)
    u['arquivo'] = os.path.basename(a)
    usr.append(u)
U = pd.concat(usr, ignore_index=True)
U['mat'] = U['Matricula'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()
U['cpf'] = U['CPF'].map(so_digitos).str.zfill(11)
U['DataRef'] = pd.to_datetime(U['DataRef'], errors='coerce')
U = U.sort_values('DataRef', ascending=False)   # cascata: mais recente primeiro
UA = U[U['arquivo'].str.contains('Atual', case=False)].copy()
nome_ant = f'Usuarios_{MESES[MES_ANT].capitalize()}'
UANT = U[U['arquivo'].str.contains(nome_ant, case=False)].copy()

def projeto(r):
    if r['mat'] in MARIANA or str(r.get('Matricula_Coordenador', '')).replace('.0', '') in MARIANA:
        return 'Remoto'
    return 'Presencial'
U['proj'] = U.apply(projeto, axis=1)
# coordenador ATUAL de cada supervisor (corrige snapshot com coordenador antigo)
sup_coord = (UA[UA['Cargo'] == 'SUPERVISOR'].set_index('NomeUsuario')['Nome_Coordenador'].to_dict())
def coord_atual(r):
    if r['Cargo'] == 'COORDENADOR/GERENTE': return r['NomeUsuario']
    if r['Cargo'] == 'SUPERVISOR': return sup_coord.get(r['NomeUsuario'], r['Nome_Coordenador'])
    return sup_coord.get(r['Nome_Supervisor'], r['Nome_Coordenador'])
U['coord'] = U.apply(coord_atual, axis=1)
LK_CPF = U.drop_duplicates('cpf').set_index('cpf')[['proj', 'coord']]
LK_MAT = U.drop_duplicates('mat').set_index('mat')[['proj', 'coord']]

# ---------------------------------------------------------------- FVE
fve = []
for nome in ('FVE AK.csv', 'FVE JGK.csv'):
    f = pd.read_csv(os.path.join(DADOS, nome), sep=';', encoding='latin-1', dtype=str)
    fve.append(f)
F = pd.concat(fve, ignore_index=True)
cnpj_txt = F['CNPJ EMPRESA'].astype(str)
if cnpj_txt.str.contains('E+', regex=False).any():
    print('ATENÇÃO: CNPJ em notação científica no FVE. Baixe o relatório de novo sem abrir no Excel.')
F['cnpj'] = cnpj_txt.str.replace(r'\D', '', regex=True)
F['cpf'] = F['CPF PROMOTOR'].map(so_digitos).str.zfill(11)
for col, novo in (('DATA INDICACAO', 'di'), ('DATA ULTIMA ATUALIZACAO', 'da')):
    F[novo] = pd.to_datetime(F[col].str.strip().str.replace('-', '/'), format='%d/%m/%Y', errors='coerce').dt.date
    ruins = F[novo].isna() & F[col].notna()
    if ruins.any(): print(f'ATENÇÃO: {ruins.sum()} datas ilegíveis em {col}')
F = F.join(LK_CPF, on='cpf')
sem = F['proj'].isna().sum()
if sem: print(f'ATENÇÃO: {sem} linhas do FVE sem promotor nos arquivos de usuários (ficam fora da separação)')

# ---------------------------------------------------------------- Produção
P = pd.read_excel(os.path.join(DADOS, 'Producao.xlsx'), engine=ENGINE)
P['mat'] = P['Matricula'].astype(str).str.replace(r'\.0$', '', regex=True)
P['cnpj'] = P['Cnpj'].map(so_digitos)
P['dc'] = pd.to_datetime(P['DataCredenciamento'], errors='coerce').dt.date
P = P.join(LK_MAT, on='mat')
orf = P['proj'].isna()
P.loc[orf, 'proj'] = P.loc[orf, 'NomeCoordenador'].map(norm).str.contains('MARIANA').map({True: 'Remoto', False: 'Presencial'})
P.loc[orf, 'coord'] = P.loc[orf, 'NomeSupervisor'].map(sup_coord).fillna(P.loc[orf, 'NomeCoordenador'])
CR = P[(P['Produto'] == 'CREDENCIAMENTO') & P['Status'].isin(['DIGITADO', 'REPESCAGEM', 'VALIDADO'])]

# ---------------------------------------------------------------- cortes
teto = min(ONTEM, FIM_MES)
corte_indic = min(F['di'].dropna().max(), teto)
corte_contas = min(F.loc[F['STATUS'] == 'Conta Aberta', 'da'].dropna().max(), teto)
def corte_robusto(datas, limite=0.30):
    d = pd.Series(datas).dropna()
    d = d[(d >= date(ANO, MES, 1)) & (d <= FIM_MES)]
    vol = {k: v for k, v in d.value_counts().items() if eh_du(k)}
    if len(vol) < 3: return d.max()
    med = pd.Series(list(vol.values())).median()
    for k in sorted(vol, reverse=True):
        if vol[k] >= limite * med: return k
    return d.max()
corte_cred = corte_robusto(CR['dc'])

# ---------------------------------------------------------------- métricas
def conta(df, col, ini, fim, grupo):
    x = df[(df[col] >= ini) & (df[col] <= fim)]
    return x.groupby(grupo)['cnpj'].nunique()
def time_ativo(u, fim=None):
    c = u[u['Cargo'] == 'CONSULTOR'].copy()
    sit = c['Situacao'].map(norm)
    ok = (sit == '') | (sit == 'FERIAS')
    if fim is None:
        ok &= c['DataDesligamento'].isna()
    else:
        ok &= (pd.to_datetime(c['DataAdmissao']).dt.date <= fim)
        dd = pd.to_datetime(c['DataDesligamento']).dt.date
        ok &= c['DataDesligamento'].isna() | (dd > fim)
    c = c[ok].drop(columns=['proj', 'coord'], errors='ignore').join(LK_MAT, on='mat')
    return c

ni, wi_at, wi_an = janela(corte_indic)
nc, wc_at, wc_an = janela(corte_contas)
nr, wr_at, wr_an = janela(corte_cred)
fmt = lambda w: f'{w[0]:%d/%m} a {w[1]:%d/%m}'
print(f'\nMês: {MESES[MES]} x {MESES[MES_ANT]} {ANO}   (motor Excel: {ENGINE})')
print(f'Indicações:     {ni} dias úteis  {fmt(wi_at)} x {fmt(wi_an)}')
print(f'Contas abertas: {nc} dias úteis  {fmt(wc_at)} x {fmt(wc_an)}')
print(f'Credenciamento: {nr} dias úteis  {fmt(wr_at)} x {fmt(wr_an)}')

CA = F[F['STATUS'] == 'Conta Aberta']
res = {}
for g in ('proj', ['proj', 'coord']):
    res[str(g)] = pd.DataFrame({
        'indic_ant': conta(F, 'di', *wi_an, g), 'indic_at': conta(F, 'di', *wi_at, g),
        'contas_ant': conta(CA, 'da', *wc_an, g), 'contas_at': conta(CA, 'da', *wc_at, g),
        'cred_ant': conta(CR, 'dc', *wr_an, g), 'cred_at': conta(CR, 'dc', *wr_at, g),
    }).fillna(0).astype(int)
ta_at = time_ativo(UA); ta_an = time_ativo(UANT, wc_an[1])
for k, g in (('proj', 'proj'), (str(['proj', 'coord']), ['proj', 'coord'])):
    r = res[k]
    r['time_ant'] = ta_an.groupby(g).size(); r['time_at'] = ta_at.groupby(g).size()
    r[['time_ant', 'time_at']] = r[['time_ant', 'time_at']].fillna(0).astype(int)
    for m in ('contas', 'cred'):
        r[f'prod_{m}_ant'] = (r[f'{m}_ant'] / r['time_ant'].where(r['time_ant'] > 0)).round(2)
        r[f'prod_{m}_at'] = (r[f'{m}_at'] / r['time_at'].where(r['time_at'] > 0)).round(2)

def var(a, b): return f'{(b / a - 1) * 100:+.1f}%' if a else '—'
pd.set_option('display.width', 200)
for proj in ('Presencial', 'Remoto'):
    if proj not in res['proj'].index: continue
    r = res['proj'].loc[proj]
    print(f'\n===== {proj.upper()} =====')
    for nome, k in (('Indicações', 'indic'), ('Contas abertas', 'contas'), ('Credenciamento', 'cred')):
        print(f'  {nome:<16} {MESES[MES_ANT]}: {int(r[k+"_ant"]):>6}   {MESES[MES]}: {int(r[k+"_at"]):>6}   variação {var(r[k+"_ant"], r[k+"_at"])}')
    print(f'  {"Time ativo":<16} {MESES[MES_ANT]}: {int(r.time_ant):>6}   {MESES[MES]}: {int(r.time_at):>6}')
    print(f'  Produtividade de contas abertas: {r.prod_contas_ant} -> {r.prod_contas_at}')
    print(f'  Produtividade de credenciamento: {r.prod_cred_ant} -> {r.prod_cred_at}')
    if proj == 'Presencial':
        t = res[str(['proj', 'coord'])].loc['Presencial']
        print('\n  Por coordenação:')
        print(t[['indic_ant', 'indic_at', 'contas_ant', 'contas_at', 'cred_ant', 'cred_at', 'time_ant', 'time_at',
                 'prod_contas_at', 'prod_cred_at']].to_string())

# ---------------------------------------------------------------- comparação com o dashboard
js = os.path.join(SAIDA, f'Resumo_Comparativo_{MESES[MES].capitalize()}.json')
if os.path.exists(js):
    d = json.load(open(js, encoding='utf-8'))
    g = d.get('geral_presencial', {}); r = res['proj'].loc['Presencial']
    print(f'\n===== CONFERÊNCIA x {os.path.basename(js)} (gerado em {d.get("gerado_em")}) — Presencial =====')
    pares = [('Indicações', 'indicacoes', 'indic'), ('Contas abertas', 'contas_abertas', 'contas'),
             ('Credenciamento', 'credenciamento', 'cred')]
    for nome, kj, k in pares:
        for lado, sfx in (('anterior', '_ant'), ('atual', '_at')):
            v_js = g.get(kj, {}).get(lado); v = int(r[k + sfx])
            st = 'OK' if v_js == v else f'DIFERENTE (dashboard {v_js})'
            print(f'  {nome:<16} {lado:<9} {v:>6}  {st}')
    for lado, sfx in (('anterior', '_ant'), ('atual', '_at')):
        v_js = g.get('time_ativo', {}).get(lado); v = int(r['time' + sfx])
        print(f'  {"Time ativo":<16} {lado:<9} {v:>6}  {"OK" if v_js == v else f"DIFERENTE (dashboard {v_js})"}')
    print('\n  Diferença pequena no mês anterior costuma ser hierarquia antiga gravada no snapshot'
          '\n  (este script usa o coordenador ATUAL do supervisor).')
else:
    print(f'\n(Sem {os.path.basename(js)} na pasta Saida para comparar.)')
