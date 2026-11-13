# RPA Downloads (base do dia)

Baixa do **Portal AK** (Usuários, Produção, Contas Pendentes de Credenciamento) e do
**Parceiro Santander** (FVE AK em Excel → convertido para `FVE AK.csv`) e entrega em
`Central\Entrada`, pronto para o validador. Agendado para **dias úteis às 07:30**.

O **FVE JGK** não é baixado aqui: só uma pessoa pode baixar. Plano: rodar uma cópia no PC
dela e mandar o arquivo para uma pasta central no OneDrive.

## Primeira vez
1. `python credenciais.py salvar AK_RPA_PortalAK`   (senha vai para o Cofre do Windows)
2. `python credenciais.py salvar AK_RPA_Santander`
3. `python token_email.py`  → entrar no Outlook Web (mateus.ferreira@almeidakruger.com.br) no navegador do robô
4. `python gravar_caminho.py portal_ak`  → caminho até os 3 downloads, depois fechar o navegador
5. `python gravar_caminho.py santander` → caminho até o FVE AK (filtro + checkbox)
6. `python rpa.py teste_login`
7. Quando rodar inteiro: `powershell -ExecutionPolicy Bypass -File agendar.ps1`

## Arquivos
- `rpa.py` robô · `credenciais.py` cofre do Windows · `gravar_caminho.py` gravador de cliques
- `token_email.py` lê o token no Outlook Web (só aceita e-mail que chegou DEPOIS do pedido)
- `converter_fve.py` Excel → CSV no formato exato do FVE atual (testado: idêntico byte a byte)
- `agendar.ps1` cria a tarefa "AK RPA Base do Dia" (seg–sex 07:30, com usuário logado)

## Status (15/10/2026)
- Portal AK: PRONTO e testado (`python rpa.py portal_ak --sem-entregar`), vai direto pelos endereços:
  - `/producoesAFConsulta` DataBase 01/01 do ano → hoje, "Gerencial" → `Producao.xlsx`
  - `/producoesAFConsulta` "Data base" = DATA_DIGITACAO, hoje−60 → hoje, "Gerencial" → `Parcial2.xlsx`
    (23/10/2026; o robô confere o período da digitação antes de entregar; desliga com `parcial2: null` no config)
  - `/relatcontratacao` mês corrente, 1º "Exportar" → `Usuarios\Usuarios Atual.xlsx` (+ coluna DataRef = dia 1 do mês)
  - `/relatDetalhes` 3º "Exportar" → `Contas_Pendentes_Credenciamento.xlsx`
  - `/producoesAFConsulta` DataBase dia 1 do mês → hoje, "Gerencial" → `Central\Parcial\Producao do Mes.xlsx`
    (23/10/2026; base da Diária e da Parcial, FORA da Entrada porque o validador só aceita 1 Produção lá (P01);
    o robô confere que a DataBase é só do mês; desliga com `producao_mes: null` no config)
- Santander (login + token + FVE AK): aguardando nova gravação
- Conversão FVE: pronta e testada · Agendamento: script pronto, ainda NÃO registrado
- Validador: o Pendentes real traz VALIDADO, e a regra C07 reprova isso (o arquivo atual do fluxo também tem)

## FVE JGK por e-mail (22/10/2026)
- `buscar_jgk.py`: procura no Outlook Web o e-mail de andressa.fontana@almeidakruger.com.br, assunto "FVE",
  anexo `ddmmaaaa - JGK.csv` com a data de HOJE. Confere das 07:40 às 08:30, a cada 5 min.
  Confere o cabeçalho e se todas as linhas são do corban JGK, depois entrega `Central\Entrada\FVE JGK.csv` (sem converter).
  Se não chegar até 08:30: log "NÃO CHEGOU" e a Entrada não é tocada.
- Teste: `python buscar_jgk.py --teste` (uma conferência, arquivo fica em temp_downloads\jgk)
- Agendar: `powershell -ExecutionPolicy Bypass -File agendar_jgk.ps1` (tarefa "AK RPA FVE JGK", seg–sex 07:40) — ainda NÃO registrado

## Usuários na Entrada (22/10/2026)
- O RPA grava `Entrada\Usuarios\Usuarios_Atual.xlsx` (substitui o de hoje; o distribuidor e o Capacity leem esse nome).
- Antes de gravar, a planilha que já estava na pasta com a MESMA DataRef com outro nome vai para
  `Central\Retirados da Entrada\aaaa-mm-dd\` (o validador reprova DataRef repetida, regra U07). Os meses anteriores ficam.
- Backup antes da mudança: `rpa_backup_20261022.py`, `config_backup_20261022.json`.
