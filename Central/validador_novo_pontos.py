"""Validador da base do dia (camada 1).

Confere Producao, FVE AK, FVE JGK e Usuarios antes de qualquer fluxo rodar.
Só LÊ os arquivos de entrada; grava apenas o laudo e o retrato do dia nesta pasta.

Uso:
    python validador.py                  valida a pasta Entrada\\ (Producao.xlsx, FVE AK.csv, FVE JGK.csv, Usuarios\\)
    python validador.py --pasta "<outra pasta>"

Saída: laudos\\AAAA-MM-DD_HHMMSS.json e .md, historico\\AAAA-MM-DD.json.
Código de saída: 0 = APROVADO (com ou sem alertas), 1 = REPROVADO.
"""
import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import holidays
import pandas as pd

AQUI = Path(__file__).resolve().parent
PASTA_LAUDOS = AQUI / 'laudos'
PASTA_HISTORICO = AQUI / 'historico'

# CNPJ CORBAN de cada empresa: identifica o FVE pelo conteúdo, não pelo nome.
CORBAN = {'AK': '03585423000109', 'JGK': '05576819000115'}

COLUNAS_PRODUCAO = [
    'Matricula', 'DataBase', 'DataDigitacao', 'Status', 'Produto', 'Substatus', 'Pontos',
    'OportunidadesDePontos', 'Cnpj', 'NomeSupervisor', 'NomeCoordenador', 'NomeExecutivoLegal',
    'DataAberturaConta', 'DataCredenciamento', 'StatusLink', 'Data_Processamento_Link',
    'ProdutoOfertado', 'PontuacaoDigitada',
]
COLUNAS_FVE = ['CPF PROMOTOR', 'DATA INDICACAO', 'DATA ULTIMA ATUALIZACAO', 'STATUS',
               'CNPJ EMPRESA', 'CNPJ CORBAN']
COLUNAS_USUARIOS = [
    'DataRef', 'Matricula', 'CPF', 'NomeUsuario', 'Cargo', 'Matricula_Supervisor',
    'Nome_Supervisor', 'Matricula_Coordenador', 'Nome_Coordenador', 'DataAdmissao',
    'DataDesligamento', 'Situacao', 'DiasTrabalhados', 'Email',
]
PRODUTOS = {'CONTA_CORRENTE_PJ', 'CONTA_CORRENTE_PJ_M2', 'CREDENCIAMENTO', 'CREDENCIAMENTO_M2'}
STATUS_PRODUCAO = {'VALIDADO', 'CANCELADO', 'DIGITADO', 'REPESCAGEM', 'ANALISE_CANCELAMENTO'}
STATUS_FVE = {'Conta Aberta', 'Negada', 'Em abertura - Web', 'Etapa Cliente',
              'Direcionada para a agencia', 'Aguardando Liberacao', 'Devolucao', 'Em Analise',
              'Aprovada', 'Rejeitada Nao Abrir - Web'}
MESES_FVE = 5  # o FVE precisa cobrir o mês corrente e os 5 anteriores (mai a out, em outubro)
# Exceção: o FVE JGK só existe a partir de 01/08/2026, então para ele basta começar em ago/2026.
INICIO_MIN_FVE = {'JGK': (2026, 8)}
# Colunas que a consulta do fluxo VBA Pendente Credenciamento lê do relatório do Portal AK.
COLUNAS_PEND_CRED = [
    'Cnpj', 'RazaoSocial', 'Telefone', 'Bairro', 'Matricula', 'NomeExecutivoLegal', 'NomeSupervisor',
    'NomeCoordenador', 'Regiao', 'Rede', 'DataConstituicao', 'DataDigitacao', 'DataBase',
    'DataAberturaConta', 'Canal_Abertura', 'DataCredenciamento', 'Segmento', 'Status',
]

FERIADOS = holidays.Brazil()


class Laudo:
    def __init__(self):
        self.checks = []

    def add(self, codigo, severidade, ok, mensagem):
        """severidade: ERRO bloqueia; ALERTA exige revisão; INFO só registra."""
        self.checks.append({'codigo': codigo, 'severidade': severidade, 'ok': bool(ok),
                            'mensagem': mensagem})
        return ok

    def status(self):
        falhas = [c for c in self.checks if not c['ok']]
        if any(c['severidade'] == 'ERRO' for c in falhas):
            return 'REPROVADO'
        if any(c['severidade'] == 'ALERTA' for c in falhas):
            return 'APROVADO COM ALERTAS'
        return 'APROVADO'


def dia_util_anterior(d):
    d -= timedelta(days=1)
    while d.weekday() >= 5 or d in FERIADOS:
        d -= timedelta(days=1)
    return d


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, 'rb') as f:
        for bloco in iter(lambda: f.read(1 << 20), b''):
            h.update(bloco)
    return h.hexdigest()


def info_arquivo(caminho):
    st = caminho.stat()
    return {'caminho': str(caminho), 'sha256': sha256(caminho), 'bytes': st.st_size,
            'modificado': datetime.fromtimestamp(st.st_mtime).isoformat(timespec='seconds')}


def mes_anterior(ano, mes, n=1):
    total = ano * 12 + (mes - 1) - n
    return total // 12, total % 12 + 1


def ultimo_retrato(ate):
    """Retrato aprovado mais recente até o dia informado, inclusive.

    Incluir o próprio dia pega a troca de um arquivo bom por um ruim na mesma manhã.
    Só retratos aprovados são gravados, então um laudo reprovado nunca vira referência.
    """
    if not PASTA_HISTORICO.exists():
        return None
    for arq in sorted(PASTA_HISTORICO.glob('*.json'), reverse=True):
        if arq.stem <= ate.isoformat():
            dados = json.loads(arq.read_text(encoding='utf-8'))
            if dados.get('status') != 'REPROVADO':
                return dados
    return None


# ---------------------------------------------------------------- Produção

def valida_producao(pasta, hoje, laudo, retrato):
    candidatos = [p for p in pasta.glob('*.xlsx')
                  if not p.name.startswith('~$') and ('roduc' in p.name.lower() or 'roduç' in p.name.lower())]
    if not laudo.add('P01', 'ERRO', len(candidatos) == 1,
                     f'Exatamente 1 arquivo de Produção na pasta (achados: {[p.name for p in candidatos]})'):
        return None
    caminho = candidatos[0]
    retrato['arquivos']['producao'] = info_arquivo(caminho)
    try:
        df = pd.read_excel(caminho, engine='calamine')
    except Exception as e:
        laudo.add('P02', 'ERRO', False, f'Produção não abriu: {e}')
        return None
    faltam = [c for c in COLUNAS_PRODUCAO if c not in df.columns]
    if not laudo.add('P02', 'ERRO', not faltam, f'Colunas obrigatórias da Produção (faltam: {faltam or "nenhuma"})'):
        return None

    db = df['DataBase']
    if not laudo.add('P03', 'ERRO', pd.api.types.is_datetime64_any_dtype(db) and db.notna().all(),
                     f'DataBase lida como data e sem vazios (tipo {db.dtype}, vazios {int(db.isna().sum())})'):
        return None
    max_db = db.max()
    laudo.add('P04', 'ERRO', max_db.date() <= hoje, f'Nenhuma DataBase no futuro (maior: {max_db:%d/%m/%Y %H:%M})')

    dig = pd.to_datetime(df['DataDigitacao'], errors='coerce')
    ref = dia_util_anterior(hoje)
    laudo.add('P05', 'ERRO', dig.max().date() >= ref,
              f'Produção atualizada: última digitação {dig.max():%d/%m/%Y %H:%M}, precisa ser de {ref:%d/%m/%Y} ou depois')

    meses = set(db.dt.to_period('M').astype(str))
    esperado = [f'{hoje.year}-{m:02d}' for m in range(1, hoje.month + 1)]
    faltando = [m for m in esperado if m not in meses]
    laudo.add('P06', 'ERRO', not faltando,
              f'Produção cobre o ano todo, jan até o mês atual (meses faltando: {faltando or "nenhum"})')
    laudo.add('P07', 'ERRO', not [m for m in meses if m > f'{hoje.year}-{hoje.month:02d}'],
              'Nenhum mês posterior ao atual')

    novos_prod = sorted(set(df['Produto'].dropna()) - PRODUTOS)
    laudo.add('P08', 'ERRO', not novos_prod, f'Produto só com os 4 valores esperados (novos: {novos_prod or "nenhum"})')
    novos_st = sorted(set(df['Status'].dropna()) - STATUS_PRODUCAO)
    laudo.add('P09', 'ALERTA', not novos_st, f'Status só com valores conhecidos (novos: {novos_st or "nenhum"})')

    mat = df['Matricula'].astype(str)
    com_ponto = int(mat.str.endswith('.0').sum())
    laudo.add('P10', 'ERRO', com_ponto == 0, f'Matrícula sem ".0" de número decimal ({com_ponto} linhas com ".0")')

    df['_mes'] = db.dt.to_period('M').astype(str)
    pontos = df.pivot_table(index='_mes', columns='Produto', values='Pontos', aggfunc='sum').fillna(0)
    pontos_mes_corrente(df, hoje, laudo, 'P11', 'Produção')
    retrato['producao'] = {
        'linhas': len(df),
        'max_database': max_db.isoformat(),
        'max_digitacao': dig.max().isoformat(),
        'linhas_por_mes': df['_mes'].value_counts().sort_index().to_dict(),
        'pontos_mes_produto': {m: {p: round(float(v), 2) for p, v in linha.items()}
                               for m, linha in pontos.iterrows()},
    }
    return df


# Em 29/10/2026 a Produção das 07:30 veio com o mês corrente sem pontos (13 em vez de ~14 mil):
# o Portal ainda não tinha calculado a pontuação. Os meses fechados vieram certos, então o H04 não pega.
# No meio de outubro a razão pontos/linha ficou entre 0,76 e 1,09 com setembro fechado em ~1,76 (43% ou mais).
MIN_LINHAS_PONTOS = 1000  # no começo do mês quase nada foi ativado ainda; só confere com volume
MIN_RAZAO_PONTOS = 0.10   # pontos/linha do mês corrente precisa ser ao menos 10% do mês anterior


def pontos_mes_corrente(df, hoje, laudo, codigo, nome, ref_df=None):
    """Reprova se o mês corrente veio sem pontuação. ref_df: de onde tirar o mês anterior (padrão: o próprio df)."""
    ref_df = df if ref_df is None else ref_df
    mes = f'{hoje.year}-{hoje.month:02d}'
    ano_a, mes_a = mes_anterior(hoje.year, hoje.month)
    anterior = f'{ano_a}-{mes_a:02d}'
    atual = df[df['_mes'] == mes]
    ant = ref_df[ref_df['_mes'] == anterior]
    if len(atual) < MIN_LINHAS_PONTOS or ant.empty:
        laudo.add(codigo, 'INFO', True, f'{nome}: pontos do mês corrente não conferidos ({len(atual)} linhas, '
                                        f'mínimo {MIN_LINHAS_PONTOS})')
        return
    razao = pd.to_numeric(atual['Pontos'], errors='coerce').sum() / len(atual)
    razao_ant = pd.to_numeric(ant['Pontos'], errors='coerce').sum() / len(ant)
    laudo.add(codigo, 'ERRO', razao >= razao_ant * MIN_RAZAO_PONTOS,
              f'{nome}: mês corrente com pontuação ({razao:.3f} ponto/linha em {len(atual)} linhas; '
              f'mês anterior {razao_ant:.3f}; mínimo {razao_ant * MIN_RAZAO_PONTOS:.3f})')


# ---------------------------------------------------------------- Parcial2 (fluxos VBA)

def valida_parcial2(pasta, hoje, laudo, retrato, prod):
    """Parcial2: a Produção dos últimos ~60 dias por DataDigitacao, exportada do Portal AK.
    Opcional: se não vier, os fluxos VBA continuam com o Parcial2 que já têm."""
    achados = [p for p in pasta.glob('*.xlsx') if 'parcial2' in p.name.lower() and not p.name.startswith('~$')]
    if not achados:
        laudo.add('Q00', 'INFO', True, 'Parcial2 não veio na Entrada: os fluxos VBA continuam com o arquivo que já têm')
        return
    if not laudo.add('Q01', 'ERRO', len(achados) == 1, f'Exatamente 1 Parcial2 (achados: {[p.name for p in achados]})'):
        return
    caminho = achados[0]
    retrato['arquivos']['parcial2'] = info_arquivo(caminho)
    try:
        abas = pd.ExcelFile(caminho, engine='calamine').sheet_names
    except Exception as e:
        laudo.add('Q02', 'ERRO', False, f'Parcial2 não abriu: {e}')
        return
    # As consultas do Power Query leem a aba por nome.
    if not laudo.add('Q02', 'ERRO', 'Dados exportados' in abas, f'Parcial2 tem a aba "Dados exportados" (abas: {abas})'):
        return
    df = pd.read_excel(caminho, sheet_name='Dados exportados', engine='calamine')
    faltam = [c for c in COLUNAS_PRODUCAO if c not in df.columns]
    if not laudo.add('Q03', 'ERRO', not faltam, f'Parcial2 com as colunas da Produção (faltam: {faltam or "nenhuma"})'):
        return
    dig = pd.to_datetime(df['DataDigitacao'], errors='coerce')
    ref = dia_util_anterior(hoje)
    laudo.add('Q04', 'ERRO', dig.max().date() >= ref,
              f'Parcial2 atualizado: última digitação {dig.max():%d/%m/%Y %H:%M}, precisa ser de {ref:%d/%m/%Y} ou depois')
    laudo.add('Q05', 'ERRO', (hoje - dig.min().date()).days >= 55,
              f'Parcial2 cobre cerca de 60 dias: começa em {dig.min():%d/%m/%Y}')
    if prod is not None:
        # O Parcial2 é um recorte da Produção: no mesmo período, o número de linhas tem que bater.
        pdig = pd.to_datetime(prod['DataDigitacao'], errors='coerce')
        fim = min(dig.max(), pdig.max())
        n_par = int(((dig >= dig.min()) & (dig <= fim)).sum())
        n_pro = int(((pdig >= dig.min()) & (pdig <= fim)).sum())
        laudo.add('X03', 'ERRO', abs(n_par - n_pro) <= max(20, n_pro * 0.01),
                  f'Parcial2 bate com a Produção no mesmo período: {n_par} linhas no Parcial2, {n_pro} na Produção')
        # O Parcial2 sai do mesmo cálculo do Portal: se a Produção veio sem pontos, ele também.
        # O mês anterior vem da Produção, porque no Parcial2 ele está cortado pelos 60 dias.
        df['_mes'] = pd.to_datetime(df['DataBase'], errors='coerce').dt.to_period('M').astype(str)
        pontos_mes_corrente(df, hoje, laudo, 'Q06', 'Parcial2', ref_df=prod)
    retrato['parcial2'] = {'linhas': len(df), 'min_digitacao': dig.min().isoformat(), 'max_digitacao': dig.max().isoformat()}


# ---------------------------------------------------------------- Contas Pendentes de Credenciamento (fluxo VBA)

def valida_pend_cred(pasta, hoje, laudo, retrato, prod):
    """Relatório do Portal AK com as contas abertas que ainda não credenciaram.
    Opcional: se não vier, o fluxo Pendente Credenciamento continua com o arquivo que já tem."""
    achados = [p for p in pasta.glob('*.xlsx') if 'pendentes' in p.name.lower() and 'credenciamento' in p.name.lower()
               and not p.name.startswith('~$')]
    if not achados:
        laudo.add('C00', 'INFO', True, 'Contas Pendentes de Credenciamento não veio na Entrada: o fluxo continua com o arquivo que já tem')
        return
    if not laudo.add('C01', 'ERRO', len(achados) == 1,
                     f'Exatamente 1 Contas Pendentes de Credenciamento (achados: {[p.name for p in achados]})'):
        return
    caminho = achados[0]
    retrato['arquivos']['pend_cred'] = info_arquivo(caminho)
    try:
        abas = pd.ExcelFile(caminho, engine='calamine').sheet_names
    except Exception as e:
        laudo.add('C02', 'ERRO', False, f'Contas Pendentes de Credenciamento não abriu: {e}')
        return
    if not laudo.add('C02', 'ERRO', 'Dados exportados' in abas,
                     f'Pendentes de Credenciamento tem a aba "Dados exportados" (abas: {abas})'):
        return
    df = pd.read_excel(caminho, sheet_name='Dados exportados', engine='calamine')
    faltam = [c for c in COLUNAS_PEND_CRED if c not in df.columns]
    if not laudo.add('C03', 'ERRO', not faltam, f'Pendentes de Credenciamento com as colunas que a consulta lê (faltam: {faltam or "nenhuma"})'):
        return
    if not laudo.add('C04', 'ERRO', len(df) > 0, f'Pendentes de Credenciamento tem linhas ({len(df)})'):
        return

    abertura = pd.to_datetime(df['DataAberturaConta'], errors='coerce')
    base = pd.to_datetime(df['DataBase'], errors='coerce')
    # O relatório só tem contas já abertas, que aparecem dias depois da digitação. A referência de
    # atualização é a última abertura de conta da Produção do dia, não a data do arquivo.
    if prod is not None:
        ref = pd.to_datetime(prod['DataAberturaConta'], errors='coerce').max().date()
        laudo.add('C05', 'ERRO', abertura.max().date() >= ref - timedelta(days=1),
                  f'Pendentes de Credenciamento atualizado: última abertura {abertura.max():%d/%m/%Y}, '
                  f'a Produção de hoje vai até {ref:%d/%m/%Y}')
    a, m = mes_anterior(hoje.year, hoje.month)
    laudo.add('C06', 'ERRO', base.min().date() <= date(a, m, 1),
              f'Pendentes de Credenciamento cobre desde o mês anterior: DataBase começa em {base.min():%d/%m/%Y}, '
              f'precisa começar até 01/{m:02d}/{a}')
    novos = sorted(set(df['Status'].dropna()) - {'DIGITADO', 'REPESCAGEM', 'VALIDADO'})
    # O Portal exporta o relatório com o status da conta e não deixa filtrar: VALIDADO vem junto e é normal
    # (o fluxo Pendente Credenciamento mantém só DIGITADO e REPESCAGEM). Confirmado pelo Mateus em 23/10/2026.
    # CANCELADO (ou status desconhecido) indica outro relatório salvo com este nome.
    laudo.add('C07', 'ERRO', not novos, f'Pendentes de Credenciamento só com status DIGITADO, REPESCAGEM ou VALIDADO (outros: {novos or "nenhum"})')

    if prod is not None:
        cnpj = df['Cnpj'].astype(str).str.replace(r'\.0$', '', regex=True)
        contas = set(prod.loc[prod['Produto'] == 'CONTA_CORRENTE_PJ', 'Cnpj'].astype(str).str.replace(r'\.0$', '', regex=True))
        sem = int((~cnpj.isin(contas)).sum())
        laudo.add('X04', 'ERRO', sem <= max(5, len(df) * 0.02),
                  f'CNPJs do Pendentes de Credenciamento existem como conta na Produção: {sem} de {len(df)} não encontrados')
        credenciados = set(prod.loc[prod['Produto'] == 'CREDENCIAMENTO', 'Cnpj'].astype(str).str.replace(r'\.0$', '', regex=True))
        ja = int(cnpj.isin(credenciados).sum())
        texto = (f'Pendentes de Credenciamento recente: {ja} de {len(df)} CNPJs já têm credenciamento na Produção '
                 '(muitos indicam relatório antigo ou outro relatório)')
        if ja > len(df) * 0.20:
            laudo.add('X05', 'ERRO', False, texto)
        else:
            laudo.add('X05', 'ALERTA', ja <= max(10, len(df) * 0.05), texto)
    retrato['pend_cred'] = {'linhas': len(df), 'max_abertura': abertura.max().date().isoformat()}


# ---------------------------------------------------------------- FVE

def le_fve(caminho, tag, laudo):
    try:
        caminho.read_bytes().decode('utf-8')
    except UnicodeDecodeError:
        laudo.add(f'F02-{tag}', 'ERRO', False, f'FVE {tag} não está em UTF-8')
        return None
    df = pd.read_csv(caminho, sep=';', dtype=str, encoding='utf-8')
    faltam = [c for c in COLUNAS_FVE if c not in df.columns]
    if not laudo.add(f'F02-{tag}', 'ERRO', not faltam,
                     f'FVE {tag}: UTF-8, separado por ";" e com as colunas obrigatórias (faltam: {faltam or "nenhuma"})'):
        return None
    return df


def valida_fve(pasta, hoje, laudo, retrato):
    fves = {}
    for tag in ('AK', 'JGK'):
        achados = [p for p in pasta.glob('*.csv') if 'fve' in p.name.lower() and tag.lower() in p.name.lower()
                   and not p.name.startswith('~$')]
        if not laudo.add(f'F01-{tag}', 'ERRO', len(achados) == 1,
                         f'Exatamente 1 arquivo FVE {tag} (achados: {[p.name for p in achados]})'):
            continue
        caminho = achados[0]
        retrato['arquivos'][f'fve_{tag.lower()}'] = info_arquivo(caminho)
        df = le_fve(caminho, tag, laudo)
        if df is None:
            continue

        corban = set(df['CNPJ CORBAN'].dropna().str.zfill(14))
        laudo.add(f'F03-{tag}', 'ERRO', corban == {CORBAN[tag]},
                  f'O conteúdo é mesmo do {tag}: CNPJ CORBAN esperado {CORBAN[tag]}, encontrado {sorted(corban)}')

        di = pd.to_datetime(df['DATA INDICACAO'], format='%d-%m-%Y', errors='coerce')
        du = pd.to_datetime(df['DATA ULTIMA ATUALIZACAO'], format='%d-%m-%Y', errors='coerce')
        invalidas = int(di.isna().sum() + du.isna().sum())
        if not laudo.add(f'F04-{tag}', 'ERRO', invalidas == 0,
                         f'FVE {tag}: todas as datas no formato dd-mm-aaaa ({invalidas} datas fora do formato)'):
            continue

        ref = dia_util_anterior(hoje)
        atraso = (ref - di.max().date()).days
        sev = 'ALERTA' if tag == 'JGK' and atraso <= 3 else 'ERRO'  # JGK tem pouco volume, pode pular um dia
        laudo.add(f'F05-{tag}', sev, di.max().date() >= ref,
                  f'FVE {tag} atualizado: última indicação {di.max():%d/%m/%Y}, precisa ser de {ref:%d/%m/%Y} ou depois')
        laudo.add(f'F06-{tag}', 'ERRO', di.max().date() <= hoje, f'FVE {tag}: nenhuma indicação no futuro')

        ano_min, mes_min = mes_anterior(hoje.year, hoje.month, MESES_FVE)
        if tag in INICIO_MIN_FVE:
            ano_min, mes_min = INICIO_MIN_FVE[tag]
            desc = f'FVE {tag} cobre desde {mes_min:02d}/{ano_min}'
        else:
            desc = f'FVE {tag} cobre {MESES_FVE} meses antes do atual'
        laudo.add(f'F07-{tag}', 'ERRO', (di.min().year, di.min().month) <= (ano_min, mes_min),
                  f'{desc}: começa em {di.min():%d/%m/%Y}, precisa começar até {mes_min:02d}/{ano_min}')

        novos = sorted(set(df['STATUS'].dropna()) - STATUS_FVE)
        laudo.add(f'F08-{tag}', 'ALERTA', not novos, f'FVE {tag}: STATUS só com valores conhecidos (novos: {novos or "nenhum"})')

        retrato[f'fve_{tag.lower()}'] = {
            'linhas': len(df),
            'max_indicacao': di.max().date().isoformat(),
            'linhas_por_mes': di.dt.to_period('M').astype(str).value_counts().sort_index().to_dict(),
        }
        fves[tag] = df.assign(_di=di)

    a, j =retrato['arquivos'].get('fve_ak'), retrato['arquivos'].get('fve_jgk')
    if a and j:
        laudo.add('F09', 'ERRO', a['sha256'] != j['sha256'], 'FVE AK e FVE JGK são arquivos diferentes')
    return fves


# ---------------------------------------------------------------- Usuários

def valida_usuarios(pasta, hoje, laudo, retrato):
    subpastas = [p for p in pasta.iterdir() if p.is_dir() and p.name.lower() == 'usuarios']
    if not laudo.add('U01', 'ERRO', len(subpastas) == 1, 'Existe exatamente 1 subpasta Usuarios'):
        return None
    sub = subpastas[0]
    travas = [p.name for p in sub.glob('~$*')]
    laudo.add('U02', 'ERRO', not travas,
              f'Nenhuma planilha de Usuários aberta no Excel (arquivos de trava: {travas or "nenhum"})')
    arquivos = sorted(p for p in sub.glob('*.xlsx') if not p.name.startswith('~$'))
    if not laudo.add('U03', 'ERRO', bool(arquivos), f'Pasta Usuarios tem planilhas ({len(arquivos)})'):
        return None

    snaps, refs = {}, {}
    for p in arquivos:
        df = pd.read_excel(p, engine='calamine')
        faltam = [c for c in COLUNAS_USUARIOS if c not in df.columns]
        laudo.add(f'U04-{p.stem}', 'ERRO', not faltam, f'{p.name}: colunas obrigatórias (faltam: {faltam or "nenhuma"})')
        if 'DataRef' not in df.columns:
            continue
        valores = pd.to_datetime(df['DataRef'], errors='coerce').dropna().unique()
        if laudo.add(f'U05-{p.stem}', 'ERRO', len(valores) == 1,
                     f'{p.name}: um único valor de DataRef ({len(valores)} encontrados)'):
            dr = pd.Timestamp(valores[0]).date()
            laudo.add(f'U06-{p.stem}', 'ERRO', dr.day == 1, f'{p.name}: DataRef no dia 1 ({dr:%d/%m/%Y})')
            refs[p.name] = dr
            snaps[dr] = df
            retrato['arquivos'][f'usuarios/{p.name}'] = info_arquivo(p)

    repetidas = len(refs) != len(set(refs.values()))
    laudo.add('U07', 'ERRO', not repetidas, 'Nenhuma DataRef repetida entre os arquivos de Usuários')
    if not snaps:
        return None

    atual_ref = max(snaps)
    inicio_mes = date(hoje.year, hoje.month, 1)
    laudo.add('U08', 'ERRO', atual_ref == inicio_mes,
              f'Usuários atual é do mês corrente: DataRef {atual_ref:%d/%m/%Y}, esperado {inicio_mes:%d/%m/%Y}')
    a, m = mes_anterior(hoje.year, hoje.month)
    laudo.add('U09', 'ERRO', date(a, m, 1) in snaps,
              f'Existe o Usuários do mês anterior com DataRef {date(a, m, 1):%d/%m/%Y} (a Diária exige)')

    atual = snaps[atual_ref]
    mat = atual['Matricula'].astype(str)
    laudo.add('U10', 'ERRO', not mat.duplicated().any(),
              f'Usuários atual sem matrícula repetida ({int(mat.duplicated().sum())} repetidas)')
    laudo.add('U11', 'ERRO', not mat.str.endswith('.0').any(), 'Usuários atual: matrícula sem ".0"')
    sit = atual['Situacao'].dropna().astype(str).str.upper()
    retrato['usuarios'] = {
        'data_ref_atual': atual_ref.isoformat(),
        'pessoas_atual': len(atual),
        'consultores_atual': int((atual['Cargo'] == 'CONSULTOR').sum()),
        'situacoes': sit.value_counts().to_dict(),
        'arquivos': {k: v.isoformat() for k, v in refs.items()},
    }
    return snaps


# ---------------------------------------------------------------- Cruzamentos

def valida_cruzamentos(prod, fves, snaps, hoje, laudo):
    if prod is None or not snaps:
        return
    todas_mat = set().union(*(set(df['Matricula'].astype(str)) for df in snaps.values()))
    mes = prod['DataBase'].dt.to_period('M') == pd.Period(hoje, 'M')
    mats = set(prod.loc[mes, 'Matricula'].astype(str))
    fora = sorted(mats - todas_mat)
    pct = len(fora) / max(len(mats), 1)
    laudo.add('X01', 'ALERTA', pct <= 0.02,
              f'Matrículas da Produção do mês encontradas em Usuários: {len(fora)} de {len(mats)} sem cadastro '
              f'({pct:.1%}){": " + ", ".join(fora[:10]) if fora else ""}')

    cpfs = set().union(*(set(df['CPF'].astype(str).str.replace(r'\.0$', '', regex=True).str.zfill(11))
                         for df in snaps.values()))
    for tag, df in fves.items():
        doms = df.loc[df['_di'].dt.to_period('M') == pd.Period(hoje, 'M'), 'CPF PROMOTOR'].dropna()
        doms = set(doms.str.replace(r'\.0$', '', regex=True).str.zfill(11))
        sem = len(doms - cpfs)
        pct = sem / max(len(doms), 1)
        laudo.add(f'X02-{tag}', 'ALERTA', pct <= 0.05,
                  f'CPFs de promotor do FVE {tag} no mês encontrados em Usuários: {sem} de {len(doms)} sem cadastro ({pct:.1%})')


# ---------------------------------------------------------------- Comparação com o dia anterior

def valida_historico(retrato, anterior, hoje, laudo):
    if anterior is None:
        laudo.add('H00', 'INFO', True, 'Sem retrato aprovado anterior: primeira validação, nada a comparar')
        return
    laudo.add('H00', 'INFO', True, f'Comparando com o retrato aprovado de {anterior["data"]}')
    arq_hoje, arq_ant = retrato['arquivos'], anterior['arquivos']
    outro_dia = anterior['data'] < hoje.isoformat()  # no mesmo dia, rodar de novo com o mesmo arquivo é normal
    for chave, sev in (('producao', 'ERRO'), ('fve_ak', 'ERRO'), ('fve_jgk', 'ALERTA'),
                      ('parcial2', 'ALERTA'), ('pend_cred', 'ALERTA')):
        if outro_dia and chave in arq_hoje and chave in arq_ant:
            laudo.add(f'H01-{chave}', sev, arq_hoje[chave]['sha256'] != arq_ant[chave]['sha256'],
                      f'{chave}: arquivo novo em relação ao de {anterior["data"]} (se for idêntico, a base de ontem foi reenviada)')

    p, pa = retrato.get('producao'), anterior.get('producao')
    if p and pa:
        laudo.add('H02', 'ERRO', p['max_digitacao'] >= pa['max_digitacao'],
                  f'Produção não voltou no tempo: última digitação {p["max_digitacao"]} (antes: {pa["max_digitacao"]})')
        mes_atual = f'{hoje.year}-{hoje.month:02d}'
        if anterior['data'][:7] == hoje.isoformat()[:7]:
            n, na = p['linhas_por_mes'].get(mes_atual, 0), pa['linhas_por_mes'].get(mes_atual, 0)
            laudo.add('H03', 'ERRO', n >= na * 0.95,
                      f'Linhas do mês atual na Produção não caíram mais de 5%: {n} hoje, {na} antes')
        a, m = mes_anterior(hoje.year, hoje.month)
        limite = f'{a}-{m:02d}'
        mudancas = []
        for mes, prods in p['pontos_mes_produto'].items():
            if mes >= limite or mes not in pa['pontos_mes_produto']:
                continue
            for prod, v in prods.items():
                va = pa['pontos_mes_produto'][mes].get(prod, 0)
                if abs(v - va) > max(1.0, abs(va) * 0.01):
                    mudancas.append(f'{mes} {prod}: {va:g} → {v:g}')
        laudo.add('H04', 'ALERTA', not mudancas,
                  f'Pontos de meses fechados estáveis (variação acima de 1%: {"; ".join(mudancas[:8]) or "nenhuma"})')

    for tag in ('ak', 'jgk'):
        f, fa = retrato.get(f'fve_{tag}'), anterior.get(f'fve_{tag}')
        if f and fa:
            comuns = [m for m in f['linhas_por_mes'] if m in fa['linhas_por_mes']]
            n = sum(f['linhas_por_mes'][m] for m in comuns)
            na = sum(fa['linhas_por_mes'][m] for m in comuns)
            laudo.add(f'H05-{tag}', 'ERRO', n >= na * 0.98,
                      f'FVE {tag.upper()}: linhas nos meses em comum não caíram mais de 2%: {n} hoje, {na} antes')

    u, ua = retrato.get('usuarios'), anterior.get('usuarios')
    if u and ua and ua['consultores_atual']:
        var = (u['consultores_atual'] - ua['consultores_atual']) / ua['consultores_atual']
        laudo.add('H06', 'ALERTA', abs(var) <= 0.10,
                  f'Consultores no Usuários atual: {u["consultores_atual"]} hoje, {ua["consultores_atual"]} antes ({var:+.1%})')


# ---------------------------------------------------------------- Saída

def escreve_md(laudo_dict):
    linhas = [f'# Laudo da base do dia: {laudo_dict["status"]}', '',
              f'Gerado em {laudo_dict["gerado_em"]} · pasta `{laudo_dict["pasta"]}`', '']
    falhas = [c for c in laudo_dict['checks'] if not c['ok']]
    if falhas:
        linhas += ['## Problemas', '']
        linhas += [f'- **{c["severidade"]} {c["codigo"]}**: {c["mensagem"]}' for c in falhas]
        linhas.append('')
    linhas += ['## Todas as verificações', '', '| Código | Severidade | Resultado | Verificação |', '| --- | --- | --- | --- |']
    linhas += [f'| {c["codigo"]} | {c["severidade"]} | {"ok" if c["ok"] else "FALHOU"} | {c["mensagem"]} |'
               for c in laudo_dict['checks']]
    linhas += ['', '## Arquivos validados (assinatura SHA-256)', '']
    linhas += [f'- `{k}`: {v["sha256"][:16]}…, {v["bytes"]:,} bytes, modificado {v["modificado"]}'
               for k, v in laudo_dict['arquivos'].items()]
    return '\n'.join(linhas) + '\n'


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')  # o console do Windows não imprime todo caractere
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pasta', default=str(AQUI / 'Entrada'), help='Pasta com a base do dia (padrão: Entrada\\)')
    ap.add_argument('--hoje', help='Data de referência AAAA-MM-DD (padrão: hoje)')
    ap.add_argument('--saida', help='Pasta para laudos e histórico (padrão: a pasta deste script). Use em testes.')
    args = ap.parse_args()

    global PASTA_LAUDOS, PASTA_HISTORICO
    if args.saida:
        PASTA_LAUDOS = Path(args.saida) / 'laudos'
        PASTA_HISTORICO = Path(args.saida) / 'historico'

    pasta = Path(args.pasta)
    hoje = date.fromisoformat(args.hoje) if args.hoje else date.today()
    laudo = Laudo()
    retrato = {'data': hoje.isoformat(), 'arquivos': {}}

    prod = valida_producao(pasta, hoje, laudo, retrato)
    valida_parcial2(pasta, hoje, laudo, retrato, prod)
    valida_pend_cred(pasta, hoje, laudo, retrato, prod)
    fves = valida_fve(pasta, hoje, laudo, retrato)
    snaps = valida_usuarios(pasta, hoje, laudo, retrato)
    valida_cruzamentos(prod, fves, snaps, hoje, laudo)
    valida_historico(retrato, ultimo_retrato(hoje), hoje, laudo)

    status = laudo.status()
    agora = datetime.now()
    resultado = {'status': status, 'gerado_em': agora.isoformat(timespec='seconds'), 'data_referencia': hoje.isoformat(),
                 'pasta': str(pasta), 'arquivos': retrato['arquivos'], 'checks': laudo.checks}

    PASTA_LAUDOS.mkdir(exist_ok=True)
    PASTA_HISTORICO.mkdir(exist_ok=True)
    base = PASTA_LAUDOS / f'{agora:%Y-%m-%d_%H%M%S}'
    base.with_suffix('.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    base.with_suffix('.md').write_text(escreve_md(resultado), encoding='utf-8')
    if status != 'REPROVADO':
        retrato['status'] = status
        (PASTA_HISTORICO / f'{hoje.isoformat()}.json').write_text(
            json.dumps(retrato, ensure_ascii=False, indent=2, default=str), encoding='utf-8')

    falhas = [c for c in laudo.checks if not c['ok']]
    print(f'{status}: {len(laudo.checks)} verificações, {len(falhas)} com problema')
    for c in falhas:
        print(f'  [{c["severidade"]}] {c["codigo"]}: {c["mensagem"]}')
    print(f'Laudo: {base.with_suffix(".md")}')
    return 1 if status == 'REPROVADO' else 0


if __name__ == '__main__':
    sys.exit(main())
