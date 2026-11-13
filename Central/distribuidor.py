"""Distribuidor da base do dia.

Só copia a base para os fluxos se existir um laudo do validador de hoje que não seja REPROVADO
e se os arquivos da entrada ainda forem exatamente os que o laudo aprovou (mesma assinatura SHA-256).

Destinos (ver FLUXOS): as pastas de dados do Fluxo Supervisores e da Diária e as fontes que as
consultas do Power Query dos fluxos VBA leem. Antes de substituir, guarda os arquivos atuais em
backups\\<data_hora>\\.
Os backups ficam FORA das pastas dos fluxos: o Fluxo Supervisores lê qualquer .xlsx da pasta
Usuarios, então um backup lá dentro quebraria a carga.

Uso:
    python distribuidor.py                      copia a base de Entrada\\ para os fluxos
    python distribuidor.py --simular            mostra o que faria, sem copiar nada
    python distribuidor.py --restaurar <pasta>  devolve aos fluxos um backup (ex.: 2026-10-09_163000)

Código de saída: 0 = distribuído (ou simulado), 1 = bloqueado ou falhou.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENTRADA = AQUI / 'Entrada'
PASTA_LAUDOS = AQUI / 'laudos'
PASTA_BACKUPS = AQUI / 'backups'
PASTA_REGISTROS = AQUI / 'distribuicoes'
BACKUPS_MANTIDOS = 10  # cada backup tem cerca de 70 MB

DOCS = Path(r'C:\Users\mateus.ferreira\Documents')
FONTE_VBA = DOCS / 'Fluxo Planilhas' / 'Fluxo Planilhas Satanica' / 'Fluxos VBA' / 'Fluxo VBA - Pendente Abertura' / 'Fonte de Dados'
# Cada destino é um lugar onde um fluxo já procura a base (os caminhos vêm do código e das consultas
# do Power Query de cada fluxo, que não são alterados). Para cada um:
#   nomes:    o nome que o destino espera para cada arquivo da base (só os listados são copiados)
#   usuarios: subpasta que recebe os arquivos de Usuários ('.' = a própria pasta; None = não recebe)
#   criar:    se a pasta pode ser criada quando não existe
FLUXOS = {
    'Fluxo Supervisores': {
        'pasta': DOCS / 'Fluxo Supervisores' / 'dados',
        # "FVE JGK.csv" é o nome que já está na pasta; o Supervisores aceita um único arquivo JGK.
        'nomes': {'producao': 'Producao.xlsx', 'fve_ak': 'FVE AK.csv', 'fve_jgk': 'FVE JGK.csv'},
        'usuarios': 'Usuarios', 'criar': False,
    },
    # Aponta para a cópia com o corte de credenciamento pela data de extração (decisão de 15/10/2026).
    'Diaria Comparativo': {
        'pasta': DOCS / 'Relatório Diária Atualizado' / 'Comparativo' / 'Dados',
        'nomes': {'producao': 'Producao.xlsx', 'fve_ak': 'FVE AK.csv', 'fve_jgk': 'FVE JGK.csv'},
        'usuarios': 'Usuarios', 'criar': False,
    },
    # Cópia do Comparativo com as melhorias, usada pelo AK Central (decisão de 13/10/2026).
    'Diaria Comparativo (Fluxo Planilhas)': {
        'pasta': DOCS / 'Fluxo Planilhas' / 'Comparativo' / 'Comparativo' / 'Dados',
        'nomes': {'producao': 'Producao.xlsx', 'fve_ak': 'FVE AK.csv', 'fve_jgk': 'FVE JGK.csv'},
        'usuarios': 'Usuarios', 'criar': False,
    },
    # Lido pelos fluxos VBA Pendente de Abertura, Contas Fora SLA, Não Digitados e Confirmação.
    # JGK com dois nomes: o Pendente de Abertura lê "FVE - JGK.csv" e o Não Digitados lê "FVE JGK.csv".
    'Fluxos VBA - Fonte de Dados': {
        'pasta': FONTE_VBA,
        'nomes': {'fve_ak': 'FVE AK.csv', 'fve_jgk': ('FVE - JGK.csv', 'FVE JGK.csv'), 'parcial2': 'Parcial2.xlsx'},
        'usuarios': None, 'criar': False,
    },
    # Lido pelo fluxo VBA Pendente Credenciamento (relatório do Portal AK).
    'Fluxos VBA - Pendente Credenciamento': {
        'pasta': FONTE_VBA.parent.parent / 'Fluxo Pendente Credenciamento' / 'Fonte de Dados',
        'nomes': {'pend_cred': 'Contas_Pendentes_Credenciamento.xlsx'},
        'usuarios': None, 'criar': False,
    },
    # Lido pelo fluxo VBA Pendente de Ativação.
    'Pendente de Ativacao (Downloads)': {
        'pasta': Path.home() / 'Downloads' / 'Diária',
        'nomes': {'producao': 'Producao.xlsx'},
        'usuarios': None, 'criar': True,
    },
    # Lido pelos fluxos VBA Contas Não Digitadas (a pasta inteira) e Capacity (Usuarios_Atual.xlsx).
    'Base_Usuarios': {
        'pasta': DOCS / 'Fluxo Planilhas' / 'Base_Usuarios',
        'nomes': {},
        'usuarios': '.', 'criar': True,
    },
}


class Bloqueio(Exception):
    pass


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, 'rb') as f:
        for bloco in iter(lambda: f.read(1 << 20), b''):
            h.update(bloco)
    return h.hexdigest()


def laudo_de_hoje(hoje):
    """Laudo mais recente com data de referência de hoje. Ele precisa ser o último gerado:
    um laudo reprovado depois de um aprovado bloqueia, porque a entrada mudou para pior."""
    laudos = sorted(PASTA_LAUDOS.glob('*.json'), reverse=True) if PASTA_LAUDOS.exists() else []
    for arq in laudos:
        laudo = json.loads(arq.read_text(encoding='utf-8'))
        if laudo['data_referencia'] == hoje.isoformat():
            return arq, laudo
    return None, None


def plano(laudo, entrada):
    """Lista (origem, chave do laudo, nome relativo no destino) de cada arquivo da base."""
    itens = []
    for chave, info in laudo['arquivos'].items():
        origem = Path(info['caminho'])
        if origem.parent.resolve() not in (entrada.resolve(), (entrada / 'Usuarios').resolve()):
            raise Bloqueio(f'O laudo validou arquivos de outra pasta ({origem.parent}), e não da Entrada.')
        itens.append((origem, chave, info['sha256']))
    return itens


def nomes_destino(fluxo, chave, origem):
    """Caminhos relativos do arquivo no destino (vazio se esse destino não recebe esse arquivo).
    Um arquivo pode ir com mais de um nome quando fluxos da mesma pasta esperam nomes diferentes."""
    cfg = FLUXOS[fluxo]
    if chave.startswith('usuarios/'):
        return [] if cfg['usuarios'] is None else [Path(cfg['usuarios']) / origem.name]
    nome = cfg['nomes'].get(chave)
    if not nome:
        return []
    return [Path(n) for n in nome] if isinstance(nome, tuple) else [Path(nome)]


def copias(itens):
    """Todas as cópias a fazer: (destino, origem, chave, assinatura, caminho relativo)."""
    for fluxo in FLUXOS:
        for origem, chave, assinatura in itens:
            for rel in nomes_destino(fluxo, chave, origem):
                yield fluxo, origem, chave, assinatura, rel


def confere_destinos(itens):
    """Arquivos de Usuários no destino que não vêm da Entrada causariam DataRef duplicada: bloqueia."""
    nomes_usr = {o.name for o, c, _ in itens if c.startswith('usuarios/')}
    for fluxo, cfg in FLUXOS.items():
        if not cfg['pasta'].exists() and not cfg['criar']:
            raise Bloqueio(f'Pasta de dados do {fluxo} não existe: {cfg["pasta"]}')
        if cfg['usuarios'] is None:
            continue
        pasta_usr = cfg['pasta'] / cfg['usuarios']
        sobrando = sorted(p.name for p in pasta_usr.glob('*.xlsx') if p.name not in nomes_usr) if pasta_usr.exists() else []
        if sobrando:
            raise Bloqueio(f'{fluxo}: a pasta de Usuários tem arquivos que não estão na Entrada {sobrando}. '
                           'Coloque-os na Entrada (e valide de novo) ou remova-os do fluxo antes de distribuir.')


def faz_backup(itens, carimbo):
    destino_bkp = PASTA_BACKUPS / carimbo
    for fluxo, origem, chave, _, rel in copias(itens):
        atual = FLUXOS[fluxo]['pasta'] / rel
        if atual.exists():
            alvo = destino_bkp / fluxo / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(atual, alvo)
    return destino_bkp


def copia_atomica(origem, destino):
    """Copia para um temporário na mesma pasta e troca de uma vez: o fluxo nunca vê um arquivo pela metade."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + '.copiando')
    try:
        shutil.copy2(origem, tmp)
        os.replace(tmp, destino)
    finally:
        tmp.unlink(missing_ok=True)


def restaura(pasta_bkp):
    """Devolve aos fluxos os arquivos de um backup."""
    for fluxo in FLUXOS:
        raiz = pasta_bkp / fluxo
        if not raiz.exists():
            continue
        for arq in raiz.rglob('*'):
            if arq.is_file():
                copia_atomica(arq, FLUXOS[fluxo]['pasta'] / arq.relative_to(raiz))
                print(f'  restaurado: {fluxo}\\{arq.relative_to(raiz)}')


def poda_backups():
    pastas = sorted(p for p in PASTA_BACKUPS.iterdir() if p.is_dir())
    for velha in pastas[:-BACKUPS_MANTIDOS]:
        shutil.rmtree(velha)


def distribui(simular):
    hoje = date.today()
    arq_laudo, laudo = laudo_de_hoje(hoje)
    if laudo is None:
        raise Bloqueio('Não há laudo do validador de hoje. Rode antes: python validador.py')
    if laudo['status'] == 'REPROVADO':
        raise Bloqueio(f'O último laudo de hoje está REPROVADO ({arq_laudo.name}). Corrija a base e valide de novo.')

    itens = plano(laudo, ENTRADA)
    for origem, chave, assinatura in itens:
        if not origem.exists() or sha256(origem) != assinatura:
            raise Bloqueio(f'{origem.name} mudou depois da validação (ou sumiu). Valide de novo antes de distribuir.')
    extras = [p.name for p in ENTRADA.rglob('*') if p.is_file() and p.resolve() not in {o.resolve() for o, _, _ in itens}]
    if extras:
        raise Bloqueio(f'A Entrada tem arquivos que o laudo não validou: {extras}')
    confere_destinos(itens)

    print(f'Laudo {arq_laudo.name}: {laudo["status"]}. {len(itens)} arquivos conferem com a assinatura do laudo.')
    for fluxo, origem, chave, _, rel in copias(itens):
        novo = '' if (FLUXOS[fluxo]['pasta'] / rel).exists() else '  (novo)'
        print(f'  {origem.name}  ->  {fluxo}\\{rel}{novo}')
    if simular:
        print('Simulação: nada foi copiado.')
        return 0

    carimbo = datetime.now().strftime('%Y-%m-%d_%H%M%S')
    pasta_bkp = faz_backup(itens, carimbo)
    print(f'Backup dos arquivos atuais dos fluxos: {pasta_bkp}')
    criados = []  # arquivos que não existiam antes: sem backup, são apagados se a distribuição falhar
    try:
        for fluxo, origem, chave, assinatura, rel in copias(itens):
            destino = FLUXOS[fluxo]['pasta'] / rel
            if not destino.exists():
                criados.append(destino)
            copia_atomica(origem, destino)
            if sha256(destino) != assinatura:
                raise Bloqueio(f'Cópia de {destino} não ficou idêntica ao arquivo validado.')
    except Exception as e:
        print(f'FALHOU durante a cópia: {e}\nRestaurando o backup…')
        restaura(pasta_bkp)
        for arq in criados:
            arq.unlink(missing_ok=True)
        raise Bloqueio('Distribuição desfeita: os fluxos voltaram aos arquivos anteriores.') from e

    PASTA_REGISTROS.mkdir(exist_ok=True)
    registro = {'distribuido_em': datetime.now().isoformat(timespec='seconds'), 'laudo': arq_laudo.name,
                'status_laudo': laudo['status'], 'backup': str(pasta_bkp),
                'arquivos': {o.name: a for o, _, a in itens},
                'fluxos': {f: str(c['pasta']) for f, c in FLUXOS.items()}}
    (PASTA_REGISTROS / f'{carimbo}.json').write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding='utf-8')
    poda_backups()
    print(f'DISTRIBUÍDO: os {len(FLUXOS)} destinos receberam a base validada, conferida arquivo a arquivo.')
    return 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')  # o console do Windows não imprime todo caractere
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--simular', action='store_true', help='Mostra o plano sem copiar nada')
    ap.add_argument('--restaurar', metavar='BACKUP', help='Nome da pasta em backups\\ a devolver aos fluxos')
    args = ap.parse_args()
    try:
        if args.restaurar:
            pasta = PASTA_BACKUPS / args.restaurar
            if not pasta.is_dir():
                raise Bloqueio(f'Backup não encontrado: {pasta}')
            restaura(pasta)
            print('Backup restaurado.')
            return 0
        return distribui(args.simular)
    except Bloqueio as e:
        print(f'BLOQUEADO: {e}')
        return 1


if __name__ == '__main__':
    sys.exit(main())
