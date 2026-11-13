"""Contas Fora SLA em pandas (substitui o Power Query "Geral" + a macro do .xlsm).

Regra (igual ao PQ em produção em 26/10/2026):
1. FVE AK (só AK, sem JGK). CNPJ = CNPJ EMPRESA como texto com 14 dígitos (zeros à esquerda).
2. Só STATUS "Aguardando Liberacao" ou "Em Analise", com DATA INDICACAO nos últimos 30 dias (até hoje).
3. SLA = dias úteis (seg-sex) depois da data-base até hoje, contando hoje. A data-base é a DATA INDICACAO
   para "Aguardando Liberacao" e a DATA ULTIMA ATUALIZACAO para "Em Analise". Fica só SLA > 3.
4. Junta com o Parcial2 (CONTA_CORRENTE_PJ, uma linha por Cnpj, a de DataReferencia mais recente) para
   trazer consultor, supervisor, coordenador e DataAberturaConta; fica só quem NÃO tem conta aberta.
5. Junta com a Resposta Comercial pelo CNPJ (sem CNPJ repetido, fica a primeira).

Defeitos do antigo mantidos de propósito (para bater com o fluxo em produção):
- Na junção, o CNPJ do Parcial2 e o da Resposta viram texto SEM zeros à esquerda, e o do FVE tem
  14 dígitos: CNPJ que começa com 0 nunca acha coordenador, abertura nem resposta.
- Conta sem coordenador (CNPJ fora do Parcial2) fica no Geral, mas não vai para nenhuma planilha
  (a macro só separa por coordenador). rodar() avisa essas contas no log.
"""
from datetime import date

import numpy as np
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.styles.colors import Color

from ak_core import config, fontes, respostas, saida

CHAVE = 'fora_sla'
STATUS = ('Aguardando Liberacao', 'Em Analise')
LIMITE_SLA = 3
COLUNAS = ['CNPJ', 'INDICAÇÃO', 'ULTIMA ATUALIZAÇÃO', 'STATUS', 'SLA', 'CONSULTOR', 'SUPERVISOR', 'COORDENADOR']
COLUNAS_RESPOSTA = ['Resposta Comercial']
COLUNAS_ROSA = {'INDICAÇÃO', 'ULTIMA ATUALIZAÇÃO', 'STATUS', 'SLA', 'Resposta Comercial'}
COLUNAS_CENTRO = {'INDICAÇÃO', 'ULTIMA ATUALIZAÇÃO', 'SLA'}
# Larguras da aba Geral do .xlsm (a macro copia a aba, então as planilhas saem com elas)
LARGURAS = {'CNPJ': 13.14, 'INDICAÇÃO': 14.29, 'ULTIMA ATUALIZAÇÃO': 22.29, 'STATUS': 16.43, 'SLA': 8.43,
            'CONSULTOR': 31.43, 'SUPERVISOR': 31.43, 'COORDENADOR': 29.14, 'Resposta Comercial': 18.29}


def chave_texto(serie):
    """Como o PQ transforma em texto uma célula numérica do Excel: o número, sem zeros à esquerda."""
    def conv(v):
        if pd.isna(v):
            return None
        if isinstance(v, (int, np.integer)) or (isinstance(v, float) and v.is_integer()):
            return str(int(v))
        return str(v).strip()
    return serie.map(conv)


def dias_uteis(base, hoje):
    """List.Dates(base+1, dias até hoje) contando só seg-sex: dias úteis em (base, hoje]."""
    if pd.isna(base):
        return pd.NA
    return int(np.busday_count((base + pd.Timedelta(days=1)).date(), (hoje + pd.Timedelta(days=1)).date()))


def preparar_producao(parcial2: pd.DataFrame) -> pd.DataFrame:
    """Query "Produção": Parcial2 só conta PJ, uma linha por Cnpj (a de DataReferencia mais recente)."""
    p = parcial2[fontes.texto(parcial2['Produto']) == 'CONTA_CORRENTE_PJ'].copy()
    p['Cnpj'] = chave_texto(p['Cnpj'])
    p['DataReferencia'] = fontes.data(p['DataReferencia'])
    p['DataAberturaConta'] = fontes.data(p['DataAberturaConta'])
    for c in ('NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador'):
        p[c] = fontes.texto(p[c])
    p = p.sort_values('DataReferencia', ascending=False, kind='mergesort', na_position='last')
    p = p.drop_duplicates('Cnpj', keep='first')
    return p[['Cnpj', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador', 'DataAberturaConta']]


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Resposta Comercial": CNPJ como texto (sem zeros à esquerda), sem CNPJ repetido."""
    if resp.empty or 'CNPJ' not in resp.columns:
        return pd.DataFrame(columns=['CNPJ', *COLUNAS_RESPOSTA])
    r = resp.copy()
    r['CNPJ'] = chave_texto(r['CNPJ'])
    r['Resposta Comercial'] = r['Resposta Comercial'] if 'Resposta Comercial' in r.columns else None
    return r.drop_duplicates('CNPJ', keep='first')[['CNPJ', *COLUNAS_RESPOSTA]]


def montar(fve_ak: pd.DataFrame, parcial2: pd.DataFrame, resp: pd.DataFrame, hoje: date = None) -> pd.DataFrame:
    """Query "Geral"."""
    hoje = pd.Timestamp(hoje or date.today())
    f = fve_ak.copy()
    f['CNPJ'] = fontes.inteiro(f['CNPJ EMPRESA']).map(lambda v: None if pd.isna(v) else str(int(v)).zfill(14))
    f['DATA INDICACAO'] = pd.to_datetime(f['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce')
    f['DATA ULTIMA ATUALIZACAO'] = pd.to_datetime(f['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y', errors='coerce')
    f = f[f['STATUS'].isin(STATUS)]
    f = f[(f['DATA INDICACAO'] >= hoje - pd.Timedelta(days=30)) & (f['DATA INDICACAO'] <= hoje)]
    base = f['DATA INDICACAO'].where(f['STATUS'] == 'Aguardando Liberacao', f['DATA ULTIMA ATUALIZACAO'])
    f['SLA'] = [dias_uteis(b, hoje) for b in base]
    f['SLA'] = f['SLA'].astype('Int64')
    f = f[f['SLA'] > LIMITE_SLA]
    f = f.sort_values('SLA', ascending=False, kind='mergesort')

    g = f.merge(preparar_producao(parcial2), left_on='CNPJ', right_on='Cnpj', how='left', validate='many_to_one')
    g = g.rename(columns={'DATA INDICACAO': 'INDICAÇÃO', 'DATA ULTIMA ATUALIZACAO': 'ULTIMA ATUALIZAÇÃO',
                          'NomeExecutivoLegal': 'CONSULTOR', 'NomeSupervisor': 'SUPERVISOR',
                          'NomeCoordenador': 'COORDENADOR'})
    g = g[g['DataAberturaConta'].isna()][COLUNAS]
    geral = g.merge(preparar_resposta(resp), on='CNPJ', how='left', validate='many_to_one')
    return geral.reset_index(drop=True)


def _visual_fora_sla(ws):
    """O visual da aba Geral deste .xlsm é diferente do padrão dos outros fluxos: cabeçalho sem negrito,
    fonte 10, centralizado (menos a Resposta), azul nas colunas de pessoas e rosa (F8696B) nas de prazo;
    dados centralizados só nas datas e no SLA; CNPJ é texto (formato Geral); F e G com a mesma largura."""
    rosa = PatternFill('solid', fgColor='FFF8696B')
    for j, nome in enumerate([c.value for c in ws[1]], 1):
        cab = ws.cell(1, j)
        cab.font = Font(name=saida.FONTE, size=10, bold=False, color=Color(theme=0))
        cab.fill = rosa if nome in COLUNAS_ROSA else saida.CAB_AZUL
        cab.alignment = Alignment() if nome in COLUNAS_RESPOSTA else Alignment(horizontal='center')
        centro = nome in COLUNAS_CENTRO
        for (cel,) in ws.iter_rows(min_row=2, min_col=j, max_col=j):
            cel.alignment = Alignment(horizontal='center') if centro else Alignment()
            if nome == 'CNPJ':
                cel.number_format = 'General'
    # No .xlsm, F:G são um bloco só (min=6, max=7) de largura 31,43
    f = ws.column_dimensions['F']
    f.min, f.max = 6, 7
    ws.column_dimensions.pop('G', None)


def separar(geral: pd.DataFrame, pasta, larguras=None) -> dict:
    """A macro em Python (saida.separar_por_coordenador espera a coluna "Coordenador"; aqui é COORDENADOR)."""
    tmp = geral.rename(columns={'COORDENADOR': 'Coordenador'})
    gerados = saida.separar_por_coordenador(tmp, pasta, {('Coordenador' if k == 'COORDENADOR' else k): v
                                                         for k, v in (larguras or {}).items()})
    for caminho in gerados.values():
        wb = load_workbook(caminho)
        ws = wb.active
        ws.cell(1, COLUNAS.index('COORDENADOR') + 1).value = 'COORDENADOR'
        _visual_fora_sla(ws)
        wb.save(caminho)
    return gerados


def rodar(d: date = None, origem_resposta='onedrive', log=print):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Fora_SLA.xlsx que o hub gravou na última execução, para comparar com o .xlsm)."""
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

    fve_ak = fontes.ler_csv_fve(cfg['fonte_fve_ak'])
    parcial2 = fontes.ler_parcial2(cfg['fonte_parcial2'])
    geral = montar(fve_ak, parcial2, resp, d)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    log(f'Geral: {len(geral)} conta(s) fora do SLA ({geral["Resposta Comercial"].notna().sum()} com resposta)')

    sem_coord = geral[geral['COORDENADOR'].isna() | (geral['COORDENADOR'].astype('string').str.strip() == '')]
    for _, l in sem_coord.iterrows():
        log(f'  AVISO: CNPJ {l["CNPJ"]} (SLA {l["SLA"]}) sem coordenador no Parcial2: não vai para nenhuma planilha')

    pasta_coord = pasta / 'por coordenador'
    pasta_coord.mkdir(exist_ok=True)
    for p in pasta_coord.glob('*.xlsx'):
        p.unlink()
    gerados = separar(geral, pasta_coord, LARGURAS)
    for nome in gerados:
        log(f'  {nome}')
    plano, sem_destino = respostas.plano_distribuicao(gerados, resp_onedrive)
    linhas = [f'{n}  ->  {dst}' for n, dst in plano] + [f'{n}  ->  SEM DESTINO (o hub apagaria)' for n in sem_destino]
    (pasta / 'plano_distribuicao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    log('Plano de distribuição (NADA foi copiado para o OneDrive):')
    for l in linhas:
        log('  ' + l)
    return {'pasta': pasta, 'geral': geral, 'gerados': gerados, 'plano': plano, 'sem_destino': sem_destino}
