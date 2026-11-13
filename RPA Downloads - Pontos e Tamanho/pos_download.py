"""Depois do download da base do dia: valida, audita, distribui e roda o Fluxo Supervisores.

Sequência (para no primeiro problema e manda um e-mail para o Mateus dizendo onde parou):
  1. espera a base completa de hoje na Entrada (até HORA_LIMITE; o FVE AK pode vir à mão);
  2. validador.py (camada 1): REPROVADO para tudo;
  3. auditor-base (camada 2, Claude sem tela): só segue com LIBERAR, registrado em Central\\auditorias;
  4. distribuidor.py (fluxos de produção, como sempre);
  5. copia a base validada (conferindo o SHA-256 do laudo) para dados\\ do Fluxo Supervisores - Front Responsivo
     (Credenciamento & dia útil);
  6. rodar_supervisores.py: gera e envia Comparativo, Pontos e Produção Santander nos 3 níveis (desde 13/11/2026, sem Zerados).

Roda uma vez por dia: depois que o envio começa, grava logs\\pos_download_<data>.envio e não envia de novo.

Uso:
    python pos_download.py            sequência completa (é o que o Agendador roda)
    python pos_download.py --teste    não espera, não registra veredito, não distribui, não copia e não envia:
                                      só valida em pasta de teste e mostra o veredito do auditor
    python pos_download.py --forcar   roda mesmo que o envio de hoje já tenha começado
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DOCS = Path.home() / 'Documents' / 'Fluxo VBA Teste'
CENTRAL = DOCS / 'Central'
ENTRADA = CENTRAL / 'Entrada'
SUPERVISORES = DOCS / 'Fluxo Supervisores - Front Responsivo (Credenciamento & dia útil)'
CLAUDE = Path.home() / '.local' / 'bin' / 'claude.exe'
EMAIL_AVISO = 'mateus.ferreira@almeidakruger.com.br'

HORA_LIMITE = (10, 0)
ESTAVEL_S = 120  # arquivo sem mexer há 2 min = download terminado
ESPERA_S = 60
BASE_DO_DIA = ['Producao.xlsx', 'Parcial2.xlsx', 'Contas_Pendentes_Credenciamento.xlsx',
               'FVE AK.csv', 'FVE JGK.csv', 'Usuarios/Usuarios_Atual.xlsx']
# chave do laudo -> nome na dados\ da cópia responsiva (usuarios/* vai para dados\Usuarios)
PARA_SUPERVISORES = {'producao': 'Producao.xlsx', 'fve_ak': 'FVE AK.csv', 'fve_jgk': 'FVE JGK.csv'}
ROBOS_DOWNLOAD = ('rpa.py', 'buscar_jgk.py')

PASTA_LOGS = AQUI / 'logs'
PASTA_BKP = AQUI / 'backups_supervisores'
MANTER_BKPS = 5

PROMPT_AUDITOR = (
    'Audite a base do dia que está em Central\\Entrada contra o laudo mais recente de hoje em Central\\laudos, '
    'seguindo as suas instruções. Esta rodada é automática (sem ninguém olhando): você só lê, não altera nada. '
    'Responda no formato das suas instruções, com LIBERAR ou SEGURAR sozinho na primeira linha.')


def prompt_auditor(hoje):
    """Se o checar_pontos.py já esperou o Portal até o limite e seguiu com pontos do mês incompletos,
    o auditor fica sabendo: essa falta, sozinha, não é motivo para SEGURAR (decisão do Mateus em 13/11/2026,
    para o Fluxo Supervisores sair cedo). Qualquer outro problema continua valendo."""
    arq = PASTA_LOGS / f'pontos_{hoje.isoformat()}.json'
    try:
        reg = json.loads(arq.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return PROMPT_AUDITOR
    if reg.get('status') != 'INCOMPLETO_ACEITO':
        return PROMPT_AUDITOR
    return PROMPT_AUDITOR + (
        '\n\nContexto da fila: o Portal AK ainda não terminou de calcular os pontos do mês corrente. A fila baixou '
        f'de novo e conferiu {reg["tentativas"]} vez(es) até {reg["conferido_em"][11:16]} e seguiu assim mesmo, '
        'por decisão do Mateus (13/11/2026): ' + '; '.join(reg['problemas']) + '. Essa falta de pontos já foi '
        'avisada ao Mateus e, sozinha, NÃO é motivo para SEGURAR: registre como ressalva. Qualquer outro '
        'problema (pontos de outros meses, linhas, datas, arquivos, aberturas ou credenciamentos) vale normalmente.')


# Camada 1 da trava do auditor: o Claude só tem leitura e Python (o resto é negado sem perguntar).
AUDITOR_PODE = ['Read', 'Glob', 'Grep', 'Skill', 'Bash(python *)', 'Bash(py *)', 'Bash(ls *)',
                'Bash(cat *)', 'Bash(head *)', 'Bash(tail *)', 'Bash(wc *)', 'Bash(sha256sum *)']
AUDITOR_NAO_PODE = ['Write', 'Edit', 'NotebookEdit', 'PowerShell', 'Agent', 'WebFetch', 'WebSearch',
                    'Bash(rm *)', 'Bash(mv *)', 'Bash(cp *)', 'Bash(touch *)', 'Bash(chmod *)']
# Camada 2: retrato (tamanho + data de modificação) de tudo que o auditor não pode mudar, antes e depois.
IGNORAR_NO_RETRATO = {'__pycache__', 'dashboards', 'logs', 'temp_downloads', 'perfil_edge', 'perfil_navegador'}


class Parada(Exception):
    pass


def pastas_protegidas():
    """Central, a cópia responsiva, a pasta do RPA, os agentes e as pastas de dados dos fluxos (do distribuidor)."""
    pastas = [CENTRAL, SUPERVISORES, AQUI, Path.home() / '.claude' / 'agents']
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('distribuidor_ro', CENTRAL / 'distribuidor.py')
        dist = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dist)
        pastas += [Path(cfg['pasta']) for cfg in dist.FLUXOS.values()]
    except Exception as e:
        log(f'Aviso: não li os destinos do distribuidor para o retrato ({e})')
    return pastas


def retrato_protegido():
    retrato = {}
    for raiz in pastas_protegidas():
        if not raiz.exists():
            continue
        for dirpath, dirnames, arquivos in os.walk(raiz):
            dirnames[:] = [d for d in dirnames if d not in IGNORAR_NO_RETRATO]
            for nome in arquivos:
                caminho = os.path.join(dirpath, nome)
                try:
                    st = os.stat(caminho)
                except OSError:
                    continue
                retrato[caminho] = (st.st_size, st.st_mtime_ns)
    return retrato


def compara_retratos(antes, depois):
    """Arquivos criados, apagados ou alterados entre os dois retratos."""
    mudou = [f'apagado: {c}' for c in antes if c not in depois]
    mudou += [f'criado: {c}' for c in depois if c not in antes]
    mudou += [f'alterado: {c}' for c in antes if c in depois and antes[c] != depois[c]]
    return sorted(mudou)


def log(msg):
    print(f'[{datetime.now():%H:%M:%S}] {msg}', flush=True)


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, 'rb') as f:
        for bloco in iter(lambda: f.read(1 << 20), b''):
            h.update(bloco)
    return h.hexdigest()


def roda(cmd, cwd, timeout, entrada=None):
    """Roda um comando, mostra a saída no log e devolve (código, texto)."""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, env=env,
                              input=entrada.encode('utf-8') if entrada else None,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise Parada(f'{Path(cmd[1]).name if len(cmd) > 1 else cmd[0]} passou de {timeout // 60} min')
    texto = proc.stdout.decode('utf-8', 'replace') + proc.stderr.decode('utf-8', 'replace')
    for linha in texto.rstrip().splitlines():
        print(f'    {linha}', flush=True)
    return proc.returncode, texto


def robos_rodando():
    """Nomes dos robôs de download ainda em execução (eles gravam na Entrada)."""
    try:
        saida = subprocess.run(['powershell', '-NoProfile', '-Command',
                                "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" | "
                                'Select-Object -ExpandProperty CommandLine'],
                               capture_output=True, timeout=60,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        linhas = saida.stdout.decode('utf-8', 'replace')
    except Exception:
        return []
    return [r for r in ROBOS_DOWNLOAD if r in linhas]


def faltando_na_entrada(hoje):
    """Arquivos da base que ainda não são de hoje ou ainda estão sendo gravados."""
    faltam = []
    agora = time.time()
    for nome in BASE_DO_DIA:
        arq = ENTRADA / nome
        if not arq.exists():
            faltam.append(f'{nome} (não existe)')
            continue
        mtime = arq.stat().st_mtime
        if date.fromtimestamp(mtime) != hoje:
            faltam.append(f'{nome} (é de {date.fromtimestamp(mtime):%d/%m})')
        elif agora - mtime < ESTAVEL_S:
            faltam.append(f'{nome} (gravado agora há pouco)')
    return faltam


def espera_base(hoje):
    limite = datetime.combine(hoje, datetime.min.time()).replace(hour=HORA_LIMITE[0], minute=HORA_LIMITE[1])
    anterior = None
    while True:
        faltam = faltando_na_entrada(hoje)
        rodando = robos_rodando()
        if not faltam and not rodando:
            log('Base do dia completa na Entrada.')
            return
        situacao = (faltam, rodando)
        if situacao != anterior:
            if rodando:
                log(f'Robô de download ainda rodando: {", ".join(rodando)}')
            if faltam:
                log('Esperando: ' + '; '.join(faltam))
            anterior = situacao
        if datetime.now() >= limite:
            raise Parada(f'A base não ficou completa até {HORA_LIMITE[0]:02d}:{HORA_LIMITE[1]:02d}. '
                         f'Faltando: {"; ".join(faltam) or "-"}. Robôs rodando: {", ".join(rodando) or "-"}. '
                         'Depois de completar a Entrada, rode à mão: python pos_download.py')
        time.sleep(ESPERA_S)


def valida(teste):
    args = [sys.executable, '-B', 'validador.py']
    if teste:
        pasta_teste = AQUI / 'temp_downloads' / 'validacao_teste'
        pasta_teste.mkdir(parents=True, exist_ok=True)
        args += ['--saida', str(pasta_teste)]
    codigo, _ = roda(args, CENTRAL, 900)
    pasta_laudos = (AQUI / 'temp_downloads' / 'validacao_teste' / 'laudos') if teste else CENTRAL / 'laudos'
    arq = sorted(pasta_laudos.glob('*.json'))[-1]
    laudo = json.loads(arq.read_text(encoding='utf-8'))
    if codigo != 0 or laudo['status'] == 'REPROVADO':
        raise Parada(f'Validador: laudo {arq.name} REPROVADO. Veja Central\\laudos\\{arq.stem}.md')
    log(f'Validador: {laudo["status"]} ({arq.name})')
    return arq, laudo


def audita(arq_laudo, teste):
    if not CLAUDE.exists():
        raise Parada(f'Claude Code não encontrado em {CLAUDE}; o auditor não rodou.')
    log('Auditor-base (Claude) começando...')
    antes = retrato_protegido()
    codigo, texto = roda([str(CLAUDE), '-p', '--agent', 'auditor-base', '--permission-mode', 'dontAsk',
                          '--allowedTools', *AUDITOR_PODE, '--disallowedTools', *AUDITOR_NAO_PODE],
                         CENTRAL, 1800, entrada=prompt_auditor(date.today()))
    mudou = compara_retratos(antes, retrato_protegido())
    if mudou:
        raise Parada('O auditor-base alterou arquivos protegidos, então o veredito dele foi descartado (SEGURAR). '
                     'Nada foi distribuído nem enviado. Arquivos alterados:\n' + '\n'.join(mudou[:50]))
    linhas = [l.strip().strip('*#> ').strip() for l in texto.splitlines() if l.strip()]
    veredito = next((l.split()[0].upper().strip('*:.') for l in linhas
                     if l.split() and l.split()[0].upper().strip('*:.') in ('LIBERAR', 'SEGURAR')), None)
    if codigo != 0 or veredito is None:
        raise Parada(f'O auditor-base não deu um veredito legível (código {codigo}). Resposta:\n{texto[-3000:]}')
    observacao = 'auditor-base (Claude, rodada automática): ' + ' | '.join(linhas[1:8])
    if teste:
        log(f'Auditor-base: {veredito} (teste: não registrado)')
    else:
        pasta = CENTRAL / 'auditorias'
        pasta.mkdir(parents=True, exist_ok=True)
        agora = datetime.now()
        reg = {'registrado_em': agora.isoformat(timespec='seconds'), 'veredito': veredito,
               'laudo': arq_laudo.name, 'observacao': observacao[:2000]}
        (pasta / f'{agora:%Y-%m-%d_%H%M%S}.json').write_text(
            json.dumps(reg, ensure_ascii=False, indent=2), encoding='utf-8')
        log(f'Auditor-base: {veredito} (registrado em Central\\auditorias)')
    if veredito != 'LIBERAR':
        raise Parada(f'O auditor-base mandou SEGURAR.\n\n{texto[-3000:]}')


def distribui():
    codigo, texto = roda([sys.executable, '-B', 'distribuidor.py'], CENTRAL, 900)
    if codigo != 0:
        raise Parada(f'Distribuidor bloqueou ou falhou:\n{texto[-2000:]}')


def copia_para_supervisores(laudo):
    """Copia a base validada para dados\\ da cópia responsiva, conferindo cada arquivo com o laudo."""
    dados = SUPERVISORES / 'dados'
    copias = []
    for chave, info in laudo['arquivos'].items():
        origem = Path(info['caminho'])
        if chave.startswith('usuarios/'):
            destino = dados / 'Usuarios' / origem.name
        elif chave in PARA_SUPERVISORES:
            destino = dados / PARA_SUPERVISORES[chave]
        else:
            continue
        if sha256(origem) != info['sha256']:
            raise Parada(f'{origem.name} mudou depois da validação; nada foi copiado para o Supervisores.')
        copias.append((origem, destino, info['sha256']))

    # O Supervisores lê qualquer .xlsx de dados\Usuarios: um arquivo que não veio da Entrada entraria na conta.
    da_entrada = {d.name for _, d, _ in copias if d.parent.name == 'Usuarios'}
    sobrando = sorted(p.name for p in (dados / 'Usuarios').glob('*.xlsx') if p.name not in da_entrada)
    if sobrando:
        raise Parada(f'dados\\Usuarios do Supervisores tem arquivos que não estão na Entrada: {sobrando}')

    bkp = PASTA_BKP / f'{datetime.now():%Y-%m-%d_%H%M%S}'
    for _, destino, _ in copias:
        if destino.exists():
            alvo = bkp / destino.relative_to(dados)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destino, alvo)
    for origem, destino, assinatura in copias:
        shutil.copy2(origem, destino)
        if sha256(destino) != assinatura:
            raise Parada(f'A cópia de {destino.name} para o Supervisores não ficou idêntica. Backup em {bkp}')
    for velho in sorted(PASTA_BKP.iterdir())[:-MANTER_BKPS]:
        shutil.rmtree(velho, ignore_errors=True)
    log(f'{len(copias)} arquivos copiados para {dados} (backup anterior em {bkp.name})')


def supervisores(enviar):
    args = [sys.executable, '-B', str(AQUI / 'rodar_supervisores.py')] + (['--enviar'] if enviar else [])
    codigo, texto = roda(args, AQUI, 4 * 3600)
    if codigo == 1:
        raise Parada(f'Fluxo Supervisores falhou:\n{texto[-3000:]}')
    return codigo, texto


def avisa(assunto, corpo):
    """E-mail para o Mateus pelo mesmo SMTP do Fluxo Supervisores (não interrompe se falhar)."""
    try:
        sys.path.insert(0, str(SUPERVISORES))
        from enviar import enviar_email
        enviar_email(destinatario=EMAIL_AVISO, assunto=assunto, corpo=corpo)
        log(f'Aviso enviado para {EMAIL_AVISO}')
    except Exception as e:
        log(f'Não consegui mandar o aviso por e-mail: {e}')


class Tee:
    """Escreve no console e no arquivo de log ao mesmo tempo."""

    def __init__(self, *saidas):
        self.saidas = saidas

    def write(self, texto):
        for s in self.saidas:
            try:
                s.write(texto)
            except Exception:
                pass

    def flush(self):
        for s in self.saidas:
            try:
                s.flush()
            except Exception:
                pass


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')
    PASTA_LOGS.mkdir(exist_ok=True)
    arq_log = open(PASTA_LOGS / f'pos_download_{datetime.now():%Y%m%d_%H%M%S}.log', 'a', encoding='utf-8')
    sys.stdout = Tee(sys.stdout, arq_log)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--teste', action='store_true', help='Só valida (em pasta de teste) e mostra o veredito do auditor')
    ap.add_argument('--forcar', action='store_true', help='Roda mesmo que o envio de hoje já tenha começado')
    args = ap.parse_args()

    hoje = date.today()
    marca = PASTA_LOGS / f'pos_download_{hoje.isoformat()}.envio'
    if marca.exists() and not args.forcar and not args.teste:
        log(f'O envio de hoje já começou ({marca.name}). Nada a fazer; use --forcar para rodar de novo.')
        return 0

    etapa = 'início'
    try:
        if not args.teste:
            etapa = 'esperar a base do dia'
            espera_base(hoje)
        etapa = 'validador'
        arq_laudo, laudo = valida(args.teste)
        etapa = 'auditor-base'
        audita(arq_laudo, args.teste)
        if args.teste:
            log('Teste concluído: nada foi distribuído, copiado ou enviado.')
            return 0
        etapa = 'distribuidor'
        distribui()
        etapa = 'cópia para o Supervisores'
        copia_para_supervisores(laudo)
        etapa = 'Fluxo Supervisores'
        PASTA_LOGS.mkdir(exist_ok=True)
        marca.write_text(datetime.now().isoformat(timespec='seconds'), encoding='utf-8')
        codigo, texto = supervisores(enviar=True)
    except Parada as e:
        log(f'PAROU em "{etapa}": {e}')
        if not args.teste:
            avisa(f'[RPA AK] Base do dia parou em: {etapa}',
                  f'A sequência automática de {hoje:%d/%m/%Y} parou na etapa "{etapa}".\n\n{e}\n\n'
                  f'Log completo em {AQUI / "logs"}.')
        return 1
    except Exception as e:
        log(f'ERRO inesperado em "{etapa}": {e!r}')
        avisa(f'[RPA AK] Erro inesperado em: {etapa}',
              f'A sequência automática de {hoje:%d/%m/%Y} deu erro na etapa "{etapa}":\n\n{e!r}\n\n'
              f'Log completo em {AQUI / "logs"}.')
        return 1

    if codigo == 2:
        problemas = texto.split('Concluído com problemas:')[-1].strip().splitlines()
        avisa('[RPA AK] Fluxo Supervisores terminou com problemas',
              f'Os boletins de {hoje:%d/%m/%Y} foram gerados e enviados, mas houve problemas:\n\n'
              + '\n'.join(problemas[-30:]) + f'\n\nLog completo em {AQUI / "logs"}.')
    log('Sequência do dia concluída.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
