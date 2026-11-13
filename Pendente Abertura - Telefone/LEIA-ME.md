# Pendente de Abertura com o telefone do cliente

Cópia do `Pendente de Abertura - VBA Macro.xlsm` de produção, criada em 11/11/2026. O original não foi alterado.

## O que mudou

Mudou só a consulta **Geral** do Power Query:

- Agora ela também lê as colunas `DDD` e `TELEFONE` do FVE (AK + JGK), que já vinham no CSV mas eram descartadas.
- A coluna nova **Telefone** fica logo depois de Razão Social, no formato `(71) 99292-9263`. Os telefones fixos ficam como `(11) 3333-4444`.

O resto continua igual. A macro acha a coluna Coordenador pelo nome, então a coluna nova não atrapalha a separação por coordenador.

## Teste (11/11/2026)

Foram 1.022 linhas, todas com telefone.
