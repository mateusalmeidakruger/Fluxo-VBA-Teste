"""Núcleo da skill parcial-consolidada-ak-v2 (consolidação), devolvendo o DataFrame com colunas extras para análise."""
import pandas as pd

def ler_xlsx(f):
    try:    return pd.read_excel(f, sheet_name=0, engine='calamine')
    except Exception: return pd.read_excel(f, sheet_name=0)
def ler_csv(f): return pd.read_csv(f, sep=';', encoding='cp1252', dtype=str)
def txt(s):  return s.astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
def cpf(s):
    t = txt(s).str.replace(r'\D', '', regex=True)
    return t.str.zfill(11).where(s.notna() & (t != ''))
def data_fve(s):
    return pd.to_datetime(s.astype(str).str.strip().str.replace('/', '-'), format='%d-%m-%Y', errors='coerce')

def consolidar(prod, fves, users, fora, REF):
    REF = pd.Period(REF)
    u = pd.concat([ler_xlsx(f) for f in users])
    u = u[u['Cargo'].isin(['CONSULTOR', 'SUPERVISOR', 'COORDENADOR/GERENTE'])].copy()
    u['CPF'] = cpf(u['CPF']); u['Matricula'] = txt(u['Matricula'])
    u['DataRef'] = pd.to_datetime(u['DataRef'], errors='coerce', dayfirst=True)
    u['ClasificacaoUsuarios'] = u['ClasificacaoUsuarios'].fillna('Presencial')
    u = u.sort_values('DataRef', ascending=False, kind='stable')
    u_cpf = u.dropna(subset=['CPF']).drop_duplicates('CPF'); u_mat = u.drop_duplicates('Matricula')
    p = ler_xlsx(prod)
    p = p[p['Produto'] == 'CONTA_CORRENTE_PJ'].copy()
    p['_mes'] = pd.to_datetime(p['DataReferencia'], errors='coerce').dt.to_period('M')
    p = p[p['_mes'] == REF]
    p = p[['Cnpj', 'Matricula', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador', 'DataBase', 'Status', 'Substatus', 'Tipo_Consultor']].copy()
    p['Matricula'] = txt(p['Matricula'])
    p = p.merge(u_mat[['Matricula', 'CPF']], on='Matricula', how='left')
    f = pd.concat([ler_csv(x).assign(Origem=x) for x in fves])
    assert not f['CNPJ EMPRESA'].astype(str).str.contains(r'E\+', na=False).any()
    for c in ['DATA INDICACAO', 'DATA ULTIMA ATUALIZACAO']:
        f[c] = data_fve(f[c]); assert not f[c].isna().any(), c
    mi, ma = f['DATA INDICACAO'].dt.to_period('M'), f['DATA ULTIMA ATUALIZACAO'].dt.to_period('M')
    f = f[(mi == REF) | (ma == REF)].copy()
    f['CPF PROMOTOR'] = cpf(f['CPF PROMOTOR'])
    f = f.merge(u_cpf[['CPF', 'NomeUsuario', 'Nome_Supervisor', 'Nome_Coordenador']],
                left_on='CPF PROMOTOR', right_on='CPF', how='left').drop(columns='CPF')
    p['Cnpj'] = pd.to_numeric(p['Cnpj'], errors='coerce').astype('Int64')
    f['CNPJ EMPRESA'] = pd.to_numeric(f['CNPJ EMPRESA'], errors='coerce').astype('Int64')
    c = p.merge(f, left_on='Cnpj', right_on='CNPJ EMPRESA', how='outer')
    o = pd.DataFrame({
        'CNPJ Novo':            c['Cnpj'].fillna(c['CNPJ EMPRESA']),
        'Executivo Novo':       c['NomeUsuario'].fillna(c['NomeExecutivoLegal']),
        'Supervisor Novo':      c['Nome_Supervisor'].fillna(c['NomeSupervisor']),
        'Coordenador Novo':     c['Nome_Coordenador'].fillna(c['NomeCoordenador']),
        'Status':               c['Status'].fillna('NÃO DIGITADO NO PORTAL AK'),
        'Substatus':            c['Substatus'],
        'Data Referencia Novo': pd.to_datetime(c['DataBase'], errors='coerce').fillna(c['DATA ULTIMA ATUALIZACAO']),
        'CPF Novo':             c['CPF PROMOTOR'].fillna(c['CPF']),
        'Origem':               c['Origem'], 'Tipo_Consultor': c['Tipo_Consultor'], 'STATUS_FVE': c.get('STATUS')})
    fz = ler_xlsx(fora); fs = set(pd.to_numeric(fz['CNPJ'], errors='coerce').dropna().astype('int64'))
    o = o[~o['CNPJ Novo'].isin(fs)]
    o = o.merge(u_cpf[['CPF', 'ClasificacaoUsuarios']], left_on='CPF Novo', right_on='CPF', how='left') \
         .drop(columns='CPF').rename(columns={'ClasificacaoUsuarios': 'Projeto'})
    return o.sort_values(['Coordenador Novo', 'Supervisor Novo'], na_position='last', kind='stable')
