# Documentação Técnica — Boletim AK (Fluxo Supervisores)

> Última atualização: 2026-09-16. Este documento descreve o estado real do código nesta data — mantenha-o atualizado conforme o sistema evoluir, especialmente a seção do Gatilho (em construção).

## 1. Visão geral

O sistema gera **PDFs mensais ("boletins")** para a estrutura de vendas da Almeida Kruger (AK), a partir de 4 fontes de dados: Produção (Portal AK), Usuários (cadastro/hierarquia), e dois CSVs de indicação do parceiro Santander (FVE AK e FVE JGK).

Existem **três boletins independentes**, cada um com seu próprio par cálculo/render, mas todos compartilhando a base de dados e as regras de hierarquia/carregamento definidas em `calculo.py`:

| Boletim | Cálculo | Render | O que mostra |
|---|---|---|---|
| **Completo** | `calculo.py` | `render.py` | Pontuação, gráfico FVE, tabelas detalhadas de contas/credenciamento, produtividade |
| **Comparativo (Resumo)** | `calculo_resumo.py` | `render_resumo.py` | Indicações FVE (tempo real) vs Contas Abertas/Credenciamento no Portal AK (defasagem de 2-3 dias), mês atual vs mês anterior |
| **Gatilho** | `calculo_gatilho.py` | `render_gatilho.py` | Classificação de performance (planilha Quadrante externa) + progresso em relação à meta de gatilho do mês (Conta+GET) — meta própria em cada nível: por executivo (Supervisor), agregada por equipe (Coordenador/Empresa) |

Cada boletim pode ser gerado em 3 **níveis** de agregação: **Supervisor** (1 linha por consultor), **Coordenador** (1 linha por supervisor) e **Empresa** (1 bloco por projeto — Presencial por coordenador, Remoto por supervisor). O Gatilho existe nos 3 níveis desde 2026-07-24; nos níveis Coordenador/Empresa as linhas são agregadas por equipe (não por pessoa) e não têm a coluna Evolução (exclusiva do Supervisor).

A interface do usuário é uma **GUI desktop em Tkinter** (`interface.py`), que também dispara o envio de e-mail dos PDFs gerados (`enviar.py`).

## 2. Estrutura de arquivos

```
Fluxo Supervisores/
├── interface.py            ← GUI Tkinter, orquestrador principal (ponto de entrada em uso — migração pra interface web em andamento, ver docs/DOCUMENTACAO.md fora deste trecho)
├── enviar.py                  ← envio de e-mail via SMTP (Office365)
├── dev/                        ← scripts de desenvolvimento/preview, fora do fluxo de produção
│   ├── demo_producao.py         (era _demo_producao.py na raiz)
│   └── preview_gatilho.py        (era _preview_gatilho.py na raiz) — descartável, valores hardcoded
├── _descartados/               ← itens sem uso confirmado (docs antigos, cache manual, gerar_boletins.py legado) — não apagados de vez por não haver Git aqui
├── calculo/                    ← pacote Python (tem __init__.py) com toda a camada de cálculo
│   ├── calculo.py               módulo compartilhado (carga de dados, hierarquia, KPIs do Completo)
│   ├── calculo_resumo.py         cálculo do Comparativo/Resumo (importa .calculo)
│   ├── calculo_gatilho.py         cálculo do Gatilho (importa .calculo)
│   └── historico_gatilho.py       I/O do histórico diário do Gatilho (ver seção 5.7) — sem lógica de negócio
├── render/                     ← pacote Python (tem __init__.py) com toda a camada de renderização/PDF
│   ├── render.py                 render/PDF do Completo + helpers genéricos (fontes, html_to_pdf) usados por todos
│   ├── render_resumo.py           render do Comparativo/Resumo (importa .render)
│   └── render_gatilho.py          render do Gatilho (importa .render)
├── templates/                  ← templates Jinja2 + CSS de cada boletim (fica na raiz — os módulos de render/ sobem 1 nível para achá-la)
│   ├── boletim_template.html + _head_css.html                 (Completo)
│   ├── boletim_resumo_template.html + _head_css_resumo.html   (Comparativo)
│   └── boletim_gatilho_template.html + _head_css_gatilho.html (Gatilho)
├── dados/                      ← ENTRADA: Producao.xlsx, Usuarios/ (snapshots mensais com DataRef), FVE AK.csv, FVE JGK.csv, Quadrante.xlsx (Gatilho)
├── dashboards/                  ← SAÍDA: PDFs/HTMLs gerados (apagados após o envio, como sempre) — era `boletins/`
└── historico/                   ← SAÍDA persistente (nunca apagada automaticamente)
    ├── gatilho/                   1 CSV pequeno por dia (matrícula/status) — ver seção 5.7 — era `historico_gatilho/`
    ├── producao/                  histórico do boletim Produção — era `Historico Parceiro Santander/`
    └── selo/                      snapshot de auditoria do selo Conta Aberta (1 Excel por mês)
```

**Import a partir da raiz** (`interface.py`, `dev/demo_producao.py`, `dev/preview_gatilho.py`): `from calculo import calculo`, `from calculo import calculo_resumo`, `from calculo import calculo_gatilho`, `from render.render import ...`, `from render.render_resumo import ...`, `from render.render_gatilho import ...`. Dentro dos próprios pacotes, os módulos usam import relativo (`from .calculo import ...`, `from . import calculo`, `from .render import ...`). Os scripts em `dev/` inserem a pasta-raiz do projeto (um nível acima deles) no `sys.path`, já que não ficam mais na raiz.

## 3. Base compartilhada — `calculo.py`

Módulo puro de cálculo (sem I/O de PDF), importado pelos outros dois módulos de cálculo. Não conhece nada de "Gatilho"/"Quadrante" — essa lógica vive inteiramente em `calculo_gatilho.py`.

### 3.1 Carregamento de dados — `carrega(pasta)` (`calculo.py:187-218`)

1. Localiza os arquivos via `localiza_arquivos()`: Producao (`*roduc*.xlsx`) e FVE AK/JGK (identificados pela tag `AK`/`JGK` no nome, não pela ordem — `achar_fve()`) por **padrão de nome** dentro de `pasta`; Usuários vem da SUBPASTA `pasta/Usuarios/` (`pasta_usuarios()`), que pode ter vários snapshots mensais (`Usuarios_Atual.xlsx`, `Usuarios_Agosto.xlsx`, ...). Quem é o snapshot "atual" e quem é "anterior" é decidido pela coluna `DataRef` de cada arquivo (um valor único por planilha, a data de referência daquele mês) — nunca pelo nome do arquivo (`carrega_usuarios_historico()`). A cascata pro Resumo/Comparativo (`carrega_usuarios_anterior()`) generaliza isso pra N snapshots: pra cada matrícula ausente do snapshot mais recente, usa a aparição mais recente dela entre os snapshots mais antigos.
2. **Producao** passa antes por `fix_xlsx_styles()` (`calculo.py:123-147`): corrige um bug conhecido em que o `styles.xml` do `.xlsx` traz cores `rgb=` inválidas que o `openpyxl` rejeita — o fix reescreve todas para preto opaco e regrava o arquivo em `/tmp`.
3. FVE AK/JGK são CSVs `;`-separados, UTF-8.
4. **Normalização de Matrícula/CPF**: remove o sufixo `.0` que o Excel injeta quando uma coluna numérica tem células vazias (`norm_matricula`, regex `\.0$`). Aplicado a `Matricula`, `Matricula_Supervisor` (se existir), e cria a coluna `CPF_str` (não sobrescreve `CPF`).
5. `DATA INDICACAO` do FVE é parseada como `%d-%m-%Y` (`errors='coerce'`), e cada linha do FVE ganha um `bucket` via `classifica_status_fve()` (CONTA_ABERTA / DERIVADA_NEGADA / RESP_AK / RESP_BANCO / EM_ABERTURA_WEB).

Retorna `(prod, usr, fve_ak, fve_jgk)`.

### 3.2 Mês vigente

`detecta_mes_ano(prod)` — o mês vigente é o **período mais recente** presente em `prod['DataBase']` (não o mais frequente), pois a planilha pode conter o mês atual e o anterior juntos. `_prod_mes_vigente(prod)` filtra a Produção para conter só esse mês.

### 3.3 Hierarquia (coordenador → supervisor → consultor)

`monta_equipe_supervisor(sup_matr, sup_nome, prod, usr)` monta a equipe de um supervisor combinando 3 fontes:
- **Cadastro em Usuários** (`Matricula_Supervisor == sup_matr`, `Cargo == 'CONSULTOR'`).
- **Órfãos da Produção**: matrículas que produziram no mês vigente sob o nome deste supervisor mas não têm cadastro em Usuários (tratados como já desligados, com dados sintéticos).
- **Produção própria do supervisor**: se ele mesmo vendeu, aparece como uma linha adicional (`origem='auto_producao'`) — **excluída explicitamente da tabela do Gatilho**, pois ali o supervisor é o titular, não um consultor.

`monta_equipe_coordenador(coord_nome, sups_do_coord, prod, usr)` agrega as equipes de todos os supervisores de um coordenador, mais os "órfãos de coordenador" (matrículas na Produção sob o nome do coordenador, mas sem supervisor identificável em Usuários — cobre tanto vagas abertas quanto supervisores desligados sem reposição). Só existe para o projeto **Presencial** (Remoto não tem camada de coordenador).

`busca_pessoa_valida(usr, nome)` resolve um nome (coordenador, por exemplo) em Usuários, exigindo `Email` preenchido e ausência de `DataDesligamento`; retorna `None` se não achar — o chamador deve decidir pular o agregado, não quebrar o lote inteiro.

### 3.4 Ativo vs status de exibição

- **Ativo** (para contagem de equipe/produtividade): `Situacao` nula **e** `DataDesligamento` nula.
- **Status de exibição** (`status_pessoa(row)`): `DESLIGADO` se tiver `DataDesligamento`; senão o valor de `Situacao` (férias, afastamento, gestante etc.); senão `ATIVO`.

### 3.5 Réguas de meta por tempo de casa

```python
REGUA_PRESENCIAL = [('1º mês', 'recém-admitido', 12, 4),
                     ('2º e 3º mês', 'em adaptação', 14, 8),
                     ('4º mês em diante', 'maduro', 16, 12)]
REGUA_REMOTO = [('1º mês', 'recém-admitido', 12, 4),
                ('2º e 3º mês', 'em adaptação', 16, 6),
                ('4º mês em diante', 'maduro', 20, 8)]
```
Cada tupla é `(período, apelido, meta_conta, meta_cred)`. É a única tabela de metas existente em `calculo.py` — usada para exibição no Completo (`kpi['regua']`) e reaproveitada pelo Gatilho para quem ainda está em experiência (ver seção 5.3).

### 3.6 Buckets de substatus (constantes centrais)

| Constante | Conteúdo | Uso |
|---|---|---|
| `SUBST_CONTA_ABERTA` | Pendente ativação (2 variantes) + Conta Ativa | Card "Contas Abertas" do Completo |
| `SUBST_CONTA_PEND` / `SUBST_CONTA_ATIVA` | Subconjuntos | Cards "pendentes"/"ativas" |
| `SUBST_CRED_TODOS` / `SUBST_CRED_PEND` / `SUBST_CRED_ATIVO` | Análogos para credenciamento GETNET | Cards de credenciamento |
| `STATUS_VALIDOS = ['DIGITADO', 'REPESCAGEM']` | Filtro geral de linhas válidas para pontuação | Usado em `kpis_time` para produzir `p_val` |

⚠️ **Cada boletim redefine sua própria variação dessas regras** (ver seção 6.3) — não são idênticas entre Completo, Comparativo e Gatilho. Ao alterar uma dessas constantes em `calculo.py`, verifique se os outros dois módulos têm uma cópia própria que também precisa mudar.

### 3.7 Núcleo de cálculo — `kpis_time`

`kpis_time(equipe, prod, usr, fve_ak, fve_jgk, projeto_forcado=None)` é a função central, agnóstica de nível (funciona igual para Supervisor/Coordenador/Empresa). Calcula:
- **Funcionário equivalente** (`func_equiv`): soma de `DiasTrabalhados` de toda a equipe (ativos ou não) dividida pelos dias úteis do mês vigente até ontem (`dias_uteis_ate_ontem`, que exclui feriados nacionais). Usado para normalizar todas as métricas de produtividade.
- Totais de FVE por bucket, filtrados ao mês vigente e a indicações com `DATA INDICACAO < hoje` (evita contar indicação com data futura/errada).
- Contas abertas e credenciamentos do mês (via `DataAberturaConta`/`DataCredenciamento` no ano/mês vigente).
- Pontuação, oportunidade de pontos, e a régua de metas do projeto detectado.

Os três boletins expõem wrappers de nível equivalentes: `kpis_supervisor` / `kpis_coordenador` / `kpis_empresa` (Completo), `kpis_resumo_*` (Comparativo), `kpis_gatilho_supervisor` / `kpis_gatilho_coordenador` / `kpis_gatilho_empresa` (Gatilho) — os dois últimos não chamam `kpis_time` (evitam trazer FVE, que o Gatilho nunca usa); replicam só a conta de `func_equiv` de que precisam (ver seção 5.9).

## 4. Boletim Comparativo (Resumo) — `calculo_resumo.py` + `render_resumo.py`

Compara **Indicações (FVE, tempo real)** com **Contas Abertas / Credenciamento (Portal AK, com defasagem de 2-3 dias)**, lado a lado, mês atual vs mês anterior (mesmo recorte de dias).

### 4.1 Regra de datas — `_periodo_equivalente(ano, mes)`

- Nunca inclui o dia de hoje (de manhã ainda não há indicação lançada, o que puxaria a comparação para baixo artificialmente).
- Mês atual: do dia 1 até ontem (ou até o fim do mês, se ontem já é de um mês posterior).
- Mês anterior: do dia 1 até o **N-ésimo dia útil** dele, sendo N os dias úteis decorridos no mês atual (`enesimo_dia_util`, que trava no último dia útil se o mês anterior for mais curto). Os dois lados comparam sempre a mesma quantidade de dias úteis.
- Dias úteis: seg–sex sem feriados nacionais **oficiais** (`calculo.feriados_nacionais`) — desde 2026-10-29 a mesma régua do Comparativo do Relatório Diária (sem Carnaval nem Corpus Christi, que são ponto facultativo).
- Se o mês ainda não começou (ontem é anterior ao mês analisado), retorna `None` e a tabela comparativa é omitida no boletim.

### 4.2 Granularidade e colunas da tabela

1 linha por consultor (nível Supervisor) / supervisor (nível Coordenador) / coordenador ou supervisor (nível Empresa). Cada linha tem 3 blocos de 4 colunas (mês anterior, mês atual, **Var. ritmo**, **Proj. mês**): **Indicações · FVE**, **Contas Abertas · Portal AK**, **Credenciamento · Portal AK**. Ordenada por indicações do mês atual (desc). A variação do total (linha final) é recalculada sobre os totais somados, não é média/soma das variações individuais.

**Var. ritmo x Proj. mês (2026-10-29).** A Var. ritmo compara os mesmos N dias úteis — sozinha ela engana quando os meses têm quantidades diferentes de dias úteis (novembro/2026 tem 19 contra 21 de outubro: ritmo +5% fecha o mês em −5%). A Proj. mês (`calculo_resumo.base_projecao`) é `acumulado ÷ dias úteis decorridos × dias úteis do mês atual`, comparada com o mês anterior **fechado** (dia 1 ao último dia); a célula mostra a variação e "projeção x fechado". A legenda acima da tabela traz a margem de empate (`margem_empate`: dias úteis do mês anterior ÷ do atual − 1, ex.: +10,5%). Mesma regra do dashboard Comparativo do Relatório Diária. No dashboard interativo, o Total da coluna é recalculado pelo filtro a partir de `data-<m>-proj`/`data-<m>-cheio` (`dashboard_shell.html`); no celular a célula ocupa a linha inteira do grupo (`_tabela_cartoes.html`).

### 4.3 Regra de "conta aberta" (específica deste boletim)

Vem do **FVE** (`calculo_resumo._contas_no_periodo_fve`), não da Produção/Portal AK: bucket `CONTA_ABERTA`, pela `DATA ULTIMA ATUALIZACAO`, `CNPJ EMPRESA` único, na **mesma janela das Indicações** (`periodo_indic` — dia 1 até ontem, nunca hoje). Decisão do usuário, 2026-09-16: contas abertas voltou a vir do FVE (tempo quase real) em vez do Portal AK (que tinha 2-3 dias de atraso) — chegou a usar o Portal por um período curto a partir de 2026-09-11 (`STATUS_ABERTURA_PORTAL`/`SUBST_CONTA_ABERTA_PORTAL` ainda existem em `calculo.py:155-158`, mas viraram código morto: nada mais importa essas constantes).

Como contas abertas agora reaproveita a janela das Indicações (que já é "sempre até ontem"), `monta_tabela_comparativa` retorna `data_max_abertura` sempre `None` — só `data_max_credenciamento` (Portal AK, com atraso de verdade) é exibido no boletim para deixar essa defasagem visível ao leitor.

**Diferença em relação ao card "Contas Abertas" do Completo** (`calculo.SUBST_CONTA_ABERTA`): o Completo continua vindo do Portal AK/Produção (snapshot do mês vigente, sem filtro de `DataAberturaConta`) — só o Comparativo/Resumo usa o FVE para essa métrica.

### 4.4 Fluxo em `render_resumo.py`

`render_html_resumo(kpi, ano, mes)` monta o HTML: gráfico combinado (indicações FVE por bucket + credenciamento por dia, via `build_chart_resumo_html`), tabela comparativa (`build_rows_comparativa_html` + `build_row_totais_html`), nota de defasagem. A conversão para PDF é feita fora (por `interface.py`, chamando `render.html_to_pdf`).

## 5. Boletim Gatilho — `calculo_gatilho.py` + `render_gatilho.py`

Existe nos 3 níveis (Supervisor/Coordenador/Empresa) desde 2026-07-24. As seções 5.1-5.8 abaixo descrevem a regra do **executivo** (a mais antiga, nível Supervisor) — a seção 5.9 descreve as metas próprias de Supervisor e Coordenador, adicionadas depois.

### 5.1 O que é o "Gatilho"

Meta combinada mensal: **bater a meta de Conta E de Credenciamento (GET) no mesmo mês**, considerando apenas pontos M0/M1 (M2 não entra). Bater as duas ao mesmo tempo "dispara" o gatilho (reconhecimento/comissão — a mecânica de negócio por trás não está no código, só a classificação).

### 5.2 Classificação por Quadrante (Verde/Amarelo/Vermelho/Plano de Ação)

Essa cor **não é calculada pelo sistema** — vem pronta da coluna `Classificação` de uma planilha externa (`Quadrante.xlsx`, gerada por Power BI sobre os últimos 3 meses), carregada por `calculo_gatilho.carrega_quadrante(pasta)`. O código apenas lê a coluna pelo nome do consultor (normalizado em upper). Quem **não** está nessa planilha recebe a classificação fixa `'Em Experiência'`.

Não há, portanto, nenhum limiar/fórmula de corte Verde/Amarelo/Vermelho implementado neste projeto — se a planilha trouxer um valor de classificação fora do conjunto esperado, ele é contado silenciosamente mas cai no badge visual "neutro" (sem alerta).

### 5.3 Regra de "período de experiência" (4º mês+ = tier maduro)

A decisão de usar a meta madura **não** é baseada em calcular o tempo de casa da pessoa — é baseada em estar ou não presente na planilha Quadrante:

| | Está na Quadrante (madura) | Não está (em experiência) |
|---|---|---|
| Classificação | Vem da coluna `Classificação` | Fixo `'Em Experiência'` |
| Meta | `META_MADURA` fixo por projeto: Presencial (16,12) / Remoto (20,8) | `_meta_por_tenure()` — consulta `REGUA_PRESENCIAL`/`REGUA_REMOTO` de `calculo.py` pelo tempo de casa real (1º / 2º-3º / 4º mês+) |
| Origem dos pontos | Colunas `Pontos Conta M0/M1 - Atual` / `Pontos GET M0/M1 - Atual` da própria Quadrante | Soma direta de `Pontos` na Produção do mês vigente |

⚠️ **Risco de manutenção**: `META_MADURA = {'Presencial': (16, 12), 'Remoto': (20, 8)}` (`calculo_gatilho.py:20`) duplica manualmente a 3ª faixa de `REGUA_PRESENCIAL`/`REGUA_REMOTO` de `calculo.py`, em vez de referenciá-la. Se a régua mudar em `calculo.py`, esta constante precisa ser atualizada manualmente também.

Se `tempo_casa` não puder ser calculado (sem `DataAdmissao`), o código assume **faixa madura por padrão** — decisão implícita, sem comentário explicando o motivo.

### 5.4 Cálculo do progresso (`kpis_gatilho_supervisor`)

Para cada consultor da equipe ativa:
1. Meta (`meta_conta`/`meta_cred`) e pontos atuais conforme a tabela acima.
2. Oportunidade (`opp_conta`/`opp_cred`): soma de `OportunidadesDePontos` da Produção + um incremento previsto (`_incremento_previsto_conta`) que tenta compensar atraso de processamento do sistema — CNPJs cujo link já processou "Conta Aberta" mas cuja pontuação ainda não apareceu.
3. Booleanos: `bateu_conta`/`bateu_cred` (pontos ≥ meta) e `possivel_conta`/`possivel_cred` (pontos + oportunidade ≥ meta).
4. Status via `classifica_status_mes()`:
   - `Atingiu` (bateu as duas) → `Foco em GET` (só conta) → `Foco em Conta` (só cred) → `Alcançável` (ainda dá pra bater as duas somando oportunidade) → `Crítico` (senão).
   - Refinamento pós-hoc: se caiu em `Crítico` e a pessoa não tem nenhum ponto em conta nem em cred, o status passa a `Zerado de Pontos` (tratado como situação distinta, comum a quem acabou de entrar).

O card-resumo "Bateram o Gatilho" (`gatilho.bateram`/`gatilho.total`/`gatilho.pct`) conta `status == 'Atingiu'` sobre **todo o escopo ativo/férias/experiência**, não só quem tem classificação na Quadrante.

⚠️ Para quem está **fora** da Quadrante, a soma de `Pontos` da Produção não filtra explicitamente M0/M1 vs M2 — o código assume implicitamente que a Produção do mês vigente já representa só M0/M1 (não há comentário confirmando essa premissa).

### 5.5 Escopo de elegibilidade

Duas populações distintas: o banner de totais usa **toda** a equipe (inclusive quem já saiu); a tabela e os resumos usam só `equipe_ativa` — `DataDesligamento` nula **e** (`Situacao` nula OU `Situacao == 'FERIAS'`). Desligados, licenças, afastamentos e gestantes são excluídos, mesmo que tenham linha na Quadrante — só a planilha de Usuários decide elegibilidade aqui, não a Quadrante (que é estática, atualizada 1x/mês).

### 5.6 Fluxo ponta a ponta

```
interface.py
  → calculo.carrega('dados')                         [prod, usr, fve_ak, fve_jgk]
  → calculo_gatilho.carrega_quadrante('dados')        [quadrante — opcional, some se ausente]

  nível Supervisor:
  → calculo_gatilho.kpis_gatilho_supervisor(sup_row, prod, usr, quadrante, historico_anterior=...)
       usa: calculo.monta_equipe_supervisor, calculo._prod_mes_vigente, calculo.detecta_mes_ano,
            calculo.STATUS_VALIDOS, calculo.REGUA_PRESENCIAL/REMOTO, calculo._iniciais
       + historico_gatilho.carrega_ultimo/salva_hoje (evolução — só aqui, ver 5.7)

  nível Coordenador (só Presencial):
  → calculo.monta_equipe_coordenador(coord_nome, grupo_sups, prod, usr)   [equipes_por_sup, equipe_total, ...]
  → calculo_gatilho.kpis_gatilho_coordenador(coord_row, equipes_por_sup, equipe_total, prod, usr, quadrante)
       1 linha agregada por supervisor + gatilho_proprio do coordenador (produtividade M0/M1+M2)

  nível Empresa (2 blocos, mesmo `grupos` que o Completo/Comparativo já montam):
  → calculo_gatilho.kpis_gatilho_empresa(nome_bloco, nome_bloco, grupos, prod, usr, quadrante)
       Presencial: 1 linha por coordenador (gatilho_proprio = produtividade 22/15)
       Remoto: 1 linha por supervisor (gatilho_proprio = GATILHO_SUPERVISOR['Remoto'], sem tier própria)

  → render_gatilho.render_html_gatilho(kpi, ano, mes)   [escolhe layout de linha pelo kpi['titular']['nivel']]
  → render.html_to_pdf(html, caminho, width='1280px', height='1800px')  ← dimensões diferentes dos outros 2 boletins
```

### 5.7 Acompanhamento diário (evolução de status) — `historico_gatilho.py`

O Gatilho é enviado **todo dia** (não uma vez por mês como os outros dois boletins), então cada geração precisa saber se o status de cada consultor melhorou, piorou ou ficou igual desde a última vez. Em vez de guardar os PDFs de dias anteriores (pesado, e ruim de "ler de volta" pra comparar), o sistema guarda só um **snapshot leve** por dia.

**Armazenamento** (`calculo/historico_gatilho.py`): pasta `historico_gatilho/` na raiz do projeto, com **um CSV por dia** (`AAAA-MM-DD.csv`), contendo por consultor: `matricula` (chave — mais confiável que nome, que pode repetir entre equipes diferentes), `nome`, `supervisor`, `status`, `classificacao`, `pontos_conta`, `pontos_cred`. Cada arquivo tem poucos KB — não há necessidade de zipar; um ano inteiro de histórico pesa menos que um único PDF do Completo. Esses arquivos **nunca são apagados automaticamente**.

- `historico_gatilho.carrega_ultimo(pasta, antes_de=None)`: carrega o snapshot mais recente salvo **antes** da data informada (default hoje) — não precisa ser exatamente ontem, pega o último disponível, o que cobre fim de semana/feriado/dia sem geração sem tratamento especial. Retorna `None` se não houver nenhum snapshot anterior (primeira vez, ou pessoa nova).
- `historico_gatilho.salva_hoje(pasta, linhas, hoje=None)`: grava/atualiza (**upsert por matrícula**) o arquivo do dia — gerar de novo no mesmo dia, ou gerar filtrado por coordenação, atualiza só as matrículas presentes no lote, sem duplicar nem apagar quem já estava lá.

**Cálculo da evolução** (`calculo/calculo_gatilho.py`, função `_evolucao`): compara o `status` de hoje com o do último snapshot usando a mesma ordem já existente no código (`STATUS_ORDER`: Atingiu é o melhor lugar, Zerado de Pontos o pior) e classifica em **Subiu / Manteve / Caiu**. Quando a pessoa não tinha snapshot anterior (entrou na equipe, ou é a 1ª geração do gatilho), o resultado é **Novo**. `kpis_gatilho_supervisor` recebe um parâmetro opcional `historico_anterior` (DataFrame indexado por matrícula) e devolve, para cada linha da tabela, as chaves novas `matricula` e `evolucao` — usadas por `render_gatilho.build_rows_gatilho_html` para desenhar o badge da coluna **Evolução** (seta verde ↑ / vermelha ↓ / cinza → / azul "Novo").

**Quando o snapshot é salvo**: no momento de **gerar** o boletim (não no envio) — decisão tomada com o usuário em 2026-07-24. Isso é mais simples de implementar (não exige guardar dados entre os passos "Gerar" e "Enviar" da interface) e cobre bem o uso real (gerar e enviar no mesmo dia). Trade-off aceito: se um dia o Gatilho for gerado só para teste e não enviado, esse dia ainda entra no histórico — mas se for gerado de novo e enviado depois no mesmo dia, o arquivo do dia é atualizado (upsert), não duplicado.

**Onde isso é orquestrado**: `interface.py`, dentro de `_gerar_nivel_supervisor`, só quando `modelo == 'gatilho'` — carrega `historico_anterior` uma vez antes do laço de supervisores, acumula as linhas de todos eles em `snapshot_hoje`, e chama `historico_gatilho.salva_hoje` uma vez ao final do laço.

### 5.9 Gatilho do Supervisor e do Coordenador (meta própria, além da dos executivos)

Além da meta do executivo (5.1-5.5), Supervisor e Coordenador têm **metas próprias** — se ELES MESMOS bateram o gatilho, não só a equipe deles. Confirmado com o usuário em 2026-07-24; decisões explícitas:
- Classificação (Verde/Amarelo/Vermelho/Plano de Ação) continua exclusiva do executivo, vinda só da Quadrante — Supervisor/Coordenador não têm classificação própria.
- "Regra 1" do executivo (mar-mai/2026, reduzida, "vale o melhor", M2 conta) **não foi implementada** — só a "Regra 2" (progressiva, vigente desde jun/2026) já existente (`META_MADURA`/`REGUA_*`). Se um dia for preciso reprocessar boletins retroativos de mar-mai/2026, a Regra 1 precisa ser implementada antes.
- Não existe (nem existirá por ora) boletim de Coordenador para o Remoto — Remoto continua só Supervisor + bloco Remoto do boletim de Empresa (linhas = supervisores).

**Metas** (`calculo_gatilho.py`):
```python
GATILHO_SUPERVISOR = {'Presencial': (160, 120), 'Remoto': (300, 120)}   # soma absoluta da equipe, M0/M1, Conta E GET
GATILHO_COORDENADOR_PRESENCIAL = (22, 15)                                # produtividade (pontos ÷ func_equiv), M0/M1+M2
```
O Coordenador Presencial é o **único** nível/projeto que soma M2 nessa conta. Coordenador não existe no Remoto (calculo.monta_equipe_coordenador já é Presencial-only) — onde uma meta "acima do supervisor" for necessária pro Remoto (bloco Remoto do boletim de Empresa), reaproveita `GATILHO_SUPERVISOR['Remoto']` em vez de uma tier própria.

**Arquitetura**: o loop de avaliação por executivo foi extraído de `kpis_gatilho_supervisor` para `_avalia_executivos()` (reaproveitado pelos 3 níveis) e o resumo por status/classificação para `_resume_linhas()`. `kpis_gatilho_coordenador` chama `_avalia_executivos` uma vez por supervisor (via `equipes_por_sup`, o mesmo parâmetro que `calculo.kpis_coordenador` já recebe) e agrega em 1 linha por supervisor; `kpis_gatilho_empresa` faz o mesmo por `grupos` (mesma lista `(nome, status, equipe_df)` que o Completo/Comparativo já montam — nenhuma mudança na montagem). A produtividade do Coordenador é calculada por um helper próprio, `_produtividade_equipe()`, que não depende de `calculo.kpis_time` (evita trazer a lógica de FVE, que o Gatilho nunca usa).

**Render/layout** (decisão do usuário: "bateu o próprio gatilho" aparece como card no banner, não como badge de texto na tabela): `render_gatilho.render_html_gatilho` escolhe entre `build_rows_gatilho_html` (executivo, Supervisor) e `build_rows_gatilho_agregado_html` (Coordenador/Empresa) por `kpi['titular']['nivel']`. Na tabela agregada, cada linha mostra: nome + contagem de ativos, uma mini-barra de Classificação da equipe e uma de Status da equipe (reaproveitam as cores de `.resumo-seg`), e a barra de progresso do **próprio** supervisor/coordenador (reaproveita `_prog_html`, já existente) contra a meta dele — a barra preencher ≥100% já comunica "bateu", sem precisar de badge de texto. O banner ganha um 3º "totem" (`gatilho_proprio`) com Bateu/Não bateu + pontos vs meta, presente em Supervisor e Coordenador (Empresa não tem meta própria, só agrega quanto a linha de baixo bateu, em `gatilho_supervisores`). A coluna Evolução (5.7) continua exclusiva do nível Supervisor.

### 5.10 O que falta / está incompleto (explícito no código)

- **`dev/preview_gatilho.py`** (era `_preview_gatilho.py` na raiz) é declaradamente descartável, com nome de supervisor (`'DANILO SAGI'`) e ano/mês (`2026, 7`) hardcoded — não usa `detecta_mes_ano`, então pode exibir um rótulo de mês incorreto se a pasta `dados/` tiver outro período.
- **`META_MADURA` duplicada manualmente** em vez de referenciar `calculo.REGUA_*` (ver 5.3) — mesmo risco se aplica a `GATILHO_SUPERVISOR`/`GATILHO_COORDENADOR_PRESENCIAL` (5.9), que também são números fixos sem fonte externa de verdade.
- **`_head_css_gatilho.html` carrega CSS herdado** de outros templates (classes `.fve-*`, `.score-*` etc.) que não são usadas neste template — peso morto no PDF. Há também duas declarações de bloco `:root` no mesmo arquivo.
- **Dimensões de PDF diferentes** (`1280×1800` vs padrão `1140×1600`) sugerem que o layout ainda não foi normalizado ao padrão dos outros dois boletins.
- Depende de um arquivo `*uadrante*.xlsx` em `dados/` sem verificação prévia na UI — se ausente, o modelo simplesmente fica indisponível (aviso no log ao carregar).
- **Regra 1 do executivo (mar-mai/2026) não implementada** e **Coordenador Remoto sem boletim próprio** — decisões conscientes, não lacunas acidentais (ver 5.9).
- Ainda sem validação com dados reais de Coordenador/Empresa — só testado com dados sintéticos nesta sessão; recomenda-se rodar `python interface.py` de verdade nesses dois níveis antes de considerar pronto pra produção.

## 6. Interface (`interface.py`) — GUI Tkinter

Ponto de entrada único em uso hoje (`python interface.py`). Ao abrir, dispara em background (thread) `calculo.carrega(PASTA_DADOS)`, `detecta_mes_ano`, e tenta `calculo_gatilho.carrega_quadrante` (se a planilha não existir, o Gatilho fica marcado indisponível sem quebrar o resto).

### 6.1 Fluxo de uso
1. Escolher **Modelo** (Completo / Comparativo / Gatilho) e **Nível** (Supervisor / Coordenador / Empresa) — os 3 modelos já suportam os 3 níveis.
2. Opcionalmente filtrar por coordenação.
3. "▶ Gerar Boletins" → gera os PDFs em `dashboards/` (com barra de progresso e log colorido; cancelável).
4. "✉ Enviar E-mails" → abre diálogo de confirmação → envia cada PDF ao destinatário certo (supervisor/coordenador/lista fixa de Empresa) e, ao final, envia um **e-mail de resumo do disparo** automaticamente para duas pessoas fixas (`MATEUS JERONIMO FERREIRA`, `ANDRESSA GIOSTRI FONTANA COUTINHO`).
5. "✕ Excluir" → remove localmente os PDFs já gerados.

### 6.2 Roteamento modelo × nível × função

| Nível | Completo | Comparativo | Gatilho |
|---|---|---|---|
| Supervisor | `calculo.kpis_supervisor` + `render.render_html` | `calculo_resumo.kpis_resumo_supervisor` + `render_resumo.render_html_resumo` | `calculo_gatilho.kpis_gatilho_supervisor` + `render_gatilho.render_html_gatilho` |
| Coordenador | `calculo.kpis_coordenador` + `render.render_html` | `calculo_resumo.kpis_resumo_coordenador` + `render_resumo.render_html_resumo` | `calculo_gatilho.kpis_gatilho_coordenador` + `render_gatilho.render_html_gatilho` |
| Empresa | `calculo.kpis_empresa` + `render.render_html` | `calculo_resumo.kpis_resumo_empresa` + `render_resumo.render_html_resumo` | `calculo_gatilho.kpis_gatilho_empresa` + `render_gatilho.render_html_gatilho` |

A conversão final para PDF é sempre `render.html_to_pdf()` (Playwright/Chromium headless), reaproveitada pelos três modelos.

## 7. Envio de e-mail — `enviar.py`

SMTP via Office365 (`smtp.office365.com:587`), remetente `analisedados.ak@almeidakruger.com.br`.

⚠️ **Risco de segurança**: a senha SMTP está **em texto puro no código-fonte** (`enviar.py`), sem uso de variável de ambiente/cofre de segredos. Se este diretório for versionado em algum sistema de controle de versão ou compartilhado, a senha fica exposta — vale considerar mover para variável de ambiente antes de qualquer publicação/backup compartilhado do projeto.

`buscar_email(usr, nome)` resolve e-mail por nome exato em Usuários; `enviar_email(destinatario, assunto, corpo, anexos)` monta e envia o e-mail com anexos em base64. Só é chamado a partir de `interface.py`, sempre manualmente (nenhum agendamento automático de envio aos destinatários finais).

## 8. Script standalone — `gerar_boletins.py` (⚠️ legado/quebrado, movido pra `_descartados/`)

Descrito no README como alternativa para rodar "sem GUI" (`python gerar_boletins.py [pasta]`). Hoje só cobre o modelo **Completo**, sem Comparativo/Gatilho, e **quebra em tempo de execução no nível Coordenador**: chama `calculo.monta_equipe_coordenador(grupo_sups, prod, usr)` (3 argumentos), mas a assinatura atual da função em `calculo.py:374` exige `(coord_nome, sups_do_coord, prod, usr)` (4 argumentos) e retorna 3 valores, não 2. Ficou desatualizado após uma refatoração que introduziu o suporte a "órfãos de coordenador". A geração de Supervisor ainda funciona (não depende dessa função). Não enviar e-mail nem tem suporte a Gatilho/Comparativo.

**Recomendação**: tratar como legado; usar `interface.py` como fonte da verdade. Se quiser manter `gerar_boletins.py` funcional, alinhar a chamada à assinatura atual de `monta_equipe_coordenador` (o arquivo está em `_descartados/gerar_boletins.py`).

## 9. Resumo de dívidas técnicas conhecidas

1. Senha SMTP em texto puro em `enviar.py` (seção 7).
2. `gerar_boletins.py` quebrado no nível Coordenador (seção 8).
3. `META_MADURA` duplicada manualmente em `calculo_gatilho.py` em vez de referenciar `calculo.REGUA_*` (seção 5.3).
4. Regras de "conta aberta"/"credenciamento" divergem entre Completo, Comparativo e Gatilho (substatus/status incluídos) — qualquer mudança de regra de negócio precisa ser replicada nos três lugares (seção 3.6/4.3).
5. Gatilho: sem filtro explícito M0/M1 para quem está fora da Quadrante (seção 5.4); CSS herdado não utilizado em `_head_css_gatilho.html`; dimensões de PDF ainda diferentes do padrão dos outros dois boletins (seção 5.10).
6. `dev/preview_gatilho.py` tem valores hardcoded (nome de supervisor, ano/mês) — não usar como referência de fluxo em produção.
7. Snapshot do histórico do Gatilho é salvo no momento de **gerar**, não de **enviar** (decisão deliberada, ver seção 5.7) — gerar só para teste sem enviar ainda registra aquele dia no histórico.
8. Metas de Supervisor (160/300+120) e Coordenador (22/15) estão hardcoded em `calculo_gatilho.py` sem fonte externa — mesma classe de risco do `META_MADURA` (seção 5.9/5.10).
9. Gatilho Coordenador/Empresa validado só com dados sintéticos nesta sessão — sem teste com dados reais de produção (seção 5.10).
10. **"Atuando do mês anterior" é uma aproximação** (seção 10.4) — sem snapshot mensal de `Usuarios`, reconstrói o passado só com `DataAdmissao`/`DataDesligamento` da base atual e a hierarquia de HOJE (não recupera troca de supervisor entre os dois meses).
12. `STATUS_ABERTURA_PORTAL`/`SUBST_CONTA_ABERTA_PORTAL` (`calculo.py:155-158`) viraram código morto desde que Contas Abertas voltou a vir do FVE no Comparativo/Resumo (2026-09-16, seção 4.3) — nada mais importa essas constantes; considerar remover se não houver plano de reverter de novo pro Portal AK.

## 10. Boletim Comparativo Diário — removido (2026-10-08)

O modelo foi removido da interface (desktop e web) junto com `calculo_diario.py`,
`render_diario.py`, `templates/boletim_diario_template.html`,
`templates/_head_css_diario.html` e os `thead_diario*`/`banner_diario_html` de
`render_interativo.py`. Cópia dos arquivos e da documentação anterior em
`_backup_antes_remover_diario_20261008_151210/`.

## 11. Ordenação por coluna nos dashboards HTML — `templates/_ordenacao_tabelas.html` (2026-10-08)

Incluído em `dashboard_shell.html`, `interativo_shell.html` e
`boletim_producao_template.html` (nunca nos PDFs). Toda tabela com `<thead>`
e 2+ linhas de dados ganha cabeçalho clicável (2º clique inverte) e, logo
acima dela, uma barrinha "Ordenado por X ↓" com o botão **Limpar ordenação**,
que volta aquela tabela pra ordem padrão.

- **Ordem padrão** (`REGRAS_PADRAO`, 1ª que bater): Comparativo → Contas
  Abertas do mês atual ↓; Zerados → Conta Aberta ↓; Pontos → Pontos Total ↓,
  Dias sem Indicar ↓ (consultor) e % Atenção ↓ (equipe); Gatilho → Pontos de
  Conta ↓. Zerados/Pontos usam a mesma coluna do rank/medalha do shell.
- **Valor da célula**: `data-ordem` na `<td>` manda quando existir; senão o
  nome (`.nm .n`), variação com sinal (`.var.down` = negativo), barras do
  Gatilho, níveis em ordem de negócio (Verde→…, Atingiu→…, Subiu→…), datas
  dd/mm/aa e números pt-BR. Vazio/"—" sempre no fim.
- Linhas de total (classe com `total`) ficam paradas; `.row-detail` acompanha
  a linha de cima. Os shells chamam `AKOrdena.reaplicar(tabela)` depois de
  filtrar, então a coluna escolhida sobrevive à troca de filtro.
- Produção mantém a ordenação própria (`th.sortable`, padrão Data Indicação ↓),
  agora também por CNPJ (`data-sort-cnpj`), com o botão renomeado pra
  "Limpar ordenação".

## 12. Comparativo v2 — modelo `resumo_v2` (2026-10-29)

Redesenho do Comparativo pensado primeiro para o celular: **projeção do mês no
topo** (cards "Fechamento projetado"), ritmo nos mesmos dias úteis, barra e
gráfico do FVE, lista da equipe (cartões no celular, tabela a partir de 900px,
"Ordenar por") e glossário ("(?)" ao lado de cada métrica + seção "Como ler
este boletim"). Spec: `docs/superpowers/specs/2026-10-29-comparativo-v2-design.md`.

- **Mesmo cálculo do v1.** `calculo/` é compartilhado e não muda: o v2 chama
  as mesmas funções de `calculo_resumo` (`kpis_resumo_supervisor/
  _coordenador/_empresa/_avulso`, `totais_comparativa`, `base_projecao`) com o
  mesmo `usr_anterior` — em `interface.py` toda decisão de cálculo usa
  `modelo in MODELOS_COMPARATIVO` (`('resumo', 'resumo_v2')`). Só o render muda.
  O v1 (`resumo`) continua gerando exatamente igual.
- **No app**: modelo "Comparativo v2" na lista (`MODELOS`, logo após
  "Comparativo"); vale para os 3 níveis. Saída em `dashboards/`:
  - Supervisor: `ComparativoV2_<Mes>_<Ano>_<slug>.html` — página única do v2
    (não passa pelo `supervisor_shell.html` do v1);
  - Coordenador: `ComparativoV2_<Mes>_<Ano>_Coordenador_<slug>.html` (abas Geral /
    Por Supervisor, `comparativo_v2/shell_interativo.html`);
  - Empresa: `ComparativoV2_<Mes>_<Ano>_Empresa_<Presencial|Remoto>.html` (Geral /
    Por Supervisor / Por Consultor no Presencial; Geral / Por Consultor no Remoto;
    `comparativo_v2/shell_dashboard.html`). Hero, Total e lista recalculam com os
    filtros; gráfico por coordenador/supervisor via `monta_chart_switch`.
  - E-mail: rótulo "Comparativo v2" (`_MODELO_EMAIL_LABEL`).

**Arquivos**

| Arquivo | Papel |
|---|---|
| `render/render_resumo_v2.py` | Componentes puros (hero, ritmo, barra FVE, gráfico, linhas, Total, cabeçalho, `hero_aba_html`, `ordena_linhas`) e a página `render_html_resumo_v2(kpi, ano, mes)` (mesma assinatura do v1). |
| `render/glossario_v2.py` | **Fonte única dos textos do glossário** (`TERMOS`), botão (?) e seção "Como ler". |
| `templates/comparativo_v2/pagina.html` | Página do Supervisor e aba Geral. |
| `templates/comparativo_v2/_estilo.html`, `_shell_estilo.html` | CSS (tokens da spec §6). |
| `templates/comparativo_v2/_glossario.html` | Marcação da seção "Como ler este boletim". |
| `templates/comparativo_v2/_interacao.html`, `_ordenar.html` | JS: balões (?), ordenação, filtros, recálculo de hero/Total. |
| `templates/comparativo_v2/shell_interativo.html`, `shell_dashboard.html` | Shells do Coordenador e da Empresa (passados a `render_interativo` via `shell_template=`). |
| `interface.py` | Registro do modelo e ramos `resumo_v2` dos 3 níveis (`_html_empresa_resumo_v2`, `_meses_v2`). |
| `dev/comparar_v1_v2.py` | Compara os números v1 × v2 (abaixo). |
| `dev/prints_v1_v2.py` | Prints lado a lado v1 × v2 (390 e 1280px) para revisão visual. |
| `dev/gerar_fixture_v2.py` | Regera `tests/fixtures/kpis_v2.pkl` (kpis reais) usado pelos testes rápidos. |

**Como gerar**: no app (web ou Tk), escolher o modelo "Comparativo v2", o nível e
o filtro, e Gerar — igual ao v1.

**Testes** (unittest; Playwright/Edge para os de navegador)

- Suíte rápida (usa a fixture; o e2e fica pulado):
  `python -m unittest discover -s tests -t . -v`
  — `test_componentes_v2`, `test_glossario_v2`, `test_pagina_v2`, `test_shell_v2`, `test_fixture`.
- Ponta a ponta com os dados reais (~2 min só para carregar; gera em pasta
  temporária e **nunca** envia e-mail):
  Git Bash `V2_E2E=1 python -m unittest tests.test_integracao_v2 -v`
  (cmd: `set V2_E2E=1 && python -m unittest tests.test_integracao_v2 -v`).
  Gera `resumo` e `resumo_v2` para Empresa (Presencial e Remoto), Coordenador e
  Supervisor (filtro `MARCIO SCKIO`), exige zero falhas, roda o
  `dev/comparar_v1_v2.py` e confere que o v1 sai **byte a byte igual** ao gerado
  pelo `interface.py` do commit anterior à integração. Com
  `V2_E2E_SAIDA=<pasta>` guarda uma cópia dos HTML (subpastas `resumo/`,
  `resumo_v2/`, `base/`).
- Comparação avulsa: `python dev/comparar_v1_v2.py <pasta_v1> <pasta_v2>` —
  pareia `Comparativo_<x>.html` com `ComparativoV2_<x>.html`, compara todo
  `data-(indic|contas|cred)-(ant|atual|proj|cheio)` por linha
  (`data-coord`/`data-sup`/nome) e os números de cada linha de Total; sai com
  código 1 se algo não bater.
- Prints: `python dev/prints_v1_v2.py <pasta_v1> <pasta_v2> docs/superpowers/prints-v2`
  (os da entrega estão em `docs/superpowers/prints-v2/`).
