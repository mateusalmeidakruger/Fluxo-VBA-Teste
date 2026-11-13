// Gera os HTMLs avulsos do Painel M2 na pasta HTML/: um da empresa (só coordenadores ativos) e um por equipe,
// cada um com JS, CSS, fontes e os dados embutidos (abre sem servidor).
// Uso: node scripts/gerar_html.mjs   (rode antes o python scripts/gerar_dados.py para atualizar os dados)
import { execFileSync } from "node:child_process"
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join } from "node:path"
import { fileURLToPath } from "node:url"
import { build } from "esbuild"

const raiz = join(dirname(fileURLToPath(import.meta.url)), "..")
const pastaSaida = join(raiz, "HTML")
const tmp = mkdtempSync(join(tmpdir(), "painel-m2-"))

const titulo = (n) =>
  n
    .toLowerCase()
    .split(" ")
    .map((p) => p.charAt(0).toUpperCase() + p.slice(1))
    .join(" ")
// "LEANDRO AUGUSTO DE PONTES FIDELIS" -> "Leandro Fidelis"
const curto = (n) => {
  const p = titulo(n).split(" ")
  return p.length > 1 ? `${p[0]} ${p.at(-1)}` : p[0]
}

try {
  // 1. JavaScript: React + componentes em um bundle só
  const js = await build({
    entryPoints: [join(raiz, "src/html/entry.tsx")],
    bundle: true,
    minify: true,
    format: "iife",
    target: "es2020",
    jsx: "automatic",
    define: { "process.env.NODE_ENV": '"production"' },
    logLevel: "error",
    write: false,
  })
  const codigo = js.outputFiles[0].text.replace(/<\/script/gi, "<\\/script")

  // 2. CSS: o mesmo globals.css do Next, compilado pelo Tailwind lendo as classes de src/
  const cssSaida = join(tmp, "painel.css")
  execFileSync(
    process.execPath,
    [join(raiz, "node_modules/@tailwindcss/cli/dist/index.mjs"), "-i", join(raiz, "src/app/globals.css"), "-o", cssSaida, "--minify"],
    { cwd: raiz, stdio: "pipe" },
  )
  const css = readFileSync(cssSaida, "utf8")

  // 3. Fontes Geist (latin) em base64
  const fonte = (arq, familia) =>
    `@font-face{font-family:"${familia}";font-weight:100 900;font-display:swap;src:url(data:font/woff2;base64,${readFileSync(
      join(raiz, "scripts/html", arq),
    ).toString("base64")}) format("woff2")}`
  const fontes = fonte("geist.woff2", "Geist") + fonte("geist-mono.woff2", "Geist Mono")
  const tema = `try{var t=localStorage.getItem("tema");if(t==="dark"||(!t&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}`

  const pagina = (dados, tituloPagina) => `<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${tituloPagina}</title>
<meta name="description" content="Reativação de contas e credenciamentos no M2 (Almeida Kruger)">
<script>${tema}</script>
<style>${fontes}:root{--font-sans:"Geist",system-ui,"Segoe UI",sans-serif;--font-geist-mono:"Geist Mono",ui-monospace,monospace}</style>
<style>${css}</style>
</head>
<body class="min-h-full flex flex-col antialiased">
<div id="raiz" class="flex min-h-full flex-1 flex-col"></div>
<script>window.__M2_DADOS__=${JSON.stringify(dados).replace(/</g, "\\u003c")};</script>
<script>${codigo}</script>
</body>
</html>`

  // 4. Dados: só os coordenadores ativos (scripts/html/coordenadores_ativos.json)
  const base = JSON.parse(readFileSync(join(raiz, "public/data/m2.json"), "utf8"))
  const ativos = JSON.parse(readFileSync(join(raiz, "scripts/html/coordenadores_ativos.json"), "utf8")).map((n) => n.toUpperCase())
  const presentes = new Set(base.linhas.map((l) => l[3]))
  for (const n of ativos) if (!presentes.has(n)) console.warn(`Aviso: ${n} não aparece no M2 da Producao`)
  const recorte = ativos.filter((n) => presentes.has(n))

  // soNosTotais (ex.: Antonio Carlos): entra nos totais da empresa, nunca nas listas nem nos HTMLs de equipe
  const soNosTotais = base.meta.soNosTotais ?? []
  const recortar = (coords, extraMeta, comTotais = false) => {
    const ficam = new Set(coords)
    const linhasFicam = new Set(comTotais ? [...coords, ...soNosTotais] : coords)
    return {
      ...base,
      meta: { ...base.meta, recorte: coords, ...extraMeta },
      linhas: base.linhas.filter((l) => linhasFicam.has(l[3])),
      pendentes: base.pendentes.filter((p) => ficam.has(p.coord)),
    }
  }

  mkdirSync(pastaSaida, { recursive: true })
  const gerados = []
  const salvar = (nome, dados, tituloPagina) => {
    const html = pagina(dados, tituloPagina)
    writeFileSync(join(pastaSaida, nome), html, "utf8")
    gerados.push(`${nome} (${(html.length / 1024 / 1024).toFixed(1)} MB, ${dados.pendentes.length} pendentes)`)
  }

  salvar("Painel M2 - Empresa.html", recortar(recorte, {}, true), "Painel M2 · Empresa")
  for (const coord of recorte) {
    salvar(`Painel M2 - Equipe ${curto(coord)}.html`, recortar([coord], { equipe: coord }), `Painel M2 · Equipe ${curto(coord)}`)
  }

  console.log(`Producao de ${base.meta.atualizadoArquivo} · ${recorte.length} coordenadores ativos · pasta ${pastaSaida}`)
  for (const g of gerados) console.log(`  ${g}`)
} finally {
  rmSync(tmp, { recursive: true, force: true })
}
