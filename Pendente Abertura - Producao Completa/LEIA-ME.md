# Pendente de Abertura: sem contas já abertas, com a Produção completa

Esta é uma cópia de `Fluxo Planilhas Satanica\Fluxos VBA\Fluxo VBA - Pendente Abertura\Contas Pendente de Abertura\Pendente de Abertura - VBA Macro.xlsm`, criada em 26/10/2026. O original não foi alterado.

## O que mudou

Mudaram só duas consultas do Power Query.

**Produção**
- **Antes:** lia o `Parcial2.xlsx`, que cobre cerca de 60 dias.
- **Agora:** lê a Produção completa em `C:\Users\mateus.ferreira\Downloads\Diária\Producao.xlsx`. É o mesmo arquivo que o Não Digitados e o Pendente de Ativação usam, e o distribuidor da Central atualiza esse arquivo.
- Marca como "Conta Aberta" o CNPJ que tem DataAberturaConta preenchida em qualquer linha de CONTA_CORRENTE_PJ.
- A ordenação usa `Table.Buffer` antes de tirar os CNPJs repetidos, para ficar sempre com a digitação mais recente.

**Geral**
- Traz a marca "Conta Aberta" e tira essas contas da lista antes de calcular o SLA.
- Tira também as contas sem nenhuma digitação na Produção, que antes apareciam como "NÃO DIGITADO NO PORTAL". Essas contas ficam com o fluxo Contas Não Digitadas (alteração de 26/10/2026, a pedido do Mateus).
- Removido o passo que escrevia "NÃO DIGITADO NO PORTAL" nas células vazias de Razão Social, Status e Substatus. Esse passo também marcava contas digitadas que não tinham substatus (159 no original de 26/10). Agora o Substatus vazio fica vazio.

O resto continua igual: FVE AK + JGK dos últimos 30 dias com status Devolução, Em abertura - Web ou Etapa Cliente, a pasta Usuários_diario, a Resposta Comercial e a macro que separa as planilhas por coordenador.

## Por quê

Em 26/10/2026 a lista do dia tinha 36 contas já abertas, de 1.183 linhas. O status do link no FVE atrasa em relação ao banco, e o fluxo nunca olhava a data de abertura. Além disso, 6 contas apareciam como "NÃO DIGITADO NO PORTAL" porque tinham sido digitadas antes da janela da Parcial2. Esse é o mesmo problema que foi corrigido no Não Digitados em 23/10.

## Teste (26/10/2026, com a base validada pela Central)

| | Original | Esta cópia |
| --- | --- | --- |
| Linhas | 1.183 | 1.073 |
| Contas já abertas na lista | 36 | 0 |
| "NÃO DIGITADO NO PORTAL" | 80 | 0 |

- Saíram 110 linhas: as 36 contas abertas e as 74 sem digitação. Não entrou nenhuma conta nova.
- As 74 sem digitação estão todas no Contas Não Digitadas de 26/10, então nenhuma conta deixa de ser cobrada.
- As 6 contas que eram "NÃO DIGITADO" por causa da janela da Parcial2 agora aparecem como CANCELADO, que é a digitação delas na Produção.
- Linhas por coordenador: Aragon 134 → 122, Gustavo 243 → 219, Leandro 318 → 283, Marcio 432 → 398, Mariana 56 → 51.
- Também saíram 2 contas abertas antes da data da indicação, que parecem ser reindicações.

## Atenção

- O resultado só fica certo se `Downloads\Diária\Producao.xlsx` for a Produção do dia.
- A macro grava as planilhas dos coordenadores na pasta desta cópia. Ela não grava no SharePoint.
