"""Pendente de Ativação em pandas (substitui o Power Query "Pendente de Ativação Geral" + a macro do .xlsm).

Regra (igual ao PQ em produção em 26/10/2026):
1. Produção completa (Downloads\\Diária\\Producao.xlsx), aba "Dados exportados".
2. Só Status DIGITADO ou REPESCAGEM com Substatus de ativação/instalação pendente (SUBSTATUS_PENDENTES).
   Vale para conta e credenciamento: o mesmo CNPJ pode aparecer uma vez por Produto.
3. Ordena por CNPJ e fica com 16 colunas (CNPJ ... PontuacaoDigitada).
4. Junta com a Resposta Comercial por ID = CNPJ & " - " & Produto (resposta sem ID repetido, fica a
   primeira), trazendo "Resposta Comercial" e "OBS".
"""
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.colors import Color
from openpyxl.utils import get_column_letter

from ak_core import config, fontes, respostas, saida

CHAVE = 'pendente_ativacao'
STATUS_PENDENTES = ('DIGITADO', 'REPESCAGEM')
SUBSTATUS_PENDENTES = ('PENDENTE ATIVAÇÃO DA CONTA PJ', 'PENDENTE INSTALAÇÃO MAQUINA GETNET',
                       'PENDENTE ATIVAÇÃO DA CONTA PJ (JA HOUVE MOVIMENTAÇÃO)', 'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO',
                       'PENDENTE ATIVAÇÃO DO CREDENCIAMENTO (JA HOUVE MOVIMENTAÇÃO)')
RENOMEAR = {'Cnpj': 'CNPJ', 'RazaoSocial': 'Razão Social', 'NomeExecutivoLegal': 'Consultor',
            'NomeSupervisor': 'Supervisor', 'NomeCoordenador': 'Coordenador', 'DataDigitacao': 'Data Digitação',
            'Data_Instalacao': 'Data Instalação'}
COLUNAS = ['CNPJ', 'Razão Social', 'Matricula', 'Consultor', 'Supervisor', 'Coordenador', 'DataAberturaConta',
           'DataCredenciamento', 'Data Instalação', 'Segmento', 'Produto', 'Status', 'Substatus', 'Pontos',
           'OportunidadesDePontos', 'PontuacaoDigitada']
COLUNAS_RESPOSTA = ['Resposta Comercial', 'OBS']
# Visual da aba Geral do .xlsm (a macro copia a aba): larguras, colunas com cabeçalho vermelho claro
# e alinhamento das células de dados. A coluna S fica vazia, só com a largura (sobra da aba Geral).
LARGURAS = {'CNPJ': 13.14, 'Razão Social': 62.0, 'Matricula': 10.14, 'Consultor': 36.43, 'Supervisor': 34.0,
            'Coordenador': 29.14, 'DataAberturaConta': 20.14, 'DataCredenciamento': 21.57, 'Data Instalação': 17.0,
            'Segmento': 10.86, 'Produto': 19.86, 'Status': 10.71, 'Substatus': 53.86, 'Pontos': 8.71,
            'OportunidadesDePontos': 22.43, 'PontuacaoDigitada': 17.71, 'Resposta Comercial': 24.71, 'OBS': 17.71}
LARGURA_COLUNA_SOBRA = 81.14
CAB_VERMELHO = PatternFill('solid', fgColor='FFF8696B')
COLUNAS_VERMELHAS = {'DataAberturaConta', 'DataCredenciamento', 'Data Instalação', 'Produto', 'Resposta Comercial', 'OBS'}
CENTRO = {'Matricula', 'DataAberturaConta', 'DataCredenciamento', 'Data Instalação', 'Segmento', 'Pontos',
          'OportunidadesDePontos', 'PontuacaoDigitada'}
ESQUERDA = {'CNPJ', 'Status'}


def _id(cnpj, produto):
    """Text.From([CNPJ]) & " - " & [Produto]; vazio se faltar um dos dois."""
    return (cnpj.astype('string') + ' - ' + produto.astype('string'))


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Reposta Comercial": ID = CNPJ - Produto, sem ID repetido (fica o primeiro)."""
    if resp.empty or 'CNPJ' not in resp.columns or 'Produto' not in resp.columns:
        return pd.DataFrame(columns=['ID', *COLUNAS_RESPOSTA])
    r = resp.copy()
    for c in COLUNAS_RESPOSTA:
        r[c] = fontes.texto(r[c]) if c in r.columns else None
    r['ID'] = _id(fontes.inteiro(r['CNPJ']), fontes.texto(r['Produto']))
    return r.dropna(subset=['ID']).drop_duplicates('ID', keep='first')[['ID', *COLUNAS_RESPOSTA]]


def montar(producao: pd.DataFrame, resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Pendente de Ativação Geral"."""
    df = producao.copy()
    df['Cnpj'] = fontes.inteiro(df['Cnpj'])
    # Matricula é "type text" no PQ: número vira texto sem casa decimal
    df['Matricula'] = fontes.inteiro(df['Matricula']).astype('string').astype(object).where(df['Matricula'].notna(), None)
    for c in ('DataAberturaConta', 'DataCredenciamento', 'Data_Instalacao'):
        df[c] = fontes.data(df[c])
    for c in ('RazaoSocial', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador', 'Segmento', 'Produto', 'Status'):
        df[c] = fontes.texto(df[c])
    for c in ('Pontos', 'OportunidadesDePontos', 'PontuacaoDigitada'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df.rename(columns=RENOMEAR)
    df = df[df['Substatus'].isin(SUBSTATUS_PENDENTES) & df['Status'].isin(STATUS_PENDENTES)]
    df = df.sort_values('CNPJ', kind='stable')[COLUNAS]
    df['ID'] = _id(df['CNPJ'], df['Produto'])
    geral = df.merge(preparar_resposta(resp), on='ID', how='left', validate='many_to_one').drop(columns='ID')
    return geral.reset_index(drop=True)


def gravar_planilha(df: pd.DataFrame, destino):
    """Igual a saida.gravar_planilha, mas com o visual da aba Geral DESTE .xlsm: cabeçalho em fonte 10
    sem negrito, várias colunas em vermelho claro (F8696B), alinhamento por coluna e a coluna S vazia."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Planilha1'
    cols = list(df.columns)
    datas = {c for c in cols if pd.api.types.is_datetime64_any_dtype(df[c])}
    for j, c in enumerate(cols, 1):
        cel = ws.cell(1, j, c)
        cel.font = Font(name=saida.FONTE, size=10, color=Color(theme=0))
        cel.fill = CAB_VERMELHO if c in COLUNAS_VERMELHAS else PatternFill('solid', fgColor=Color(theme=4, tint=-0.249977111117893))
        if c in LARGURAS:
            ws.column_dimensions[get_column_letter(j)].width = LARGURAS[c]
    sobra = len(cols) + 1
    ws.cell(1, sobra).font = Font(name=saida.FONTE, size=11)
    ws.column_dimensions[get_column_letter(sobra)].width = LARGURA_COLUNA_SOBRA
    fonte_dados = Font(name=saida.FONTE, size=9)
    alinh = {c: Alignment(horizontal='center') if c in CENTRO else Alignment(horizontal='left') if c in ESQUERDA else None
             for c in cols}
    for i, linha in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(linha, 1):
            c = cols[j - 1]
            cel = ws.cell(i, j, saida._valor(v))
            cel.font = fonte_dados
            if alinh[c]:
                cel.alignment = alinh[c]
            if c in datas:
                cel.number_format = 'mm-dd-yy'
            elif c == 'CNPJ':
                cel.number_format = '0'
    if len(df):
        ws.auto_filter.ref = f'A1:{get_column_letter(len(cols))}{len(df) + 1}'
    wb.save(destino)


def separar_por_coordenador(geral: pd.DataFrame, pasta) -> dict:
    """Mesma regra de saida.separar_por_coordenador, com o gravador deste fluxo."""
    coord = geral['Coordenador'].astype('string').str.strip()
    gerados = {}
    for nome in coord.dropna().loc[lambda s: s != ''].unique():
        destino = pasta / f'{nome}.xlsx'
        gravar_planilha(geral[coord == nome], destino)
        gerados[destino.name] = destino
    return gerados


def rodar(d: date = None, origem_resposta='onedrive', log=print):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Pendente_Ativacao.xlsx que o hub gravou na última execução, para comparar com o .xlsm)."""
    d = d or date.today()
    cfg = config.fluxo(CHAVE)
    pasta = config.pasta_saida(CHAVE, d)
    log(f'{cfg["nome"]}: saída em {pasta}')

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

    producao = fontes.ler_producao(cfg['fonte_producao'])
    geral = montar(producao, resp)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    log(f'Geral: {len(producao)} linhas na Produção -> {len(geral)} pendentes de ativação '
        f'({geral["CNPJ"].nunique()} CNPJs; {geral["Resposta Comercial"].notna().sum()} com resposta)')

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
