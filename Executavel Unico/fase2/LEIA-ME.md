# AK Central, Fase 2: núcleo comum + fluxos VBA em pandas

Criado em 23/10/2026. Nada aqui altera os fluxos em produção: lê as mesmas fontes, grava só em
`saida_teste\` e, para o OneDrive, apenas **mostra** o plano de distribuição (não copia).

## Estrutura
- `config.json`: caminhos (OneDrive, Central, fontes de cada fluxo) e lista de coordenadores
- `ak_core\fontes.py`: leitura única de Produção, Parcial2, FVE AK+JGK, Usuários e Pendentes (+ conversões no estilo do Power Query)
- `ak_core\respostas.py`: Parte 1 do hub (junta as respostas do OneDrive) e o plano da Parte 3
- `ak_core\saida.py`: a macro `Separar_Abas_Com_Planilha1` em Python (uma planilha por coordenador, mesmo visual)
- `fluxos\<fluxo>.py`: `montar()` = o Power Query; `rodar()` = o fluxo inteiro em modo teste
- `rodar_fluxo.py`: `python rodar_fluxo.py pendente_credenciamento`
- `comparar.py`: `python comparar.py pendente_credenciamento` (novo x .xlsm x OneDrive de hoje)

## Status dos fluxos
| Fluxo | Status |
|---|---|
| Pendente Credenciamento | PRONTO. Em 23/10 bateu com o antigo: Geral (401 linhas) e as 6 planilhas do OneDrive iguais em valores e visual |
| Confirmação | PRONTO (26/10). Geral 1.811 linhas e as 5 planilhas iguais ao antigo em valores e visual |
| Pendente de Ativação | PRONTO (26/10). Geral 2.195 linhas igual; planilhas iguais (Aragon só difere na largura da coluna A, editada pelo coordenador) |
| Contas Fora SLA | PRONTO (26/10). Geral 16 contas e as 4 planilhas iguais; avisa no log a conta sem coordenador |
| Não Digitados | PRONTO (26/10). Geral 130 linhas e as 5 planilhas iguais (versão de 23/10, Produção completa) |
| Pendente de Abertura | PRONTO (26/10) com a regra CORRIGIDA: sem contas abertas, sem não digitados, sem "NÃO DIGITADO NO PORTAL" no Substatus. Bate com a cópia corrigida (1.073). `corrigido=False` reproduz o antigo (1.183, igual ao .xlsm e ao OneDrive) |

## Diferença conhecida
Ordem das linhas: o Power Query devolve as linhas na ordem que sai da junção com a Resposta
(sem regra de negócio). O fluxo novo mantém a ordem do Portal. O conteúdo é o mesmo.

## Pendências de negócio (26/10/2026)
- Separar Confirmação, Pendente de Credenciamento e Pendente de Ativação (hoje repetem contas: 365, 918 e 211 em comum). Sugestão: ordem do funil Confirmação > Credenciamento > Ativação. Aguardando o Mateus.
- Fora SLA: CNPJ com zero à esquerda nunca casa com a Parcial2 no Power Query (mantido igual para bater).
- Não Digitados: CNPJ só com digitação CANCELADA e reindicado não entra; FVE sem filtro de status (entram Negada/Conta Aberta).
- Coordenador sem pasta no OneDrive (Antonio Carlos, Maysa) tem a planilha apagada pelo hub.
