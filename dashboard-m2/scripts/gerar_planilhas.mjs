// Gera as planilhas de pendentes do M2 por coordenador (mesmo layout do botão "Baixar Excel" do painel) na pasta Planilhas/.
// Cada arquivo tem as abas Pendentes, Sem consultor, Resumo por supervisor e Como ler. Também gera uma da empresa.
// Uso: node scripts/gerar_planilhas.mjs   (rode antes o python scripts/gerar_dados.py para atualizar os dados)
import { mkdirSync, mkdtempSync, readFileSync, rmSync } from "node:fs"
import { createRequire } from "node:module"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import { build } from "esbuild"

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..")
const pastaSaida = join(raiz, "Planilhas")
const tmp = mkdtempSync(join(tmpdir(), "planilhas-m2-"))

const dataHora = (iso) => {
  const d = new Date(iso)
  return `${d.toLocaleDateString("pt-BR")} às ${d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`
}

try {
  // o módulo de exportação é TypeScript do painel: empacota para o Node junto com o ExcelJS
  const modulo = join(tmp, "exportar-excel.cjs")
  await build({
    entryPoints: [join(raiz, "src/lib/exportar-excel.ts")],
    bundle: true,
    platform: "node",
    format: "cjs",
    target: "node20",
    outfile: modulo,
    logLevel: "error",
  })
  const { montarWorkbook } = createRequire(import.meta.url)(modulo)

  const dados = JSON.parse(readFileSync(join(raiz, "public/data/m2.json"), "utf8"))
  const ativos = JSON.parse(readFileSync(join(raiz, "scripts/html/coordenadores_ativos.json"), "utf8")).map((n) => n.toUpperCase())
  const { meta } = dados
  const fontesFat = Object.entries(meta.faturamento?.fontes ?? {})
  const base = [
    `Producao de ${dataHora(meta.atualizadoArquivo)}`,
    fontesFat.length ? `Faturamento Getnet: ${fontesFat.map(([rede, f]) => `${rede} de ${dataHora(f.atualizado)}`).join(", ")}` : "Sem arquivo de faturamento",
    `Gerado em ${dataHora(new Date().toISOString())}`,
  ]

  const curto = (n) => {
    const p = n.toLowerCase().split(" ").map((x) => x.charAt(0).toUpperCase() + x.slice(1))
    return p.length > 1 ? `${p[0]} ${p.at(-1)}` : p[0]
  }

  mkdirSync(pastaSaida, { recursive: true })
  const salvar = async (nome, lista, equipe) => {
    const wb = await montarWorkbook(lista, {
      mesAtual: meta.mesAtual,
      mesesFat: meta.faturamento?.meses ?? null,
      equipe,
      soDesligados: false,
      abaSemConsultor: true,
      filtros: [],
      base,
    })
    await wb.xlsx.writeFile(join(pastaSaida, nome))
    const desligados = lista.filter((p) => p.desligado).length
    const pontos = lista.reduce((s, p) => s + p.op, 0)
    console.log(`  ${nome}: ${lista.length} pendentes · ${pontos.toLocaleString("pt-BR")} pts de oportunidade nos pendentes · ${desligados} sem consultor`)
  }

  console.log(`Producao de ${meta.atualizadoArquivo} · pasta ${pastaSaida}`)
  const ficam = new Set(ativos)
  await salvar(`Pendentes M2 ${meta.mesAtual} - Empresa.xlsx`, dados.pendentes.filter((p) => ficam.has(p.coord)))
  for (const coord of ativos) {
    const lista = dados.pendentes.filter((p) => p.coord === coord)
    if (!lista.length) {
      console.warn(`  Aviso: ${coord} sem pendentes no mês, planilha não gerada`)
      continue
    }
    await salvar(`Pendentes M2 ${meta.mesAtual} - ${curto(coord)}.xlsx`, lista, coord)
  }
} finally {
  rmSync(tmp, { recursive: true, force: true })
}
