# IMPORTANTE: Qualquer alteracao neste arquivo ou no index.html exige recompilar o Iniciar.exe.
# Comando: pyinstaller Iniciar.spec  (rodar dentro da pasta Codigos)

from flask import Flask, render_template
from flask_socketio import SocketIO
import threading
import pandas as pd
import os
import sys
import shutil
import win32com.client
import pythoncom
import time
from datetime import datetime
import locale
import webbrowser
import unicodedata


# =================================================================
# CONFIGURACOES GLOBAIS (identicas ao script original)
# =================================================================

locale.setlocale(locale.LC_TIME, "Portuguese_Brazil.1252")

pasta_raiz = r"C:\Users\mateus.ferreira\OneDrive - ALMEIDA KRUGER\Intranet Almeida Kruger - Analítico"
ano = datetime.now().strftime("%Y")
mes = datetime.now().strftime("%B").capitalize()

coordenadores = [
    "ANTONIO CARLOS PEREIRA DA COSTA",
    "LEANDRO AUGUSTO DE PONTES FIDELIS",
    "GUSTAVO KRUGER",
    "MARCIO SCKIO",
    "ARAGON ARAUJO DE ARAGAO",
    "MARIANA FREIRE KRUGER",
]

max_tentativas = 2

FLUXOS = [
    {
        "nome": "Pendente de Abertura",
        "pasta_filtro": "Pendente de Abertura",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Pendente Abertura\Resposta Comercial\Resposta_Pendente_Abertura.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Pendente Abertura\Contas Pendente de Abertura\Pendente de Abertura - VBA Macro.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
    {
        "nome": "Pendente de Ativação",
        "pasta_filtro": "CONTA E ADQ PENDENTE DE ATIVAÇÃO",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Pendente Ativação\Resposta Comercial\Resposta_Pendente_Ativacao.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Pendente Ativação\Pendente de Ativação CONTA\Pendente de Ativação.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
    {
        "nome": "Não Digitados",
        "pasta_filtro": "Contas Não Digitadas",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Nao Digitados\Resposta Comercia\Resposta_Nao_Digitado.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Nao Digitados\Não Digitados\Contas Não Digitadas.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
    {
        "nome": "Pendente Credenciamento",
        "pasta_filtro": "Pendente Credenciamento",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Pendente Credenciamento\Resposta Comercial\Resposta_Pendente_Cred.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Pendente Credenciamento\Pendente Credenciamento\Pendente Credenciamento.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
    {
        "nome": "Confirmação Cliente",
        "pasta_filtro": "Confirmação Cliente",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Confirmação\Resposta Comercial\Resposta_Confirmacao.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Confirmação\Contas Confirmadas\Confirmacao Contas.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
    {
        "nome": "Contas Fora SLA",
        "pasta_filtro": "Contas Fora do SLA",
        "saida": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Contas For SLA\Resposta Comercial\Resposta_Fora_SLA.xlsx",
        "caminho_excel": r"C:\Users\mateus.ferreira\Documents\Fluxo Planilhas\Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Contas For SLA\Fora SLA\Contas Fora SLA.xlsm",
        "nome_macro": "Separar_Abas_Com_Planilha1",
        "excel_habilitado": True,
        "timeout_refresh": 120,
    },
]


# =================================================================
# FLASK + SOCKETIO
# =================================================================

if getattr(sys, 'frozen', False):
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
app.config["SECRET_KEY"] = "fluxos-ak-2026"
socketio = SocketIO(app, async_mode="threading")

cancelado = threading.Event()
confirmacao_event = threading.Event()
confirmacao_resultado = {"confirmar": False}
execucao_ativa = False


# =================================================================
# FUNCOES AUXILIARES (identicas ao original)
# =================================================================

def normalizar(texto):
    return unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode("ascii").upper()


def encontrar_coordenador(nome_arquivo):
    arq_norm = normalizar(nome_arquivo)
    return next(
        (c for c in coordenadores if normalizar(c) in arq_norm), None
    )


def arquivo_esta_aberto(caminho):
    pasta = os.path.dirname(caminho)
    nome = os.path.basename(caminho)
    return os.path.exists(os.path.join(pasta, "~$" + nome))


def limpar_pasta_macro(pasta_macro, nomes_para_apagar, escrever):
    apagados = 0
    for nome_arquivo in nomes_para_apagar:
        origem = os.path.join(pasta_macro, nome_arquivo)
        try:
            if os.path.exists(origem):
                os.remove(origem)
                escrever(f"  Removido: {nome_arquivo}", "normal")
                apagados += 1
        except Exception as e:
            escrever(f"  Nao foi possivel remover {nome_arquivo}: {e}", "aviso")
    escrever(f"{apagados} arquivo(s) removido(s) da pasta do macro.", "ok")


# =================================================================
# EXECUCAO DE UM FLUXO (adaptada para web)
# =================================================================

def executar_fluxo_web(fluxo, escrever, set_status):
    nome             = fluxo["nome"]
    pasta_filtro     = fluxo["pasta_filtro"]
    saida            = fluxo["saida"]
    caminho_excel    = fluxo["caminho_excel"]
    pasta_macro      = os.path.dirname(caminho_excel)
    nome_macro       = fluxo["nome_macro"]
    excel_habilitado = fluxo["excel_habilitado"]
    timeout_refresh  = fluxo["timeout_refresh"]

    def checar_cancelamento():
        if cancelado.is_set():
            escrever("\nFluxo cancelado pelo usuario.", "aviso")
            return True
        return False

    def separador(titulo):
        escrever(f"\n{'='*50}", "separador")
        escrever(f"  {titulo}", "resumo")
        escrever(f"{'='*50}", "separador")

    # --- PARTE 1 - CONSOLIDACAO ---
    separador(f"{nome} — Parte 1: Consolidacao")

    lista_dfs         = []
    sucesso           = 0
    erro              = 0
    arquivos_com_erro = []
    arquivos_em_uso   = []
    mapa_destinos     = {}
    mapa_pastas       = {}

    for raiz, dirs, arquivos in os.walk(pasta_raiz):
        if checar_cancelamento():
            return False

        partes = raiz.replace("\\", "/").split("/")

        if not (pasta_filtro in partes and ano in partes and mes in partes):
            continue
        if not any(coord in partes for coord in coordenadores):
            continue

        coord_atual = next((c for c in coordenadores if c in partes), "Desconhecido")

        if coord_atual not in mapa_pastas:
            mapa_pastas[coord_atual] = raiz
            escrever(f"Pasta mapeada: {coord_atual}", "info")

        for arquivo in arquivos:
            if not arquivo.endswith(".xlsx"):
                continue

            caminho = os.path.join(raiz, arquivo)

            if arquivo not in mapa_destinos:
                mapa_destinos[arquivo] = []
            mapa_destinos[arquivo].append(caminho)

            if arquivo_esta_aberto(caminho):
                escrever(f"EM USO: {arquivo} ({coord_atual}) — lendo mesmo assim...", "aviso")
                arquivos_em_uso.append(f"{coord_atual} -> {arquivo}")

            for tentativa in range(1, max_tentativas + 1):
                if checar_cancelamento():
                    return False
                try:
                    df = pd.read_excel(caminho)
                    lista_dfs.append(df)
                    escrever(f"OK: {arquivo}", "ok")
                    sucesso += 1
                    break
                except Exception as e:
                    if tentativa < max_tentativas:
                        escrever(f"   Tentativa {tentativa} falhou. Tentando em 3s...", "aviso")
                        time.sleep(3)
                    else:
                        escrever(f"ERRO: {arquivo} — {e}", "erro")
                        arquivos_com_erro.append(f"{coord_atual} -> {arquivo}")
                        erro += 1

    if not lista_dfs:
        escrever("\nNenhum arquivo de resposta encontrado — continuando sem consolidar.", "aviso")
        escrever("   O Excel usara o consolidado existente (mes anterior).", "aviso")
    else:
        try:
            os.makedirs(os.path.dirname(saida), exist_ok=True)
            df_final = pd.concat(lista_dfs, ignore_index=True)
            df_final.to_excel(saida, index=False)
            escrever(f"\nConsolidado salvo em:\n   {saida}", "info")
        except Exception as e:
            escrever(f"\nERRO ao salvar consolidado: {e}", "erro")
            return False

    escrever(f"\n  Sucesso : {sucesso}", "ok")
    escrever(f"  Erros   : {erro}", "erro" if erro > 0 else "normal")

    if arquivos_em_uso:
        escrever(f"\n  Em uso durante a coleta ({len(arquivos_em_uso)}):", "aviso")
        for item in arquivos_em_uso:
            escrever(f"     {item}", "aviso")

    if arquivos_com_erro:
        escrever(f"\n  Falhas definitivas na leitura ({len(arquivos_com_erro)}):", "erro")
        for item in arquivos_com_erro:
            escrever(f"     {item}", "erro")

    if not excel_habilitado:
        escrever(f"\nPartes 2 e 3 desabilitadas para este fluxo.", "aviso")
        escrever(f"   Configure o Excel e mude 'excel_habilitado' para True.", "aviso")
        return True

    if checar_cancelamento():
        return False

    # --- PARTE 2 - EXCEL E MACRO ---
    separador(f"{nome} — Parte 2: Excel e Macro")

    wb    = None
    excel = None
    salvar = False  # so salva a planilha se a atualizacao e a macro terminarem sem erro

    try:
        escrever("Abrindo arquivo Excel...", "info")
        excel = win32com.client.Dispatch("Excel.Application")
        excel.Visible = True
        excel.DisplayAlerts = False
        wb = excel.Workbooks.Open(caminho_excel)
        escrever("Arquivo aberto.", "ok")

        if checar_cancelamento():
            return False

        # Atualiza conexao por conexao, esperando cada uma terminar. Com o RefreshAll em segundo
        # plano, um erro do Power Query (fonte faltando, coluna renomeada) passava calado e a macro
        # rodava com os dados antigos: o Pendente de Abertura ficou parado em 14/10/2026 assim.
        escrever("Atualizando dados (conexao por conexao)...", "info")
        falhas = []
        inicio = time.time()
        for i in range(1, wb.Connections.Count + 1):
            if checar_cancelamento():
                return False
            conn = wb.Connections.Item(i)
            try:
                conn.OLEDBConnection.BackgroundQuery = False
            except Exception:
                pass
            try:
                conn.Refresh()
            except Exception as e:
                falhas.append(conn.Name)
                escrever(f"FALHA ao atualizar {conn.Name}: {e}", "erro")

        if falhas:
            escrever(f"\n{len(falhas)} consulta(s) nao atualizaram. Macro e distribuicao canceladas "
                     "para nao mandar dados antigos aos coordenadores.", "erro")
            escrever("Confira se as fontes do fluxo existem e estao com o nome certo (Fonte de Dados, "
                     "Downloads\\Diária, Base_Usuarios) e rode de novo.", "aviso")
            return False
        escrever(f"Atualizacao concluida em {int(time.time() - inicio)}s, sem erros.", "ok")

        if checar_cancelamento():
            return False

        escrever(f"Executando macro: {nome_macro}", "info")
        excel.Run(nome_macro)
        escrever("Macro executada com sucesso!", "ok")

        wb.Save()
        salvar = True
        escrever("Arquivo salvo.", "ok")

    except Exception as e:
        escrever(f"\nErro na Parte 2: {e}", "erro")
        return False

    finally:
        try:
            if wb:
                wb.Close(SaveChanges=salvar)
            if excel:
                excel.Quit()
            escrever("Excel fechado.", "normal")
        except:
            pass

    if checar_cancelamento():
        return False

    # --- PARTE 3 - DISTRIBUICAO ---
    separador(f"{nome} — Parte 3: Distribuicao")

    previa      = []
    sem_destino = []

    gerados = {}
    for arq in os.listdir(pasta_macro):
        if arq.endswith(".xlsx") and not arq.startswith("~$"):
            gerados[arq] = os.path.join(pasta_macro, arq)

    coords_distribuidos = set()

    for nome_arquivo, lista_caminhos in mapa_destinos.items():
        if nome_arquivo not in gerados:
            continue
        for destino in lista_caminhos:
            try:
                linhas_antes = len(pd.read_excel(destino))
            except:
                linhas_antes = "?"
            previa.append((nome_arquivo, gerados[nome_arquivo], destino, linhas_antes))
            escrever(f"{nome_arquivo}", "info")
            escrever(f"     Destino : {destino}", "normal")
            escrever(f"     Linhas antes da substituicao: {linhas_antes}", "normal")
        coord = encontrar_coordenador(nome_arquivo)
        if coord:
            coords_distribuidos.add(coord)

    for arq, origem in gerados.items():
        if any(arq == p[0] for p in previa):
            continue
        coord = encontrar_coordenador(arq)
        if coord and coord not in coords_distribuidos and coord in mapa_pastas:
            destino = os.path.join(mapa_pastas[coord], arq)
            previa.append((arq, origem, destino, "—"))
            coords_distribuidos.add(coord)
            escrever(f"{arq}", "info")
            escrever(f"     Destino : {mapa_pastas[coord]}", "normal")
            escrever(f"     Vinculado ao coordenador: {coord}", "normal")
        elif coord is None or coord not in mapa_pastas:
            sem_destino.append(arq)
            escrever(f"Gerado sem destino mapeado (sera apagado): {arq}", "aviso")

    todos_gerados = set(
        n for n, o, d, l in previa
    ) | set(sem_destino)

    if not previa:
        escrever("\nNenhum arquivo para distribuir.", "aviso")
        return True

    escrever(f"\n  Total a substituir: {len(previa)} arquivo(s)", "resumo")
    if sem_destino:
        escrever(f"  Sem destino (serao apagados): {len(sem_destino)}", "aviso")
    escrever(f"\n  Confirme no painel para prosseguir com a substituicao.", "resumo")

    # Aguarda confirmacao via WebSocket
    confirmacao_event.clear()
    confirmacao_resultado["confirmar"] = False
    socketio.emit("mostrar_confirmacao")
    confirmacao_event.wait()

    if not confirmacao_resultado["confirmar"]:
        escrever("\nSubstituicao cancelada.", "aviso")
        escrever("Apagando arquivos gerados para limpar o estado...", "info")
        limpar_pasta_macro(pasta_macro, todos_gerados, escrever)
        return False

    escrever("\nIniciando substituicao...", "info")

    sub_sucesso = 0
    sub_erro    = []

    for nome_arquivo, origem, destino, linhas_antes in previa:
        if checar_cancelamento():
            return False
        try:
            shutil.copy2(origem, destino)
            try:
                linhas_depois = len(pd.read_excel(destino))
            except:
                linhas_depois = "?"
            escrever(f"{nome_arquivo}", "ok")
            escrever(f"     Antes: {linhas_antes}  ->  Depois: {linhas_depois} linhas", "normal")
            sub_sucesso += 1
        except Exception as e:
            escrever(f"ERRO ao substituir {nome_arquivo}: {e}", "erro")
            sub_erro.append(nome_arquivo)

    escrever("\nRemovendo arquivos distribuidos da pasta do macro...", "info")
    nomes_para_apagar = todos_gerados - set(sub_erro)
    limpar_pasta_macro(pasta_macro, nomes_para_apagar, escrever)

    separador(f"{nome} — Concluido")
    escrever(f"  Lidos com sucesso   : {sucesso}", "ok")
    escrever(f"  Erros na leitura    : {erro}", "erro" if erro > 0 else "normal")
    escrever(f"  Redistribuidos      : {sub_sucesso}", "ok")
    escrever(f"  Erros distribuicao  : {len(sub_erro)}", "erro" if sub_erro else "normal")

    if sub_erro:
        escrever(f"\n  Verifique manualmente (arquivo mantido na pasta do macro):", "erro")
        for item in sub_erro:
            escrever(f"     {item}", "erro")

    return True


# =================================================================
# ORQUESTRACAO
# =================================================================

def rodar_fluxos_web(fluxos_selecionados):
    global execucao_ativa
    pythoncom.CoInitialize()

    def escrever(msg, tag="normal"):
        socketio.emit("log", {"msg": msg, "tag": tag})

    def set_status(msg, cor):
        socketio.emit("status", {"msg": msg, "cor": cor})

    socketio.emit("execucao_iniciada")
    set_status("Rodando...", "#89b4fa")
    escrever(f"Execucao iniciada: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    escrever(f"Fluxos: {', '.join(f['nome'] for f in fluxos_selecionados)}\n")

    total      = len(fluxos_selecionados)
    concluidos = 0

    for i, fluxo in enumerate(fluxos_selecionados):
        if cancelado.is_set():
            escrever("\nExecucao interrompida antes de iniciar o proximo fluxo.", "aviso")
            break

        set_status(f"Rodando: {fluxo['nome']}...", "#89b4fa")
        socketio.emit("fluxo_progresso", {
            "indice": FLUXOS.index(fluxo),
            "status": "rodando",
        })

        ok = executar_fluxo_web(fluxo, escrever, set_status)

        socketio.emit("fluxo_progresso", {
            "indice": FLUXOS.index(fluxo),
            "status": "concluido" if ok else "erro",
        })

        if ok:
            concluidos += 1

    escrever(f"\n{'='*50}", "separador")
    escrever(f"  RESUMO GERAL", "resumo")
    escrever(f"{'='*50}", "separador")
    escrever(
        f"  Fluxos concluidos : {concluidos} / {total}",
        "ok" if concluidos == total else "aviso",
    )
    escrever(f"{'='*50}\n", "separador")

    if cancelado.is_set():
        set_status("Execucao cancelada pelo usuario.", "#f9e2af")
    elif concluidos == total:
        set_status(f"Tudo concluido! ({concluidos} fluxo(s))", "#a6e3a1")
    else:
        set_status(f"{concluidos}/{total} fluxo(s) concluidos — veja o log", "#f9e2af")

    pythoncom.CoUninitialize()
    execucao_ativa = False
    socketio.emit("execucao_finalizada")


# =================================================================
# ROTAS E EVENTOS SOCKETIO
# =================================================================

@app.route("/")
def index():
    return render_template("index.html", fluxos=FLUXOS, mes=mes, ano=ano)


@socketio.on("iniciar")
def handle_iniciar(data):
    global execucao_ativa
    if execucao_ativa:
        return
    execucao_ativa = True
    cancelado.clear()

    sel = data.get("fluxo", "todos")
    if sel == "todos":
        fluxos_sel = FLUXOS
    else:
        fluxos_sel = [FLUXOS[int(sel)]]

    socketio.start_background_task(rodar_fluxos_web, fluxos_sel)


@socketio.on("parar")
def handle_parar():
    cancelado.set()


@socketio.on("confirmar")
def handle_confirmar():
    confirmacao_resultado["confirmar"] = True
    confirmacao_event.set()


@socketio.on("cancelar_sub")
def handle_cancelar_sub():
    confirmacao_resultado["confirmar"] = False
    confirmacao_event.set()


@socketio.on("limpar_gerados")
def handle_limpar():
    def escrever(msg, tag="normal"):
        socketio.emit("log", {"msg": msg, "tag": tag})

    escrever("\nLimpando arquivos gerados nas pastas dos macros...", "info")
    total = 0
    for fluxo in FLUXOS:
        pasta_macro = os.path.dirname(fluxo["caminho_excel"])
        if not os.path.isdir(pasta_macro):
            continue
        for arq in os.listdir(pasta_macro):
            if arq.endswith(".xlsx") and not arq.startswith("~$"):
                try:
                    os.remove(os.path.join(pasta_macro, arq))
                    escrever(f"  Removido: {arq}  ({fluxo['nome']})", "normal")
                    total += 1
                except Exception as e:
                    escrever(f"  Erro ao remover {arq}: {e}", "aviso")
    if total == 0:
        escrever("Nenhum arquivo gerado encontrado.", "aviso")
    else:
        escrever(f"{total} arquivo(s) removido(s).", "ok")


# =================================================================
# INICIALIZACAO
# =================================================================

if __name__ == "__main__":
    threading.Timer(1.5, lambda: webbrowser.open("http://localhost:5000")).start()
    print("\n  Servidor rodando em http://localhost:5000")
    print("  Pressione Ctrl+C para encerrar.\n")
    socketio.run(app, host="127.0.0.1", port=5000, debug=False, allow_unsafe_werkzeug=True)
