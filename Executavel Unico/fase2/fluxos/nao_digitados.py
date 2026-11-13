"""Contas Não Digitadas em pandas (substitui o Power Query "FVE Base"/"FVE Consolidado" + a macro do .xlsm).

Regra (igual ao PQ em produção desde 23/10/2026, que lê a Produção completa):
1. FVE AK + FVE JGK ("FVE AK.csv" e "FVE JGK.csv" da Fonte de Dados dos VBA), todos os status.
2. Só indicações dos últimos 30 dias: Duration.Days(agora - DATA INDICACAO) <= 30 (data futura também entra).
3. Junta com a Produção (só CONTA_CORRENTE_PJ, uma linha por CNPJ: a de DataBase mais recente).
   Fica só quem não tem Status na Produção ("NÃO DIGITADO NO PORTAL AK"): CNPJ com qualquer digitação,
   até CANCELADA, não entra.
4. Consultor/Supervisor/Coordenador vêm da Base_Usuarios (pasta inteira) pelo CPF PROMOTOR: para cada
   CPF vale a planilha com a DataRef mais recente.
5. Junta com a Resposta Comercial pelo CNPJ (sem CNPJ repetido, fica a primeira): "Resposta Comercial" e
   "Observção" (o nome com erro de digitação é o do .xlsm e das planilhas dos coordenadores).
6. 9 colunas, ordenado por CNPJ. Linha sem coordenador fica na Geral, mas a macro não a manda para ninguém.
"""
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormatObject, Rule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.colors import Color
from openpyxl.styles.differential import DifferentialStyle
from openpyxl.utils import get_column_letter

from ak_core import config, fontes, respostas

CHAVE = 'nao_digitados'
JANELA_DIAS = 30
STATUS_NAO_DIGITADO = 'NÃO DIGITADO NO PORTAL AK'
COLUNAS = ['CNPJ', 'Indicação Link', 'Última Movimentação Link', 'Status Link', 'Consultor', 'Supervisor',
           'Coordenador', 'Resposta Comercial', 'Observção']
COLUNAS_RESPOSTA = ['Resposta Comercial', 'Observção']
DATAS = ('Indicação Link', 'Última Movimentação Link')
# Larguras da aba Geral do .xlsm (A..AF); a macro copia a aba, então as planilhas saem com elas
LARGURAS = [13.140625, 13.85546875, 22.7109375, 20.140625, 35.140625, 34.0, 29.140625, 18.42578125, 11.42578125,
            10.5703125, 9.7109375, 8.7109375, 14.28515625, 18.42578125, 22.0, 41.7109375, 17.7109375, 21.0,
            8.85546875, 15.42578125, 81.140625, 39.28515625, 13.5703125, 13.0, 13.28515625, 9.140625,
            27.42578125, 16.28515625, 17.42578125, 40.7109375, 17.42578125, 40.7109375]
ULTIMA_COLUNA_ABA = 24  # a aba Geral vai até X: a cópia da macro leva o cabeçalho vazio de J a X

# Visual da aba Geral (diferente do padrão de ak_core.saida): cabeçalho tamanho 9, colunas do link em
# vermelho escuro, respostas em vermelho claro, datas centralizadas e CNPJ repetido destacado.
CAB_AZUL = PatternFill('solid', fgColor=Color(theme=4, tint=-0.249977111117893))
CAB_LINK = PatternFill('solid', fgColor='FFC00000')
CAB_RESPOSTA = PatternFill('solid', fgColor='FFF8696B')
COR_CABECALHO = {'Indicação Link': CAB_LINK, 'Última Movimentação Link': CAB_LINK, 'Status Link': CAB_LINK,
                 'Resposta Comercial': CAB_RESPOSTA, 'Observção': CAB_RESPOSTA}
FONTE = 'Aptos Narrow'


# ---------------------------------------------------------------- Power Query

def preparar_fve(fve: pd.DataFrame, hoje: date) -> pd.DataFrame:
    """Query "FVE Base" até o filtro dos 30 dias."""
    df = pd.DataFrame({
        'Base FVE': fve['Origem'],
        'Indicação Link': pd.to_datetime(fve['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce'),
        'Última Movimentação Link': pd.to_datetime(fve['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y', errors='coerce'),
        'CPF PROMOTOR': fontes.inteiro(fve['CPF PROMOTOR']),
        'CNPJ': fontes.inteiro(fve['CNPJ EMPRESA']),
        'Status Link': fontes.texto(fve['STATUS']),
    })
    dias = (pd.Timestamp(hoje) - df['Indicação Link']).dt.days
    return df[dias <= JANELA_DIAS]


def preparar_producao(prod: pd.DataFrame) -> pd.DataFrame:
    """Query "Produção": só conta PJ, uma linha por CNPJ (a de DataBase mais recente)."""
    df = pd.DataFrame({'CNPJ': fontes.inteiro(prod['Cnpj']), 'Produto': fontes.texto(prod['Produto']),
                       'DataBase': fontes.data(prod['DataBase']), 'Status': fontes.texto(prod['Status'])})
    df = df[df['Produto'] == 'CONTA_CORRENTE_PJ']
    df = df.sort_values('DataBase', ascending=False, kind='mergesort', na_position='last')
    return df.drop_duplicates('CNPJ', keep='first')[['CNPJ', 'Status']]


def preparar_usuarios(usr: pd.DataFrame) -> pd.DataFrame:
    """Query "Base_Usuarios": por CPF, a linha da planilha com a DataRef mais recente."""
    df = pd.DataFrame({'CPF': fontes.inteiro(usr['CPF']), 'DataRef': fontes.data(usr['DataRef']),
                       'Consultor': fontes.texto(usr['NomeUsuario']), 'Supervisor': fontes.texto(usr['Nome_Supervisor']),
                       'Coordenador': fontes.texto(usr['Nome_Coordenador'])})
    df = df.sort_values('DataRef', ascending=False, kind='mergesort', na_position='last')
    return df.drop_duplicates('CPF', keep='first')[['CPF', 'Consultor', 'Supervisor', 'Coordenador']]


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Resposta Comercial": CNPJ inteiro, sem CNPJ repetido (fica o primeiro)."""
    if resp.empty or 'CNPJ' not in resp.columns:
        return pd.DataFrame(columns=['CNPJ', *COLUNAS_RESPOSTA])
    r = resp.copy()
    for c in COLUNAS_RESPOSTA:
        r[c] = fontes.texto(r[c]) if c in r.columns else None
    r['CNPJ'] = fontes.inteiro(r['CNPJ'])
    return r.dropna(subset=['CNPJ']).drop_duplicates('CNPJ', keep='first')[['CNPJ', *COLUNAS_RESPOSTA]]


def montar(fve: pd.DataFrame, prod: pd.DataFrame, usr: pd.DataFrame, resp: pd.DataFrame, hoje: date = None) -> pd.DataFrame:
    """Query "FVE Consolidado" (a tabela da aba Geral). hoje = dia da atualização (DateTime.LocalNow do PQ)."""
    hoje = hoje or date.today()
    df = preparar_fve(fve, hoje)
    df = df.merge(preparar_producao(prod), on='CNPJ', how='left', validate='many_to_one')
    df = df[df['Status'].isna()]  # sem digitação de conta PJ: "NÃO DIGITADO NO PORTAL AK"
    df = df.merge(preparar_usuarios(usr), left_on='CPF PROMOTOR', right_on='CPF', how='left', validate='many_to_one')
    df = df.merge(preparar_resposta(resp), on='CNPJ', how='left', validate='many_to_one')
    df = df.sort_values('CNPJ', kind='mergesort', na_position='first')
    return df[COLUNAS].reset_index(drop=True)


# ---------------------------------------------------------------- macro Separar_Abas_Com_Planilha1

def _valor(v):
    if v is None or v is pd.NA or v is pd.NaT or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    return v.item() if hasattr(v, 'item') else v


def gravar_planilha(df: pd.DataFrame, destino: Path):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Planilha1'
    cols = list(df.columns)
    for j, c in enumerate(cols, 1):
        cel = ws.cell(1, j, c)
        cel.font = Font(name=FONTE, size=9, bold=True, color=Color(theme=0))
        cel.fill = COR_CABECALHO.get(c, CAB_AZUL)
    for j in range(len(cols) + 1, ULTIMA_COLUNA_ABA + 1):  # cabeçalho vazio que vem da aba Geral
        ws.cell(1, j).font = Font(name=FONTE, size=11, color=Color(theme=1))
    for j, w in enumerate(LARGURAS, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    fonte_dados = Font(name=FONTE, size=9)
    for i, linha in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(linha, 1):
            cel = ws.cell(i, j, _valor(v))
            cel.font = fonte_dados
            if cols[j - 1] in DATAS:
                cel.number_format = 'mm-dd-yy'  # formato 14 do Excel: data curta do Windows (dd/mm/aaaa)
                cel.alignment = Alignment(horizontal='center')
            elif cols[j - 1] == 'CNPJ':
                cel.number_format = '0'
                cel.alignment = Alignment(horizontal='left')
    if len(df):
        ultima = len(df) + 1
        ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}{ultima}'
        # CNPJ repetido destacado (formatação condicional da aba Geral)
        ws.conditional_formatting.add(f'A2:A{ultima}', Rule(type='duplicateValues', dxf=DifferentialStyle(
            font=Font(color='FF9C0006'), fill=PatternFill(bgColor='FFFFC7CE'))))
    wb.save(destino)


def separar_por_coordenador(geral: pd.DataFrame, pasta: Path) -> dict:
    """Uma planilha por coordenador (na ordem em que aparecem), sem os vazios. Devolve {arquivo: caminho}."""
    pasta = Path(pasta)
    coord = geral['Coordenador'].astype('string').str.strip()
    gerados = {}
    for nome in coord.dropna().loc[lambda s: s != ''].unique():
        destino = pasta / f'{nome}.xlsx'
        gravar_planilha(geral[coord == nome], destino)
        gerados[destino.name] = destino
    return gerados


# ---------------------------------------------------------------- fluxo inteiro

def rodar(d: date = None, origem_resposta='onedrive', log=print, hoje: date = None):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Nao_Digitado.xlsx que o hub gravou na última execução, para comparar com o .xlsm).
    hoje: data usada na janela de 30 dias; com 'antiga', o padrão é o dia da última gravação do .xlsm
    (o DateTime.LocalNow da última atualização do PQ)."""
    d = d or date.today()
    cfg = config.fluxo(CHAVE)
    if hoje is None:
        hoje = (datetime.fromtimestamp(Path(cfg['xlsm_antigo']).stat().st_mtime).date()
                if origem_resposta == 'antiga' else d)
    pasta = config.pasta_saida(CHAVE, d)
    log(f'{cfg["nome"]}: saída em {pasta} (janela de {JANELA_DIAS} dias até {hoje:%d/%m/%Y})')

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
    prod = fontes.ler_producao(cfg['fonte_producao'])
    usr = fontes.ler_usuarios(cfg['fonte_usuarios'])
    geral = montar(fve, prod, usr, resp, hoje)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    sem_coord = geral['Coordenador'].isna().sum()
    log(f'Geral: {len(fve)} linhas no FVE -> {len(geral)} não digitadas '
        f'({geral["Resposta Comercial"].notna().sum()} com resposta, {sem_coord} sem coordenador)')

    pasta_coord = pasta / 'por coordenador'
    pasta_coord.mkdir(exist_ok=True)
    for p in pasta_coord.glob('*.xlsx'):
        p.unlink()
    gerados = separar_por_coordenador(geral, pasta_coord)
    for nome in gerados:
        log(f'  {nome}')
    plano, sem_destino = respostas.plano_distribuicao(gerados, resp_onedrive)
    linhas = [f'{n}  ->  {dst}' for n, dst in plano] + [f'{n}  ->  SEM DESTINO (o hub apagaria)' for n in sem_destino]
    (pasta / 'plano_distribuicao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    log('Plano de distribuição (NADA foi copiado para o OneDrive):')
    for l in linhas:
        log('  ' + l)
    return {'pasta': pasta, 'geral': geral, 'gerados': gerados, 'plano': plano, 'sem_destino': sem_destino}
