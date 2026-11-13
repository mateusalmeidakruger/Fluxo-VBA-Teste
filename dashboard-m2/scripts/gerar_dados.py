"""Gera public/data/m2.json a partir da Producao.xlsx (só os produtos M2).

Uso: python scripts/gerar_dados.py [caminho_da_producao]
Padrão: Downloads/Diária/Producao.xlsx

Também cruza os pendentes com:
- a Usuarios_Atual distribuída pela Central (consultor ativo ou desligado);
- os arquivos de faturamento Getnet do Santander (SAIDA_INFO_FAT_GETNET AK/JGK*.xlsx em Downloads,
  sempre o mais recente de cada), que mostram se a máquina já está passando valor.
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PADRAO = Path.home() / "Downloads" / "Diária" / "Producao.xlsx"
USUARIOS = Path.home() / "Documents" / "Fluxo Planilhas" / "Base_Usuarios" / "Usuarios_Atual.xlsx"
PASTA_FATURAMENTO = Path.home() / "Downloads"
SAIDA = Path(__file__).resolve().parent.parent / "public" / "data" / "m2.json"

CANCELADOS = {"CANCELADO", "ANALISE_CANCELAMENTO"}

# Herança pedida pela Andressa em 10/11/2026: o coordenador novo assume o histórico do antigo
HERANCA = {
    "MAYSA SOUZA MOREIRA": "ARAGON ARAUJO DE ARAGAO",
    "MARCIO ANACLETO DA SILVA": "GUSTAVO KRUGER",
}
# saiu sem herdeiro: o M2 dele conta só nos totais da empresa (para bater com o Comparativo),
# mas ele não aparece como coordenador em filtros, rankings, histórico nem listas (pedido de 10/11/2026)
SO_NOS_TOTAIS = ["ANTONIO CARLOS PEREIRA DA COSTA"]

# um único mês com movimento e no máximo isso = só o valor para ativar a máquina
LIMITE_SO_ATIVOU = 600.0
MESES_FAT = {"Ago": "08", "Set": "09", "Out": "10", "Nov": "11", "Dez": "12"}


def texto(s):
    return s.fillna("SEM INFORMAÇÃO").astype(str).str.strip()


def matricula(s):
    return s.astype(str).str.strip().str.replace(r"\.0$", "", regex=True)


def so_digitos(v):
    if pd.isna(v):
        return ""
    return re.sub(r"\D", "", str(v).removesuffix(".0"))


def usuarios_ativos():
    """Matrículas ativas na Usuarios_Atual: está na base e sem DataDesligamento."""
    if not USUARIOS.exists():
        print(f"Aviso: {USUARIOS} não encontrado; ninguém será marcado como desligado")
        return None, None
    u = pd.read_excel(USUARIOS, engine="calamine")
    u["Matricula"] = matricula(u["Matricula"])
    ativos = set(u.loc[u["DataDesligamento"].isna(), "Matricula"])
    return ativos, datetime.fromtimestamp(USUARIOS.stat().st_mtime).isoformat(timespec="minutes")


def mais_recente(prefixo):
    arquivos = [p for p in PASTA_FATURAMENTO.glob(f"{prefixo}*.xlsx") if not p.name.startswith("~$")]
    return max(arquivos, key=lambda p: p.stat().st_mtime) if arquivos else None


def faturamento():
    """CNPJ -> situação da máquina, TPV médio e valores por mês (AK + JGK)."""
    fontes, partes = {}, []
    for rede in ("AK", "JGK"):
        arq = mais_recente(f"SAIDA_INFO_FAT_GETNET {rede}")
        if arq is None:
            print(f"Aviso: arquivo de faturamento {rede} não encontrado em {PASTA_FATURAMENTO}")
            continue
        df = pd.read_excel(arq, engine="calamine")
        fontes[rede] = {"arquivo": arq.name, "atualizado": datetime.fromtimestamp(arq.stat().st_mtime).isoformat(timespec="minutes")}
        partes.append(df)
    if not partes:
        return {}, fontes, None
    fat = pd.concat(partes, ignore_index=True)
    colunas = [c for c in fat.columns if c.startswith("Total ") and c.split()[-1] in MESES_FAT]
    ano = int(fat["DT_CRDT"].max().year)
    meses = [f"{ano}-{MESES_FAT[c.split()[-1]]}" for c in colunas]
    fat["cnpj"] = fat["CPF_CNPJ"].astype("int64").astype(str).str.zfill(14)
    # CNPJ repetido: soma o faturamento e fica com o primeiro credenciamento
    fat = fat.groupby("cnpj", as_index=False).agg({**{c: "sum" for c in colunas}, "DT_CRDT": "min"})

    saida = {}
    for r in fat.itertuples(index=False):
        valores = [float(r[1 + i]) for i in range(len(colunas))]  # r = (cnpj, totais..., DT_CRDT)
        inicio = r.DT_CRDT.strftime("%Y-%m") if pd.notna(r.DT_CRDT) else meses[0]
        janela = [v for m, v in zip(meses, valores) if m >= inicio] or valores
        total = sum(janela)
        com_movimento = [v for v in janela if v > 0]
        if valores[-1] > 0:
            situacao = "movimentando"
        elif total == 0:
            situacao = "nunca_usou"
        elif len(com_movimento) == 1 and total <= LIMITE_SO_ATIVOU:
            situacao = "so_ativou"
        else:
            situacao = "parou"
        saida[r.cnpj] = {
            "situacao": situacao,
            "tpv": round(total / len(janela), 2),
            "mesAtual": round(valores[-1], 2),
            "meses": [round(v, 2) for v in valores],
        }
    return saida, fontes, meses


def status_m01(df):
    """(CNPJ, produto do M2) -> status e substatus do registro M0/M1 de origem.
    Um CNPJ pode ter mais de uma digitação: prefere a da mesma abertura de conta do M2 e, entre elas, a mais recente."""
    m01 = df[df["Produto"].isin(["CONTA_CORRENTE_PJ", "CREDENCIAMENTO"])][
        ["Cnpj", "Produto", "Status", "Substatus", "DataAberturaConta", "DataBase"]
    ].copy()
    m01["produto"] = m01["Produto"].map({"CONTA_CORRENTE_PJ": "conta", "CREDENCIAMENTO": "get"})
    m01 = m01.sort_values("DataBase")
    saida = {}
    for (cnpj, produto), g in m01.groupby(["Cnpj", "produto"]):
        saida[(cnpj, produto)] = g
    return saida


def origem_m01(registros, abertura):
    if registros is None:
        return None
    mesma = registros[registros["DataAberturaConta"] == abertura]
    r = (mesma if len(mesma) else registros).iloc[-1]
    return {"status": str(r["Status"]), "substatus": "" if pd.isna(r["Substatus"]) else str(r["Substatus"])}


def main():
    origem = Path(sys.argv[1]) if len(sys.argv) > 1 else PADRAO
    df = pd.read_excel(origem, engine="calamine")
    tel = df[["Cnpj", "Telefone"]].dropna().assign(t=lambda x: x["Telefone"].map(so_digitos))
    cnpjs_por_telefone = tel.drop_duplicates(["Cnpj", "t"]).groupby("t")["Cnpj"].nunique().to_dict()
    m2 = df[df["Produto"].isin(["CONTA_CORRENTE_PJ_M2", "CREDENCIAMENTO_M2"])].copy()

    conta = m2["Produto"] == "CONTA_CORRENTE_PJ_M2"
    m2["produto"] = conta.map({True: "conta", False: "get"})
    m2["mes"] = m2["DataBase"].dt.strftime("%Y-%m")
    m2["canal"] = texto(m2["Tipo_Consultor"])
    m2["coord"] = texto(m2["NomeCoordenador"]).replace(HERANCA)
    m2["sup"] = texto(m2["NomeSupervisor"])
    m2["cons"] = texto(m2["NomeExecutivoLegal"])
    m2["mat"] = matricula(m2["Matricula"])

    ativa = m2["Conta_Ativa_M2"].where(conta, m2["Get_Ativa_M2"])
    movi = m2["Conta_Movi_M2"].where(conta, m2["Get_Movi_M2"])
    m2["ativa"] = (ativa == "SIM").astype(int)
    m2["movi"] = (movi == "SIM").astype(int)
    m2["canc"] = m2["Status"].isin(CANCELADOS).astype(int)
    # pendente = ainda pode reativar: não ativou e não foi cancelado
    m2["pend"] = ((m2["ativa"] == 0) & (m2["canc"] == 0)).astype(int)
    m2["dig"] = (m2["Status"] == "DIGITADO").astype(int)
    m2["pts"] = m2["Pontos"].fillna(0)
    m2["op"] = m2["OportunidadesDePontos"].fillna(0)

    chaves = ["mes", "produto", "canal", "coord", "sup", "cons"]
    agg = (
        m2.groupby(chaves, as_index=False)
        .agg(n=("Cnpj", "size"), ativa=("ativa", "sum"), movi=("movi", "sum"),
             canc=("canc", "sum"), pend=("pend", "sum"), pts=("pts", "sum"), op=("op", "sum"))
    )

    # mês em apuração = banco ainda não mandou o fechamento (maioria DIGITADO)
    dig_mes = m2.groupby("mes")["dig"].mean()
    em_apuracao = sorted(dig_mes[dig_mes > 0.5].index.tolist())
    mes_atual = m2["mes"].max()

    ativos, usuarios_em = usuarios_ativos()
    fat, fontes_fat, meses_fat = faturamento()

    pend = m2[(m2["mes"] == mes_atual) & (m2["pend"] == 1)]
    m01 = status_m01(df)
    pendentes = []
    for r in pend.itertuples():
        cnpj = str(r.Cnpj).zfill(14)
        pendentes.append({
            "cnpj": cnpj,
            "razao": str(r.RazaoSocial or ""),
            "telefone": so_digitos(r.Telefone),
            "telCompartilhado": int(cnpjs_por_telefone.get(so_digitos(r.Telefone), 0)),
            "produto": r.produto,
            "substatus": "" if pd.isna(r.Substatus) else str(r.Substatus),
            "abertura": r.DataAberturaConta.strftime("%Y-%m-%d") if pd.notna(r.DataAberturaConta) else "",
            "op": float(r.op),
            "canal": r.canal, "coord": r.coord, "sup": r.sup, "cons": r.cons,
            "desligado": ativos is not None and r.mat not in ativos,
            "fat": fat.get(cnpj),
            "m01": origem_m01(m01.get((r.Cnpj, r.produto)), r.DataAberturaConta),
        })

    dados = {
        "meta": {
            "arquivo": str(origem),
            "atualizadoArquivo": datetime.fromtimestamp(origem.stat().st_mtime).isoformat(timespec="minutes"),
            "geradoEm": datetime.now().isoformat(timespec="minutes"),
            "mesAtual": mes_atual,
            "emApuracao": em_apuracao,
            "meses": sorted(m2["mes"].unique().tolist()),
            "soNosTotais": SO_NOS_TOTAIS,
            "usuarios": usuarios_em,
            "faturamento": {"fontes": fontes_fat, "meses": meses_fat, "limiteSoAtivou": LIMITE_SO_ATIVOU},
        },
        "linhas": [
            [r.mes, r.produto, r.canal, r.coord, r.sup, r.cons,
             int(r.n), int(r.ativa), int(r.movi), int(r.canc), int(r.pend), float(r.pts), float(r.op)]
            for r in agg.itertuples()
        ],
        "pendentes": pendentes,
    }
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    com_fat = [p for p in pendentes if p["fat"]]
    situacoes = pd.Series([p["fat"]["situacao"] for p in com_fat]).value_counts().to_dict()
    print(f"{len(agg)} linhas agregadas, {len(pendentes)} pendentes -> {SAIDA}")
    print(f"  consultor desligado: {sum(p['desligado'] for p in pendentes)} pendentes")
    cancelados_m01 = [p for p in pendentes if p["m01"] and p["m01"]["status"] in CANCELADOS]
    print(f"  cancelou no M0/M1: {len(cancelados_m01)} pendentes · sem registro M0/M1: {sum(p['m01'] is None for p in pendentes)}")
    print(f"  faturamento: {len(com_fat)} pendentes com dado ({sum(p['produto'] == 'get' for p in com_fat)} GET) · {situacoes}")
    print(f"  fontes: {fontes_fat}")


if __name__ == "__main__":
    main()
