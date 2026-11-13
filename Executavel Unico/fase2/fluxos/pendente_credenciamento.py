"""Pendente Credenciamento em pandas (substitui o Power Query "Geral" + a macro do .xlsm).

Regra (igual ao PQ em produção desde 23/10/2026):
1. Contas_Pendentes_Credenciamento.xlsx, aba "Dados exportados".
2. Só Status DIGITADO ou REPESCAGEM (o Portal exporta todos os status).
3. Renomeia e fica com 13 colunas.
4. Junta com a Resposta Comercial pelo CNPJ (resposta sem CNPJ repetido, fica a primeira),
   trazendo "Resposta Comercial" e "Observação".
"""
from datetime import date
from pathlib import Path

import pandas as pd

from ak_core import config, fontes, respostas, saida

CHAVE = 'pendente_credenciamento'
STATUS_PENDENTES = ('DIGITADO', 'REPESCAGEM')
RENOMEAR = {'Cnpj': 'CNPJ', 'RazaoSocial': 'Razão Social', 'NomeExecutivoLegal': 'Consultor',
            'NomeSupervisor': 'Supervisor', 'NomeCoordenador': 'Coordenador', 'DataDigitacao': 'Data Digitação',
            'DataBase': 'Data Base', 'DataAberturaConta': 'Data Abertura', 'DataCredenciamento': 'Data Credenciamento'}
COLUNAS = ['CNPJ', 'Razão Social', 'Telefone', 'Matricula', 'Consultor', 'Supervisor', 'Coordenador',
           'Data Digitação', 'Data Base', 'Data Abertura', 'Data Credenciamento', 'Segmento', 'Status']
COLUNAS_RESPOSTA = ['Resposta Comercial', 'Observação']
# Larguras da aba Geral do .xlsm (a macro copia a aba, então as planilhas saem com elas)
LARGURAS = {'CNPJ': 13.1, 'Razão Social': 46.9, 'Telefone': 12.0, 'Matricula': 12.4, 'Consultor': 35.1,
            'Supervisor': 34.0, 'Coordenador': 29.1, 'Data Digitação': 17.0, 'Data Base': 12.9,
            'Data Abertura': 16.4, 'Data Credenciamento': 23.9, 'Segmento': 13.3, 'Status': 10.7,
            'Resposta Comercial': 22.3, 'Observação': 21.0}


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Resposta Comercial": CNPJ inteiro, sem CNPJ repetido (fica o primeiro)."""
    if resp.empty or 'CNPJ' not in resp.columns:
        return pd.DataFrame(columns=['CNPJ', *COLUNAS_RESPOSTA])
    r = resp.copy()
    for c in COLUNAS_RESPOSTA:
        r[c] = fontes.texto(r[c]) if c in r.columns else None
    r['CNPJ'] = fontes.inteiro(r['CNPJ'])
    return r.dropna(subset=['CNPJ']).drop_duplicates('CNPJ', keep='first')[['CNPJ', *COLUNAS_RESPOSTA]]


def montar(fonte: pd.DataFrame, resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Geral"."""
    df = fonte.copy()
    for c in ('Cnpj', 'Telefone', 'Matricula'):
        df[c] = fontes.inteiro(df[c])
    for c in ('DataConstituicao', 'DataDigitacao', 'DataBase', 'DataAberturaConta', 'DataCredenciamento'):
        df[c] = fontes.data(df[c])
    for c in ('RazaoSocial', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador', 'Segmento', 'Status'):
        df[c] = fontes.texto(df[c])
    df = df[df['Status'].isin(STATUS_PENDENTES)]
    df = df.rename(columns=RENOMEAR)[COLUNAS]
    geral = df.merge(preparar_resposta(resp), on='CNPJ', how='left', validate='many_to_one')
    return geral.reset_index(drop=True)


def rodar(d: date = None, origem_resposta='onedrive', log=print):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Pendente_Cred.xlsx que o hub gravou na última execução, para comparar com o .xlsm)."""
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

    fonte = fontes.ler_pendentes(cfg['fonte'])
    geral = montar(fonte, resp)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    log(f'Geral: {len(fonte)} linhas na fonte -> {len(geral)} pendentes '
        f'({geral["Resposta Comercial"].notna().sum()} com resposta)')

    pasta_coord = pasta / 'por coordenador'
    pasta_coord.mkdir(exist_ok=True)
    for p in pasta_coord.glob('*.xlsx'):
        p.unlink()
    gerados = saida.separar_por_coordenador(geral, pasta_coord, LARGURAS)
    for nome, caminho in gerados.items():
        log(f'  {nome}')
    plano, sem_destino = respostas.plano_distribuicao(gerados, resp_onedrive)
    linhas = [f'{n}  ->  {dst}' for n, dst in plano] + [f'{n}  ->  SEM DESTINO (o hub apagaria)' for n in sem_destino]
    (pasta / 'plano_distribuicao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    log('Plano de distribuição (NADA foi copiado para o OneDrive):')
    for l in linhas:
        log('  ' + l)
    return {'pasta': pasta, 'geral': geral, 'gerados': gerados, 'plano': plano, 'sem_destino': sem_destino}
