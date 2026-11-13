import sys, json
import pandas as pd

BASE, OUT = sys.argv[1], sys.argv[2]
SUP = 'NATALIA ALMEIDA BARCELOS'
MESES = {'2026-08': 'Agosto', '2026-09': 'Setembro', '2026-10': 'Outubro'}
MS = list(MESES)

ABERTA = {'PENDENTE ATIVAÇÃO DA CONTA PJ', 'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)', 'CONTA ATIVA'}
GET_OK = {'PENDENTE INSTALAÇÃO MAQUINA GETNET', 'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO',
          'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO (JA HOUVE MOVIMENTAÇÃO)', 'CREDENCIAMENTO GETNET ATIVO'}
CANC = {'CANCELADO', 'ANALISE_CANCELAMENTO'}

prod = pd.read_excel(f'{BASE}/Producao.xlsx', engine='calamine')
prod['Matricula'] = pd.to_numeric(prod['Matricula'], errors='coerce')
prod['Substatus'] = prod['Substatus'].astype(str).str.upper().str.strip()
prod['mes_base'] = pd.to_datetime(prod['DataBase'], errors='coerce').dt.strftime('%Y-%m')
prod['mes_ab'] = pd.to_datetime(prod['DataAberturaConta'], errors='coerce').dt.strftime('%Y-%m')
prod['mes_cr'] = pd.to_datetime(prod['DataCredenciamento'], errors='coerce').dt.strftime('%Y-%m')
# M0 = ponto no mês do M0 do CNPJ; M1 = ponto que rolou para o mês seguinte (sem M0, usa o mês da digitação)
ref_m0 = pd.to_datetime(prod['M0'], errors='coerce').fillna(pd.to_datetime(prod['DataDigitacao'], errors='coerce')).dt.strftime('%Y-%m')
prod['fase'] = (prod['mes_base'] > ref_m0).map({True: 'M1', False: 'M0'})


def usuarios(nome):
    u = pd.read_excel(f'{BASE}/Usuarios/Usuarios_{nome}.xlsx', engine='calamine')
    u['Matricula'] = pd.to_numeric(u['Matricula'], errors='coerce')
    u['Situacao'] = u['Situacao'].fillna('ATIVO').astype(str)
    return u


U = {m: usuarios(n) for m, n in MESES.items()}
atual = usuarios('Atual')
julho = usuarios('Julho')

# Usuarios_Atual de 05/11 veio com DataAdmissao corrompida (dia/mês trocados ou texto):
# admissão vem das bases mensais (a mais recente vence) e só cai na Atual para quem não está nelas
adm = {}
for df in [atual] + [U[m] for m in MS]:
    for _, r in df.iterrows():
        d = pd.to_datetime(r.DataAdmissao, errors='coerce') if not isinstance(r.DataAdmissao, str) else pd.NaT
        if pd.notna(d) and (df is not atual or r.Matricula not in adm):
            adm[r.Matricula] = d
eq = {m: U[m][(U[m].Nome_Supervisor == SUP) & (U[m].Cargo == 'CONSULTOR')] for m in MS}
eq_atual = atual[(atual.Nome_Supervisor == SUP) & (atual.Cargo == 'CONSULTOR')]

# ----- movimentação da equipe -----
mov = []
todos_mat = set(eq_atual.Matricula).union(*[set(eq[m].Matricula) for m in MS])
for mat in sorted(todos_mat):
    presenca = {m: bool(mat in set(eq[m].Matricula)) for m in MS}
    presenca['atual'] = bool(mat in set(eq_atual.Matricula))
    reg = atual[atual.Matricula == mat]
    fonte = reg if len(reg) else pd.concat([eq[m][eq[m].Matricula == mat] for m in MS]).tail(1)
    r = fonte.iloc[0]
    sup_atual = atual.loc[atual.Matricula == mat, 'Nome_Supervisor']
    mov.append({'matricula': int(mat), 'nome': str(r.NomeUsuario).title(), 'presenca': presenca,
                'situacao_atual': str(reg.iloc[0].Situacao) if len(reg) else 'FORA DA BASE ATUAL',
                'desligamento': str(r.DataDesligamento)[:10] if pd.notna(r.get('DataDesligamento')) else None,
                'sup_atual': str(sup_atual.iloc[0]) if len(sup_atual) else None,
                'admissao': str(adm[mat].date()) if mat in adm else ''})
nd = prod[(prod.NomeSupervisor == SUP) & (prod.Tipo_Consultor == 'Nao_Definido') & prod.mes_base.isin(MS)]
fora_base = []
for mat, g in nd.groupby('Matricula'):
    j = julho[julho.Matricula == mat]
    fora_base.append({'matricula': int(mat), 'nome': str(g.NomeExecutivoLegal.iloc[0]).title(), 'linhas': int(len(g)),
                      'pontos': float(g.Pontos.sum()), 'meses': sorted(g.mes_base.unique().tolist()),
                      'julho': (str(j.iloc[0].Situacao) + ' ' + str(j.iloc[0].DataDesligamento)[:10]) if len(j) else 'não está em julho'})

# ----- métricas -----
dias = {}
for m in MS:
    for _, r in U[m].iterrows():
        dias[(r.Matricula, m)] = float(r.DiasTrabalhados) if pd.notna(r.DiasTrabalhados) else None


def mes_casa(mat, mes):
    a = pd.to_datetime(adm.get(mat), errors='coerce')
    if pd.isna(a):
        return None
    y, mm = map(int, mes.split('-'))
    return (y - a.year) * 12 + (mm - a.month) + 1


def gatilho(mc):
    if mc is None or mc >= 4:
        return 16, 12
    if mc == 1:
        return 12, 4
    return 14, 8


def bloco(df, mes):
    c = df[(df.Produto == 'CONTA_CORRENTE_PJ') & (df.mes_ab == mes) & df.Substatus.isin(ABERTA)]
    g = df[(df.Produto == 'CREDENCIAMENTO') & (df.mes_cr == mes) & df.Substatus.isin(GET_OK)]
    b = df[df.mes_base == mes]
    c2 = b[(b.Produto == 'CONTA_CORRENTE_PJ_M2') & (b.Substatus != 'COMPLIANCE')]
    g2 = b[(b.Produto == 'CREDENCIAMENTO_M2') & (b.Substatus != 'COMPLIANCE')]
    get_cnpj = set(df[(df.Produto == 'CREDENCIAMENTO') & df.Substatus.isin(GET_OK)].Cnpj)
    pts = lambda p: round(float(b.loc[b.Produto == p, 'Pontos'].sum()), 1)
    return {
        'contas_abertas': int(len(c)), 'contas_ativas': int((c.Substatus == 'CONTA ATIVA').sum()),
        'contas_perdidas': int((c.Status.isin(CANC) & (c.Substatus != 'CONTA ATIVA')).sum()),
        'contas_b1': int((c.Segmento == 'B1').sum()),
        'contas_mais1ano': int((c.PeriodoConstituicao.astype(str).str.startswith('Maior')).sum()),
        'contas_com_get': int(c.Cnpj.isin(get_cnpj).sum()),
        'gets_cred': int(len(g)), 'gets_ativas': int((g.Substatus == 'CREDENCIAMENTO GETNET ATIVO').sum()),
        'gets_perdidas': int((g.Status.isin(CANC) & (g.Substatus != 'CREDENCIAMENTO GETNET ATIVO')).sum()),
        'pts_conta': pts('CONTA_CORRENTE_PJ'), 'pts_get': pts('CREDENCIAMENTO'),
        'pts_conta_m2': pts('CONTA_CORRENTE_PJ_M2'), 'pts_get_m2': pts('CREDENCIAMENTO_M2'),
        'n_conta_pont': int(((b.Produto == 'CONTA_CORRENTE_PJ') & (b.Pontos > 0)).sum()),
        'n_get_pont': int(((b.Produto == 'CREDENCIAMENTO') & (b.Pontos > 0)).sum()),
        'pts_m0': round(float(b.loc[b.Produto.isin(['CONTA_CORRENTE_PJ', 'CREDENCIAMENTO']) & (b.fase == 'M0'), 'Pontos'].sum()), 1),
        'pts_m1': round(float(b.loc[b.Produto.isin(['CONTA_CORRENTE_PJ', 'CREDENCIAMENTO']) & (b.fase == 'M1'), 'Pontos'].sum()), 1),
        'm2_conta_total': int(len(c2)), 'm2_conta_ativas': int((c2.Substatus == 'CONTA ATIVA').sum()),
        'm2_get_total': int(len(g2)), 'm2_get_ativas': int((g2.Substatus == 'CREDENCIAMENTO GETNET ATIVO').sum()),
        'm2_get_perdidas': int((g2.Status.isin(CANC) & (g2.Substatus != 'CREDENCIAMENTO GETNET ATIVO')).sum()),
        'opp_conta': round(float(b.loc[(b.Produto == 'CONTA_CORRENTE_PJ') & ~b.Status.isin(CANC), 'OportunidadesDePontos'].sum()), 1),
        'opp_get': round(float(b.loc[(b.Produto == 'CREDENCIAMENTO') & ~b.Status.isin(CANC), 'OportunidadesDePontos'].sum()), 1),
        'opp_get_m2': round(float(b.loc[(b.Produto == 'CREDENCIAMENTO_M2') & ~b.Status.isin(CANC), 'OportunidadesDePontos'].sum()), 1),
        'opp_conta_m2': round(float(b.loc[(b.Produto == 'CONTA_CORRENTE_PJ_M2') & ~b.Status.isin(CANC), 'OportunidadesDePontos'].sum()), 1),
    }


# FVE
fve = pd.concat([pd.read_csv(f'{BASE}/FVE AK.csv', sep=';', dtype=str, encoding='latin1'),
                 pd.read_csv(f'{BASE}/FVE JGK.csv', sep=';', dtype=str, encoding='latin1')])
fve['mes'] = pd.to_datetime(fve['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce').dt.strftime('%Y-%m')
fve['cpf'] = fve['CPF PROMOTOR'].str.replace(r'\D', '', regex=True).str.zfill(11)
cpf_mat = {}
for df in list(U.values()) + [atual]:
    for _, r in df.iterrows():
        if pd.notna(r.CPF):
            cpf_mat[str(int(float(r.CPF))).zfill(11)] = r.Matricula
fve['mat'] = fve.cpf.map(cpf_mat)


def fv(mat, mes):
    f = fve[(fve.mat == mat) & (fve.mes == mes)]
    s = f.STATUS.value_counts()
    return {'indicacoes': int(len(f)), 'fve_abertas': int(s.get('Conta Aberta', 0)), 'negadas': int(s.get('Negada', 0)),
            'paradas': int(s.get('Em abertura - Web', 0) + s.get('Etapa Cliente', 0)),
            'etapa_cliente': int(s.get('Etapa Cliente', 0)), 'abertura_web': int(s.get('Em abertura - Web', 0))}


# ----- coorte: conta pelo mês de abertura, GET pelo mês de credenciamento; ativou até M1 -----
prox = {'2026-08': '2026-09', '2026-09': '2026-10', '2026-10': '2026-11'}
# valor estimado de um item que não ativou: mediana dos pontos de itens ativos do mesmo produto/segmento/constituição
ativos_pts = prod[prod.Pontos > 0]
VAL = ativos_pts.groupby(['Produto', 'Segmento', 'PeriodoConstituicao']).Pontos.median().to_dict()
VAL_P = ativos_pts.groupby('Produto').Pontos.median().to_dict()
NAO_PAGA = {'CONTA ABERTA DERIVADA', 'CONTA DERIVADA', 'CONTA ANTIGA ESTÁ ENCERRADA HÁ MENOS DE 180 DIAS',
            'CONTA ABERTA SEM RASTRO PORTAL FVE', 'CREDENCIAMENTO SEM DOMICILIO BANCARIO SANTANDER'}


def valor(df, produto):
    return float(sum(VAL.get((produto, s, p), VAL_P.get(produto, 0)) for s, p in zip(df.Segmento, df.PeriodoConstituicao)))


def coorte(df, mes):
    c = df[(df.Produto == 'CONTA_CORRENTE_PJ') & (df.mes_ab == mes)]
    g = df[(df.Produto == 'CREDENCIAMENTO') & (df.mes_cr == mes)]
    c_at = c[(c.Substatus == 'CONTA ATIVA') & (c.mes_base <= prox[mes])]
    g_at = g[(g.Substatus == 'CREDENCIAMENTO GETNET ATIVO') & (g.mes_base <= prox[mes])]
    c_np = c[c.Substatus.isin(NAO_PAGA)]
    g_np = g[g.Substatus.isin(NAO_PAGA)]
    c_perd = c[~c.index.isin(c_at.index) & ~c.index.isin(c_np.index)]
    g_perd = g[~g.index.isin(g_at.index) & ~g.index.isin(g_np.index)]
    b = df[df.mes_base == mes]
    m2 = b[(b.Produto == 'CREDENCIAMENTO_M2') & (b.Substatus != 'COMPLIANCE') & (b.Substatus != 'CREDENCIAMENTO GETNET ATIVO')]
    cred_cnpj = set(df[(df.Produto == 'CREDENCIAMENTO') & df.DataCredenciamento.notna()].Cnpj)
    return {'co_contas': int(len(c)), 'co_contas_at': int(len(c_at)), 'co_contas_np': int(len(c_np)), 'co_contas_perd': int(len(c_perd)),
            'co_gets': int(len(g)), 'co_gets_at': int(len(g_at)), 'co_gets_np': int(len(g_np)), 'co_gets_perd': int(len(g_perd)),
            'co_sem_get': int((~c.Cnpj.isin(cred_cnpj)).sum()),
            'perd_conta': valor(c_perd, 'CONTA_CORRENTE_PJ'), 'perd_get': valor(g_perd, 'CREDENCIAMENTO'),
            'perd_get_m2': valor(m2, 'CREDENCIAMENTO_M2'), 'n_get_m2_perd': int(len(m2))}


cons = []
for _, r in eq_atual.iterrows():
    mat = r.Matricula
    df = prod[prod.Matricula == mat]
    adm_dt = adm.get(mat, pd.NaT)
    linha = {'matricula': int(mat), 'nome': str(r.NomeUsuario).title(), 'situacao': r.Situacao,
             'admissao': str(adm_dt.date()) if pd.notna(adm_dt) else None,
             'experiencia': bool(pd.notna(adm_dt) and (pd.Timestamp('2026-11-05') - adm_dt).days < 90), 'meses': {}}
    for m in MS:
        x = bloco(df, m)
        x.update(fv(mat, m))
        x.update(coorte(df, m))
        mc = mes_casa(mat, m)
        gc, gg = gatilho(mc)
        x.update({'mes_casa': mc, 'gat_conta': gc, 'gat_get': gg, 'ativo_no_mes': bool(mc is not None and mc >= 1),
                  'dias': dias.get((mat, m))})
        x['bateu'] = bool(x['ativo_no_mes'] and x['pts_conta'] >= gc and x['pts_get'] >= gg)
        linha['meses'][m] = x
    cons.append(linha)

equipe = {}
for m in MS:
    mats = set(eq[m].Matricula)
    df = prod[prod.Matricula.isin(mats)]
    x = bloco(df, m)
    x.update(coorte(df, m))
    f = fve[fve.mat.isin(mats) & (fve.mes == m)].STATUS.value_counts()
    x.update({'etapa_cliente': int(f.get('Etapa Cliente', 0)), 'abertura_web': int(f.get('Em abertura - Web', 0))})
    x.update({'consultores': len(mats), 'indicacoes': int(f.sum()), 'negadas': int(f.get('Negada', 0)),
              'paradas': int(f.get('Em abertura - Web', 0) + f.get('Etapa Cliente', 0)), 'fve_abertas': int(f.get('Conta Aberta', 0)),
              'dias': float(sum(dias.get((mm, m)) or 0 for mm in mats))})
    x['sup_gatilho'] = bool(x['pts_conta'] >= 160 and x['pts_get'] >= 120)
    equipe[m] = x

pend = pd.read_excel(f'{BASE}/Contas_Pendentes_Credenciamento.xlsx', engine='calamine')
pend['Matricula'] = pd.to_numeric(pend['Matricula'], errors='coerce')
pend_eq = pend[pend.Matricula.isin(set(eq_atual.Matricula))]

json.dump({'equipe': equipe, 'consultores': cons, 'movimentacao': mov, 'fora_base': fora_base,
           'pendentes': {'total': int(len(pend_eq)), 'por_consultor': {int(k): int(v) for k, v in pend_eq.Matricula.value_counts().items()}}},
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=str)
print('ok')
