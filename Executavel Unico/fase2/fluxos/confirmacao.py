"""Confirmação Cliente em pandas (substitui o Power Query "Confirmacao Contas Geral" + a macro do .xlsm).

Regra (igual ao PQ em produção em 26/10/2026):
1. Parcial2.xlsx, aba "Dados exportados".
2. Só Produto CONTA_CORRENTE_PJ com DataAberturaConta preenchida.
3. "Mês Analisado": só conta aberta no mês de hoje (DataAberturaConta no mesmo mês/ano da data de execução).
4. Só Confirmação Atendimento = "NÃO".
5. Renomeia e fica com 10 colunas (Matricula como texto, igual ao PQ).
6. Junta com a Resposta Comercial pelo CNPJ (resposta sem CNPJ repetido, fica a primeira),
   trazendo só "Resposta Comercial".
"""
from copy import copy
from datetime import date

import openpyxl
import pandas as pd

from ak_core import config, fontes, respostas, saida

CHAVE = 'confirmacao'
RENOMEAR = {'Cnpj': 'CNPJ', 'RazaoSocial': 'Razão Social', 'NomeExecutivoLegal': 'Consultor',
            'NomeSupervisor': 'Supervisor', 'NomeCoordenador': 'Coordenador',
            'ConfirmacaoAtendimento': 'Confirmação Atendimento', 'DataAberturaConta': 'Data Abertura Conta',
            'DataReferencia': 'Data Referencia'}
COLUNAS = ['CNPJ', 'Razão Social', 'Telefone', 'Matricula', 'Consultor', 'Supervisor', 'Coordenador',
           'Data Abertura Conta', 'Data Referencia', 'Confirmação Atendimento']
COLUNAS_RESPOSTA = ['Resposta Comercial']
# Larguras da aba Geral do .xlsm (a macro copia a aba, então as planilhas saem com elas)
LARGURAS = {'CNPJ': 13.1, 'Razão Social': 55.0, 'Telefone': 10.4, 'Matricula': 13.0, 'Consultor': 35.1,
            'Supervisor': 34.0, 'Coordenador': 29.1, 'Data Abertura Conta': 18.6, 'Data Referencia': 15.4,
            'Confirmação Atendimento': 23.7, 'Resposta Comercial': 18.7}


def ajustar_cabecalho(caminho):
    """A aba Geral deste .xlsm tem o cabeçalho em tamanho 10 e "Resposta Comercial" em azul, como as
    demais colunas (o padrão de ak_core.saida é 11 e resposta em vermelho)."""
    wb = openpyxl.load_workbook(caminho)
    ws = wb.active
    azul = copy(ws['A1'].fill)
    for cel in ws[1]:
        fonte = copy(cel.font)
        fonte.sz = 10
        cel.font = fonte
        cel.fill = copy(azul)
    wb.save(caminho)


def preparar_resposta(resp: pd.DataFrame) -> pd.DataFrame:
    """Query "Resposta Comercial": CNPJ inteiro, sem CNPJ repetido (fica o primeiro)."""
    if resp.empty or 'CNPJ' not in resp.columns:
        return pd.DataFrame(columns=['CNPJ', *COLUNAS_RESPOSTA])
    r = resp.copy()
    for c in COLUNAS_RESPOSTA:
        r[c] = fontes.texto(r[c]) if c in r.columns else None
    r['CNPJ'] = fontes.inteiro(r['CNPJ'])
    return r.dropna(subset=['CNPJ']).drop_duplicates('CNPJ', keep='first')[['CNPJ', *COLUNAS_RESPOSTA]]


def montar(parcial2: pd.DataFrame, resp: pd.DataFrame, hoje: date = None) -> pd.DataFrame:
    """Query "Confirmacao Contas Geral". hoje = DateTime.LocalNow() do PQ (define o mês analisado)."""
    hoje = hoje or date.today()
    df = parcial2.copy()
    for c in ('Cnpj', 'Telefone'):
        df[c] = fontes.inteiro(df[c])
    for c in ('DataAberturaConta', 'DataReferencia'):
        df[c] = fontes.data(df[c])
    for c in ('RazaoSocial', 'Matricula', 'NomeExecutivoLegal', 'NomeSupervisor', 'NomeCoordenador',
              'ConfirmacaoAtendimento', 'Produto'):
        df[c] = fontes.texto(df[c])
    df = df[(df['Produto'] == 'CONTA_CORRENTE_PJ') & df['DataAberturaConta'].notna()]
    inicio_mes = pd.Timestamp(hoje.year, hoje.month, 1)
    df = df[df['DataAberturaConta'].dt.to_period('M') == inicio_mes.to_period('M')]
    df = df.rename(columns=RENOMEAR)[COLUNAS]
    df = df.sort_values('CNPJ', kind='stable')
    df = df[df['Confirmação Atendimento'] == 'NÃO']
    geral = df.merge(preparar_resposta(resp), on='CNPJ', how='left', validate='many_to_one')
    return geral.reset_index(drop=True)


def rodar(d: date = None, origem_resposta='onedrive', log=print):
    """Roda o fluxo inteiro em MODO TESTE: grava tudo em fase2\\saida_teste e só mostra o plano de
    distribuição para o OneDrive (não copia nada para lá).
    origem_resposta: 'onedrive' (junta as respostas agora, como o hub) ou 'antiga' (usa o
    Resposta_Confirmacao.xlsx que o hub gravou na última execução, para comparar com o .xlsm)."""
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

    parcial2 = fontes.ler_parcial2(cfg['fonte_parcial2'])
    geral = montar(parcial2, resp, d)
    geral.to_excel(pasta / 'Geral.xlsx', index=False)
    log(f'Geral: {len(parcial2)} linhas na Parcial2 -> {len(geral)} contas abertas no mês sem confirmação '
        f'({geral["Resposta Comercial"].notna().sum()} com resposta)')

    pasta_coord = pasta / 'por coordenador'
    pasta_coord.mkdir(exist_ok=True)
    for p in pasta_coord.glob('*.xlsx'):
        p.unlink()
    gerados = saida.separar_por_coordenador(geral, pasta_coord, LARGURAS)
    for nome, caminho in gerados.items():
        ajustar_cabecalho(caminho)
        log(f'  {nome}')
    plano, sem_destino = respostas.plano_distribuicao(gerados, resp_onedrive)
    linhas = [f'{n}  ->  {dst}' for n, dst in plano] + [f'{n}  ->  SEM DESTINO (o hub apagaria)' for n in sem_destino]
    (pasta / 'plano_distribuicao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')
    log('Plano de distribuição (NADA foi copiado para o OneDrive):')
    for l in linhas:
        log('  ' + l)
    return {'pasta': pasta, 'geral': geral, 'gerados': gerados, 'plano': plano, 'sem_destino': sem_destino}
