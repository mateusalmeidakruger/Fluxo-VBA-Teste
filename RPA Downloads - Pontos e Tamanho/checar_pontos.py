r"""Confere se o Portal AK terminou de calcular os pontos do mês corrente na Produção da Entrada.

Por que existe: o Portal calcula os pontos aos poucos. Já pegamos o mês corrente incompleto várias vezes
(29/10 pontos zerados às 07:30; 11/11 DIGITADO zerado às 08:09 e certo às 09:16; 12-13/11
CREDENCIAMENTO_M2 com 1/3 das linhas aptas sem ponto). O auditor segurava e o Fluxo Supervisores atrasava.

Conferências (só no mês corrente, por DataBase):
  - CREDENCIAMENTO_M2: das linhas aptas (Get_Ativa_M2 e Get_Movi_M2 = SIM), quantas estão com 0 ponto.
    Em mês fechado fica entre 2% e 4%; acima de max_aptas_sem_ponto_m2 (10%) = incompleto.
  - CONTA_CORRENTE_PJ_M2: o mesmo, com Conta_Ativa_M2 e Conta_Movi_M2.
  - DIGITADO zerado: CONTA_CORRENTE_PJ ou CREDENCIAMENTO com status DIGITADO e soma de pontos 0.
  Cada uma só vale com linhas suficientes (min_aptas_para_conferir / min_digitado_para_conferir),
  para não acusar falso problema no começo do mês.

Uso:
    python checar_pontos.py                    confere uma vez (código 0 = completo, 2 = incompleto)
    python checar_pontos.py --esperar          enquanto incompleto, espera intervalo_min, roda
                                               rpa.py portal_ak e confere de novo, até o limite (10:30);
                                               no limite segue assim mesmo e avisa por e-mail (decisão do
                                               Mateus em 13/11/2026: a fila não para por causa disso)
    ... --arquivo X.xlsx                       confere outra Produção (testes)
    ... --agora HH:MM                          finge que agora é HH:MM (testes da espera)
    ... --sem-baixar                           no --esperar, não roda o rpa.py nem dorme (testes)

Grava o resultado em logs\pontos_<data>.json; o pos_download.py lê esse arquivo para avisar o auditor.
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
CFG = json.loads((AQUI / 'config.json').read_text(encoding='utf-8'))
REGRAS = CFG['checar_pontos']
PRODUCAO = Path(CFG['pasta_entrada']) / CFG['portal_ak']['arquivos']['producao']
LOGS = AQUI / 'logs'
COLUNAS = ['DataBase', 'Produto', 'Status', 'Pontos', 'Get_Ativa_M2', 'Get_Movi_M2', 'Conta_Ativa_M2', 'Conta_Movi_M2']
M2 = {'CREDENCIAMENTO_M2': ('Get_Ativa_M2', 'Get_Movi_M2'),
      'CONTA_CORRENTE_PJ_M2': ('Conta_Ativa_M2', 'Conta_Movi_M2')}


def log(msg):
    linha = f'{datetime.now():%H:%M:%S} {msg}'
    print(linha, flush=True)


def ler_producao(arquivo):
    df = pd.read_excel(arquivo, engine='calamine', usecols=COLUNAS)  # openpyxl quebra no stylesheet do Portal
    df['DataBase'] = pd.to_datetime(df['DataBase'], errors='coerce', dayfirst=True)
    df['Pontos'] = pd.to_numeric(df['Pontos'], errors='coerce').fillna(0)
    return df


def avaliar(df, hoje):
    """Devolve (problemas, medidas) do mês corrente de hoje. problemas vazio = pontos completos."""
    mes = df[(df['DataBase'].dt.year == hoje.year) & (df['DataBase'].dt.month == hoje.month)]
    sim = lambda col: mes[col].astype(str).str.strip().str.upper() == 'SIM'
    problemas, medidas = [], {}
    for produto, (ativa, movi) in M2.items():
        aptas = mes[(mes['Produto'] == produto) & sim(ativa) & sim(movi)]
        sem = int((aptas['Pontos'] == 0).sum())
        taxa = sem / len(aptas) if len(aptas) else 0.0
        medidas[produto] = {'aptas': len(aptas), 'sem_ponto': sem, 'taxa_sem_ponto': round(taxa, 4)}
        if len(aptas) >= REGRAS['min_aptas_para_conferir'] and taxa > REGRAS['max_aptas_sem_ponto_m2']:
            problemas.append(f'{produto}: {sem} de {len(aptas)} linhas aptas sem ponto ({taxa:.0%}, '
                             f'máximo {REGRAS["max_aptas_sem_ponto_m2"]:.0%})')
    for produto in ('CONTA_CORRENTE_PJ', 'CREDENCIAMENTO'):
        dig = mes[(mes['Produto'] == produto) & (mes['Status'].astype(str).str.upper() == 'DIGITADO')]
        pontos = float(dig['Pontos'].sum())
        medidas[f'{produto}_DIGITADO'] = {'linhas': len(dig), 'pontos': pontos}
        if len(dig) >= REGRAS['min_digitado_para_conferir'] and pontos == 0:
            problemas.append(f'{produto} DIGITADO: {len(dig)} linhas e 0 pontos')
    return problemas, medidas


def conferir(arquivo, hoje):
    problemas, medidas = avaliar(ler_producao(arquivo), hoje)
    for nome, m in medidas.items():
        log(f'  {nome}: {m}')
    log('Pontos do mês: ' + ('COMPLETOS' if not problemas else 'INCOMPLETOS -> ' + ' | '.join(problemas)))
    return problemas, medidas


def gravar(hoje, status, problemas, medidas, tentativas):
    LOGS.mkdir(exist_ok=True)
    reg = {'data': hoje.isoformat(), 'conferido_em': datetime.now().isoformat(timespec='seconds'),
           'status': status, 'tentativas': tentativas, 'problemas': problemas, 'medidas': medidas}
    (LOGS / f'pontos_{hoje.isoformat()}.json').write_text(json.dumps(reg, ensure_ascii=False, indent=2),
                                                          encoding='utf-8')


def avisa_seguiu(hoje, problemas, tentativas):
    """E-mail para o Mateus pelo mesmo caminho do pos_download (não interrompe se falhar)."""
    from pos_download import avisa
    avisa('[RPA AK] Pontos do mês incompletos: a fila seguiu assim mesmo',
          f'Às {REGRAS["limite"]} de {hoje:%d/%m/%Y} o Portal AK ainda não tinha terminado de calcular os pontos '
          f'do mês, depois de {tentativas} conferência(s):\n\n' + '\n'.join(f'- {p}' for p in problemas) +
          '\n\nA fila seguiu com a última Produção baixada (validador, auditor, distribuição, Supervisores e VBA). '
          'Os boletins de hoje saem com esses pontos a menos.')


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--esperar', action='store_true')
    ap.add_argument('--arquivo', default=str(PRODUCAO))
    ap.add_argument('--agora', help='HH:MM (testes)')
    ap.add_argument('--sem-baixar', action='store_true')
    args = ap.parse_args()

    hoje = date.today()
    inicio_real = datetime.now()
    agora_falso = datetime.combine(hoje, datetime.strptime(args.agora, '%H:%M').time()) if args.agora else None
    agora = lambda: agora_falso + (datetime.now() - inicio_real) if agora_falso else datetime.now()
    h, m = map(int, REGRAS['limite'].split(':'))
    limite = datetime.combine(hoje, datetime.min.time()).replace(hour=h, minute=m)
    intervalo = timedelta(minutes=REGRAS['intervalo_min'])
    gravar_resultado = not args.sem_baixar and args.arquivo == str(PRODUCAO)

    tentativa = 1
    log(f'Conferência {tentativa} dos pontos do mês em {args.arquivo}')
    problemas, medidas = conferir(args.arquivo, hoje)
    while problemas and args.esperar:
        if agora() + intervalo > limite:
            log(f'Limite de {REGRAS["limite"]} atingido com pontos incompletos: a fila segue assim mesmo (e-mail de aviso)')
            if gravar_resultado:
                gravar(hoje, 'INCOMPLETO_ACEITO', problemas, medidas, tentativa)
                avisa_seguiu(hoje, problemas, tentativa)
            return 0
        if args.sem_baixar:
            log(f'TESTE: aqui esperaria {REGRAS["intervalo_min"]} min e rodaria rpa.py portal_ak')
            agora_falso = (agora_falso or datetime.now()) + intervalo
            inicio_real = datetime.now()
        else:
            log(f'Esperando {REGRAS["intervalo_min"]} min para baixar o Portal AK de novo')
            time.sleep(intervalo.total_seconds())
            codigo = subprocess.run([sys.executable, '-B', str(AQUI / 'rpa.py'), 'portal_ak'], cwd=AQUI).returncode
            log(f'rpa.py portal_ak terminou: {codigo}')  # se falhou, a Entrada ficou com a Produção anterior
        tentativa += 1
        log(f'Conferência {tentativa} dos pontos do mês')
        problemas, medidas = conferir(args.arquivo, hoje)

    if gravar_resultado:
        gravar(hoje, 'COMPLETO' if not problemas else 'INCOMPLETO', problemas, medidas, tentativa)
    return 0 if not problemas or args.esperar else 2


if __name__ == '__main__':
    sys.exit(main())
