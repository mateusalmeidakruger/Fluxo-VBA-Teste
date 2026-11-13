# Orientação — Pasta Comparativo (Almeida Kruger)

> Documento de referência para reproduzir as análises desta pasta.
> Conecte a pasta, leia as skills AK (ContextoAK, ProducaoAK, UsuariosAK, FveAK, CruzamentoDiariaAK, GatilhoAK, AnalistaDiaria) e siga as regras abaixo.

---

## 1. Objetivo

Comparativo de **início de mês**: os primeiros dias úteis do mês corrente contra a mesma janela do mês anterior, quebrado por **coordenador → supervisor**. Entregáveis:

- **Dashboard HTML** (bonito para print), uma aba por coordenador.
- **Texto para o corpo do e-mail**, na sequência texto → imagem.

A análise é **personalizada por coordenação** — cada equipe tem sua realidade. Não é um esqueleto fixo: destacar quem puxa, quem recua, e dar direcionamento.

---

## 2. Arquivos (pasta `Dados`) e como tratar cada um

| Arquivo | O que é | Como tratar |
|---|---|---|
| `FVE AK.csv` / `FVE JGK.csv` | Sistema do banco (Santander). Origem de **indicações** e **contas abertas**. CSV `;`, encoding latin-1 | **Tratar os dois como uma base única** (concatenar). NÃO usar o nome do arquivo para separar Presencial/Remoto — isso confunde (há supervisores no JGK). O projeto vem do cruzamento com usuários. |
| `Producao.xlsx` | Produção. Origem de **credenciamentos** | Coluna `Cnpj`, `DataCredenciamento`, `Produto`, `Status` |
| `Quadrante - Consultores fora da Experiência.xlsx` | Classificação do gatilho **já calculada** (Verde/Amarelo/Vermelho/Plano de Ação) | **Não recalcular gatilho.** Só consultores ativos fora da experiência (não traz desligados nem quem está em experiência). Liga por **nome** (não tem matrícula) |
| `Usuarios_Atual.xlsx` | Base de funcionários atual | Fonte da verdade de hierarquia e status |
| `Usuarios_Julho.xlsx` / `Usuarios_Junho.xlsx` | Snapshots de meses anteriores | Usados na cascata para não perder ninguém |
| `PainelVagas <Mês>.xlsx` | Painel de vagas (capacity) | **Não usado nesta versão** — o "atuando" passou a vir da base de usuários |

---

## 3. Janela de dias úteis

- Pegar os **N primeiros dias úteis do mês corrente**, excluindo **hoje** (ainda está sendo produzido), e a **mesma quantidade** de dias úteis do mês anterior. Só **feriados nacionais** contam.
- Exemplo desta análise: **Agosto 03–07 (5 dias úteis)** contra **Julho 01–07 (dias úteis 1, 2, 3, 6 e 7 = 5 dias úteis)**.
- **Credenciamento tem janela própria** (ver 4.3).

---

## 4. Regras de cálculo (contagem sempre por CNPJ único)

### 4.1 Indicações — FVE
Contar `CNPJ EMPRESA` único filtrando **`DATA INDICACAO`** dentro da janela (5 dias úteis).

### 4.2 Contas abertas — FVE
`STATUS = "Conta Aberta"`, contar `CNPJ EMPRESA` único por **`DATA ULTIMA ATUALIZACAO`** dentro da janela (5 dias úteis).

### 4.3 Credenciamento — Producao  ⚠️ janela própria, calculada sozinha
- `Produto = CREDENCIAMENTO`, `Status ∈ {DIGITADO, REPESCAGEM, VALIDADO}`, contar `Cnpj` único por **`DataCredenciamento`**.
- **Comparar N dias úteis**, porque o dado do credenciamento vem com atraso. `CORTE_CRED` é **automático**: é a data máxima de `DataCredenciamento` em `Producao.xlsx` (não existe dado mais novo que isso, então não há nada para ajustar manualmente a cada rodada). O mesmo vale para `CORTE_CONTAS` (máximo de `DataAberturaConta`) e `CORTE_INDIC` (máximo de `DATA INDICACAO` no FVE).

### 4.4 Time ativo — Usuarios (não é mais do PainelVagas)
- `Cargo = CONSULTOR`, **efetivamente trabalhando ou volta em prazo certo**: sem desligamento e com `Situacao` **vazia ou FÉRIAS**. **AFASTAMENTO e GESTANTE não contam** (retorno indeterminado; regra ajustada em 23/09/2026 — entre 01/09/2026 e essa data, férias também não contava).
- **Mês corrente**: usar `Usuarios_Atual` **sem filtro de data** — a planilha é baixada no dia, então já está atualizada.
- **Mês anterior**: usar o snapshot daquele mês (`Usuarios_<Mês>`), que está congelado. Aqui a regra de **data é obrigatória**: admitido **até o último dia da janela** e não desligado até lá (desligado depois do dia final conta, porque naquele dia ainda trabalhava).

### 4.5 Produtividade
Produção da janela ÷ **time ativo do próprio mês**: contas abertas ÷ time ativo e credenciamento ÷ time ativo.
- Na **tabela por supervisão**, as colunas se chamam **Produtividade de contas abertas** e **Produtividade de credenciamento**, sempre do mês corrente.
- No bloco **O mês em números**, o 4º card compara a **produtividade do mês corrente com a do mês anterior** (cada mês com o seu próprio time ativo).

---

## 5. Cruzamentos

- **FVE ↔ Usuarios → por CPF** (`CPF PROMOTOR`). Cascata: **Usuarios_Atual → Julho → Junho** (pega quem saiu da base atual).
- **Producao ↔ Usuarios → por Matricula.** Mesma cascata. Matrícula órfã (não achou) → usar nome/hierarquia da própria produção (desligado de mês anterior).
- **Hierarquia é sempre a de Usuarios** (fonte da verdade). O cargo define o bucket: consultor → seu supervisor; supervisor → ele mesmo; coordenador → nível coordenação.
- **Remoto** = equipe da **Mariana Kruger** (matrícula `12958` ou `REMOTO`). Presencial = todo o resto. Sempre separados.
- **Quadrante** liga por **nome** (normalizar: maiúsculas, sem acento).
- **Quem entra na lista de abas de coordenador**: mesma regra do detalhamento por
  supervisão (seção 7) aplicada um nível acima — só aparece coordenador **ativo**,
  ou **desligado mas com equipe ativa embaixo dele** (a equipe existe, precisa de
  dono). Coordenador desligado e sem ninguém na equipe some da lista de abas e das
  tabelas "Resultado por coordenação" nos dois dashboards (`_coord_ativo_ou_com_equipe`
  em `gerar_dashboard.py`).

---

## 6. Regras de apresentação (inegociáveis)

- **Nunca abreviar** — nem mês, nem coluna, nem "Contas abertas" / "Credenciamento".
- Sem textos entre parênteses desnecessários no HTML.
- Hierarquia sempre **Coordenador → Supervisor → Consultor**.
- **Presencial e Remoto separados**.
- Valores da tabela **centralizados**; colunas de produtividade **destacadas**.
- Datas por extenso; nomes completos.

---

## 7. Estrutura do dashboard (ordem dos blocos = ordem do e-mail)

1. **O mês em números** — 4 cards: Indicações, Contas abertas, Credenciamento e **Produtividade** (mês anterior → mês corrente + variação). O time ativo aparece como linha de texto abaixo dos cards.
2. **Histórico do ano** — 2 gráficos de linha em SVG (Contas abertas, Credenciamento), um ponto por mês de janeiro até o mês corrente, com área sob a linha, rótulo de valor e variação percentual mês a mês em cada ponto. **Cada mês entra só com os primeiros N dias úteis** (N = dias úteis já decorridos no mês corrente até o corte automático daquela métrica) — nunca o mês fechado inteiro, senão o mês corrente (sempre parcial) apareceria como queda frente aos meses fechados. N é fixo por métrica (contas/credenciamento podem ter N diferentes, já que os cortes são independentes). **Decisão de 2026-09-15: sem detalhamento por coordenador/supervisão** — cada aba Presencial (visão geral e todos os coordenadores) mostra o mesmo valor cheio do Presencial inteiro; a aba Remoto mostra o valor cheio do Remoto. **100% baseado na Produção, sem consultar Usuários**: Presencial/Remoto é decidido direto pelo `NomeCoordenador` cru da própria Produção (Mariana = Remoto, resto = Presencial), sem cascata nem cruzamento por matrícula — isso evita o problema de matrícula órfã (que não resolve em Usuários) ficar de fora dos dois grupos. Indicações não entra (vem do FVE, que não tem coluna de coordenador crua). Fonte: `historico_mensal()` em `comparativo_core.py`.
3. **Resultado por supervisão** — tabela ordenada **da maior queda ao maior crescimento em contas abertas**. Colunas: contas abertas mês anterior / mês corrente / variação / **Produtividade de contas abertas**; credenciamento mês anterior / mês corrente / variação / **Produtividade de credenciamento**. Linha de total da coordenação.
4. **Performance por nível de entrega** — 4 faixas horizontais do Quadrante (Alta performance/Verde, Quase sempre entregam/Amarelo, Baixa performance/Vermelho, Em plano de ação). **Sem** o nível de experiência.
5. **Ritmo diário e necessidade do mês** — 3 gráficos de barra horizontal (indicações, contas abertas, credenciamento). Três barras: média do mês anterior por dia útil; necessário por dia no mês corrente (total do mês anterior ÷ dias úteis do mês corrente); ritmo atual (produção da janela ÷ dias decorridos). Barra verde se ≥ necessário, vermelha se abaixo. **Explicação em negrito antes dos gráficos.**
6. **Pontos de atenção** — cards personalizados: como o mês abriu; quem puxou; ponto de ação (**adaptativo** — "Credenciamento é o ponto de ação" se caiu, ou "Onde ficar de olho" se subiu, nomeando os supervisores que recuaram); leitura por nível.

Uma aba por coordenador. A lista de presenciais é **dinâmica**: puxa de `Usuarios_Atual` quem tem `Cargo = COORDENADOR/GERENTE` e `projeto = Presencial`, filtrando por ativo ou com equipe ativa. Os nomes das abas são gerados automaticamente (primeiro nome, ou primeiro + sobrenome quando há colisão). (Remoto/Mariana é projeto separado — incluir só se pedido.)

---

## 8. Texto do e-mail

Ordem: **números → resultado por supervisão → performance por nível → ritmo → pontos de atenção**. Um **título por bloco**, **linha separadora** entre eles, e marcador `[Imagem N]` no ponto onde entra o print de cada bloco. Copiar e colar direto. Sempre incluir a **observação do credenciamento em 4 dias úteis**.

---

## 9. Ressalvas e insights recorrentes

- **VALIDADO ausente na Produção**: credenciamentos que já ativaram podem ter saído da base. A comparação de credenciamento pode ficar distorcida — sempre avisar.
- **Janela do credenciamento**: comparar 5 dias de um mês contra 4 efetivos do outro é injusto. Igualar os dias úteis dos dois lados (4×4) muda a leitura — nesta análise a "queda geral" do credenciamento virou alta/estável na maioria depois do ajuste.
- **Duas lentes diferentes, não confundir**: a **tabela** compara começo contra começo (justo); o **ritmo** compara o pace atual contra o total do mês fechado anterior. Credenciamento é "back-loaded" (acelera no fim do mês), então no ritmo aparece abaixo do necessário no começo — não é queda real.
- **Crescimento de contas pode vir de novos** (consultores em experiência, fora do Quadrante). Tratar como leitura à parte.
- **Régua absoluta** (gatilho e projeção), nunca média do time.
- **Gap temporal**: pendente recente pode já ter ativado — o banco é a fonte da verdade e devolve com atraso.

---

## 10. Checklist ao rodar em um novo chat

1. Conectar a pasta e ler as skills AK.
2. Confirmar a **janela de dias úteis** do mês (excluir hoje) — `ANO`, `MES_ATUAL`, `MES_ANT` continuam manuais em `comparativo_core.py`; os cortes (`CORTE_CONTAS`/`CORTE_CRED`/`CORTE_INDIC`) são automáticos, não precisam de conferência.
3. Rodar os cálculos (seções 4 e 5), separando Presencial/Remoto.
4. Gerar o dashboard (seção 7) e os textos (seção 8) por coordenador.
5. Validar: somas batem com os totais, CNPJ único, cascata de usuários, atuando coerente.
