"""Preenche Cadast_Santand.csv e Inclusao_Massiva_Usuarios.xlsx direto da Usuarios_Atual, sem a lista do RH.

Uso: python preencher_entrantes_base.py <Usuarios_Atual.xlsx> <data de admissão AAAA-MM-DD> <pasta Arquivos Modelos>
- Entram os CONSULTORES com DataAdmissao igual à data informada.
- Supervisor, CPF do supervisor, e-mail, nascimento e telefone vêm todos da base.
- Não separa AK x JGK: isso continua sendo feito depois (ver SKILL cadastro-entrantes).
"""
import sys, os, shutil, datetime as dt
import pandas as pd
import openpyxl

USU, DATA, PASTA = sys.argv[1:4]
CNPJ_AK = '03585423000109'


def cpf(v):
    v = pd.to_numeric(v, errors='coerce')
    return None if pd.isna(v) or v == 0 else str(int(v)).zfill(11)


U = pd.read_excel(USU, engine='calamine')
if U.Data_Nascimento.map(lambda v: isinstance(v, str)).any():
    sys.exit('Usuarios_Atual com datas quebradas (texto em Data_Nascimento): use o export direto do sistema')

adm = pd.to_datetime(U.DataAdmissao, errors='coerce').dt.date
e = U[(adm == pd.Timestamp(DATA).date()) & (U.Cargo.str.upper() == 'CONSULTOR')]

saida, faltas = [], []
for _, u in e.iterrows():
    nasc = None if pd.isna(u.Data_Nascimento) else pd.Timestamp(u.Data_Nascimento).to_pydatetime()
    email = u.Email.strip() if isinstance(u.Email, str) else ''
    tel = '' if pd.isna(u.Telefone) else str(u.Telefone).replace('.0', '').strip()
    s = dict(nome=u.NomeUsuario.strip(), cpf=cpf(u.CPF), email=email, tel=tel, sup=cpf(u.CPF_Supervisor),
             sup_nome=u.Nome_Supervisor, coord=u.Nome_Coordenador, nasc=nasc, mat=u.Matricula)
    saida.append(s)
    if nasc is None: faltas.append((s['nome'], 'data de nascimento'))
    if not email: faltas.append((s['nome'], 'e-mail'))
    if not tel: faltas.append((s['nome'], 'telefone'))
    if not s['sup']: faltas.append((s['nome'], f'CPF do supervisor ({s["sup_nome"]})'))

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
    ws.cell(i, 3, s['sup']).number_format = '@'
    ws.cell(i, 4, s['nome'])
    ws.cell(i, 5, s['cpf']).number_format = '@'
    ws.cell(i, 6, s['nasc']).number_format = 'dd/mm/yyyy'
    ws.cell(i, 7, s['email'] or None)
    ws.cell(i, 8, int(s['tel']) if s['tel'].isdigit() else (s['tel'] or None))
wb.save(p)

print(f'{len(saida)} entrantes gravados · backup em {bk}')
for s in saida:
    print(f'{s["mat"]} | {s["nome"]} | sup {s["sup_nome"]} {s["sup"]} | coord {s["coord"]} | '
          f'nasc {s["nasc"].date() if s["nasc"] else "-"} | {s["email"]} | {s["tel"]}')
print('FALTAS:')
for n, o in faltas:
    print(f' - {n}: {o}')
