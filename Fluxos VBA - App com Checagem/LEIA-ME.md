# App dos Fluxos VBA, com checagem da atualização

Cópia de `Fluxo Planilhas Satanica\Codigos`, feita em 23/10/2026. O original não foi alterado.

## O que mudou (só em `Fluxo_Planilhas_Web.py`, Parte 2)

| Antes | Agora |
| --- | --- |
| `RefreshAll()` em segundo plano, esperando as conexões pararem (até 120 s) | Atualiza conexão por conexão e espera cada uma terminar |
| Um erro do Power Query (fonte faltando, nome errado) passava calado. A macro rodava com os dados antigos e distribuía | Erro em qualquer conexão: aparece **FALHA** no log, a macro e a distribuição são canceladas e o fluxo fica como erro |
| Se o tempo de 120 s acabasse, seguia mesmo assim | Não existe mais esse tempo. Espera a atualização terminar |
| Salvava a planilha mesmo quando dava erro | Só salva se a atualização e a macro terminarem sem erro |

Foi assim que o Pendente de Abertura ficou com os dados de 14/10 até 23/10/2026, sem nenhum aviso.

A atualização ficou um pouco mais lenta: o Não Digitados levou 75 s no teste, contra cerca de 45 s antes.

## Teste (23/10/2026, com planilhas descartáveis e sem OneDrive)

- Com o JGK apontando para um arquivo que não existe: deu FALHA em "Consulta - FVE Consolidado", a macro não rodou, a planilha não foi salva e o fluxo retornou erro.
- Normal: atualizou sem erros, rodou a macro, salvou e gerou as 6 planilhas dos coordenadores.

## Para usar

O AK Central e o atalho abrem o app de `Fluxo Planilhas Satanica\Codigos`. Para valer, o `Fluxo_Planilhas_Web.py` de lá precisa ser trocado por este, com backup. Se for usar o `Iniciar.exe`, ele também precisa ser recompilado (`Recompilar Iniciar.bat`).
