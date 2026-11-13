"""Pendente de Abertura em pandas (substitui o Power Query "Geral" + a macro do .xlsm).

Regra CORRIGIDA (cópia de 26/10/2026, Fluxo VBA Teste\\Pendente Abertura - Producao Completa), padrão:
1. FVE AK + FVE JGK ("FVE - JGK.csv"); indicação há no máximo 30 dias e STATUS Devolucao,
   Em abertura - Web ou Etapa Cliente.
2. Produção completa (Downloads\\Diária\\Producao.xlsx), só CONTA_CORRENTE_PJ; uma linha por CNPJ
   (a de DataBase mais recente). CNPJ com DataAberturaConta em QUALQUER linha está "Conta Aberta".
3. Junta FVE x Produção pelo CNPJ; tira as contas já abertas e as sem digitação na Produção
   (essas ficam com o fluxo Contas Não Digitadas). Substatus vazio fica vazio.
4. SLA = dias corridos desde a indicação.
5. Consultor/Supervisor/Coordenador pelo CPF do promotor, nos Usuários (Usuários_diario) da DataRef
   mais recente de cada CPF.
6. Junta a Resposta Comercial pelo CNPJ (Posição, OBS). O PQ não tira CNPJ repetido da resposta.

corrigido=False reproduz o .xlsm original: Produção = Parcial2 (~60 dias), sem os dois filtros, e as
células vazias de Razão Social, Status e Substatus viram "NÃO DIGITADO NO PORTAL".
"""
from datetime import date
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.worksheet.datavalidation import DataValidation

from ak_core import config, fontes, respostas, saida

CHAVE = 'pendente_abertura'
STATUS_LINK = ('Devolucao', 'Em abertura - Web', 'Etapa Cliente')
DIAS_INDICACAO = 30
NAO_DIGITADO = 'NÃO DIGITADO NO PORTAL'
COLUNAS = ['CNPJ', 'Razão Social', 'Consultor', 'Supervisor', 'Coordenador', 'Data Indicação',
           'Última Movimentação', 'Status Link', 'Motivo da Devolução', 'SLA', 'Data Digitação', 'Segmento',
           'Status', 'Substatus', 'Pontuação Digitada', 'Oportunidade de Pontos', 'Pontos']
COLUNAS_RESPOSTA = ['Posição', 'OBS']
# Visual da aba Geral do .xlsm (a macro copia a aba, então as planilhas saem com ele)
LARGURAS = {'CNPJ': 13.14, 'Razão Social': 55.57, 'Consultor': 36.43, 'Supervisor': 34.0, 'Coordenador': 29.14,
            'Data Indicação': 17.29, 'Última Movimentação': 23.86, 'Status Link': 14.0,
            'Motivo da Devolução': 53.43, 'SLA': 7.43, 'Data Digitação': 17.0, 'Segmento': 13.29, 'Status': 10.0,
            'Substatus': 41.71, 'Pontuação Digitada': 21.57, 'Oportunidade de Pontos': 26.43, 'Pontos': 10.43,
            'Posição': 11.14, 'OBS': 7.86}
# No original a coluna Status é mais larga (cabe o "NÃO DIGITADO NO PORTAL")
LARGURAS_ORIGINAL = {**LARGURAS, 'Status': 19.86}
CAB_VERMELHO = {'Data Indicação', 'Última Movimentação', 'Status Link', 'Motivo da Devolução', 'SLA'}
CAB_ROSA = {'Posição', 'OBS'}
CENTRO = {'Data Indicação', 'Última Movimentação', 'SLA', 'Data Digitação', 'Segmento', 'Pontuação Digitada',
          'Oportunidade de Pontos', 'Pontos'}
OPCOES_POSICAO = 'Conta Aberta,Conta Negada,Desistência Cliente,Direcionado Agência,Tratativa Link'


# ---------------------------------------------------------------- consultas

def preparar_fve(fve: pd.DataFrame) -> pd.DataFrame:
    """Queries "FVE AK" e "FVE JGK" (só as colunas que o Geral usa)."""
    df = pd.DataFrame({
        'DATA INDICACAO': pd.to_datetime(fve['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce'),
        'DATA ULTIMA ATUALIZACAO': pd.to_datetime(fve['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y', errors='coerce'),
        'CPF PROMOTOR': fontes.inteiro(fve['CPF PROMOTOR']),
        'CNPJ EMPRESA': fontes.inteiro(fve['CNPJ EMPRESA']),
        'STATUS': fontes.texto(fve['STATUS']),
        'ULTIMO MOTIVO DEVOLUCAO': fontes.texto(fve['ULTIMO MOTIVO DEVOLUCAO']),
    })
    return df


def preparar_producao(prod: pd.DataFrame, corrigido: bool) -> pd.DataFrame:
    """Query "Produção": uma linha por CNPJ (DataBase mais recente) + marca Conta Aberta (corrigido)."""
    df = prod[fontes.texto(prod['Produto']) == 'CONTA_CORRENTE_PJ'].copy()
    df['Cnpj'] = fontes.inteiro(df['Cnpj'])
    for c in ('DataDigitacao', 'DataBase'):
        df[c] = fontes.data(df[c])
    for c in ('RazaoSocial', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador', 'Segmento', 'Status'):
        df[c] = fontes.texto(df[c])
    for c in ('Pontos', 'OportunidadesDePontos', 'PontuacaoDigitada'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    if corrigido:
        abertura = df['DataAberturaConta']
        abertos = set(df.loc[abertura.notna() & (abertura.astype(str).str.strip() != ''), 'Cnpj'].dropna())
        df['Conta Aberta'] = df['Cnpj'].isin(abertos)
    df = df.rename(columns={'Cnpj': 'CNPJ', 'RazaoSocial': 'RAZÃO SOCIAL', 'DataDigitacao': 'Data Digitação',
                            'OportunidadesDePontos': 'Oportunidade de Pontos',
                            'PontuacaoDigitada': 'Pontuação Digitada'})
    # Table.Sort é estável: em DataBase igual fica a ordem do arquivo; Table.Distinct fica com a primeira
    df = df.sort_values('DataBase', ascending=False, kind='stable')
    df = df.dropna(subset=['CNPJ']).drop_duplicates('CNPJ', keep='first')
    cols = ['CNPJ', 'RAZÃO SOCIAL', 'Data Digitação', 'Segmento', 'Status', 'Substatus', 'Pontos',
            'Oportunidade de Pontos', 'Pontuação Digitada'] + (['Conta Aberta'] if corrigido else [])
    return df[cols].rename(columns={'Status': 'Status.1'})


def preparar_usuarios(usr: pd.DataFrame) -> pd.DataFrame:
    """Query "Usuarios": por CPF, a linha da DataRef mais recente."""
    df = usr.copy()
    df['CPF'] = fontes.inteiro(df['CPF'])
    df['DataRef'] = fontes.data(df['DataRef'])
    df = df.sort_values('DataRef', ascending=False, kind='stable').drop_duplicates('CPF', keep='first')
    df = df.rename(columns={'NomeUsuario': 'Consultor', 'Nome_Supervisor': 'Supervisor',
                            'Nome_Coordenador': 'Coordenador'})
    for c in ('Consultor', 'Supervisor', 'Coordenador'):
        df[c] = fontes.texto(df[c])
    return df[['CPF', 'Consultor', 'Supervisor', 'Coordenador']]


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Resposta Comercial": só o CNPJ vira inteiro; o PQ NÃO tira CNPJ repetido."""
    if resp.empty or 'CNPJ' not in resp.columns:
        return pd.DataFrame(columns=['CNPJ', *COLUNAS_RESPOSTA])
    r = resp.copy()
    for c in COLUNAS_RESPOSTA:
        if c not in r.columns:
            r[c] = None
    r['CNPJ'] = fontes.inteiro(r['CNPJ'])
    return r[['CNPJ', *COLUNAS_RESPOSTA]]


def montar(fve: pd.DataFrame, prod: pd.DataFrame, usr: pd.DataFrame, resp: pd.DataFrame,
           d: date = None, corrigido: bool = True) -> pd.DataFrame:
    """Query "Geral". fve = FVE AK + JGK empilhados; prod = Produção completa (corrigido) ou Parcial2."""
    hoje = pd.Timestamp(d or date.today())
    f = preparar_fve(fve)
    dias = (hoje - f['DATA INDICACAO']).dt.days
    f = f[(dias <= DIAS_INDICACAO) & f['STATUS'].isin(STATUS_LINK)]
    g = f.merge(preparar_producao(prod, corrigido), left_on='CNPJ EMPRESA', right_on='CNPJ', how='left',
                validate='many_to_one').drop(columns='CNPJ')
    if corrigido:
        g = g[g['Conta Aberta'] != True]  # noqa: E712 (vazio = sem digitação: fica para o filtro seguinte)
        g = g[g['Status.1'].notna()]
    g['SLA'] = (hoje - g['DATA INDICACAO']).dt.days
    if not corrigido:
        for c in ('RAZÃO SOCIAL', 'Status.1', 'Substatus'):
            g[c] = g[c].where(g[c].notna(), NAO_DIGITADO)
    g = g.merge(preparar_usuarios(usr), left_on='CPF PROMOTOR', right_on='CPF', how='left', validate='many_to_one')
    g = g.rename(columns={'CNPJ EMPRESA': 'CNPJ', 'RAZÃO SOCIAL': 'Razão Social', 'DATA INDICACAO': 'Data Indicação',
                          'DATA ULTIMA ATUALIZACAO': 'Última Movimentação', 'STATUS': 'Status Link',
                          'ULTIMO MOTIVO DEVOLUCAO': 'Motivo da Devolução', 'Status.1': 'Status'})[COLUNAS]
    geral = g.merge(preparar_resposta(resp), on='CNPJ', how='left')
    return geral.reset_index(drop=True)


# ---------------------------------------------------------------- planilhas

def aplicar_visual(caminho: Path):
    """O que a aba Geral do .xlsm tem além do padrão de ak_core.saida: cores do cabeçalho, alinhamento
    por coluna, CNPJ repetido em vermelho e a lista de opções em Posição."""
    wb = load_workbook(caminho)
    ws = wb.active
    cols = [c.value for c in ws[1]]
    n = ws.max_row
    for j, nome in enumerate(cols, 1):
        cab = ws.cell(1, j)
        if nome in CAB_VERMELHO:
            cab.fill = PatternFill('solid', fgColor='FFC00000')
        elif nome in CAB_ROSA:
            cab.fill = PatternFill('solid', fgColor='FFF8696B')
        alinhar = Alignment(horizontal='left' if nome == 'CNPJ' else 'center' if nome in CENTRO else None)
        for i in range(2, n + 1):
            cel = ws.cell(i, j)
            cel.alignment = alinhar
            if cel.number_format != 'mm-dd-yy' and nome != 'CNPJ':
                cel.number_format = 'General'
    if n > 1:
        letra_pos = ws.cell(1, cols.index('Posição') + 1).column_letter
        ws.conditional_formatting.add(f'A2:A{n}', Rule(type='duplicateValues', dxf=DifferentialStyle(
            font=Font(color='FF9C0006'), fill=PatternFill(bgColor='FFFFC7CE'))))
        dv = DataValidation(type='list', formula1=f'"{OPCOES_POSICAO}"', allow_blank=True)
        dv.add(f'{letra_pos}2:{letra_pos}{n}')
        ws.add_data_validation(dv)
    wb.save(caminho)


def ler_usuarios(pasta) -> pd.DataFrame:
    """Folder.Files de Usuários_diario, aba "Dados exportados" de cada planilha (sem ocultos/travas)."""
    dfs = []
    for p in sorted(Path(pasta).glob('*.xlsx')):
        if p.name.startswith('~$'):
            continue
        dfs.append(fontes.ler_xlsx(p, 'Dados exportados'))
    return pd.concat(dfs, ignore_index=True)


def rodar(d: date = None, origem_resposta='onedrive', corrigido=True, log=print):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Pendente_Abertura.xlsx que o hub gravou na última execução, para comparar com o .xlsm).
    corrigido=False: regra do .xlsm original (Parcial2, com "NÃO DIGITADO NO PORTAL")."""
    d = d or date.today()
    cfg = config.fluxo(CHAVE)
    pasta = config.pasta_saida(CHAVE + ('' if corrigido else '_original'), d)
    log(f'{cfg["nome"]} ({"regra corrigida" if corrigido else "regra original"}): saída em {pasta}')

    resp_onedrive = respostas.consolidar(cfg['pasta_filtro'], d)
    log(f'OneDrive: {len(resp_onedrive.lidos)} planilha(s) lida(s), {len(resp_onedrive.erros)} erro(s), '
        f'{len(resp_onedrive.em_uso)} em uso; pastas: {", ".join(resp_onedrive.pastas) or "nenhuma"}')
    for e in resp_onedrive.erros:
        log(f'  ERRO {e}')
    if origem_resposta == 'antiga':
        resp = fontes.ler_xlsx(cfg['resposta_antiga'])
        log(f'Resposta: usando a gravada pelo hub ({len(resp)} linhas)')
    else:
        resp = resp_onedrive.df
        resp.to_excel(pasta / 'Resposta consolidada.xlsx', index=False)
        log(f'Resposta: consolidada agora ({len(resp)} linhas)')

    fve = fontes.ler_fve(cfg['fonte_fve_ak'], cfg['fonte_fve_jgk'])
    if corrigido:
        prod = fontes.ler_producao(cfg['fonte_producao'])
    else:
        prod = fontes.ler_parcial2(Path(cfg['fonte_fve_ak']).parent / 'Parcial2.xlsx')
    usr = ler_usuarios(cfg['fonte_usuarios'])
    geral = montar(fve, prod, usr, resp, d, corrigido)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    log(f'Geral: {len(geral)} linhas ({geral["Posição"].notna().sum()} com resposta)')

    pasta_coord = pasta / 'por coordenador'
    pasta_coord.mkdir(exist_ok=True)
    for p in pasta_coord.glob('*.xlsx'):
        p.unlink()
    gerados = saida.separar_por_coordenador(geral, pasta_coord, LARGURAS if corrigido else LARGURAS_ORIGINAL)
    for nome, caminho in gerados.items():
        aplicar_visual(caminho)
        log(f'  {nome}')
    plano, sem_destino = respostas.plano_distribuicao(gerados, resp_onedrive)
    linhas = [f'{n}  ->  {dst}' for n, dst in plano] + [f'{n}  ->  SEM DESTINO (o hub apagaria)' for n in sem_destino]
    (pasta / 'plano_distribuicao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    log('Plano de distribuição (NADA foi copiado para o OneDrive):')
    for l in linhas:
        log('  ' + l)
    return {'pasta': pasta, 'geral': geral, 'gerados': gerados, 'plano': plano, 'sem_destino': sem_destino}
