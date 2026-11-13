# Comparativo v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Novo modelo `resumo_v2` ("Comparativo v2") no Fluxo Supervisores: o mesmo boletim Comparativo, com layout mobile-first, menos poluição e glossário, nos níveis Supervisor, Coordenador e Empresa.

**Architecture:** O cálculo é o do `resumo` atual (`calculo/calculo_resumo.py`, intocado). Um render novo (`render/render_resumo_v2.py`) transforma o mesmo `kpi` em HTML com templates próprios (`templates/comparativo_v2/`). Coordenador/Empresa reaproveitam `render/render_interativo.py`, que ganha só um parâmetro opcional `shell_template` para usar os shells do v2; os outros 5 modelos seguem nos shells atuais.

**Tech Stack:** Python 3 (Windows), Jinja2 3.1, pandas, Playwright 1.61 com Edge (`channel='msedge'`) para testes de layout, `unittest` da biblioteca padrão (pytest **não** está instalado — não instalar).

**Spec:** `docs/superpowers/specs/2026-10-29-comparativo-v2-design.md` (leia antes de cada tarefa).

**Raiz de trabalho:** `C:\Users\mateus.ferreira\Documents\Fluxo VBA Teste\Fluxo Supervisores - Comparativo v2` — todos os caminhos abaixo são relativos a ela. Não é repositório git: **não há passo de commit**; ao fim de cada tarefa, rode a suíte inteira.

## Global Constraints

- Não alterar nada em `calculo/`. Não alterar o visual/saída dos modelos `resumo`, `gatilho`, `zerados`, `pontos`, `producao`, `completo`.
- **Nunca** chamar envio de e-mail (`enviar.py`, `_enviar*`) em teste ou script; saídas de teste só em pasta temporária (`tempfile.mkdtemp()`), nunca em `dashboards/`.
- HTML autocontido: CSS e JS inline, **sem** URL externa (`http://`/`https://` proibidos no HTML gerado, exceto em texto do rodapé, que não tem).
- Tokens de cor (spec §6): fundo `#F7F8FA`, superfície `#FFFFFF`, borda `#E4E7EC`, texto `#101828`, texto secundário `#5B6576`, destaque `#1D4ED8`, positivo `#067647`, negativo `#B42318`, neutro `#667085`, fundo da projeção `#FFF8EB`.
- Tipografia: `Inter, system-ui, -apple-system, "Segoe UI", sans-serif`; pesos 400 e 600 apenas; escala 12/14/16/20/32 px; números com `font-variant-numeric: tabular-nums`.
- Verde/vermelho só para direção e sempre com seta SVG + sinal + texto. Alvos de toque ≥ 44px. Foco visível. `prefers-reduced-motion` respeitado. Só tema claro.
- Sem rolagem lateral da página em 375–1280px; só o gráfico diário rola dentro do próprio bloco.
- Rótulos de exibição: "Contas abertas" (sem "Portal AK"), "Credenciamento", "Indicações"; colunas "Var. ritmo" e "Proj. mês".
- Números no padrão BR: milhar com ponto, decimal com vírgula, 1 casa nas variações (`fmt_br` / `fmt_int` de `render/render.py`).
- Arquivos de saída do v2: `ComparativoV2_<Mes>_<Ano>_<slug>.html`, `ComparativoV2_<Mes>_<Ano>_Coordenador_<slug>.html`, `ComparativoV2_<Mes>_<Ano>_Empresa_<Bloco>.html`.

## Review Focus

1. **Linha com mês anterior = 0** (consultor novo): Proj. mês deve mostrar "novo" (sem % infinito), e a ordenação não pode quebrar — teste em Task 2.
2. **Mês com dias úteis diferentes** (novembro 19 × outubro 21): a frase de margem de empate muda de forma; testar as 3 formas com `base` sintético — Task 2.
3. **Filtro que esconde todas as linhas** (supervisor sem equipe na aba): hero e Total devem mostrar 0 e variação neutra, sem `NaN` — Task 5.
4. **Nome longo** (ex.: "LEANDRO AUGUSTO DE PONTES FIDELIS") em 390px: não pode gerar rolagem lateral — Task 4 (fixture tem esse nome no nível Empresa; Task 5 cobre).
5. **Credenciamento sem dado no mês** (`periodo_cred` caindo no fallback de indicações): bloco de ritmo deve mostrar o período usado sem quebrar — Task 2.

---

### Task 1: Fixture de dados e harness de testes

**Files:**
- Create: `dev/gerar_fixture_v2.py`
- Create: `tests/__init__.py` (vazio), `tests/util_v2.py`
- Create (gerado): `tests/fixtures/kpis_v2.pkl`

**Interfaces:**
- Produces: `tests/util_v2.py` com
  - `carrega_fixture() -> dict` com chaves `'ano'`, `'mes'`, `'kpi_supervisor'`, `'kpi_coordenador'`, `'kpi_empresa'`, `'sup_kpis'` (lista de `(coord_nome, sup_nome, kpi_sup)` do bloco Presencial) — kpis exatamente como `calculo_resumo` devolve.
  - `abre_pagina(html: str, largura: int) -> (browser, page)` (Playwright, Edge headless, `device_scale_factor=1`), e `fecha(browser)`.
  - `tem_rolagem_lateral(page) -> bool` = `document.documentElement.scrollWidth > window.innerWidth`.

- [ ] **Step 1:** `dev/gerar_fixture_v2.py`: carrega dados como `app_web/app_headless.BoletimAppHeadless` (espera `_dados_prontos`), escolhe o supervisor **"RAFAEL LEMOS QUINTANILHA"** (fallback: primeiro supervisor ATIVO com equipe), o coordenador **"MARCIO SCKIO"**, e o bloco Empresa **Presencial**; calcula com `calculo_resumo.kpis_resumo_supervisor/_coordenador/_empresa` (mesmos argumentos que `interface.py` usa, incluindo `usr_anterior=app._usr_anterior`) e grava `tests/fixtures/kpis_v2.pkl` com `pickle`. Não gera HTML, não envia nada.
- [ ] **Step 2:** Rodar `python dev/gerar_fixture_v2.py` → arquivo criado, imprime os 3 títulos e nº de linhas de cada `tabela_comparativa`.
- [ ] **Step 3:** Teste `tests/test_fixture.py::test_fixture_tem_projecao`: carrega a fixture e assert que `kpi_supervisor['tabela_totais']` tem `contas_proj`, `contas_cheio`, `contas_proj_variacao` e que `kpi_empresa['tabela_comparativa']` tem ≥ 1 linha.
- [ ] **Step 4:** `python -m unittest discover -s tests -v` → PASS.

---

### Task 2: Componentes do v2 (funções puras)

**Files:**
- Create: `render/render_resumo_v2.py`
- Test: `tests/test_componentes_v2.py`

**Interfaces:**
- Consumes: fixture (Task 1); `calculo.calculo_resumo.base_projecao(periodo)` → `(n_du, du_mes, du_ant, (ini_ant, fim_ant))` e `margem_empate(base) -> float`; `render.render.fmt_br, fmt_int, MESES`.
- Produces (todas `-> str` de HTML, sem `<html>`/`<body>`):
  - `seta_variacao(v: float | None, novo: bool = False) -> str` — `<span class="v2-var up|down|flat">` + SVG + texto `"+1,1%"`/`"−0,1%"`/`"0,0%"`; `novo=True` → texto `"novo"` classe `up`.
  - `frase_empate(base: tuple, mes_atual: str, mes_ant: str) -> str` — as 3 formas da spec §3 item 3 (usar `margem_empate`; valor com vírgula, ex. `+10,5%`).
  - `hero_html(totais: dict, base_contas: tuple, mes_atual: str, mes_ant: str) -> str` — 3 cards na ordem Contas abertas (classe `v2-card--principal`), Credenciamento, Indicações. Cada card: projeção arredondada (`fmt_int(round(proj))`), seta da Proj. mês contra `<m>_cheio`, texto `"vs {cheio} em {mes_ant} fechado"`, linha `"Ritmo nos mesmos dias úteis"` + seta da `<m>_variacao`, e `glossario_botao('proj')`. Elementos recalculáveis com `data-v2="<m>-proj"`, `data-v2="<m>-cheio"`, `data-v2-var="<m>-proj"`, `data-v2-var="<m>-ritmo"`.
  - `ritmo_html(totais: dict, periodos: dict) -> str` — 1 linha por métrica: `"{ant} → {atual}"` + `falta N` / `+N além` / `igualou` + período (`dd/mm a dd/mm`) de `periodos['indic'|'contas'|'cred']`.
  - `barra_fve_html(totais_fve: dict, pct: dict) -> str` — barra empilhada com 5 segmentos (ordem `aberta, banco, ak, web, negada`, largura = pct) + legenda com quantidade e `%`.
  - `grafico_html(chart: list) -> str` — envolve `render_resumo.build_chart_resumo_html(chart)` em `<div class="v2-grafico" tabindex="0">` (rolável).
  - `linhas_html(linhas: list) -> str` — 1 `<tr>` por linha com os mesmos `data-*` do v1 (`render_resumo._attrs_totais`) **mais** `data-contas-pv`, `data-cred-pv`, `data-indic-pv` (= `<m>_proj_variacao`, ou `-9999` quando `<m>_cheio == 0`) e `data-nome`. Células: nome+status; para cada métrica na ordem **Contas, Credenciamento, Indicações**: anterior, atual, Var. ritmo, Proj. mês (`proj x cheio` + seta). Cada `<td>` de métrica leva `data-grupo="Contas abertas|Credenciamento|Indicações"` e `data-rotulo` (`"{mes_ant}"`, `"{mes_atual}"`, `"Var. ritmo"`, `"Proj. mês"`) para o layout de cartão.
  - `total_html(totais: dict) -> str` — `<tr class="v2-total linha-total-dash">` com os mesmos valores e alvos recalculáveis (`data-card="<m>-ant|<m>-atual|<m>-proj|<m>-cheio"`, `data-card-var="<m>"`, `data-card-proj="<m>"` — mesmos nomes que o JS do v1 já entende).
  - `ordena_linhas(linhas: list) -> list` — ordem padrão: `contas_proj_variacao` crescente; linhas com `contas_cheio == 0` no fim; desempate por nome.

- [ ] **Step 1: testes** em `tests/test_componentes_v2.py`:
  - `test_seta_variacao_formatos`: `seta_variacao(1.1)` contém `"+1,1%"` e `up`; `(-0.1)` contém `"0,1%"` e `down`; `(0)` contém `"0,0%"` e `flat`; `(None, novo=True)` contém `"novo"`.
  - `test_frase_empate_tres_formas`: base `(10, 19, 21, ...)` → contém `"+10,5%"` e `"para empatar"`; `(10, 22, 21, ...)` → contém `"abaixo"`; `(10, 21, 21, ...)` → contém `"ritmo igual fecha igual"`.
  - `test_hero_ordem_e_valores` (fixture supervisor): índice de `"Contas abertas"` < `"Credenciamento"` < `"Indicações"`; contém `fmt_int(round(totais['contas_proj']))` e `fmt_int(totais['contas_cheio'])`.
  - `test_linhas_atributos` (fixture empresa): nº de `<tr ` == nº de linhas; cada linha tem `data-contas-proj`, `data-contas-pv`, `data-grupo="Contas abertas"`.
  - `test_cheio_zero_vira_novo`: linha sintética com `contas_cheio=0, contas_proj=5` → `linhas_html` contém `"novo"` e `data-contas-pv="-9999"`; `ordena_linhas` a põe no fim.
  - `test_ritmo_periodo_fallback`: `periodos['cred']` igual a `periodos['indic']` → `ritmo_html` não levanta e mostra o período.
  - `test_sem_url_externa`: nenhum dos HTMLs acima contém `http`.
- [ ] **Step 2:** `python -m unittest tests.test_componentes_v2 -v` → FAIL (módulo não existe).
- [ ] **Step 3:** Implementar `render/render_resumo_v2.py` (só funções, sem Jinja). Como a Task 3 roda em paralelo, `hero_html` recebe o botão por parâmetro: assinatura final `hero_html(totais, base_contas, mes_atual, mes_ant, botao=lambda chave: '')`; a Task 4 passa `glossario_botao`. Este módulo **não** importa `render.glossario_v2`.
- [ ] **Step 4:** testes → PASS; suíte inteira → PASS.

---

### Task 3: Glossário (textos + botão (?))

**Files:**
- Create: `render/glossario_v2.py`
- Create: `templates/comparativo_v2/_glossario.html`
- Test: `tests/test_glossario_v2.py`

**Interfaces:**
- Produces:
  - `render/glossario_v2.py`: `TERMOS: dict[str, tuple[str, str]]` (chave → (título, definição)) com as chaves **`proj`, `ritmo`, `empate`, `falta`, `dias_uteis`, `indicacoes`, `contas`, `cred`, `status_fve`, `totais`** e os textos da spec §5 (pode polir a redação, sem mudar o sentido); `glossario_botao(chave: str) -> str` → `<button type="button" class="v2-q" aria-expanded="false" aria-controls="v2-q-{chave}-{n}" aria-label="O que é {título}?">?</button><span role="tooltip" id="..." class="v2-tip" hidden>{definição}</span>` (`n` = contador do módulo para ids únicos); `secao_glossario_html(exemplo: dict) -> str` renderiza `_glossario.html`.
  - `_glossario.html`: seção `<section id="como-ler" class="v2-glossario">` com título "Como ler este boletim", `<dl>` com os 10 termos e um exemplo numérico usando `exemplo = {'mes_atual','mes_ant','du_mes','du_ant','atual','n','proj','cheio'}`.

- [ ] **Step 1: testes**: `test_dez_termos` (len 10, chaves exatas); `test_botao_acessivel` (contém `aria-expanded="false"`, `aria-controls`, `role="tooltip"`, `hidden`; dois botões da mesma chave têm ids diferentes); `test_secao_tem_todos` (cada título aparece na seção; exemplo com `{'mes_atual':'novembro','mes_ant':'outubro','du_mes':19,'du_ant':21,'atual':800,'n':10,'proj':1520,'cheio':1600}` mostra `"1.520"` e `"1.600"`).
- [ ] **Step 2:** rodar → FAIL. **Step 3:** implementar. **Step 4:** rodar → PASS; suíte → PASS.

---

### Task 4: Página do nível Supervisor (+ estilo)

**Files:**
- Create: `templates/comparativo_v2/pagina.html`, `templates/comparativo_v2/_estilo.html`
- Modify: `render/render_resumo_v2.py` (adiciona a função de página)
- Test: `tests/test_pagina_v2.py`

**Interfaces:**
- Consumes: Task 2 e Task 3.
- Produces: `render_html_resumo_v2(kpi: dict, ano: int, mes: int) -> str` — **mesma assinatura** de `render_resumo.render_html_resumo`; HTML completo com **um** `<style>` e um `<body>` (o `render_interativo` extrai `<style>` e `<body>` por regex — manter `<body>…</body>` e um único `<style>…</style>`). Blocos na ordem da spec §3 (1→8). A lista usa `ordena_linhas`, mostra o Total no topo (cartão) e no fim da tabela (`total_html`). Botão "Como ler" no cabeçalho → `href="#como-ler"`. Para o nível Empresa (`titular['nivel']=='empresa'`), cabeçalho "Visão {projeto} · Empresa" como no v1.
- `_estilo.html`: tokens da seção Global Constraints; layout coluna única < 900px, cards lado a lado e tabela ≥ 900px; < 900px cada `tr` vira cartão (grid 3 colunas por grupo; a célula Proj. mês ocupa a linha inteira do grupo; rótulos via `td::before{content:attr(data-rotulo)}` e nome do grupo via `data-grupo`); `.v2-grafico{overflow-x:auto}`; `.v2-tip` balão posicionado abaixo do botão, largura máx. `min(280px, 90vw)`.

- [ ] **Step 1: testes** (fixture supervisor e empresa):
  - `test_paridade_numeros`: para cada linha e para os totais, todo `data-*` de `_attrs_totais` presente no v1 (`render_resumo.build_rows_comparativa_html`) aparece com o **mesmo valor** no HTML do v2.
  - `test_ordem_blocos`: índices crescentes de `"Fechamento projetado"`, `"Ritmo nos mesmos dias úteis"`, `"Indicações no FVE"`, `"Equipe"`, `"Como ler este boletim"` (título da lista é sempre "Equipe"; o subtítulo diz "por consultor"/"por supervisor"/"por coordenador" conforme `kpi['linha_label']`).
  - `test_um_style_um_body`: exatamente 1 `<style>` e 1 `<body`; sem `http`.
  - `test_sem_rolagem_lateral` (Playwright): HTML do supervisor e da empresa em 390, 768 e 1280px → `tem_rolagem_lateral` False; e em 390px o nome mais longo da fixture empresa está visível sem corte horizontal (`el.scrollWidth <= el.clientWidth + 1`).
  - `test_tooltip_toque` (Playwright, 390px): clicar no primeiro `.v2-q` → seu tooltip visível e `aria-expanded="true"`; `Escape` → oculto.
- [ ] **Step 2:** rodar → FAIL. **Step 3:** implementar (JS do balão inline na página, ~30 linhas: toggle por clique, fecha em Esc e clique fora; sem animação se `prefers-reduced-motion`). **Step 4:** PASS; suíte → PASS.
- [ ] **Step 5:** salvar prints 390/1280 do supervisor em pasta temporária e anexar os caminhos no relatório da tarefa.

---

### Task 5: Shells interativos do v2 (Coordenador e Empresa)

**Files:**
- Modify: `render/render_interativo.py` — `render_html_interativo(..., shell_template='interativo_shell.html')` e `render_html_dashboard(..., shell_template='dashboard_shell.html')`; trocar o nome fixo do `get_template` pelo parâmetro. Nada mais muda.
- Create: `templates/comparativo_v2/shell_interativo.html` (cópia de `templates/interativo_shell.html` com o visual do v2), `templates/comparativo_v2/shell_dashboard.html` (cópia de `templates/dashboard_shell.html` com o visual do v2), `templates/comparativo_v2/_interacao.html` (JS do v2 incluído nos dois shells).
- Modify: `render/render_resumo_v2.py` — `thead_v2(kpi, rotulo: str) -> str`, `hero_aba_html(totais, base_contas, mes_atual, mes_ant) -> str` (hero recalculável para as abas filtradas).
- Test: `tests/test_shell_v2.py`

**Interfaces:**
- Consumes: Task 4.
- Produces: shells que recebem **o mesmo contexto** dos shells atuais (mesmas variáveis Jinja) — a lógica JS de abas, filtros, ordenação e `recalcularTotalComparativa`/`somarAtributosDeLinhas` é **copiada** dos shells atuais (inclusive o trecho `data-card-proj` adicionado em 29/10); `_interacao.html` acrescenta: (a) "Ordenar por ▾" (`<select class="v2-ordenar">` com opções Proj. contas `data-contas-pv`, Proj. credenciamento `data-cred-pv`, Proj. indicações `data-indic-pv`, Var. ritmo contas (calcula de `data-contas-atual`/`-ant`), Nome `data-nome`), reordenando só as linhas visíveis e mantendo `.linha-total-dash` no fim; (b) recálculo do `hero_aba_html` da aba a partir das linhas visíveis (`[data-v2]` = soma; `[data-v2-var]` = `(proj−cheio)/cheio` ou `(atual−ant)/ant`, 1 casa, `cheio==0` → `"novo"`, tudo 0 → `0,0%` neutro); (c) os balões (?) (mesma lógica da Task 4) dentro do shell.
- Abas por nível = **as mesmas do v1** (não criar abas novas): Coordenador = Geral + painel por supervisor (`render_html_interativo`, `mostrar_aba_consultor=False`); Empresa/Presencial = Geral + Por Supervisor + Por Consultor; Empresa/Remoto = Geral + Por Consultor (`render_html_dashboard`).
- `thead_v2`: mesmas 1 + 12 colunas da Task 2 (Contas, Credenciamento, Indicações × anterior/atual/Var. ritmo/Proj. mês), cabeçalhos clicáveis só ≥ 900px.

- [ ] **Step 1: testes**:
  - `test_outros_modelos_inalterados`: `render_html_dashboard`/`render_html_interativo` chamados **sem** `shell_template` produzem HTML byte-a-byte igual ao de antes da mudança (capturar a saída de referência no início do teste com o template padrão lido do disco — comparar `get_template` usado == `'dashboard_shell.html'`/`'interativo_shell.html'` via mock de `Environment.get_template`).
  - `test_filtro_recalcula_total` (Playwright 1280px, HTML Empresa montado com `render_html_dashboard(..., shell_template='comparativo_v2/shell_dashboard.html')` a partir da fixture `sup_kpis`, usando `monta_aba_supervisores`/`monta_aba_consultores` com `linhas_html`, `thead_v2`, `total_html`): escolher o 1º coordenador no filtro → Total `contas-proj` == `round(soma de data-contas-proj das linhas visíveis)`.
  - `test_filtro_vazio_sem_nan`: forçar filtro que esconde tudo (supervisor inexistente via JS) → nenhum texto `NaN` na página, hero com `0`.
  - `test_ordenar_proj_contas`: selecionar "Proj. contas" → `data-contas-pv` das linhas visíveis em ordem crescente; Total continua último.
  - `test_sem_rolagem_lateral_shell`: 390/768/1280 nas abas Geral e Por Consultor → sem rolagem lateral.
- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** PASS; suíte → PASS.

---

### Task 6: Integração no app + verificação de ponta a ponta

**Files:**
- Modify: `interface.py`
- Create: `dev/comparar_v1_v2.py`
- Modify: `docs/DOCUMENTACAO.md` (nova seção "Comparativo v2")
- Test: `tests/test_integracao_v2.py`

**Interfaces:**
- Consumes: Tasks 4 e 5.
- `interface.py`:
  - `MODELOS`: acrescentar `('resumo_v2', 'Comparativo v2', 'Comparativo com layout para celular, projeção do mês no topo e glossário.')` logo após `resumo`; `ROTULO_SUPERVISOR_HTML['resumo_v2'] = 'Comparativo'`; `MODELOS_INTERATIVOS` inclui `'resumo_v2'`; o dicionário de rótulos da linha ~97 e o da linha ~1825 ganham `'resumo_v2': 'Comparativo v2'`.
  - Em todo `modelo == 'resumo'` que decide **cálculo** ou `usr_anterior`, usar `modelo in ('resumo', 'resumo_v2')`.
  - Nos 3 níveis, quando `modelo == 'resumo_v2'`: usar `render_html_resumo_v2`, `linhas_html`/`total_html` no lugar de `build_rows_comparativa_html`/`build_row_totais_html`, `thead_v2` no lugar de `thead_resumo*`, `hero_aba_html` no lugar de `build_saldo_card_html`, e `shell_template='comparativo_v2/shell_interativo.html'` (Coordenador) / `'comparativo_v2/shell_dashboard.html'` (Empresa); nomes de arquivo com prefixo `ComparativoV2_` (Global Constraints). O gráfico por coordenador/supervisor continua via `monta_chart_switch` com `build_chart_resumo_html` (o CSS do v2 estiliza as mesmas classes).
- `dev/comparar_v1_v2.py <pasta_v1> <pasta_v2>`: para cada par de arquivos (mesmo sufixo), extrai todos os `data-(indic|contas|cred)-(ant|atual|proj|cheio)` por `data-sup`/`data-coord`/linha e reporta diferenças; sai com código 1 se houver alguma.

- [ ] **Step 1: teste** `test_integracao_v2.py::test_tres_niveis_geram_e_batem`: usa `app_web.app_headless.BoletimAppHeadless` com `interface.PASTA_SAIDA` = `tempfile.mkdtemp()` (duas pastas: v1 e v2); gera `resumo` e `resumo_v2` para `empresa`, `coordenador` filtro `MARCIO SCKIO` e `supervisor` filtro `MARCIO SCKIO`; assert `_ultima_geracao['falhas'] == []` nos 6 lotes, arquivos `ComparativoV2_*` existem, e `dev/comparar_v1_v2.py` retorna 0. **Nunca** chamar `_enviar*`. (Teste lento, ~3–5 min: marcar com `@unittest.skipUnless(os.environ.get('V2_E2E'), ...)` e rodar explicitamente.)
- [ ] **Step 2:** `set V2_E2E=1` e rodar → FAIL. **Step 3:** implementar. **Step 4:** PASS; suíte rápida (sem `V2_E2E`) → PASS.
- [ ] **Step 5:** gerar prints lado a lado v1 × v2 (390 e 1280px; Supervisor, Coordenador, Empresa) em `docs/superpowers/prints-v2/` e escrever a seção da DOCUMENTACAO (o que é o v2, arquivos, como gerar, que `calculo/` é compartilhado com o v1).

---

## Ordem de execução com agentes

- Task 1 → (Task 2 ∥ Task 3) → Task 4 → (Task 5 ∥ preparação da Task 6: só `dev/comparar_v1_v2.py`) → Task 6.
- Revisão (spec + código) ao fim de cada tarefa; revisão final do conjunto antes de apresentar ao Mateus.
