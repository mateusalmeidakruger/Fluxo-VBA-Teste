# Contas Não Digitadas: busca na Produção completa

Cópia de `Fluxo Planilhas Satanica\Fluxos VBA\Fluxo Nao Digitados\Não Digitados\Contas Não Digitadas.xlsm`, criada em 23/10/2026. O original não foi alterado.

## O que mudou

Só a consulta **Produção** do Power Query:

- **Antes:** lia o `Parcial2.xlsx`, que cobre cerca de 60 dias por DataDigitacao.
- **Agora:** lê a Produção completa em `C:\Users\mateus.ferreira\Downloads\Diária\Producao.xlsx`, o mesmo arquivo do Pendente de Ativação e o mesmo destino do distribuidor.

O resto continua igual: FVE AK + JGK dos últimos 30 dias, só `CONTA_CORRENTE_PJ`, Base_Usuarios, Resposta Comercial e a macro que separa as planilhas por coordenador.

## Por quê

Um CNPJ digitado antes do início do Parcial2 e indicado de novo no FVE aparecia como "NÃO DIGITADO NO PORTAL AK". Em 23/10/2026 eram 42 de 194 contas: 11 VALIDADO, 1 REPESCAGEM e cerca de 30 só com digitação CANCELADA.

Qualquer digitação de conta, inclusive CANCELADA, conta como digitada. Esse é o mesmo critério que o original já usava dentro do Parcial2.

## Teste (23/10/2026, com a Produção validada da Central\Entrada)

- Original: 194 contas. Cópia: 153.
- Saíram exatamente as 42 já digitadas.
- Entrou 1 conta, 51043700000102. Ela foi digitada às 08:40:23, depois da extração da Produção (08:38) e antes da do Parcial2 (08:40). É só diferença de horário entre os dois downloads.

## Atenção

O resultado só fica certo se `Downloads\Diária\Producao.xlsx` for a Produção do dia. Em 23/10/2026 esse arquivo ainda era de 16/10.

A macro grava as planilhas dos coordenadores na pasta desta cópia, não na pasta do original.
