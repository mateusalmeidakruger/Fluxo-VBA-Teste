"use client"

import { useMemo, useState } from "react"
import { exportarExcel } from "@/lib/exportar-excel"
import { AlertTriangleIcon, FileSpreadsheetIcon, LoaderIcon, SearchIcon, UserXIcon, XIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Filtro } from "@/components/m2/filtros"
import {
  SITUACOES,
  TODOS,
  cancelouM01,
  mesCurto,
  mesLongo,
  moeda,
  num,
  pts,
  rotuloStatusM01,
  situacaoDe,
  telefoneFmt,
  titulo,
  type Pendente,
} from "@/lib/m2"
import { cn } from "@/lib/utils"

const LIMITE = 300

function cnpjFmt(c: string) {
  return c.replace(/^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$/, "$1.$2.$3/$4-$5")
}

const dataBr = (iso: string) => iso.split("-").reverse().join("/")
const infoSituacao = (id: string) => SITUACOES.find((s) => s.id === id)!

type Grupo = { nome: string; coord: string; get: number; conta: number; op: number }

export function Pendentes({
  lista,
  mesAtual,
  mesesFat,
  soDesligados = false,
  equipe,
  rodapeExcel = [],
}: {
  lista: Pendente[]
  mesAtual: string
  mesesFat: string[] | null
  soDesligados?: boolean
  equipe?: string
  // linhas de rodapé do Excel: de quando são a Producao, o faturamento etc.
  rodapeExcel?: string[]
}) {
  const [exportando, setExportando] = useState(false)
  const [coord, setCoord] = useState(TODOS)
  const [sup, setSup] = useState(TODOS)
  const [produto, setProduto] = useState<"todos" | "get" | "conta">("todos")
  const [situacao, setSituacao] = useState(TODOS)
  const [consultor, setConsultor] = useState<"todos" | "ativo" | "desligado">("todos")
  const [m01, setM01] = useState<"todos" | "cancelado" | "nao_cancelado">("todos")
  const [busca, setBusca] = useState("")

  const base = useMemo(() => (soDesligados ? lista.filter((p) => p.desligado) : lista), [lista, soDesligados])
  const doProduto = useMemo(
    () =>
      base
        .filter((p) => produto === "todos" || p.produto === produto)
        .filter((p) => situacao === TODOS || situacaoDe(p) === situacao)
        .filter((p) => consultor === "todos" || (consultor === "desligado") === p.desligado)
        .filter((p) => m01 === "todos" || (m01 === "cancelado") === cancelouM01(p)),
    [base, produto, situacao, consultor, m01],
  )
  const doCoord = useMemo(() => doProduto.filter((p) => coord === TODOS || p.coord === coord), [doProduto, coord])

  const opCoord = useMemo(
    () => [
      { value: TODOS, label: "Todos os coordenadores" },
      ...[...new Set(base.map((p) => p.coord))].sort().map((c) => ({ value: c, label: titulo(c) })),
    ],
    [base],
  )
  const opSup = useMemo(
    () => [
      { value: TODOS, label: "Todos os supervisores" },
      ...[...new Set(base.filter((p) => coord === TODOS || p.coord === coord).map((p) => p.sup))]
        .sort()
        .map((s) => ({ value: s, label: titulo(s) })),
    ],
    [base, coord],
  )
  const opSituacao = [{ value: TODOS, label: "Todas as situações" }, ...SITUACOES.map((s) => ({ value: s.id, label: s.rotulo }))]

  // painel da esquerda: quantos pendentes e quantos pontos cada supervisor tem
  const grupos = useMemo(() => {
    const m = new Map<string, Grupo>()
    for (const p of doCoord) {
      if (!m.has(p.sup)) m.set(p.sup, { nome: p.sup, coord: p.coord, get: 0, conta: 0, op: 0 })
      const g = m.get(p.sup)!
      g[p.produto]++
      g.op += p.op
    }
    return [...m.values()].sort((a, b) => b.op - a.op || b.get + b.conta - (a.get + a.conta))
  }, [doCoord])
  const maior = Math.max(1, ...grupos.map((g) => g.get + g.conta))

  const filtrada = useMemo(() => {
    const termo = busca.trim().toUpperCase()
    const digitos = termo.replace(/\D/g, "")
    return doCoord
      .filter((p) => sup === TODOS || p.sup === sup)
      .filter(
        (p) =>
          !termo ||
          p.razao.toUpperCase().includes(termo) ||
          p.cons.includes(termo) ||
          (digitos.length >= 4 && (p.cnpj.includes(digitos) || p.telefone.includes(digitos))),
      )
      .sort((a, b) => a.sup.localeCompare(b.sup) || a.cons.localeCompare(b.cons) || b.op - a.op)
  }, [doCoord, sup, busca])

  // resumo por situação da máquina (sobre o recorte atual, sem o filtro de situação)
  const porSituacao = useMemo(() => {
    const c = new Map<string, { n: number; op: number }>()
    for (const p of base
      .filter((p) => produto === "todos" || p.produto === produto)
      .filter((p) => consultor === "todos" || (consultor === "desligado") === p.desligado)
      .filter((p) => coord === TODOS || p.coord === coord)
      .filter((p) => sup === TODOS || p.sup === sup)) {
      const s = situacaoDe(p)
      if (!c.has(s)) c.set(s, { n: 0, op: 0 })
      c.get(s)!.n++
      c.get(s)!.op += p.op
    }
    return c
  }, [base, produto, consultor, coord, sup])

  const opAberta = filtrada.reduce((s, p) => s + p.op, 0)
  async function baixarExcel() {
    setExportando(true)
    try {
      const filtrosAtivos = [
        coord !== TODOS && `Coordenador ${titulo(coord)}`,
        sup !== TODOS && `Supervisor ${titulo(sup)}`,
        situacao !== TODOS && `Situação ${infoSituacao(situacao).rotulo}`,
        produto !== "todos" && `Produto ${produto === "get" ? "GET" : "Conta"}`,
        consultor !== "todos" && `Consultor ${consultor}`,
        m01 !== "todos" && (m01 === "cancelado" ? "Cancelou no M0/M1" : "Não cancelou no M0/M1"),
        busca.trim() && `Busca "${busca.trim()}"`,
      ].filter(Boolean) as string[]
      await exportarExcel(filtrada, { mesAtual, mesesFat, equipe, soDesligados, filtros: filtrosAtivos, base: rodapeExcel })
    } finally {
      setExportando(false)
    }
  }

  const temFiltro =
    coord !== TODOS || sup !== TODOS || produto !== "todos" || situacao !== TODOS || consultor !== "todos" || m01 !== "todos" || busca !== ""

  function limpar() {
    setCoord(TODOS)
    setSup(TODOS)
    setProduto("todos")
    setSituacao(TODOS)
    setConsultor("todos")
    setM01("todos")
    setBusca("")
  }

  return (
    <div className="flex flex-col gap-4">
      {soDesligados && (
        <div className="flex items-start gap-3 rounded-xl border border-status-critico/40 bg-card p-4 text-sm">
          <UserXIcon className="mt-0.5 size-5 shrink-0 text-texto-critico" />
          <p className="leading-relaxed">
            <strong className="font-medium">Estes clientes não têm mais consultor.</strong>{" "}
            <span className="text-muted-foreground">
              O consultor que vendeu foi desligado, então ninguém vai ligar para eles se o supervisor ou o gerente não
              assumir. A chance de reativar cai muito sem essa conversa.
            </span>
          </p>
        </div>
      )}

      <section className="flex flex-wrap items-end gap-3 rounded-xl border bg-card p-4">
        {!equipe && (
          <Filtro
            rotulo="Coordenador"
            valor={coord}
            opcoes={opCoord}
            onChange={(v) => {
              setCoord(v)
              setSup(TODOS)
            }}
            largura="w-64"
          />
        )}
        <Filtro rotulo="Supervisor" valor={sup} opcoes={opSup} onChange={setSup} largura="w-64" />
        <Filtro rotulo="Situação da máquina" valor={situacao} opcoes={opSituacao} onChange={setSituacao} largura="w-48" />
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-medium text-muted-foreground">Produto</span>
          <Tabs value={produto} onValueChange={(v) => setProduto(v as typeof produto)}>
            <TabsList>
              <TabsTrigger value="todos">Todos</TabsTrigger>
              <TabsTrigger value="get">GET</TabsTrigger>
              <TabsTrigger value="conta">Conta</TabsTrigger>
            </TabsList>
          </Tabs>
        </label>
        {!soDesligados && (
          <label className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted-foreground">Consultor</span>
            <Tabs value={consultor} onValueChange={(v) => setConsultor(v as typeof consultor)}>
              <TabsList>
                <TabsTrigger value="todos">Todos</TabsTrigger>
                <TabsTrigger value="ativo">Ativo</TabsTrigger>
                <TabsTrigger value="desligado">Desligado</TabsTrigger>
              </TabsList>
            </Tabs>
          </label>
        )}
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-medium text-muted-foreground">M0/M1</span>
          <Tabs value={m01} onValueChange={(v) => setM01(v as typeof m01)}>
            <TabsList>
              <TabsTrigger value="todos">Todos</TabsTrigger>
              <TabsTrigger value="cancelado">Cancelou</TabsTrigger>
              <TabsTrigger value="nao_cancelado">Não cancelou</TabsTrigger>
            </TabsList>
          </Tabs>
        </label>
        <label className="flex flex-col gap-1.5">
          <span className="text-xs font-medium text-muted-foreground">Buscar</span>
          <div className="relative">
            <SearchIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              placeholder="CNPJ, telefone, empresa ou consultor"
              className="w-64 bg-card pl-8"
            />
          </div>
        </label>
        {temFiltro && (
          <button
            className="h-8 px-2 text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
            onClick={limpar}
          >
            Limpar filtros
          </button>
        )}
        <div className="ml-auto flex items-end gap-6">
          <div className="text-right">
            <div className="text-xs text-muted-foreground">Pendentes</div>
            <div className="tabular text-2xl font-semibold">{num(filtrada.length)}</div>
          </div>
          <div className="text-right">
            <div className="text-xs text-muted-foreground">Oportunidade dos pendentes</div>
            <div className="tabular text-2xl font-semibold">{pts(opAberta)}</div>
          </div>
          <Button onClick={baixarExcel} disabled={!filtrada.length || exportando}>
            {exportando ? <LoaderIcon className="animate-spin" /> : <FileSpreadsheetIcon />} Baixar Excel
          </Button>
        </div>
      </section>

      {/* situação da máquina: clicar filtra a lista */}
      <section className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        {SITUACOES.map((s) => {
          const v = porSituacao.get(s.id) ?? { n: 0, op: 0 }
          const ativo = situacao === s.id
          return (
            <button
              key={s.id}
              onClick={() => setSituacao(ativo ? TODOS : s.id)}
              title={s.descricao}
              className={cn(
                "flex flex-col gap-1 rounded-xl border bg-card p-3 text-left transition-colors hover:bg-muted/60",
                ativo && "ring-2 ring-foreground/30",
              )}
            >
              <span className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                <span className="size-2.5 rounded-full" style={{ background: s.cor }} /> {s.rotulo}
                {ativo && <XIcon className="ml-auto size-3.5" />}
              </span>
              <span className="tabular text-xl font-semibold">{num(v.n)}</span>
              <span className="tabular text-xs text-muted-foreground">{pts(v.op)} pts de oportunidade</span>
            </button>
          )
        })}
      </section>

      <div className="grid gap-4 xl:grid-cols-[300px_minmax(0,1fr)] 2xl:grid-cols-[340px_minmax(0,1fr)]">
        <Card className="xl:sticky xl:top-20 xl:max-h-[calc(100dvh-6rem)]">
          <CardHeader>
            <CardTitle>Por supervisor</CardTitle>
            <CardDescription>Ordenado por oportunidade (pts) · clique para filtrar</CardDescription>
          </CardHeader>
          <CardContent className="min-h-0 overflow-auto">
            <div className="mb-3 flex items-center gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-sm bg-serie-get" /> GET
              </span>
              <span className="flex items-center gap-1.5">
                <span className="size-2.5 rounded-sm bg-serie-conta" /> Conta
              </span>
            </div>
            <ul className="flex flex-col gap-0.5">
              {grupos.map((g) => {
                const ativo = sup === g.nome
                return (
                  <li key={g.nome}>
                    <button
                      onClick={() => setSup(ativo ? TODOS : g.nome)}
                      className={cn(
                        "grid w-full gap-1.5 rounded-md px-2 py-2 text-left hover:bg-muted",
                        ativo && "bg-muted ring-1 ring-border",
                      )}
                    >
                      <div className="flex items-baseline gap-2 text-sm">
                        <span className="min-w-0 truncate font-medium">{titulo(g.nome)}</span>
                        {ativo && <XIcon className="size-3.5 shrink-0 text-muted-foreground" />}
                        <span className="tabular ml-auto shrink-0 font-medium">{pts(g.op)} pts</span>
                      </div>
                      <div className="flex h-1.5 gap-px overflow-hidden rounded-full bg-muted">
                        <div className="h-full bg-serie-get" style={{ width: `${(g.get / maior) * 100}%` }} />
                        <div className="h-full bg-serie-conta" style={{ width: `${(g.conta / maior) * 100}%` }} />
                      </div>
                      <div className="flex justify-between gap-2 text-xs text-muted-foreground">
                        <span className="truncate">{titulo(g.coord)}</span>
                        <span className="tabular shrink-0">
                          {num(g.get + g.conta)} {g.get + g.conta === 1 ? "pendente" : "pendentes"}
                        </span>
                      </div>
                    </button>
                  </li>
                )
              })}
              {grupos.length === 0 && <li className="py-6 text-center text-sm text-muted-foreground">Nenhum pendente.</li>}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>
              {soDesligados ? "Pendentes sem consultor" : "Pendentes de reativação"} · {mesLongo(mesAtual)}
            </CardTitle>
            <CardDescription>
              M2 do mês que ainda não ativou e não foi cancelado · TPV = média mensal passada na máquina desde o
              credenciamento
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="max-h-[calc(100dvh-16rem)] min-h-96 overflow-auto rounded-lg border">
              <Table>
                <TableHeader className="sticky top-0 z-10 bg-card">
                  <TableRow>
                    <TableHead>Empresa</TableHead>
                    <TableHead>Telefone</TableHead>
                    <TableHead>Produto</TableHead>
                    <TableHead className="text-right">Oportunidade</TableHead>
                    <TableHead>Máquina</TableHead>
                    <TableHead>M0/M1</TableHead>
                    <TableHead className="text-right">TPV médio</TableHead>
                    <TableHead className="text-right">{mesesFat ? mesCurto(mesesFat.at(-1)!) : "Mês"}</TableHead>
                    <TableHead>Consultor</TableHead>
                    <TableHead>Supervisor</TableHead>
                    <TableHead className="text-right">Abertura</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filtrada.slice(0, LIMITE).map((p) => {
                    const s = infoSituacao(situacaoDe(p))
                    return (
                      <TableRow key={`${p.cnpj}-${p.produto}`}>
                        <TableCell className="max-w-56 2xl:max-w-72">
                          <div className="truncate font-medium" title={p.razao}>
                            {p.razao}
                          </div>
                          <div className="tabular text-xs text-muted-foreground">{cnpjFmt(p.cnpj)}</div>
                        </TableCell>
                        <TableCell className="tabular whitespace-nowrap">
                          {p.telefone ? (
                            <span
                              className="inline-flex items-center gap-1"
                              title={
                                p.telCompartilhado >= 3
                                  ? `Este telefone aparece em ${p.telCompartilhado} CNPJs diferentes: provavelmente é do consultor, não do cliente`
                                  : undefined
                              }
                            >
                              <a className="hover:underline" href={`tel:+55${p.telefone}`}>
                                {telefoneFmt(p.telefone)}
                              </a>
                              {p.telCompartilhado >= 3 && (
                                <AlertTriangleIcon className="size-3.5 text-status-alerta" aria-label="Telefone repetido" />
                              )}
                            </span>
                          ) : (
                            <span className="text-muted-foreground">—</span>
                          )}
                        </TableCell>
                        <TableCell>
                          <Badge variant="outline" className="gap-1.5">
                            <span className={cn("size-2 rounded-full", p.produto === "get" ? "bg-serie-get" : "bg-serie-conta")} />
                            {p.produto === "get" ? "GET" : "Conta"}
                          </Badge>
                        </TableCell>
                        <TableCell className="tabular text-right font-medium">{p.op ? pts(p.op) : "—"}</TableCell>
                        <TableCell className="whitespace-nowrap" title={`${s.descricao}${p.substatus ? ` · ${titulo(p.substatus)}` : ""}`}>
                          <span className="inline-flex items-center gap-1.5 text-sm">
                            <span className="size-2 rounded-full" style={{ background: s.cor }} />
                            {s.rotulo}
                          </span>
                        </TableCell>
                        <TableCell className="whitespace-nowrap" title={p.m01?.substatus ? titulo(p.m01.substatus) : undefined}>
                          {cancelouM01(p) ? (
                            <span className="text-sm font-medium text-texto-critico">Cancelou</span>
                          ) : (
                            <span className="text-sm text-muted-foreground">{rotuloStatusM01(p)}</span>
                          )}
                        </TableCell>
                        <TableCell
                          className="tabular text-right"
                          title={p.fat && mesesFat ? mesesFat.map((m, i) => `${mesCurto(m)}: ${moeda(p.fat!.meses[i] ?? 0)}`).join(" · ") : undefined}
                        >
                          {p.fat ? moeda(p.fat.tpv) : "—"}
                        </TableCell>
                        <TableCell className="tabular text-right text-muted-foreground">{p.fat ? moeda(p.fat.mesAtual) : "—"}</TableCell>
                        <TableCell className="max-w-48">
                          <div className="truncate">{titulo(p.cons)}</div>
                          {p.desligado && <div className="text-xs font-medium text-texto-critico">desligado</div>}
                        </TableCell>
                        <TableCell className="max-w-48 truncate text-muted-foreground">{titulo(p.sup)}</TableCell>
                        <TableCell className="tabular text-right">{dataBr(p.abertura)}</TableCell>
                      </TableRow>
                    )
                  })}
                  {filtrada.length === 0 && (
                    <TableRow>
                      <TableCell colSpan={11} className="py-10 text-center text-muted-foreground">
                        Nenhum pendente com esses filtros.
                      </TableCell>
                    </TableRow>
                  )}
                </TableBody>
              </Table>
            </div>
            <p className="mt-2 text-xs text-muted-foreground">
              {filtrada.length > LIMITE
                ? `Mostrando ${num(LIMITE)} de ${num(filtrada.length)}. O Excel leva a lista inteira, com o faturamento mês a mês.`
                : `${num(filtrada.length)} pendente(s). O Excel traz também o faturamento mês a mês.`}{" "}
              Passe o mouse no TPV para ver cada mês e no M0/M1 para ver o motivo do cancelamento. O alerta ao lado do telefone indica número repetido em 3 ou mais CNPJs
              (provavelmente do consultor).
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
