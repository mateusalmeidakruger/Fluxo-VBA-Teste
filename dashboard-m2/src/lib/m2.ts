// Tipos, agregação e formatação dos dados de M2 (public/data/m2.json, gerado por scripts/gerar_dados.py)

export type Produto = "conta" | "get"

// [mes, produto, canal, coord, sup, cons, n, ativa, movi, canc, pend, pts, op]
export type Linha = [string, Produto, string, string, string, string, number, number, number, number, number, number, number]

export type SituacaoFat = "movimentando" | "parou" | "so_ativou" | "nunca_usou"

export type Faturamento = { situacao: SituacaoFat; tpv: number; mesAtual: number; meses: number[] }

export type Pendente = {
  cnpj: string
  razao: string
  telefone: string
  // em quantos CNPJs da Producao esse telefone aparece (3 ou mais = provavelmente do consultor)
  telCompartilhado: number
  desligado: boolean
  fat: Faturamento | null
  // registro de origem (M0/M1) do mesmo CNPJ e produto
  m01: { status: string; substatus: string } | null
  produto: Produto
  substatus: string
  abertura: string
  op: number
  canal: string
  coord: string
  sup: string
  cons: string
}

export type DadosM2 = {
  meta: {
    arquivo: string
    atualizadoArquivo: string
    geradoEm: string
    mesAtual: string
    emApuracao: string[]
    meses: string[]
    usuarios?: string | null
    // coordenadores que contam só nos totais da empresa (não aparecem em filtros, rankings, histórico nem listas)
    soNosTotais?: string[]
    faturamento?: {
      fontes: Record<string, { arquivo: string; atualizado: string }>
      meses: string[] | null
      limiteSoAtivou: number
    }
    // preenchidos só no HTML avulso (scripts/gerar_html.mjs)
    recorte?: string[]
    periodoPadrao?: string
    equipe?: string
  }
  linhas: Linha[]
  pendentes: Pendente[]
}

export type Totais = { n: number; ativa: number; canc: number; pend: number; pts: number; op: number }
export type ParTotais = Record<Produto, Totais>

export type Filtros = { canal: string; coord: string; sup: string }
export const TODOS = "__todos__"

export const REGUA_GET = 0.7

// coordenadores que saíram: não aparecem no ranking de coordenadores (pedido em 10/11/2026)
export const COORDENADORES_INATIVOS = new Set([
  "MAYSA SOUZA MOREIRA",
  "TBA SP E LITORAL NORTE",
  "ANTONIO CARLOS PEREIRA DA COSTA",
  "MARCIO ANACLETO DA SILVA",
])

const vazio = (): Totais => ({ n: 0, ativa: 0, canc: 0, pend: 0, pts: 0, op: 0 })
export const parVazio = (): ParTotais => ({ conta: vazio(), get: vazio() })

function somar(t: Totais, l: Linha) {
  t.n += l[6]
  t.ativa += l[7]
  t.canc += l[9]
  t.pend += l[10]
  t.pts += l[11]
  t.op += l[12]
}

export function passaFiltro(f: Filtros, canal: string, coord: string, sup: string) {
  return (
    (f.canal === TODOS || canal === f.canal) &&
    (f.coord === TODOS || coord === f.coord) &&
    (f.sup === TODOS || sup === f.sup)
  )
}

export function filtrarLinhas(linhas: Linha[], f: Filtros) {
  return linhas.filter((l) => passaFiltro(f, l[2], l[3], l[4]))
}

export function totaisPorMes(linhas: Linha[]) {
  const porMes = new Map<string, ParTotais>()
  for (const l of linhas) {
    if (!porMes.has(l[0])) porMes.set(l[0], parVazio())
    somar(porMes.get(l[0])![l[1]], l)
  }
  return porMes
}

export function totais(linhas: Linha[], meses: Set<string>) {
  const t = parVazio()
  for (const l of linhas) if (meses.has(l[0])) somar(t[l[1]], l)
  return t
}

export type Nivel = "coord" | "sup" | "cons"
const IDX: Record<Nivel, number> = { coord: 3, sup: 4, cons: 5 }

export type LinhaRanking = ParTotais & { nome: string; pai: string }

export function ranking(linhas: Linha[], meses: Set<string>, nivel: Nivel): LinhaRanking[] {
  const grupos = new Map<string, LinhaRanking>()
  for (const l of linhas) {
    if (!meses.has(l[0])) continue
    const nome = l[IDX[nivel]] as string
    if (!grupos.has(nome)) {
      const pai = nivel === "sup" ? l[3] : nivel === "cons" ? l[4] : l[2]
      grupos.set(nome, { nome, pai, ...parVazio() })
    }
    const g = grupos.get(nome)!
    // coordenador pode ter consultores em mais de um canal
    if (nivel === "coord" && !g.pai.split(", ").includes(l[2])) g.pai += `, ${l[2]}`
    somar(g[l[1]], l)
  }
  return [...grupos.values()]
}

// totais de cada coordenador/supervisor/consultor mês a mês
export function historico(linhas: Linha[], nivel: Nivel) {
  const porNome = new Map<string, Map<string, ParTotais>>()
  for (const l of linhas) {
    const nome = l[IDX[nivel]] as string
    if (!porNome.has(nome)) porNome.set(nome, new Map())
    const meses = porNome.get(nome)!
    if (!meses.has(l[0])) meses.set(l[0], parVazio())
    somar(meses.get(l[0])![l[1]], l)
  }
  return porNome
}

export const taxa = (t: Totais) => (t.n ? t.ativa / t.n : null)
export const taxaCanc = (t: Totais) => (t.n ? t.canc / t.n : null)

// ---------- períodos ----------

export type Periodo = { id: string; rotulo: string; meses: string[] }

export function periodos(meta: DadosM2["meta"]): Periodo[] {
  const fechados = meta.meses.filter((m) => !meta.emApuracao.includes(m))
  const lista: Periodo[] = []
  if (fechados.length >= 3) lista.push({ id: "f3", rotulo: "Últimos 3 meses fechados", meses: fechados.slice(-3) })
  if (fechados.length >= 6) lista.push({ id: "f6", rotulo: "Últimos 6 meses fechados", meses: fechados.slice(-6) })
  lista.push({ id: "fall", rotulo: `Ano todo · meses fechados (${mesCurto(fechados[0])}–${mesCurto(fechados.at(-1)!)})`, meses: fechados })
  for (const m of [...meta.meses].reverse()) {
    const apur = meta.emApuracao.includes(m)
    lista.push({ id: m, rotulo: `${mesLongo(m)}${apur ? " · em apuração" : ""}`, meses: [m] })
  }
  return lista
}

// janela imediatamente anterior, com o mesmo tamanho, para o comparativo dos KPIs
export function periodoAnterior(todos: string[], meses: string[]) {
  const ini = todos.indexOf(meses[0])
  if (ini < meses.length) return null
  return todos.slice(ini - meses.length, ini)
}

// ---------- formatação ----------

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
const MESES_LONGOS = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]

export function mesCurto(m: string) {
  const [a, mm] = m.split("-")
  return `${MESES[+mm - 1]}/${a.slice(2)}`
}

export function mesLongo(m: string) {
  const [a, mm] = m.split("-")
  return `${MESES_LONGOS[+mm - 1]} ${a}`
}

// M2 nasce 2 meses-calendário depois da abertura
export function safra(m: string) {
  const [a, mm] = m.split("-").map(Number)
  const d = new Date(a, mm - 3, 1)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`
}

const nf = new Intl.NumberFormat("pt-BR")
const nf1 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 })
export const num = (v: number) => nf.format(Math.round(v))
export const pts = (v: number) => nf1.format(v)
export const pct = (v: number | null, casas = 1) =>
  v === null ? "—" : `${(v * 100).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas })}%`

export function rotuloCanal(c: string) {
  return ({ Presencial: "Presencial", Remoto: "Remoto", Remoto_Brasil: "Remoto Brasil", Nao_Definido: "Não definido" } as Record<string, string>)[c] ?? c
}

export function titulo(nome: string) {
  const minusc = new Set(["da", "de", "do", "das", "dos", "e"])
  return nome
    .toLowerCase()
    .split(" ")
    .map((p, i) => (i > 0 && minusc.has(p) ? p : p.charAt(0).toUpperCase() + p.slice(1)))
    .join(" ")
}

export function dataHora(iso: string) {
  const d = new Date(iso)
  return `${d.toLocaleDateString("pt-BR")} às ${d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`
}

// ---------- faturamento da máquina (arquivo Getnet do Santander) ----------

export const SITUACOES: { id: SituacaoFat | "sem_dado"; rotulo: string; descricao: string; cor: string }[] = [
  { id: "movimentando", rotulo: "Movimentando", descricao: "Passou valor no mês atual: está perto de ativar", cor: "var(--status-bom)" },
  { id: "parou", rotulo: "Usou e parou", descricao: "Passou valor em meses anteriores, nada no mês atual", cor: "var(--status-alerta)" },
  { id: "so_ativou", rotulo: "Só ativou", descricao: "Um único movimento pequeno: só o valor para ativar a máquina", cor: "var(--status-serio)" },
  { id: "nunca_usou", rotulo: "Nunca usou", descricao: "Nenhum real passado desde o credenciamento", cor: "var(--status-critico)" },
  { id: "sem_dado", rotulo: "Sem dado", descricao: "CNPJ não está no arquivo de faturamento", cor: "var(--muted-foreground)" },
]

export const situacaoDe = (p: Pendente) => p.fat?.situacao ?? "sem_dado"

export const cancelouM01 = (p: Pendente) => p.m01?.status === "CANCELADO" || p.m01?.status === "ANALISE_CANCELAMENTO"

export function rotuloStatusM01(p: Pendente) {
  if (!p.m01) return "Sem registro"
  return (
    { CANCELADO: "Cancelado", ANALISE_CANCELAMENTO: "Em análise de cancelamento", VALIDADO: "Validado", REPESCAGEM: "Repescagem", DIGITADO: "Digitado" } as Record<string, string>
  )[p.m01.status] ?? p.m01.status
}

const moedaFmt = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 })
export const moeda = (v: number) => moedaFmt.format(v)

export function telefoneFmt(t: string) {
  const d = t.replace(/^55(?=\d{10,11}$)/, "")
  if (d.length === 11) return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`
  if (d.length === 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`
  return t
}
