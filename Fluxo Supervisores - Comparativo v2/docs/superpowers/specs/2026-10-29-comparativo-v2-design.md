# Comparativo v2 — redesign responsivo do boletim Comparativo (Fluxo Supervisores)

Data: 2026-10-29 · Autor: Mateus (AK) com Claude · Status: aguardando revisão

## 1. Objetivo

Redesenhar o boletim **Comparativo** do Fluxo Supervisores (o que vai por e-mail para
supervisores e coordenadores) para:

1. ser lido com conforto no **celular** (o link chega por e-mail);
2. ter **menos poluição visual**;
3. trazer um **glossário** que explique as métricas (Var. ritmo, Proj. mês, margem de empate etc.)
   de forma que supervisores e coordenadores entendam sozinhos.

A primeira pergunta que a página responde é: **"vou fechar o mês acima ou abaixo do mês passado?"**

### O que o usuário pediu × o que é premissa

| Pedido explícito | Premissa (validada na conversa) |
|---|---|
| Layout responsivo para mobile | Números e regras de cálculo **não mudam** (mesmos do v1 de 29/10, com Proj. mês) |
| Menos poluição visual | Trabalho em **cópia**: `Fluxo VBA Teste\Fluxo Supervisores - Comparativo v2` |
| Glossário das métricas | Original e a cópia `Front Responsivo` não são tocados |
| Foco em design | Promoção para produção só com aval do Mateus |

### Fora de escopo
- Outros boletins (Completo, Gatilho, Zerados, Pontos, Produção) — continuam no visual atual.
- Dashboard Comparativo do Relatório Diária.
- Textos de e-mail.
- Qualquer mudança em `calculo/` (inclusive o rótulo "Contas Abertas · Portal AK", cuja fonte real é o FVE —
  no v2 o rótulo de exibição passa a dizer só "Contas abertas", sem citar fonte; a fonte vai para o glossário).

## 2. Abordagem escolhida (A)

Um **modelo novo** no app, `resumo_v2` ("Comparativo v2"), ao lado do `resumo` atual:

- templates, CSS e render **próprios** do v2;
- reaproveita `calculo_resumo` sem alteração (mesmos `kpi`, `tabela_comparativa`, `tabela_totais`);
- shell interativo **próprio** para Coordenador/Empresa, reaproveitando só a *lógica* de filtro,
  ordenação e recálculo de total (não o visual do `dashboard_shell.html`, que é compartilhado por 5 modelos);
- permite gerar v1 e v2 lado a lado para comparar.

Descartadas: (B) redesenhar no lugar — afeta os outros 5 modelos via shell compartilhado e impede o antes/depois;
(C) SPA alimentada por JSON — reescrita grande, foge do formato HTML autocontido que vai no e-mail.

## 3. Estrutura da página (mobile-first)

Coluna única no celular; em telas ≥ 900px os cards ficam lado a lado e a lista vira tabela.
Largura máxima do conteúdo: 1120px.

Ordem dos blocos:

1. **Cabeçalho compacto** — nome do titular, papel (Supervisão/Coordenação/Visão Empresa), projeto,
   coordenação (quando houver), "Atualizado até DD/MM · N de M dias úteis", nº de consultores ativos,
   botão **"Como ler"** (âncora para o glossário).
2. **Fechamento projetado** (hero) — três cards:
   - **Contas abertas** (card principal, maior): projeção do mês em destaque, variação contra o mês anterior
     fechado (seta + %), "vs X em <mês> fechado", e embaixo, menor, "Ritmo nos mesmos dias úteis: ±Y%".
   - **Credenciamento** e **Indicações** (cards menores, lado a lado no celular): mesma estrutura, compacta.
   - Cada card tem o ícone **(?)** com a definição.
3. **Margem de empate** — uma linha logo abaixo dos cards:
   - mês atual com menos DUs: "Novembro tem 19 dias úteis contra 21 de outubro: para empatar, o ritmo diário
     precisa ficar +10,5% acima da média de outubro."
   - mais DUs: "… empata mesmo com ritmo até X% abaixo …"; iguais: "… ritmo igual fecha igual."
4. **Ritmo nos mesmos dias úteis** — substitui o card "Quanto falta para igualar". Uma linha por métrica:
   "Contas · set 833 → out 832 · falta 1" (ou "+46 além" / "igualou"), com o período de cada métrica
   (as janelas diferem: indicações/contas até ontem, credenciamento até a data do Portal).
5. **Indicações no FVE** — os 5 cards de status viram **uma barra empilhada** (Conta Aberta, Resp. Banco,
   Resp. AK, Em Abertura Web, Derivada/Negada) + legenda com quantidade e %. Abaixo, o **gráfico diário**
   (indicações empilhadas por status + credenciamento), que no celular **rola na horizontal dentro do bloco**.
6. **Equipe** — lista por consultor (Supervisor) / supervisor (Coordenador) / coordenador ou supervisor (Empresa):
   - celular: um cartão por linha com nome + status e três linhas (Contas, Credenciamento, Indicações),
     cada uma com: atual, Var. ritmo, Proj. mês (projeção × fechado e %);
   - tela grande: tabela agrupada (mesmas colunas do v1: anterior, atual, Var. ritmo, Proj. mês por métrica);
   - **Total da equipe** aparece no topo da lista (cartão destacado) e como última linha na tabela;
   - ordenação padrão: **pior variação da projeção de contas primeiro**; controle "Ordenar por ▾" com:
     Proj. contas, Proj. credenciamento, Proj. indicações, Var. ritmo contas, Nome.
7. **Como ler este boletim** (glossário, §5) — inclui as notas que hoje ficam soltas acima da tabela.
8. Rodapé — "Comparativo gerado em …· Confidencial".

## 4. Níveis e interatividade

- **Supervisor**: página única (§3). Arquivo HTML como hoje no `Front Responsivo`.
- **Coordenador** e **Empresa**: abas **Geral / Por Supervisor / Por Consultor** mantidas.
  - Filtros de Coordenador/Supervisor mantidos; no celular viram `<select>` em largura total.
  - Ordenação: cabeçalho clicável na tabela (≥ 900px) e "Ordenar por ▾" (sempre visível no celular).
  - Ao filtrar, **cards do hero, linha de ritmo e Total** são recalculados a partir das linhas visíveis
    (mesma soma de `data-*` do v1: `-ant`, `-atual`, `-proj`, `-cheio`).
  - A variação recalculada usa as mesmas fórmulas do Python (`_variacao`), arredondada a 1 casa.

## 5. Glossário

Duas formas de acesso:
- **(?)** ao lado de cada métrica: botão que abre um balão com a definição curta (toque no celular,
  clique/teclado no desktop; fecha com Esc, toque fora ou no próprio botão). Implementação: `<button>`
  com `aria-expanded` + `<div role="tooltip">`; sem bibliotecas.
- Seção **"Como ler este boletim"** no fim, com todas as definições e um exemplo numérico.

Termos (texto final revisado na implementação, mantendo o sentido):

| Termo | Definição |
|---|---|
| Proj. mês | Média por dia útil do mês atual × dias úteis do mês, comparada com o mês anterior **fechado**. Responde "vou fechar acima ou abaixo?". |
| Var. ritmo | Compara os **mesmos N dias úteis** nos dois meses. Mostra se o ritmo está melhor, não o fechamento. |
| Margem de empate | Quanto o ritmo diário precisa superar a média do mês anterior para empatar, quando os meses têm dias úteis diferentes (ex.: 19 × 21 → +10,5%). |
| Falta / além | Diferença em unidades nos mesmos dias úteis: quantas faltam para igualar o mês anterior naquele ponto. |
| Dias úteis | Segunda a sexta, sem feriados nacionais oficiais (régua única com o Comparativo do Relatório Diária). |
| Indicações | CNPJs indicados no FVE (Parceiro Santander) pela data de indicação; nunca conta o dia de hoje. |
| Contas abertas | Indicações com status Conta Aberta no FVE, pela data da última atualização. |
| Credenciamento | Credenciamentos (Digitado/Repescagem/Validado) no Portal AK pela data de credenciamento; atualiza com atraso, por isso tem janela própria. |
| Status do FVE | Conta Aberta, Resp. Banco, Resp. AK, Em Abertura Web, Derivada/Negada — situação atual de cada indicação. |
| Por que os totais podem não bater | Produção pessoal de quem lidera e de desligados entra nos totais mas não vira linha na lista. |

## 6. Sistema visual

- Tokens em `:root`: fundo `#F7F8FA`, superfície `#FFFFFF`, borda `#E4E7EC`, texto `#101828`,
  texto secundário `#5B6576`, destaque único (azul AK) `#1D4ED8`, positivo `#067647`, negativo `#B42318`,
  neutro `#667085`; fundo da projeção `#FFF8EB` (mesmo tom âmbar já usado na coluna Proj. mês).
- Verde/vermelho **só para direção**, sempre com seta (SVG inline) + sinal + texto — nunca só cor.
- Tipografia: pilha de sistema (`Inter` se disponível, senão `system-ui`), **2 pesos** (400 e 600),
  escala 12 / 14 / 16 / 20 / 32; números com `font-variant-numeric: tabular-nums`.
- Espaçamento em múltiplos de 4/8; cards com borda de 1px e raio 12px; sem sombras fortes, sem gradientes.
- Só tema claro.
- Alvos de toque ≥ 44px; foco visível em todos os controles.
- `prefers-reduced-motion`: sem animações (só transição de opacidade do balão do glossário, desligada se reduzido).
- Sem dependências externas: HTML autocontido (CSS e JS inline), igual ao v1.

## 7. Arquitetura e arquivos

Na cópia `Fluxo Supervisores - Comparativo v2`:

| Arquivo | Papel |
|---|---|
| `render/render_resumo_v2.py` (novo) | Monta o contexto do v2 a partir do mesmo `kpi` do v1: hero, ritmo, barra FVE, gráfico, lista (cartões + tabela), glossário. Funções puras (kpi → HTML/ctx). |
| `templates/comparativo_v2/pagina.html` (novo) | Página do nível Supervisor e conteúdo da aba Geral. |
| `templates/comparativo_v2/_estilo.html` (novo) | CSS do v2 (tokens §6). |
| `templates/comparativo_v2/_glossario.html` (novo) | Seção "Como ler" + textos dos balões (fonte única dos textos). |
| `templates/comparativo_v2/_interacao.html` (novo) | JS: balões (?), ordenação, filtros, recálculo de hero/ritmo/Total. |
| `templates/comparativo_v2/shell.html` (novo) | Shell com abas para Coordenador/Empresa. |
| `interface.py` (alterado) | Registra `resumo_v2` em `MODELOS`, rótulos e `MODELOS_INTERATIVOS`; nos ramos de geração dos 3 níveis, quando `modelo == 'resumo_v2'`, usa o cálculo do `resumo` e o render v2. Saída: `ComparativoV2_<Mes>_<Ano>_<...>.html`. |

`calculo/` não é alterado. O `resumo` (v1) continua gerando igual.

## 8. Testes e aceite

1. **Paridade de números** (automático): para os 3 níveis, com os dados de 29/10, todo valor exibido no v2
   (anterior, atual, Var. ritmo, Proj. mês, fechado, totais, falta/além, status FVE) é igual ao do v1.
   Script compara os `data-*` e os números renderizados das duas saídas.
2. **Responsivo** (automático, Playwright/Edge): prints em **390, 768 e 1280px** dos 3 níveis;
   falha se `document.documentElement.scrollWidth > innerWidth` (sem rolagem lateral da página).
3. **Interação** (automático): no dashboard da Empresa, filtrar por um coordenador → hero e Total iguais à
   soma das linhas visíveis; ordenar por "Proj. contas" → ordem crescente de variação; balão (?) abre/fecha
   com toque e Esc.
4. **Revisão visual** (manual, Mateus/Andressa): prints lado a lado v1 × v2.
5. **Segurança operacional**: os testes geram arquivos só em pasta temporária e **nunca** chamam envio de e-mail.

Aceite: 1–3 passam e o Mateus aprova os prints do item 4.

## 9. Execução com agentes

Após aprovação desta spec e do plano: execução por subagentes (superpowers:subagent-driven-development),
com tarefas independentes em paralelo quando não compartilham arquivos:
- Agente 1 — `render_resumo_v2.py` + `pagina.html` + `_estilo.html` (nível Supervisor);
- Agente 2 — `_glossario.html` (textos + balões);
- Agente 3 — `shell.html` + `_interacao.html` (Coordenador/Empresa), depois do Agente 1;
- Agente 4 — integração no `interface.py` + testes de paridade, responsivo e interação;
- revisão de código e de spec ao fim de cada tarefa.

## 10. Riscos

- **Divergência de números v1 × v2** → mitigado pelo teste de paridade (§8.1).
- **Arquivo HTML maior** (CSS/JS inline em cada boletim) → aceitável; v1 já é autocontido.
- **`enviar.py` tem senha SMTP em texto puro** e a cópia herda isso → nenhum teste chama envio; registrar
  que a cópia não deve ser usada para disparo antes da promoção.
- **Glossário desatualizado** se a regra mudar → textos num único arquivo (`_glossario.html`).
