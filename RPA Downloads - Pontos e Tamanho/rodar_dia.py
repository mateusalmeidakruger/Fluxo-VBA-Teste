"""Sequência do dia em fila única:
rpa.py santander -> buscar_jgk.py -> espera até 08:05 -> rpa.py portal_ak -> checar_pontos.py --esperar
-> pos_download.py -> rodar_vba.py.

checar_pontos.py (13/11/2026): se o Portal ainda não terminou os pontos do mês (M2 aptos sem ponto, DIGITADO
zerado), baixa o Portal AK de novo a cada 30 min até 10:30; depois segue assim mesmo e avisa por e-mail.

O Portal AK só é baixado a partir das 08:05: em 29/10/2026, às 07:30, os pontos do mês corrente
ainda não estavam calculados no Portal (outubro com 13 pontos em vez de ~14 mil) e o auditor-base segurou.

rpa.py e buscar_jgk.py usam o mesmo perfil do Edge; em tarefas separadas eles se atropelavam
(28/10/2026: o PC acordou atrasado, o JGK abriu o Edge às 07:40 e o rpa.py, recuperado às 07:45,
morreu ao abrir o perfil em uso). Aqui um só começa depois que o outro termina.

Uma falha no download não interrompe a fila: o pos_download.py espera a Entrada completa até 10:00
(dá tempo de pôr o FVE AK à mão) e avisa por e-mail se não completar.
O rodar_vba.py só roda os fluxos VBA se a base de hoje foi distribuída (pos_download_<data>.envio).
"""
import ctypes
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PORTAL_AK_A_PARTIR = (8, 5)  # hora, minuto
ETAPAS = [(['rpa.py', 'santander'], 3600), (['buscar_jgk.py'], 3600), ('ESPERAR_PORTAL', 0),
          (['rpa.py', 'portal_ak'], 3600), (['checar_pontos.py', '--esperar'], 4 * 3600),
          (['pos_download.py'], 8 * 3600), (['rodar_vba.py'], 4 * 3600)]

# Pede ao Windows para não suspender enquanto a fila roda (a tela pode apagar).
# Vale até este processo terminar, mesmo se ele morrer com erro.
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def main():
    log = open(AQUI / 'logs' / f'dia_{datetime.now():%Y%m%d_%H%M%S}.log', 'a', encoding='utf-8')
    if ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED):
        log.write(f'{datetime.now():%H:%M:%S} Windows avisado: sem suspensão até a fila terminar\n')
    else:
        log.write(f'{datetime.now():%H:%M:%S} AVISO: não consegui impedir a suspensão do Windows\n')
    for etapa, limite in ETAPAS:
        if etapa == 'ESPERAR_PORTAL':
            alvo = datetime.now().replace(hour=PORTAL_AK_A_PARTIR[0], minute=PORTAL_AK_A_PARTIR[1], second=0)
            if datetime.now() < alvo:
                log.write(f'{datetime.now():%H:%M:%S} esperando até {alvo:%H:%M} para baixar o Portal AK\n')
                log.flush()
                time.sleep((alvo - datetime.now()).total_seconds())
            continue
        script = ' '.join(etapa)
        log.write(f'{datetime.now():%H:%M:%S} começando {script}\n')
        log.flush()
        try:
            # stdout/stderr no log: o rpa.py morreu em 28/10 sem deixar o erro em lugar nenhum
            codigo = subprocess.run([sys.executable, '-B', str(AQUI / etapa[0]), *etapa[1:]], cwd=AQUI,
                                    timeout=limite, stdout=log, stderr=log).returncode
        except subprocess.TimeoutExpired:
            codigo = 'tempo esgotado'
        log.write(f'{datetime.now():%H:%M:%S} {script} terminou: {codigo}\n')
        log.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main())
