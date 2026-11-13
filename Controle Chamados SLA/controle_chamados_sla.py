"""
Controle de Chamados x Contas Fora do SLA
-----------------------------------------
Lê (somente leitura) as listas diárias "Contas Fora do SLA" de cada coordenador
no SharePoint sincronizado e compara com "Análise Dados\\Controle de Chamados.xlsx".

Gera um relatório em .\\saida\\ dizendo, CNPJ a CNPJ, o que fazer:
  ABRIR CHAMADO   -> está fora do SLA e não tem chamado
  ACOMPANHAR      -> tem chamado em andamento
  REINCIDENTE     -> chamado concluído/cancelado, mas a conta continua fora do SLA
  SAIU DO SLA     -> chamado em andamento cujo CNPJ não está mais em nenhuma lista
  + aba de qualidade dos dados (CNPJ inválido, data de abertura vazia etc.)

Uso:  python controle_chamados_sla.py [--mes 10] [--ano 2026]
"""
import argparse
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from datetime import date, datetime

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

# ---------------------------------------------------------------- config
BASE = os.path.join(os.path.expanduser("~"), "OneDrive - ALMEIDA KRUGER",
                    "Intranet Almeida Kruger - Analítico")
CONTROLE = os.path.join(BASE, "Análise Dados", "Controle de Chamados.xlsx")
PASTA_SLA = "Contas Fora do SLA"
# pastas da raiz que não são de coordenador
IGNORAR = {"AK", "ACOMPANHAMENTO COMERCIAL", "ANALISE DADOS", "SEM USO"}
DIAS_ALERTA_CHAMADO = 7          # chamado em andamento há mais que isso = alerta
SAIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saida")

MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


# ---------------------------------------------------------------- utilidades
def sem_acento(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    return "".join(c for c in s if not unicodedata.combining(c)).strip().upper()


def cnpj_valido(d):
    if len(d) != 14 or len(set(d)) == 1:
        return False
    def dv(base, pesos):
        r = sum(int(a) * b for a, b in zip(base, pesos)) % 11
        return "0" if r < 2 else str(11 - r)
    p1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    d1 = dv(d[:12], p1)
    d2 = dv(d[:12] + d1, [6] + p1)
    return d[12:] == d1 + d2


def normalizar_cnpj(v):
    """Retorna (cnpj_14_digitos | None, problema | None)."""
    if v is None or str(v).strip() == "":
        return None, "CNPJ vazio"
    if isinstance(v, float):
        v = f"{v:.0f}"
    bruto = str(v).strip()
    d = re.sub(r"\D", "", bruto)
    if len(d) > 14:
        return None, f"CNPJ com {len(d)} dígitos"
    problema = None
    if len(d) < 14:
        d = d.zfill(14)
        problema = "CNPJ sem zero à esquerda (completado)"
    if not cnpj_valido(d):
        return d, "CNPJ com dígito verificador inválido"
    if re.search(r"[^\d./\-\s]", bruto) or re.search(r"\s", bruto.strip()):
        problema = "CNPJ digitado com caracteres estranhos"
    return d, problema


def fmt_cnpj(d):
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}" if d and len(d) == 14 else (d or "")


def como_data(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        for f in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"):
            try:
                return datetime.strptime(v.strip(), f).date()
            except ValueError:
                pass
    return None


def abrir_copia(caminho, tmp):
    """Copia para pasta temporária (evita trava do OneDrive/Excel) e abre."""
    destino = os.path.join(tmp, f"{len(os.listdir(tmp))}_{os.path.basename(caminho)}")
    shutil.copy2(caminho, destino)
    return openpyxl.load_workbook(destino, data_only=True, read_only=True)


def ler_tabela(ws, coluna_chave="CNPJ"):
    """Acha a linha de cabeçalho (primeira com a coluna-chave) e devolve dicts."""
    linhas = ws.iter_rows(values_only=True)
    cab = None
    for r in linhas:
        nomes = [sem_acento(c) for c in r]
        if any(n.startswith(coluna_chave) for n in nomes):
            cab = nomes
            break
    if not cab:
        return []
    out = []
    for r in linhas:
        if r is None or all(c is None or str(c).strip() == "" for c in r[:len(cab)]):
            continue
        out.append({cab[i]: r[i] for i in range(min(len(cab), len(r))) if cab[i]})
    return out


def pegar(reg, *nomes):
    for n in nomes:
        for k, v in reg.items():
            if k == n or k.startswith(n):
                return v
    return None


# ---------------------------------------------------------------- leitura
def pasta_do_mes(pasta_ano, mes, ano):
    alvos = {MESES[mes - 1].upper(), f"{mes:02d}.{ano}", f"{MESES[mes - 1].upper()} {ano}"}
    for nome in os.listdir(pasta_ano):
        if sem_acento(nome) in alvos and os.path.isdir(os.path.join(pasta_ano, nome)):
            return os.path.join(pasta_ano, nome)
    return None


def ler_listas_sla(mes, ano, tmp):
    registros, coordenadores = [], []
    for coord in sorted(os.listdir(BASE)):
        if sem_acento(coord) in IGNORAR or not os.path.isdir(os.path.join(BASE, coord)):
            continue
        pasta_ano = os.path.join(BASE, coord, str(ano))
        info = {"coordenador": coord, "arquivos": 0, "contas": 0, "obs": ""}
        coordenadores.append(info)
        if not os.path.isdir(pasta_ano):
            info["obs"] = f"sem pasta {ano}"
            continue
        pm = pasta_do_mes(pasta_ano, mes, ano)
        sla_dir = os.path.join(pm, PASTA_SLA) if pm else None
        if not sla_dir or not os.path.isdir(sla_dir):
            info["obs"] = "sem lista de Contas Fora do SLA no mês"
            continue
        arquivos = [f for f in os.listdir(sla_dir)
                    if f.lower().endswith((".xlsx", ".xlsm")) and not f.startswith("~$")]
        if not arquivos:
            info["obs"] = "pasta do SLA vazia"
        for arq in arquivos:
            caminho = os.path.join(sla_dir, arq)
            info["arquivos"] += 1
            mtime = datetime.fromtimestamp(os.path.getmtime(caminho))
            info["obs"] = f"atualizado em {mtime:%d/%m %H:%M}"
            wb = abrir_copia(caminho, tmp)
            for ws in wb.worksheets:
                for reg in ler_tabela(ws):
                    if pegar(reg, "CNPJ") in (None, "") and not pegar(reg, "CONSULTOR"):
                        continue
                    cnpj, prob = normalizar_cnpj(pegar(reg, "CNPJ"))
                    registros.append({
                        "cnpj": cnpj, "cnpj_original": pegar(reg, "CNPJ"), "problema": prob,
                        "indicacao": como_data(pegar(reg, "INDICACAO")),
                        "ultima_atualizacao": como_data(pegar(reg, "ULTIMA ATUALIZACAO")),
                        "status": pegar(reg, "STATUS"), "sla": pegar(reg, "SLA"),
                        "consultor": pegar(reg, "CONSULTOR"), "supervisor": pegar(reg, "SUPERVISOR"),
                        "coordenador": pegar(reg, "COORDENADOR") or coord,
                        "resposta_comercial": pegar(reg, "RESPOSTA COMERCIAL"),
                        "pasta": coord, "arquivo": arq,
                    })
                    info["contas"] += 1
            wb.close()
    return registros, coordenadores


def ler_controle(tmp):
    wb = abrir_copia(CONTROLE, tmp)
    ws = wb["Planilha1"] if "Planilha1" in wb.sheetnames else wb.worksheets[0]
    hoje = date.today()
    chamados = []
    for i, reg in enumerate(ler_tabela(ws, "CNPJ"), start=2):
        ticket = pegar(reg, "TICKET")
        if not ticket and not pegar(reg, "CNPJ"):
            continue
        cnpj, prob = normalizar_cnpj(pegar(reg, "CNPJ"))
        abertura = como_data(pegar(reg, "DATA ABERTURA"))
        situacao = sem_acento(pegar(reg, "SITUACAO"))
        chamados.append({
            "linha": i, "cnpj": cnpj, "cnpj_original": pegar(reg, "CNPJ"), "problema": prob,
            "abertura": abertura, "status": pegar(reg, "STATUS"),
            "consultor": pegar(reg, "CONSULTOR"), "supervisor": pegar(reg, "SUPERVISOR"),
            "coordenador": pegar(reg, "COORDENADOR"), "ticket": ticket,
            "atualizacao_parceiro": pegar(reg, "ATUALIZACAO PARCEIRO"),
            "situacao": pegar(reg, "SITUACAO"),
            "em_andamento": situacao not in ("CONCLUIDO", "CANCELADO"),
            "dias_aberto": (hoje - abertura).days if abertura else None,
            "obs": pegar(reg, "OBSERVACOES", "OBSERVACAO"),
        })
    wb.close()
    return chamados


def num_ticket(c):
    m = re.search(r"(\d+)\s*$", str(c["ticket"] or ""))
    return int(m.group(1)) if m else 0


# ---------------------------------------------------------------- cruzamento
def cruzar(sla, chamados, coordenadores):
    por_cnpj = {}
    for c in chamados:
        if c["cnpj"]:
            por_cnpj.setdefault(c["cnpj"], []).append(c)
    for lst in por_cnpj.values():
        lst.sort(key=lambda c: (c["abertura"] or date.min, num_ticket(c)), reverse=True)

    abrir, acompanhar, reincidente = [], [], []
    vistos = set()
    for s in sla:
        if not s["cnpj"] or s["cnpj"] in vistos:
            continue
        vistos.add(s["cnpj"])
        hist = por_cnpj.get(s["cnpj"], [])
        if not hist:
            abrir.append(s)
            continue
        ult = hist[0]
        item = dict(s, chamado=ult, qtd_chamados=len(hist))
        if any(c["em_andamento"] for c in hist):
            item["chamado"] = next(c for c in hist if c["em_andamento"])
            acompanhar.append(item)
        else:
            reincidente.append(item)

    sem_lista = {sem_acento(i["coordenador"]) for i in coordenadores if i["contas"] == 0}
    saiu = []
    for c in chamados:
        if c["em_andamento"] and c["cnpj"] and c["cnpj"] not in vistos:
            coord = sem_acento(c["coordenador"])
            sem = any(coord == x or set(coord.split()) <= set(x.split()) for x in sem_lista)
            saiu.append(dict(c, motivo="coordenador sem lista SLA no mês - conferir manualmente"
                             if sem else "não está mais na lista - conferir e concluir"))

    qualidade = []
    for c in chamados:
        if c["problema"]:
            qualidade.append(("Controle de Chamados", f"linha {c['linha']}", c["ticket"],
                              c["cnpj_original"], c["problema"]))
        if not c["abertura"]:
            qualidade.append(("Controle de Chamados", f"linha {c['linha']}", c["ticket"],
                              c["cnpj_original"], "DATA ABERTURA vazia (Dias em Aberto não calcula)"))
    tickets = {}
    for c in chamados:
        if c["ticket"]:
            tickets.setdefault(str(c["ticket"]).strip(), []).append(c["linha"])
    for t, ls in tickets.items():
        if len(ls) > 1:
            qualidade.append(("Controle de Chamados", f"linhas {ls}", t, "", "Ticket repetido"))
    for s in sla:
        if s["problema"]:
            qualidade.append((f"SLA {s['pasta']}", s["arquivo"], "", s["cnpj_original"], s["problema"]))
    dup = {}
    for s in sla:
        if s["cnpj"]:
            dup.setdefault(s["cnpj"], set()).add(s["pasta"])
    for k, v in dup.items():
        if len(v) > 1:
            qualidade.append(("Listas SLA", ", ".join(sorted(v)), "", fmt_cnpj(k),
                              "CNPJ em mais de um coordenador"))
    return abrir, acompanhar, reincidente, saiu, qualidade


# ---------------------------------------------------------------- relatório
AZUL = PatternFill("solid", fgColor="1F4E78")
ESTILOS = {"ABRIR": "TableStyleMedium3", "ACOMP": "TableStyleMedium2",
           "REINC": "TableStyleMedium7", "SAIU": "TableStyleMedium4",
           "QUAL": "TableStyleMedium1", "BASE": "TableStyleLight9"}


def aba(wb, titulo, cab, linhas, estilo):
    ws = wb.create_sheet(titulo)
    ws.append(cab)
    for l in linhas:
        ws.append(list(l))
    if linhas:
        nome = re.sub(r"\W", "", sem_acento(titulo)).title()
        t = Table(displayName=nome, ref=f"A1:{get_column_letter(len(cab))}{len(linhas) + 1}")
        t.tableStyleInfo = TableStyleInfo(name=estilo, showRowStripes=True)
        ws.add_table(t)
    else:
        ws.cell(2, 1, "Nada a listar hoje.")
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = AZUL
    for i, col in enumerate(cab, start=1):
        larg = max([len(str(col))] + [len(str(l[i - 1] or "")) for l in linhas[:500]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(larg + 2, 10), 55)
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if isinstance(c.value, (date, datetime)):
                c.number_format = "DD/MM/YYYY"
    ws.freeze_panes = "A2"
    return ws


def gerar(mes, ano):
    tmp = tempfile.mkdtemp(prefix="sla_chamados_")
    try:
        sla, coordenadores = ler_listas_sla(mes, ano, tmp)
        chamados = ler_controle(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    abrir, acompanhar, reinc, saiu, qualidade = cruzar(sla, chamados, coordenadores)
    abrir.sort(key=lambda s: -(s["sla"] if isinstance(s["sla"], (int, float)) else 0))
    reinc.sort(key=lambda s: -(s["sla"] if isinstance(s["sla"], (int, float)) else 0))
    hoje = date.today()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Resumo"
    ws["A1"] = f"CONTROLE DE CHAMADOS x CONTAS FORA DO SLA - {MESES[mes-1].title()}/{ano}"
    ws["A1"].font = Font(bold=True, size=14, color="1F4E78")
    ws["A2"] = f"Gerado em {datetime.now():%d/%m/%Y %H:%M}"
    ws.append([])
    ws.append(["Indicador", "Qtd", "O que fazer"])
    ind = [
        ("Contas fora do SLA (únicas)", len({s['cnpj'] for s in sla if s['cnpj']}), ""),
        ("ABRIR CHAMADO", len(abrir), "Fora do SLA e sem chamado: abrir hoje"),
        ("REINCIDENTE", len(reinc), "Chamado concluído, mas conta segue fora do SLA: avaliar novo chamado"),
        ("ACOMPANHAR", len(acompanhar), "Chamado em andamento: cobrar retorno do parceiro"),
        (f"  dos quais há mais de {DIAS_ALERTA_CHAMADO} dias", sum(1 for a in acompanhar if (a['chamado']['dias_aberto'] or 0) > DIAS_ALERTA_CHAMADO), "Escalar"),
        ("SAIU DO SLA", len(saiu), "Chamado em andamento cujo CNPJ saiu da lista: conferir e concluir"),
        ("Problemas de dados", len(qualidade), "Corrigir no Controle de Chamados"),
    ]
    for i in ind:
        ws.append(list(i))
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = AZUL
    ws.append([])
    ws.append(["Coordenador (pasta)", "Contas no SLA", "Abrir", "Reincidente", "Acompanhar", "Situação da lista"])
    hdr = ws.max_row
    for c in ws[hdr]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = AZUL
    for info in coordenadores:
        p = info["coordenador"]
        ws.append([p, info["contas"],
                   sum(1 for s in abrir if s["pasta"] == p),
                   sum(1 for s in reinc if s["pasta"] == p),
                   sum(1 for s in acompanhar if s["pasta"] == p),
                   info["obs"]])
    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 14
    ws.column_dimensions["C"].width = 70
    for col in "DEF":
        ws.column_dimensions[col].width = 16
    ws.column_dimensions["F"].width = 42

    # colunas na MESMA ORDEM do Controle de Chamados -> dá para copiar e colar
    aba(wb, "Abrir Chamado",
        ["CNPJ CHAMADO", "DATA ABERTURA", "STATUS", "CONSULTOR", "SUPERVISOR", "COORDENADOR",
         "Ticket Solicitação", "Atualização Parceiro", "Situação", "Dias em Aberto", "Observações",
         "", "SLA (dias)", "Indicação", "Última Atualização", "Resposta Comercial"],
        [(s["cnpj"], hoje, s["status"], s["consultor"], s["supervisor"], s["coordenador"],
          "", False, "Andamento", "", "", "", s["sla"], s["indicacao"], s["ultima_atualizacao"],
          s["resposta_comercial"]) for s in abrir], ESTILOS["ABRIR"])

    aba(wb, "Reincidentes",
        ["CNPJ", "SLA (dias)", "Status SLA", "Última Atualização", "Consultor", "Supervisor",
         "Coordenador", "Último Ticket", "Aberto em", "Situação", "Observação do chamado", "Qtd chamados"],
        [(s["cnpj"], s["sla"], s["status"], s["ultima_atualizacao"], s["consultor"], s["supervisor"],
          s["coordenador"], s["chamado"]["ticket"], s["chamado"]["abertura"], s["chamado"]["situacao"],
          s["chamado"]["obs"], s["qtd_chamados"]) for s in reinc], ESTILOS["REINC"])

    aba(wb, "Acompanhar",
        ["CNPJ", "SLA (dias)", "Status SLA", "Consultor", "Supervisor", "Coordenador", "Ticket",
         "Aberto em", "Dias em aberto", "Atualização Parceiro", "Alerta", "Observação do chamado"],
        [(s["cnpj"], s["sla"], s["status"], s["consultor"], s["supervisor"], s["coordenador"],
          s["chamado"]["ticket"], s["chamado"]["abertura"], s["chamado"]["dias_aberto"],
          s["chamado"]["atualizacao_parceiro"],
          "; ".join(x for x in [
              f"+{DIAS_ALERTA_CHAMADO} dias" if (s["chamado"]["dias_aberto"] or 0) > DIAS_ALERTA_CHAMADO else "",
              "sem data de abertura" if not s["chamado"]["abertura"] else "",
              "sem retorno do parceiro" if not s["chamado"]["atualizacao_parceiro"] else ""] if x),
          s["chamado"]["obs"]) for s in acompanhar], ESTILOS["ACOMP"])

    aba(wb, "Saiu do SLA",
        ["CNPJ", "Ticket", "Aberto em", "Dias em aberto", "Status do chamado", "Coordenador",
         "Consultor", "Observação do chamado", "Motivo"],
        [(c["cnpj"], c["ticket"], c["abertura"], c["dias_aberto"], c["status"], c["coordenador"],
          c["consultor"], c["obs"], c["motivo"]) for c in saiu], ESTILOS["SAIU"])

    aba(wb, "Qualidade dos Dados", ["Origem", "Onde", "Ticket", "Valor", "Problema"],
        qualidade, ESTILOS["QUAL"])

    aba(wb, "Base SLA Consolidada",
        ["CNPJ", "Indicação", "Última Atualização", "Status", "SLA", "Consultor", "Supervisor",
         "Coordenador", "Resposta Comercial", "Arquivo"],
        [(s["cnpj"] or s["cnpj_original"], s["indicacao"], s["ultima_atualizacao"], s["status"], s["sla"],
          s["consultor"], s["supervisor"], s["coordenador"], s["resposta_comercial"],
          f"{s['pasta']}\\{s['arquivo']}") for s in sla], ESTILOS["BASE"])

    os.makedirs(SAIDA, exist_ok=True)
    destino = os.path.join(SAIDA, f"Chamados_SLA_{hoje:%Y-%m-%d}.xlsx")
    try:
        wb.save(destino)
    except PermissionError:
        destino = destino.replace(".xlsx", f"_{datetime.now():%H%M%S}.xlsx")
        wb.save(destino)

    print(f"Contas fora do SLA: {len({s['cnpj'] for s in sla if s['cnpj']})}")
    for info in coordenadores:
        print(f"  {info['coordenador']:<36} {info['contas']:>4}  {info['obs']}")
    print(f"Chamados no controle: {len(chamados)}")
    print(f"ABRIR CHAMADO: {len(abrir)} | REINCIDENTE: {len(reinc)} | ACOMPANHAR: {len(acompanhar)} "
          f"| SAIU DO SLA: {len(saiu)} | Problemas de dados: {len(qualidade)}")
    print(f"Relatório: {destino}")
    return destino


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mes", type=int, default=date.today().month)
    ap.add_argument("--ano", type=int, default=date.today().year)
    a = ap.parse_args()
    if not os.path.exists(CONTROLE):
        sys.exit(f"Não achei o Controle de Chamados em {CONTROLE}")
    gerar(a.mes, a.ano)
