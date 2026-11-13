# Painel Central AK

Uma página para conduzir o dia inteiro: validar a base, distribuir, conferir as fontes dos fluxos VBA e abrir os três apps que já existem.

**O painel não altera nenhum código nem planilha dos fluxos.** Ele só lê as pastas, roda o validador e o distribuidor da Central e inicia os apps como eles já são.

## Como abrir

Dois cliques em `Iniciar Painel.bat` (ou `python painel.py`). A página abre em http://localhost:5070.

## Os quatro passos

1. **Base do dia.** Mostra o laudo de hoje. Botões: Validar a base, Simular distribuição, Distribuir para os fluxos. Sem laudo aprovado, nada abaixo é liberado.
2. **Pré-voo dos fluxos VBA.** Lê, direto do arquivo de cada `.xlsm` (sem abrir o Excel), os caminhos que as consultas do Power Query usam e confere se cada fonte existe e é de hoje. Também avisa se a planilha está aberta no Excel. Os arquivos de Resposta Comercial são refeitos pelo hub ao rodar, então só bloqueiam se faltarem.
3. **Rodar os fluxos.** Um cartão por app: Fluxos VBA (porta 5000), Fluxo Supervisores (5151) e Diária (8050). O botão inicia o app numa janela própria, ou abre a página se ele já estiver rodando. Os Fluxos VBA só liberam com o pré-voo em ordem.
4. **Saídas de hoje.** Dashboards, PDFs e laudos gerados hoje, com clique para abrir.

## Por que o pré-voo existe

O hub dos Fluxos VBA atualiza o Excel com os alertas desligados e segue em frente mesmo se a atualização falhar ou passar de 120 segundos. Se uma fonte do Power Query não existir, a macro roda sobre os dados antigos guardados na planilha, o hub salva e distribui aos gerentes sem aviso. Em 09/10/2026 isso aconteceu com o Pendente de Ativação: a planilha salva às 09:30 tinha dados só até 05/10 (abertura) e 06/10 (credenciamento), porque `Downloads\Diária\Producao.xlsx` não existia.

## Dependências

- Python com `flask`.
- A Central nesta pasta (`Central\`): validador.py, distribuidor.py, laudos, histórico e backups.
- Os três apps nos caminhos de sempre (configurados no início de `painel.py`).
