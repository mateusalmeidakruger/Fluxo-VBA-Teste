"""Guarda e lê as senhas do RPA no Cofre de Credenciais do Windows (nunca em arquivo).

Uso:
    python credenciais.py salvar AK_RPA_PortalAK
    python credenciais.py salvar AK_RPA_Santander
    python credenciais.py ver                     lista quais já estão salvas (sem mostrar senha)
"""
import getpass
import sys

import win32cred

NOMES = ['AK_RPA_PortalAK', 'AK_RPA_Santander']


def salvar(nome):
    usuario = input(f'Usuário/login para {nome}: ').strip()
    senha = getpass.getpass('Senha (não aparece ao digitar): ')
    win32cred.CredWrite({
        'Type': win32cred.CRED_TYPE_GENERIC,
        'TargetName': nome,
        'UserName': usuario,
        'CredentialBlob': senha,
        'Persist': win32cred.CRED_PERSIST_LOCAL_MACHINE,
    }, 0)
    print(f'{nome} salvo no Cofre do Windows.')


def ler(nome):
    """Devolve (usuario, senha). Erro claro se ainda não foi salvo."""
    try:
        c = win32cred.CredRead(nome, win32cred.CRED_TYPE_GENERIC)
    except Exception:
        raise SystemExit(f'Credencial {nome} não encontrada. Rode: python credenciais.py salvar {nome}')
    return c['UserName'], c['CredentialBlob'].decode('utf-16-le')


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == 'salvar':
        salvar(sys.argv[2])
    elif len(sys.argv) >= 2 and sys.argv[1] == 'ver':
        for n in NOMES:
            try:
                u, _ = ler(n)
                print(f'{n}: salvo (usuário {u})')
            except SystemExit:
                print(f'{n}: NÃO salvo')
    else:
        print(__doc__)
