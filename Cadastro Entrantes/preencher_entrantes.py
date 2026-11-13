"""Preenche Cadast_Santand.csv e Inclusao_Massiva_Usuarios.xlsx com os entrantes da lista do RH.

Uso: python preencher_entrantes.py <Entrantes.xlsx> <Usuarios_Atual.xlsx> <pasta Arquivos Modelos>
- Entram só os que não estão em "Desistencia".
- E-mail e data de nascimento vêm da Usuarios_Atual (a lista do RH não tem).
- A Usuarios_Atual de 05/11 veio com dia/mês trocados nas datas (e "00:00:00" quando o dia era > 12):
  a data que existe é destrocada; a que virou "00:00:00" fica em branco para preencher à mão.
"""
import sys, os, shutil, datetime as dt
import pandas as pd
import openpyxl

ENT, USU, PASTA = sys.argv[1:4]
CNPJ_AK = '03585423000109'

e = pd.read_excel(ENT, engine='calamine', dtype=str)
e = e[e.StatusAtual.str.upper() != 'DESISTENCIA'].copy()
e['cpf'] = e.Cpf.str.replace(r'\D', '', regex=True).str.zfill(11)

U = pd.read_excel(USU, engine='calamine')
U['cpf'] = pd.to_numeric(U.CPF, errors='coerce').fillna(0).astype('int64').astype(str).str.zfill(11)
cpf_por_nome = dict(zip(U.NomeUsuario, U.cpf))
# base quebrada (texto "00:00:00" nas datas) => as datas que sobraram vêm com dia/mês trocados
QUEBRADA = U.Data_Nascimento.map(lambda v: isinstance(v, str)).any()
print('base com datas quebradas: destrocando dia/mês' if QUEBRADA else 'base com datas íntegras')


def nascimento(v):
    if isinstance(v, str) or pd.isna(v):
        return None
    v = pd.Timestamp(v)
    return dt.datetime(v.year, v.day, v.month) if QUEBRADA else dt.datetime(v.year, v.month, v.day)


saida, faltas = [], []
for _, r in e.iterrows():
    u = U[U.cpf == r.cpf]
    if u.empty:
        faltas.append((r.Nome, 'não está na Usuarios_Atual'))
        continue
    u = u.iloc[0]
    sup_nome = r.UsuarioNome
    sup_cpf = cpf_por_nome.get(sup_nome)
    nasc = nascimento(u.Data_Nascimento)
    email = (u.Email or '').strip() if isinstance(u.Email, str) else ''
    tel = str(r.Celular or r.Telefone or u.Telefone or '').strip()
    saida.append(dict(nome=r.Nome.strip(), cpf=r.cpf, email=email, tel=tel, sup=sup_cpf, sup_nome=sup_nome, nasc=nasc,
                      cargo=u.Cargo, mat=r.Matricula))
    if nasc is None: faltas.append((r.Nome, 'data de nascimento'))
    if not email: faltas.append((r.Nome, 'e-mail'))
    if not sup_cpf: faltas.append((r.Nome, f'CPF do supervisor ({sup_nome})'))

# backup dos modelos antes de sobrescrever
bk = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backup_modelos_' + dt.datetime.now().strftime('%Y%m%d_%H%M%S'))
os.makedirs(bk)
for f in ['Cadast_Santand.csv', 'Inclusao_Massiva_Usuarios.xlsx']:
    shutil.copy2(os.path.join(PASTA, f), bk)

# CSV no mesmo formato do modelo: ; e CRLF
with open(os.path.join(PASTA, 'Cadast_Santand.csv'), 'w', encoding='latin-1', newline='') as f:
    f.write('NOME COMPLETO;CPF;EMAIL;TELEFONE\r\n')
    for s in saida:
        f.write(f'{s["nome"]};{s["cpf"]};{s["email"]};{s["tel"]}\r\n')

# XLSX: limpa as linhas antigas e escreve a partir da linha 2, mantendo as validações do modelo
p = os.path.join(PASTA, 'Inclusao_Massiva_Usuarios.xlsx')
wb = openpyxl.load_workbook(p)
ws = wb.active
for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
    for c in row:
        c.value = None
for i, s in enumerate(saida, start=2):
    ws.cell(i, 1, CNPJ_AK).number_format = '@'
    ws.cell(i, 2, '600-Consultor').number_format = '@'
    c = ws.cell(i, 3, s['sup']); c.number_format = '@'
    ws.cell(i, 4, s['nome'])
    c = ws.cell(i, 5, s['cpf']); c.number_format = '@'
    c = ws.cell(i, 6, s['nasc']); c.number_format = 'dd/mm/yyyy'
    ws.cell(i, 7, s['email'] or None)
    ws.cell(i, 8, int(s['tel']) if s['tel'].isdigit() else (s['tel'] or None))
wb.save(p)

print(f'{len(saida)} entrantes gravados · backup em {bk}')
for s in saida:
    print(f'{s["mat"]} | {s["nome"]} | {s["cargo"]} | sup {s["sup_nome"]} {s["sup"]} | nasc {s["nasc"].date() if s["nasc"] else "-"} | {s["email"]} | {s["tel"]}')
print('FALTAS:')
for n, o in faltas:
    print(f' - {n}: {o}')
