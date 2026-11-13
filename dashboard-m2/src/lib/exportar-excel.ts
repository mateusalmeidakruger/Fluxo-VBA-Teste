// Exporta a lista de pendentes para um .xlsx já formatado (gerado no navegador, funciona offline no HTML avulso)
import type { Borders, Fill, Font, Worksheet } from "exceljs"
import {
  SITUACOES,
  cancelouM01,
  mesCurto,
  mesLongo,
  rotuloCanal,
  rotuloStatusM01,
  situacaoDe,
  telefoneFmt,
  titulo,
  type Pendente,
  type SituacaoFat,
} from "@/lib/m2"

export type ContextoExcel = {
  mesAtual: string
  mesesFat: string[] | null
  equipe?: string
  soDesligados: boolean
  // planilhas em lote: além da lista principal, uma aba só com os pendentes de consultor desligado
  abaSemConsultor?: boolean
  filtros: string[]
  base: string[]
}

// cores no padrão do painel (sem o "#")
const NAVY = "FF0F1A2A"
const TINTA = "FF1F1F1D"
const TINTA_2 = "FF52514E"
const TINTA_3 = "FF898781"
const LINHA = "FFE1E0D9"
const ZEBRA = "FFF8F8F6"
const AZUL = "FF2A78D6"
const LARANJA = "FFD95926"
const VERMELHO = "FFB42D2D"

const COR_SITUACAO: Record<SituacaoFat | "sem_dado", { fundo: string; texto: string }> = {
  movimentando: { fundo: "FFE3F4E3", texto: "FF0B6B0B" },
  parou: { fundo: "FFFFF4D6", texto: "FF8A5A00" },
  so_ativou: { fundo: "FFFDE8DE", texto: "FF9A3B12" },
  nunca_usou: { fundo: "FFFBE2E2", texto: "FF9B2222" },
  sem_dado: { fundo: "FFF1F1EF", texto: TINTA_2 },
}

const FONTE = "Calibri"
const fonte = (extra: Partial<Font> = {}): Partial<Font> => ({ name: FONTE, size: 10, color: { argb: TINTA }, ...extra })
const preenchimento = (argb: string): Fill => ({ type: "pattern", pattern: "solid", fgColor: { argb } })
const linhaInferior: Partial<Borders> = { bottom: { style: "thin", color: { argb: LINHA } } }

const MOEDA = '"R$" #,##0.00;-"R$" #,##0.00;"–"'
const PONTOS = '#,##0.0;-#,##0.0;"–"'
const INTEIRO = '#,##0;-#,##0;"–"'

const cnpjFmt = (c: string) => c.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5")
const dataIso = (iso: string) => {
  if (!iso) return null
  const [a, m, d] = iso.split("-").map(Number)
  return new Date(Date.UTC(a, m - 1, d))
}

function cabecalho(ws: Worksheet, linha: number, ultimaColuna: number, tituloTexto: string, linhas: string[]) {
  ws.mergeCells(linha, 1, linha, ultimaColuna)
  const t = ws.getCell(linha, 1)
  t.value = tituloTexto
  t.font = fonte({ size: 16, bold: true, color: { argb: NAVY } })
  ws.getRow(linha).height = 26
  linhas.forEach((texto, i) => {
    ws.mergeCells(linha + 1 + i, 1, linha + 1 + i, ultimaColuna)
    const c = ws.getCell(linha + 1 + i, 1)
    c.value = texto
    c.font = fonte({ size: 10, color: { argb: i === 0 ? TINTA_2 : TINTA_3 } })
  })
}

function estiloCabecalhoTabela(ws: Worksheet, linha: number, colunas: number) {
  const r = ws.getRow(linha)
  r.height = 30
  for (let c = 1; c <= colunas; c++) {
    const cel = r.getCell(c)
    cel.font = fonte({ bold: true, color: { argb: "FFFFFFFF" } })
    cel.fill = preenchimento(NAVY)
    cel.alignment = { vertical: "middle", horizontal: "left", wrapText: true, indent: 1 }
  }
}

type Coluna = {
  titulo: string
  largura: number
  valor: (p: Pendente) => string | number | Date | null
  formato?: string
  alinhar?: "left" | "right" | "center"
  estilo?: (p: Pendente) => { fonte?: Partial<Font>; fundo?: string } | null
}

export async function montarWorkbook(lista: Pendente[], ctx: ContextoExcel) {
  const { default: ExcelJS } = await import("exceljs")
  const wb = new ExcelJS.Workbook()
  wb.creator = "Painel M2 · Almeida Kruger"
  wb.created = new Date()

  const recorte = ctx.equipe ? `Equipe ${titulo(ctx.equipe)}` : "Empresa · só coordenadores ativos"
  // ---------------- abas de lista ----------------
  function abaLista(nomeAba: string, tituloLista: string, itens: Pendente[]) {
    const opTotal = itens.reduce((s, p) => s + p.op, 0)
    const desligados = itens.filter((p) => p.desligado).length
    const ws = wb.addWorksheet(nomeAba, {
      views: [{ state: "frozen", xSplit: 1, ySplit: 6, showGridLines: false }],
      pageSetup: { orientation: "landscape", fitToPage: true, fitToWidth: 1, fitToHeight: 0, paperSize: 9 },
    })

    const colunas: Coluna[] = [
      { titulo: "Empresa", largura: 50, valor: (p) => p.razao, estilo: () => ({ fonte: fonte({ bold: true }) }) },
      { titulo: "CNPJ", largura: 20, valor: (p) => cnpjFmt(p.cnpj) },
      { titulo: "Telefone", largura: 17, valor: (p) => (p.telefone ? telefoneFmt(p.telefone) : null) },
      {
        titulo: "Obs. telefone",
        largura: 20,
        valor: (p) => (p.telCompartilhado >= 3 ? `Repetido em ${p.telCompartilhado} CNPJs` : null),
        estilo: (p) => (p.telCompartilhado >= 3 ? { fonte: fonte({ italic: true, color: { argb: "FF8A5A00" } }) } : null),
      },
      {
        titulo: "Produto",
        largura: 10,
        valor: (p) => (p.produto === "get" ? "GET" : "Conta"),
        alinhar: "center",
        estilo: (p) => ({ fonte: fonte({ bold: true, color: { argb: p.produto === "get" ? LARANJA : AZUL } }) }),
      },
      { titulo: "Oportunidade (pts)", largura: 13, valor: (p) => p.op, formato: PONTOS, alinhar: "right" },
      {
        titulo: "Situação da máquina",
        largura: 18,
        valor: (p) => SITUACOES.find((s) => s.id === situacaoDe(p))!.rotulo,
        alinhar: "center",
        estilo: (p) => {
          const c = COR_SITUACAO[situacaoDe(p)]
          return { fundo: c.fundo, fonte: fonte({ bold: true, color: { argb: c.texto } }) }
        },
      },
      {
      titulo: "Status no M0/M1",
      largura: 16,
      valor: (p) => rotuloStatusM01(p),
      alinhar: "center",
      estilo: (p) =>
        cancelouM01(p) ? { fonte: fonte({ bold: true, color: { argb: VERMELHO } }), fundo: "FFFBE2E2" } : { fonte: fonte({ color: { argb: TINTA_3 } }) },
    },
    {
      titulo: "Motivo no M0/M1",
      largura: 30,
      valor: (p) => (cancelouM01(p) && p.m01?.substatus ? titulo(p.m01.substatus) : null),
      estilo: () => ({ fonte: fonte({ color: { argb: TINTA_2 } }) }),
    },
    { titulo: "TPV médio", largura: 13, valor: (p) => (p.fat ? p.fat.tpv : null), formato: MOEDA, alinhar: "right" },
      ...(ctx.mesesFat ?? []).map(
        (m, i): Coluna => ({
          titulo: `Faturamento ${mesCurto(m)}`,
          largura: 13,
          valor: (p) => (p.fat ? (p.fat.meses[i] ?? 0) : null),
          formato: MOEDA,
          alinhar: "right",
          estilo: () => (i === (ctx.mesesFat?.length ?? 0) - 1 ? { fonte: fonte({ bold: true }) } : null),
        }),
      ),
      { titulo: "Substatus", largura: 34, valor: (p) => (p.substatus ? titulo(p.substatus) : "Sem substatus"), estilo: () => ({ fonte: fonte({ color: { argb: TINTA_2 } }) }) },
      { titulo: "Consultor", largura: 30, valor: (p) => titulo(p.cons) },
      {
        titulo: "Consultor desligado",
        largura: 12,
        valor: (p) => (p.desligado ? "Sim" : "Não"),
        alinhar: "center",
        estilo: (p) => (p.desligado ? { fonte: fonte({ bold: true, color: { argb: VERMELHO } }), fundo: "FFFBE2E2" } : { fonte: fonte({ color: { argb: TINTA_3 } }) }),
      },
      { titulo: "Supervisor", largura: 30, valor: (p) => titulo(p.sup) },
      { titulo: "Coordenador", largura: 30, valor: (p) => titulo(p.coord) },
      { titulo: "Canal", largura: 14, valor: (p) => rotuloCanal(p.canal) },
      { titulo: "Abertura da conta", largura: 13, valor: (p) => dataIso(p.abertura), formato: "dd/mm/yyyy", alinhar: "center" },
    ]

    cabecalho(ws, 1, colunas.length, `${tituloLista} · ${mesLongo(ctx.mesAtual)}`, [
      `${recorte} · ${itens.length.toLocaleString("pt-BR")} pendentes · ${opTotal.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} pts de oportunidade nos pendentes · ${desligados} com consultor desligado · ${itens.filter(cancelouM01).length} cancelaram no M0/M1`,
      ctx.filtros.length ? `Filtros: ${ctx.filtros.join(" · ")}` : "Sem filtros aplicados",
      ctx.base.join(" · "),
    ])

    const linhaCab = 6
    colunas.forEach((c, i) => {
      ws.getColumn(i + 1).width = c.largura
      ws.getCell(linhaCab, i + 1).value = c.titulo
    })
    estiloCabecalhoTabela(ws, linhaCab, colunas.length)

    itens.forEach((p, idx) => {
      const r = ws.getRow(linhaCab + 1 + idx)
      r.height = 18
      colunas.forEach((c, i) => {
        const cel = r.getCell(i + 1)
        cel.value = c.valor(p)
        cel.font = fonte()
        cel.border = linhaInferior
        cel.alignment = { vertical: "middle", horizontal: c.alinhar ?? "left", indent: c.alinhar ? 0 : 1 }
        if (c.formato) cel.numFmt = c.formato
        if (idx % 2 === 1) cel.fill = preenchimento(ZEBRA)
        const e = c.estilo?.(p)
        if (e?.fonte) cel.font = e.fonte
        if (e?.fundo) cel.fill = preenchimento(e.fundo)
      })
    })
    if (itens.length)
      ws.autoFilter = { from: { row: linhaCab, column: 1 }, to: { row: linhaCab + itens.length, column: colunas.length } }
  }

  if (ctx.soDesligados) abaLista("Sem consultor", "Pendentes sem consultor", lista)
  else abaLista("Pendentes", "Pendentes de reativação M2", lista)
  if (ctx.abaSemConsultor && !ctx.soDesligados)
    abaLista("Sem consultor", "Pendentes sem consultor", lista.filter((p) => p.desligado))

  // ---------------- aba 2: resumo por supervisor ----------------
  const rs = wb.addWorksheet("Resumo por supervisor", {
    views: [{ state: "frozen", ySplit: 5, showGridLines: false }],
    pageSetup: { orientation: "landscape", fitToPage: true, fitToWidth: 1, fitToHeight: 0, paperSize: 9 },
  })
  type Linha = { sup: string; coord: string; get: number; conta: number; op: number; desl: number; canc01: number } & Record<SituacaoFat | "sem_dado", number>
  const porSup = new Map<string, Linha>()
  for (const p of lista) {
    if (!porSup.has(p.sup))
      porSup.set(p.sup, { sup: p.sup, coord: p.coord, get: 0, conta: 0, op: 0, desl: 0, canc01: 0, movimentando: 0, parou: 0, so_ativou: 0, nunca_usou: 0, sem_dado: 0 })
    const l = porSup.get(p.sup)!
    l[p.produto]++
    l.op += p.op
    l[situacaoDe(p)]++
    if (p.desligado) l.desl++
    if (cancelouM01(p)) l.canc01++
  }
  const resumo = [...porSup.values()].sort((a, b) => b.op - a.op)
  const colResumo: { titulo: string; largura: number; v: (l: Linha) => string | number; fmt?: string; sit?: SituacaoFat | "sem_dado" }[] = [
    { titulo: "Supervisor", largura: 34, v: (l) => titulo(l.sup) },
    { titulo: "Coordenador", largura: 30, v: (l) => titulo(l.coord) },
    { titulo: "Oportunidade dos pendentes (pts)", largura: 20, v: (l) => l.op, fmt: PONTOS },
    { titulo: "Pendentes", largura: 11, v: (l) => l.get + l.conta, fmt: INTEIRO },
    { titulo: "GET", largura: 9, v: (l) => l.get, fmt: INTEIRO },
    { titulo: "Conta", largura: 9, v: (l) => l.conta, fmt: INTEIRO },
    ...SITUACOES.map((s) => ({ titulo: s.rotulo, largura: 15, v: (l: Linha) => l[s.id], fmt: INTEIRO, sit: s.id })),
    { titulo: "Consultor desligado", largura: 12, v: (l) => l.desl, fmt: INTEIRO },
    { titulo: "Cancelou no M0/M1", largura: 12, v: (l) => l.canc01, fmt: INTEIRO },
  ]
  cabecalho(rs, 1, colResumo.length, `Resumo por supervisor · ${mesLongo(ctx.mesAtual)}`, [
    `${recorte} · ordenado pela oportunidade de pontuação dos pendentes`,
    ctx.filtros.length ? `Filtros: ${ctx.filtros.join(" · ")}` : "Sem filtros aplicados",
  ])
  const cabR = 5
  colResumo.forEach((c, i) => {
    rs.getColumn(i + 1).width = c.largura
    rs.getCell(cabR, i + 1).value = c.titulo
  })
  estiloCabecalhoTabela(rs, cabR, colResumo.length)
  colResumo.forEach((c, i) => {
    if (c.sit) {
      const cel = rs.getCell(cabR, i + 1)
      cel.fill = preenchimento(COR_SITUACAO[c.sit].fundo)
      cel.font = fonte({ bold: true, color: { argb: COR_SITUACAO[c.sit].texto } })
    }
  })
  resumo.forEach((l, idx) => {
    const r = rs.getRow(cabR + 1 + idx)
    r.height = 18
    colResumo.forEach((c, i) => {
      const cel = r.getCell(i + 1)
      cel.value = c.v(l)
      cel.font = fonte({ bold: i === 0 })
      cel.border = linhaInferior
      cel.alignment = { vertical: "middle", horizontal: c.fmt ? "right" : "left", indent: c.fmt ? 0 : 1 }
      if (c.fmt) cel.numFmt = c.fmt
      if (idx % 2 === 1) cel.fill = preenchimento(ZEBRA)
    })
  })
  // linha de total
  const tot = rs.getRow(cabR + 1 + resumo.length)
  tot.height = 20
  colResumo.forEach((c, i) => {
    const cel = tot.getCell(i + 1)
    if (i === 0) cel.value = "Total"
    else if (c.fmt) {
      const letra = rs.getColumn(i + 1).letter
      cel.value = resumo.length ? { formula: `SUM(${letra}${cabR + 1}:${letra}${cabR + resumo.length})` } : 0
      cel.numFmt = c.fmt
    }
    cel.font = fonte({ bold: true, color: { argb: NAVY } })
    cel.border = { top: { style: "medium", color: { argb: NAVY } } }
    cel.alignment = { vertical: "middle", horizontal: c.fmt ? "right" : "left", indent: c.fmt ? 0 : 1 }
  })
  if (resumo.length)
    rs.addConditionalFormatting({
      ref: `C${cabR + 1}:C${cabR + resumo.length}`,
      rules: [
        {
          type: "dataBar",
          priority: 1,
          minLength: 0,
          maxLength: 100,
          gradient: false,
          border: false,
          showValue: true,
          color: { argb: "FFEB6834" },
          cfvo: [{ type: "min" }, { type: "max" }],
        } as never,
      ],
    })

  // ---------------- aba 3: como ler ----------------
  const leg = wb.addWorksheet("Como ler", { views: [{ showGridLines: false }] })
  leg.getColumn(1).width = 26
  leg.getColumn(2).width = 100
  cabecalho(leg, 1, 2, "Como ler esta planilha", ["Definições usadas no Painel M2"])
  let lin = 4
  const secao = (nome: string) => {
    leg.mergeCells(lin, 1, lin, 2)
    const c = leg.getCell(lin, 1)
    c.value = nome
    c.font = fonte({ bold: true, size: 11, color: { argb: "FFFFFFFF" } })
    c.fill = preenchimento(NAVY)
    c.alignment = { indent: 1, vertical: "middle" }
    leg.getRow(lin).height = 22
    lin++
  }
  const item = (termo: string, texto: string, cor?: { fundo: string; texto: string }) => {
    const a = leg.getCell(lin, 1)
    const b = leg.getCell(lin, 2)
    a.value = termo
    b.value = texto
    a.font = fonte({ bold: true, color: { argb: cor?.texto ?? TINTA } })
    if (cor) a.fill = preenchimento(cor.fundo)
    b.font = fonte({ color: { argb: TINTA_2 } })
    a.alignment = { vertical: "middle", indent: 1 }
    b.alignment = { vertical: "middle", wrapText: true, indent: 1 }
    a.border = linhaInferior
    b.border = linhaInferior
    leg.getRow(lin).height = 30
    lin++
  }
  secao("Situação da máquina (faturamento Getnet desde o credenciamento)")
  for (const s of SITUACOES) item(s.rotulo, s.descricao, COR_SITUACAO[s.id])
  lin++
  secao("Colunas")
  item("Oportunidade (pts)", "OportunidadesDePontos do cliente pendente: pontos que ainda entram se o M2 ativar. O banco pode converter só parte.")
  item("TPV médio", "Valor médio passado na máquina por mês desde o mês do credenciamento, contando os meses sem movimento.")
  item("Faturamento por mês", "Débito + crédito + Pix do mês, pelo arquivo SAIDA_INFO_FAT_GETNET do Santander. O mês atual vem parcial.")
  item("Consultor desligado", "O consultor que vendeu não está mais ativo na Usuarios: supervisor ou gerente precisa assumir o contato.")
  item("Status no M0/M1", "Como está o registro de origem (M0/M1) do mesmo CNPJ e produto. Cancelado = o banco cancelou a conta ou o credenciamento lá no M0/M1; o motivo aparece na coluna ao lado.")
  item("Obs. telefone", "O mesmo número aparece em 3 ou mais CNPJs da produção: provavelmente é o telefone do consultor, não do cliente.")
  item("Pendente", "M2 do mês que ainda não ativou e não foi cancelado: ainda dá para reativar.")

  return wb
}

// "LEANDRO AUGUSTO DE PONTES FIDELIS" -> "Leandro_Fidelis"
export function nomeArquivoExcel(ctx: ContextoExcel) {
  const sufixo = ctx.equipe ? titulo(ctx.equipe).split(" ").filter((_, i, v) => i === 0 || i === v.length - 1).join("_") : "Empresa"
  return `${ctx.soDesligados ? "Sem_consultor" : "Pendentes"}_M2_${ctx.mesAtual}_${sufixo}.xlsx`
}

// botão "Baixar Excel" do painel: monta e baixa no navegador
export async function exportarExcel(lista: Pendente[], ctx: ContextoExcel) {
  const wb = await montarWorkbook(lista, ctx)
  const buffer = await wb.xlsx.writeBuffer()
  const blob = new Blob([buffer], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" })
  const a = document.createElement("a")
  a.href = URL.createObjectURL(blob)
  a.download = nomeArquivoExcel(ctx)
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
