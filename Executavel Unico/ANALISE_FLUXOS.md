# Análise dos fluxos para o Executável Único AK

Data: 13/10/2026. Análise somente leitura — nenhum arquivo dos fluxos foi alterado.
Sem dados pessoais e sem credenciais neste documento.

---

## 1. O que existe hoje

| App | Pasta viva | Entrada | Servidor | Porta | O que faz | Sai para fora? |
|---|---|---|---|---|---|---|
| **Painel Central** | `Fluxo VBA Teste` | `painel.py` | Flask | 5070 | Valida e distribui a base do dia, pré-voo do Power Query, abre os 3 apps | Não |
| **Boletim Supervisores** | `Fluxo Supervisores` | `Menu_Principal.py` | Flask + SSE | 5151 | Gera Comparativo, Gatilho, Zerados, Pontos, Produção por Supervisor / Coordenador / Empresa (PDF via Playwright ou HTML) | **E-mail SMTP Office365** |
| **Fluxos VBA (hub)** | `Fluxo Planilhas\Fluxo Planilhas Satanica\Codigos` | `Fluxo_Planilhas_Web.py` | Flask-SocketIO | 5000 | Consolida respostas do OneDrive → abre Excel (COM) → RefreshAll + macro → distribui um .xlsx por coordenador no OneDrive | **Cópia para OneDrive/Intranet** |
| **Relatório Diária** | `Relatório Diária\Comparativo` | `Codigo\Gerar_Dashboards.py` | `http.server` (stdlib) | 8050 | Dashboard Comparativo do mês + forecast + JSON para o e-mail do CEO | Não (e-mail é manual) |

- **Nenhum .exe existe hoje.** O `Iniciar.spec` (só do hub VBA, onefile) nunca foi compilado nesta máquina.
- **Python real:** só o 3.14.8. PyInstaller 6.22, pywin32, pandas 3.0.6, Flask, Flask-SocketIO, Playwright (+ chromium), calamine, holidays, scipy já instalados.
- **`Fluxo Planilhas\Comparativo\Comparativo` é uma cópia divergente da Diária** — ninguém aponta para ela, mas tem melhorias que a viva não tem (card "Distância para crescer", aba Remoto por consultor) e falta a ela o fallback de leitor que a viva tem. **Precisa de decisão de merge.**

### 1.1 Fluxos VBA (7 planilhas)
| Fluxo | Fontes | Regra principal |
|---|---|---|
| Pendente de Abertura | FVE AK + JGK, Parcial2, `Documents\Diária\Usuários_diario`, Resposta | FVE ≤30 dias em Devolução / Em abertura Web / Etapa Cliente, SLA corrido |
| Pendente de Ativação | `Downloads\Diária\Producao.xlsx`, Resposta | Substatus "pendente ativação/instalação", DIGITADO/REPESCAGEM |
| Não Digitados | FVE (pasta), Parcial2, Base_Usuarios, Resposta | FVE ≤30 dias sem CNPJ na Produção |
| Pendente Credenciamento | `Contas_Pendentes_Credenciamento.xlsx`, Resposta | Só renomeia colunas |
| Confirmação | Parcial2, Resposta | Conta PJ aberta no mês com Confirmação = NÃO |
| Contas Fora SLA | FVE AK (sem JGK), Parcial2, Resposta | Aguardando Liberação/Em Análise, >3 dias úteis, sem abertura |
| Capacity (fora do hub) | Usuarios_Atual | Uma aba por coordenador; termina com MsgBox |

As 6 macros do hub são o mesmo código: "separa a aba Geral em um arquivo por COORDENADOR".

---

## 2. O que se repete entre os fluxos (vira um núcleo comum)

| Lógica | Onde aparece hoje |
|---|---|
| Ler Producao.xlsx (com correção de estilos) | Supervisores, Diária, Pendente Ativação (PQ) |
| Ler FVE AK + JGK | Supervisores (utf-8), Diária (latin-1), 3 PQs |
| Usuários por `DataRef` / último por CPF | Supervisores, Diária (2x), 2 PQs |
| Produção PJ dedup por CNPJ | 3 PQs |
| Dias úteis / feriados | Supervisores (cálculo próprio), Diária (lib `holidays`), validador (`holidays`) |
| Gatilho (Regra 1 / Regra 2, réguas) | Supervisores e Diária — **com diferenças** |
| Time ativo (com/sem férias) | 3 definições diferentes |
| Separar por coordenador | 6 macros VBA idênticas |

**Regras que divergem entre os fluxos** (precisam de uma definição oficial antes de unificar):
1. Gatilho Regra 1: Supervisores aplica a tudo até mai/26 com todos os produtos; Diária só mar–mai com M0/M1/M2.
2. Férias: conta no Comparativo, não conta no Zerados da Diária, regra própria no Supervisores.
3. Conta aberta na Produção: 3 substatus (Diária) vs 4 com "Derivada" (Supervisores).
4. Remoto: por nome de coordenador (Supervisores) vs matrícula/cargo (Diária).
5. Nome do arquivo JGK: `FVE - JGK.csv` vs `FVE JGK.csv`.
6. "Mês atual" nos PQs: janela de 30 dias (Abertura, Não Digitados) vs mês calendário (Confirmação).

---

## 3. Bugs e riscos encontrados (nada foi corrigido)

### Críticos
1. **Senha do e-mail em texto puro** em `Fluxo Supervisores\enviar.py:12-13`. Qualquer cópia/backup leva a senha. Recomendo trocar a senha e guardar no Cofre de Credenciais do Windows.
2. **Não Digitados provavelmente quebrado**: o PQ lê `FVE JGK.csv`, o arquivo real é `FVE - JGK.csv`.
3. **Duplicidade no Pendente de Abertura** continua (Resposta sem `Table.Distinct`), já diagnosticada em 08/10 e não aplicada.
4. **Hub VBA distribui dados velhos se o refresh falhar** (timeout de 120 s sem checagem de erro).
5. **Distribuição de hoje vai travar**: arquivo extra em `Central\Entrada\Claude outputs\`.
6. **Base de 13/10 copiada à mão** para `Downloads\Diária` e `Base_Usuarios`, sem passar pelo validador.

### Importantes
7. Virada de ano na Diária: em janeiro, o "mês anterior" vira dezembro do ano corrente (futuro).
8. Forecast da Diária roda sem `--mes`: escolher outro mês mostra a projeção do mês automático.
9. Forecast usa Produção para contas abertas; o card usa FVE.
10. Fora SLA: CNPJ com zero à esquerda não casa com a Produção; não lê JGK.
11. Gatilho (Supervisores) soma pontos de CANCELADO na classificação; chave por nome (homônimos).
12. Mês de casa com 3 definições diferentes.
13. Histórico do gatilho é gravado mesmo em geração cancelada.
14. `confirmacao_event.wait()` sem timeout trava o hub se o navegador fechar.
15. Pendente de Abertura lê `Documents\Diária\Usuários_diario`, que o distribuidor não alimenta.
16. Pré-voo dá "ok" para pasta com um arquivo novo e outros velhos.
17. Validador cai com exceção (sem laudo) se uma coluna de data vier toda inválida.
18. Hub VBA depende de internet (socket.io por CDN e Google Fonts).

### Para o empacotamento
- Os 3 apps chamam `subprocess([sys.executable, script.py])`: dentro de um .exe, `sys.executable` é o próprio .exe.
- Caminhos via `__file__` (dados, histórico, saídas) iriam para a pasta temporária do PyInstaller.
- Caminhos absolutos de `mateus.ferreira` no Python **e dentro de todas as consultas Power Query**.
- Excel desktop + macros + OneDrive sincronizado são obrigatórios para os fluxos VBA.
- Playwright precisa do Chromium fora do .exe (`PLAYWRIGHT_BROWSERS_PATH`).
- `comparativo_core` lê planilhas no `import` (estado global): não troca de mês sem reiniciar.
- `/tmp` fixo no Supervisores vira `C:\tmp`.
- Requirements do Supervisores pedem pandas 2.2; a máquina tem 3.0.6.

---

## 4. Proposta de arquitetura

### Fase 1 — Executável único sem mexer nos fluxos (rápida, baixo risco)
Um **`AK_Central.exe`** (PyInstaller **onedir**, sem UPX — antivírus corporativo bloqueia menos) que:

1. Traz embutido o Python 3.14 + todas as bibliotecas dos 4 apps (Flask, SocketIO, pandas, openpyxl, calamine, pywin32, holidays, scipy, playwright, jinja2, tkinter).
2. Abre **uma porta só** com o Painel Central (o `painel.py` atual, adaptado) e uma janela de navegador.
3. Roda os apps **a partir das pastas vivas**, sem copiar código: o .exe aceita `AK_Central.exe --run <script.py> [args]` e executa o script com `runpy`. Isso também resolve os `subprocess([sys.executable, ...])` internos da Diária, porque eles passam a chamar o próprio .exe com o caminho do script.
4. Caminhos ficam num `config.json` ao lado do .exe (pasta Documents, OneDrive, Downloads), não no código.
5. Fluxo do dia dentro do painel: **Validar → Auditor (camada 2) → Distribuir → liberar apps**, com a liberação exigindo distribuição feita hoje (hoje só exige laudo).

Vantagem: zero alteração nos fluxos em produção; quando um fluxo for atualizado, o .exe já roda a versão nova.
Limite: continua com 4 servidores internos e com Excel/COM no VBA.

### Fase 2 — Núcleo comum (evolução por fora, módulo por módulo)
1. `ak_core`: um carregador único de Produção / FVE / Usuários / Parcial2, dias úteis, time ativo, gatilho — com as regras oficiais decididas na seção 2.
2. Reescrever os 6 fluxos VBA em pandas (PQ + macro de separar por coordenador viram ~1 função cada) → elimina a dependência de Excel/COM e os caminhos dentro do Power Query.
3. Supervisores e Diária passam a usar o `ak_core`, como blueprints de um Flask só, com fila de tarefas.
4. Validar cada módulo novo comparando a saída com a do fluxo antigo no mesmo dia, antes de desligar o antigo.

---

## 5. Decisões pendentes do Mateus
1. Começar pela Fase 1 (empacotar o que existe) ou ir direto à Fase 2?
2. Comparativo: qual cópia vale (`Relatório Diária` viva ou `Fluxo Planilhas\Comparativo` com as melhorias)?
3. Credencial de e-mail: trocar a senha e mover para o Cofre do Windows?
4. Regras divergentes da seção 2: qual é a oficial em cada uma?
5. Capacity entra no executável?
