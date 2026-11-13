# Instrução de geração — Forecast e Dashboard Comparativo

## Pré-requisitos (instalar uma vez)

```bash
pip install pandas openpyxl python-calamine holidays numpy scipy
```

## Estrutura de arquivos

```
Comparativo Gustavo/
├── Codigo/
│   ├── comparativo_core.py      ← núcleo de dados (config aqui)
│   ├── gerar_dashboard.py       ← gera o Dashboard Comparativo
│   ├── forecast_ak.py           ← gera o modelo de forecast
│   ├── gatilho_classificacao.py ← classificação de consultores
│   ├── gerar_pagina_textos.py    ← página dos textos com botão de copiar
│   ├── forecast_results.json    ← saída do forecast (lido pelo dashboard)
│   └── INSTRUCAO_FORECAST.md    ← este arquivo
├── Dados/
│   ├── Producao.xlsx
│   ├── Usuarios/               (snapshots mensais com coluna DataRef: Usuarios_Atual.xlsx, Usuarios_Agosto.xlsx, ...)
│   ├── FVE AK.csv
│   └── FVE JGK.csv
└── Dashboards/
    ├── Dashboard_Comparativo_Agosto.html
    ├── Textos_Para_Copiar.html  ← textos com botão de copiar
    └── forecast_report.html     ← relatório detalhado do forecast
```

## Atualização diária — passo a passo

### 1. Atualizar os dados

Substituir os arquivos na pasta `Dados/` com as versões mais recentes extraídas do sistema:
- **Producao.xlsx** — exportar do BI
- **FVE AK.csv** e **FVE JGK.csv** — exportar do sistema do banco

### 2. Atualizar as datas de corte

Abrir `comparativo_core.py` e atualizar as 3 linhas de corte (seção 1):

```python
CORTE_CONTAS = date(2026, 8, 26)    # ← data até onde contas está confiável
CORTE_CRED   = date(2026, 8, 27)    # ← data até onde credenciamento está confiável
CORTE_INDIC  = date(2026, 8, 28)    # ← indicações (normalmente ontem)
```

**Importante:** `forecast_ak.py` herda essas datas automaticamente. Não precisa atualizar em dois lugares.

### 3. Rodar o forecast

```bash
cd "Comparativo Gustavo/Codigo"
python forecast_ak.py
```

Ele vai:
- Construir a base histórica normalizada (jan–jul)
- Rodar backtesting de 5 modelos × 5 meses × 7 posições
- Otimizar os pesos do modelo híbrido
- Gerar o forecast do mês atual
- Salvar `forecast_results.json` na pasta Codigo/

**Saída esperada:** resumo dos MAPEs e o forecast (ex: "FORECAST HÍBRIDO: 2.889")

### 4. Gerar o Dashboard Comparativo

```bash
python gerar_dashboard.py
```

Ele vai:
- Carregar todos os dados via comparativo_core
- Ler `forecast_results.json` (se existir) para a projeção
- Gerar `Dashboards/Dashboard_Comparativo_Agosto.html`
- Gerar os textos de e-mail (`Texto_Email_*.md`)

Na **Visão Geral**, a projeção usa o modelo híbrido (5 componentes, backtesting).
Nas **abas por coordenação**, a projeção é linear (run rate simples), pois o modelo é calibrado com dados da empresa inteira.

### 5. Gerar a página de textos para copiar

```bash
python gerar_pagina_textos.py
```

Lê os `Texto_Email_*.md` da pasta `Dashboards` e escreve
`Dashboards/Textos_Para_Copiar.html`: um cartão por coordenação, cada um com
botão que copia o texto já formatado (negrito preservado) para colar direto no
e-mail. Rodar sempre **depois** de `gerar_dashboard.py`.

O arquivo é um fragmento HTML válido como página: abre direto no navegador e
também pode ser publicado como Artifact sem nenhuma alteração.

### 6. (Opcional) Relatório detalhado do forecast

O `forecast_report.html` na pasta Dashboards/ é o relatório completo com:
- Comparação dos 5 modelos
- Heatmap de erro por posição no mês
- Composição dos pesos
- Curva histórica
- Metodologia

Para atualizar esse relatório, peça ao Claude com os dados novos.

## O que muda a cada dia?

Ao atualizar o corte (ex: de 25/08 para 26/08):
- O **acumulado real** aumenta (mais um dia de produção)
- A **posição no mês** avança (DU 18 → DU 19)
- Os **pesos do modelo** são recalibrados pelo backtesting
- O **forecast final** se ajusta — quanto mais perto do fim do mês, mais preciso

## Virada de mês

Ao iniciar um novo mês (ex: setembro):
1. Atualizar em `comparativo_core.py`:
   - `MES_ATUAL, MES_ANT = 9, 8`
   - Novas datas de corte
2. Agosto vira automaticamente mês de treino para o modelo
3. Rodar `forecast_ak.py` → `gerar_dashboard.py` normalmente

## Sobre o modelo

O forecast combina 5 componentes com pesos otimizados:

| Componente | O que faz |
|---|---|
| **Run Rate** | Projeção linear simples (acumulado ÷ DUs decorridos × DUs totais) |
| **Curva Histórica** | Usa o padrão de % realizado por posição no mês (mediana jan–jul) |
| **Produção Restante** | Acumulado + mediana da produção restante dos meses anteriores |
| **Meses Semelhantes** | Projeta pelo comportamento dos meses com trajetória parecida |
| **Tendência Recente** | Combina ritmo dos últimos 5 DUs com ritmo histórico restante |

Os pesos são calibrados por backtesting (SLSQP) minimizando o MAPE, sem vazamento de dados futuros.
