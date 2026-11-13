# AK Central (Fase 1)

Um executável só para a operação diária: valida a base, registra o veredito do auditor, distribui
e abre os três apps. Os fluxos **não foram alterados**: o executável roda o código das pastas de sempre.

## Como usar
1. Abra `dist\AK_Central\AK_Central.exe` (pode criar um atalho na Área de Trabalho).
2. O painel abre no navegador em http://localhost:5070.
3. Siga a **Linha do dia**:
   1. **Validar a base**: coloque os arquivos em `Central\Entrada` e clique em Validar.
   2. **Veredito do auditor**: rode o agente `auditor-base` no Claude Code e registre LIBERAR ou SEGURAR.
   3. **Distribuir**: copia a base para as pastas dos fluxos (com backup).
4. Com as três etapas feitas, os botões dos apps liberam:
   - Boletim Supervisores (porta 5151)
   - Fluxos VBA, 6 planilhas, sem o Capacity (porta 5000), que também exige o pré-voo em ordem
   - Relatório Diária, cópia do `Fluxo Planilhas\Comparativo` (porta 8050)

## Configuração
`dist\AK_Central\config.json`, ao lado do .exe:
- `documentos`: pasta base (padrão `%USERPROFILE%\Documents`, funciona em qualquer usuário).
- `apps`: pasta, script e porta de cada app, e os arquivos de dados conferidos.
- `exigir_auditor` / `exigir_distribuicao`: liga/desliga cada trava.

## O que mudou em relação ao painel.py
- Uma porta só para o painel; os apps rodam pelo próprio executável (Python 3.14 e todas as bibliotecas dentro).
- Nova etapa do auditor (camada 2), gravada em `Central\auditorias`.
- Apps só liberam com a distribuição **do laudo atual** feita hoje.
- Pré-voo de pastas olha o arquivo mais antigo (um arquivo novo não esconde os velhos).
- Capacity fora do pré-voo e do executável.
- Corrigidos: erro com corpo vazio nas rotas, timeout do validador sem tratamento, abertura de `.xlsm` pelo painel.

## Recompilar
Dê dois cliques em `app\Construir AK Central.bat` (usa o Python 3.14 do PC e o PyInstaller).
O build varre os fluxos e inclui no .exe toda biblioteca que eles importam. Se um fluxo passar a usar
uma biblioteca nova, basta instalar no Python e recompilar.

## Requisitos do PC
- Excel desktop com macros (Fluxos VBA) e OneDrive sincronizado com a Intranet.
- Chromium do Playwright em `%LOCALAPPDATA%\ms-playwright` (PDFs do Boletim Supervisores).
- Internet para o hub VBA (ele carrega o socket.io e as fontes de CDN).

## Testes feitos em 13/10/2026
- 40 bibliotecas importadas pelos fluxos carregam dentro do .exe; PDF via Playwright gerado;
  win32com, tkinter e locale pt-BR funcionando.
- Painel servido pelo .exe; distribuição simulada rodou pelo .exe (bloqueou corretamente por um
  arquivo extra na Entrada).
- **Ainda não testado:** abrir cada app real pelo .exe (sobe servidores, Excel e e-mail; fazer na primeira rodada real).
