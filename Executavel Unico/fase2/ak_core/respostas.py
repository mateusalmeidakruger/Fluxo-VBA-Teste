"""Parte 1 do hub VBA: junta as planilhas que os coordenadores devolvem no OneDrive.

Só LÊ o OneDrive. Mesma regra do Fluxo_Planilhas_Web.py: entra toda pasta cujo caminho tem
<pasta_filtro>, o ano, o mês e o nome de um coordenador, e todo .xlsx dentro dela (primeira aba).
"""
import os
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from .config import CFG, nome_mes


def normalizar(t):
    return unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode('ascii').upper()


def coordenador_do_arquivo(nome_arquivo):
    arq = normalizar(nome_arquivo)
    return next((c for c in CFG['coordenadores'] if normalizar(c) in arq), None)


@dataclass
class Respostas:
    df: pd.DataFrame                                   # tudo empilhado (vazio se nada foi achado)
    destinos: dict = field(default_factory=dict)       # nome do arquivo -> [caminhos onde ele já está]
    pastas: dict = field(default_factory=dict)         # coordenador -> pasta do mês
    lidos: list = field(default_factory=list)
    erros: list = field(default_factory=list)
    em_uso: list = field(default_factory=list)


def consolidar(pasta_filtro, d: date = None) -> Respostas:
    d = d or date.today()
    ano, mes = str(d.year), nome_mes(d)
    coords = CFG['coordenadores']
    r = Respostas(df=pd.DataFrame())
    dfs = []
    for raiz, _, arquivos in os.walk(CFG['pasta_raiz_onedrive']):
        partes = raiz.replace('\\', '/').split('/')
        if not (pasta_filtro in partes and ano in partes and mes in partes):
            continue
        coord = next((c for c in coords if c in partes), None)
        if coord is None:
            continue
        r.pastas.setdefault(coord, raiz)
        for arq in arquivos:
            if not arq.endswith('.xlsx'):
                continue
            caminho = os.path.join(raiz, arq)
            r.destinos.setdefault(arq, []).append(caminho)
            if os.path.exists(os.path.join(raiz, '~$' + arq)):
                r.em_uso.append(caminho)
            try:
                dfs.append(pd.read_excel(caminho))
                r.lidos.append(caminho)
            except Exception as e:
                r.erros.append(f'{caminho}: {e}')
    if dfs:
        r.df = pd.concat(dfs, ignore_index=True)
    return r


def plano_distribuicao(gerados: dict, resp: Respostas):
    """Mesma regra da Parte 3 do hub, SEM copiar nada: para onde cada planilha gerada iria.
    gerados: {nome do arquivo: caminho}. Devolve (lista de (arquivo, destino), arquivos sem destino)."""
    plano, sem_destino, coords_ok = [], [], set()
    for nome, caminhos in resp.destinos.items():
        if nome in gerados:
            plano += [(nome, destino) for destino in caminhos]
            c = coordenador_do_arquivo(nome)
            if c:
                coords_ok.add(c)
    for nome in gerados:
        if any(nome == p[0] for p in plano):
            continue
        c = coordenador_do_arquivo(nome)
        if c and c not in coords_ok and c in resp.pastas:
            plano.append((nome, str(Path(resp.pastas[c]) / nome)))
            coords_ok.add(c)
        else:
            sem_destino.append(nome)
    return plano, sem_destino
