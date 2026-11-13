# Central da base do dia

Um só lugar para receber a base do dia, validar e distribuir para os fluxos. Nenhum fluxo roda com uma base que não passou na validação.

## Rotina diária

1. **Baixar** os arquivos do dia e colocar em `Entrada\`, substituindo os de ontem:
   - `Producao.xlsx`
   - `FVE AK.csv`
   - `FVE JGK.csv` (aqui sempre com este nome; o distribuidor renomeia para cada fluxo)
   - `Parcial2.xlsx` (opcional; se não vier, os fluxos VBA continuam com o que já têm)
   - `Contas_Pendentes_Credenciamento.xlsx`, do Portal AK (opcional, mesma regra)
   - `Usuarios\Usuarios_Atual.xlsx`, mais os arquivos dos meses anteriores (`Usuarios_Setembro.xlsx` etc.)
2. **Validar** (camada 1): `python validador.py`
   - Resultado no terminal e em `laudos\`. REPROVADO: o laudo diz o que está errado; baixe de novo e valide de novo.
3. **Auditar** (camada 2): pedir ao Claude "rode o auditor-base". Ele responde LIBERAR ou SEGURAR.
4. **Distribuir**: `python distribuidor.py` (ou `--simular` para só ver o plano).
   - Só funciona com o laudo de hoje aprovado e com os arquivos idênticos aos validados.
   - Copia para 6 destinos, cada um com o nome que o fluxo espera: `Fluxo Supervisores\dados`,
     `Relatório Diária Atualizado\Comparativo\Dados`, a `Fonte de Dados` dos fluxos VBA (FVE e Parcial2),
     a `Fonte de Dados` do Pendente Credenciamento,
     `Downloads\Diária` (Produção do Pendente de Ativação) e `Documents\Fluxo Planilhas\Base_Usuarios`
     (Usuários do Não Digitados e do Capacity).
5. Rodar os fluxos normalmente.

Tudo isso também pode ser feito pelo Painel Central (`..\Iniciar Painel.bat`).

Não copie mais a base à mão para as pastas dos fluxos: a cópia manual pula a validação.

## Virada de mês

O `Usuarios_Atual.xlsx` do mês que fechou vira `Usuarios_<Mês>.xlsx` (com `DataRef` no dia 1 daquele mês) e o novo Atual entra. A Diária exige o arquivo do mês anterior, e o validador confere isso.

## Se algo der errado depois de distribuir

Cada distribuição guarda os arquivos anteriores dos fluxos em `backups\<data_hora>\` (são mantidos os 10 mais recentes, cerca de 64 MB cada). Para voltar:

    python distribuidor.py --restaurar 2026-10-09_161841

Os backups ficam fora das pastas dos fluxos de propósito: o Fluxo Supervisores lê qualquer `.xlsx` da pasta Usuarios.

## Pastas

| Pasta | Conteúdo |
| --- | --- |
| `Entrada\` | A base do dia, como foi baixada |
| `laudos\` | Um laudo por validação (`.json` para os scripts, `.md` para ler) |
| `historico\` | Retrato de cada dia aprovado, usado para comparar com o dia seguinte |
| `backups\` | Arquivos dos fluxos antes de cada distribuição |
| `distribuicoes\` | Registro de cada distribuição: laudo usado, assinaturas, backup |
