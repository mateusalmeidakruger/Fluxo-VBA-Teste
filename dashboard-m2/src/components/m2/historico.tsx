"use client"

import { useMemo, useState } from "react"
import { CartesianGrid, Line, LineChart, ReferenceArea, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, type ChartConfig } from "@/components/ui/chart"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  COORDENADORES_INATIVOS,
  REGUA_GET,
  historico,
  mesCurto,
  num,
  parVazio,
  pct,
  pts,
  safra,
  taxa,
  titulo,
  type Linha,
  type Nivel,
  type ParTotais,
} from "@/lib/m2"

type Metrica = "tGet" | "tConta" | "nGet" | "pts"

const METRICAS: { id: Metrica; rotulo: string; taxa: boolean }[] = [
  { id: "tGet", rotulo: "Reativação GET", taxa: true },
  { id: "tConta", rotulo: "Reativação Conta", taxa: true },
  { id: "nGet", rotulo: "Volume M2 GET", taxa: false },
  { id: "pts", rotulo: "Pontos M2", taxa: false },
]

function valor(t: ParTotais | undefined, m: Metrica): number | null {
  if (!t) return null
  if (m === "tGet") return taxa(t.get)
  if (m === "tConta") return taxa(t.conta)
  if (m === "nGet") return t.get.n || null
  return t.conta.pts + t.get.pts || null
}

function formatar(v: number | null, m: Metrica) {
  if (v === null) return "—"
  return m === "pts" ? pts(v) : m === "nGet" ? num(v) : pct(v, 0)
}

// no máximo 5 linhas no gráfico: é o limite da paleta categórica; o resto fica só na matriz
const MAX_SERIES = 5
const CORES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"]
const ROTULO_NIVEL: Record<Nivel, [string, string]> = {
  coord: ["Coordenador", "coordenadores"],
  sup: ["Supervisor", "supervisores"],
  cons: ["Consultor", "consultores"],
}

function somarPar(alvo: ParTotais, t: ParTotais) {
  for (const p of ["conta", "get"] as const) {
    alvo[p].n += t[p].n
    alvo[p].ativa += t[p].ativa
    alvo[p].canc += t[p].canc
    alvo[p].pend += t[p].pend
    alvo[p].pts += t[p].pts
    alvo[p].op += t[p].op
  }
}

export function Historico({
  linhas,
  meses,
  emApuracao,
  nivel,
}: {
  linhas: Linha[]
  meses: string[]
  emApuracao: string[]
  nivel: Nivel
}) {
  const [metrica, setMetrica] = useState<Metrica>("tGet")
  const info = METRICAS.find((m) => m.id === metrica)!
  const fechados = useMemo(() => meses.filter((m) => !emApuracao.includes(m)), [meses, emApuracao])

  const linhasTabela = useMemo(() => {
    const h = historico(linhas, nivel)
    return [...h.entries()]
      .filter(([nome]) => nivel !== "coord" || !COORDENADORES_INATIVOS.has(nome))
      .map(([nome, porMes]) => {
        const ano = parVazio()
        for (const m of fechados) {
          const t = porMes.get(m)
          if (t) somarPar(ano, t)
        }
        return { nome, porMes, ano }
      })
      .sort((a, b) => b.ano.get.n + b.ano.conta.n - (a.ano.get.n + a.ano.conta.n))
  }, [linhas, nivel, fechados])

  const series = linhasTabela.slice(0, MAX_SERIES)
  const dadosGrafico = meses.map((m) => {
    const ponto: Record<string, number | string | null> = { mes: m }
    series.forEach((s, i) => (ponto[`s${i}`] = valor(s.porMes.get(m), metrica)))
    return ponto
  })
  const config = Object.fromEntries(series.map((s, i) => [`s${i}`, { label: titulo(s.nome), color: CORES[i] }])) as ChartConfig

  // escala da cor de fundo da matriz: taxa vai de 0 a 100%; volume e pontos, até o maior valor da tabela
  const maximo = info.taxa
    ? 1
    : Math.max(1, ...linhasTabela.flatMap((r) => meses.map((m) => valor(r.porMes.get(m), metrica) ?? 0)))
  const fundo = (v: number | null) =>
    v === null ? undefined : `color-mix(in oklab, var(--seq) ${Math.round((v / maximo) * 38)}%, transparent)`

  const [rotuloNivel, rotuloPlural] = ROTULO_NIVEL[nivel]

  return (
    <div className="flex flex-col gap-5">
      <section className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          Mês a mês de {linhasTabela.length} {rotuloPlural} · {mesCurto(meses[0])} a {mesCurto(meses.at(-1)!)}
          {emApuracao.length > 0 && ` · ${emApuracao.map(mesCurto).join(" e ")} ainda em apuração`}
        </p>
        <Tabs value={metrica} onValueChange={(v) => setMetrica(v as Metrica)}>
          <TabsList>
            {METRICAS.map((m) => (
              <TabsTrigger key={m.id} value={m.id}>
                {m.rotulo}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>
            {info.rotulo} por {rotuloNivel.toLowerCase()}, mês a mês
          </CardTitle>
          <CardDescription>
            {linhasTabela.length > MAX_SERIES
              ? `Os ${MAX_SERIES} com mais volume no ano; todos estão na tabela abaixo`
              : "Cada mês corresponde à safra aberta 2 meses antes"}
            {metrica === "tGet" && ` · linha tracejada = régua de ${pct(REGUA_GET, 0)}`}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="mb-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted-foreground">
            {series.map((s, i) => (
              <span key={s.nome} className="flex items-center gap-1.5">
                <span className="h-0.5 w-4 rounded" style={{ background: CORES[i] }} />
                {titulo(s.nome)}
              </span>
            ))}
          </div>
          <ChartContainer config={config} className="aspect-auto h-80 w-full">
            <LineChart data={dadosGrafico} margin={{ top: 8, right: 24, left: 0, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--grade)" />
              {emApuracao.length > 0 && (
                <ReferenceArea x1={emApuracao[0]} x2={emApuracao.at(-1)} fill="var(--muted)" fillOpacity={0.9} ifOverflow="extendDomain" />
              )}
              <XAxis dataKey="mes" tickFormatter={mesCurto} tickLine={false} axisLine={false} tickMargin={8} padding={{ left: 12, right: 12 }} />
              <YAxis
                domain={info.taxa ? [0, 1] : [0, "auto"]}
                ticks={info.taxa ? [0, 0.25, 0.5, 0.75, 1] : undefined}
                tickFormatter={(v) => (info.taxa ? pct(v, 0) : num(v))}
                tickLine={false}
                axisLine={false}
                width={52}
              />
              {metrica === "tGet" && (
                <ReferenceLine y={REGUA_GET} stroke="var(--foreground)" strokeOpacity={0.5} strokeDasharray="4 4" />
              )}
              <Tooltip
                cursor={{ stroke: "var(--border)", strokeWidth: 1 }}
                content={({ active, payload, label }) =>
                  active && payload?.length ? (
                    <div className="grid min-w-56 gap-1.5 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md">
                      <div className="font-medium">
                        {mesCurto(String(label))}{" "}
                        <span className="font-normal text-muted-foreground">· safra {mesCurto(safra(String(label)))}</span>
                      </div>
                      {[...payload]
                        .sort((a, b) => Number(b.value ?? -1) - Number(a.value ?? -1))
                        .map((p) => {
                          const i = Number(String(p.dataKey).slice(1))
                          return (
                            <div key={String(p.dataKey)} className="flex items-center gap-2">
                              <span className="size-2.5 rounded-full" style={{ background: CORES[i] }} />
                              <span className="text-muted-foreground">{titulo(series[i].nome)}</span>
                              <span className="tabular ml-auto font-medium">
                                {formatar(p.value === undefined ? null : Number(p.value), metrica)}
                              </span>
                            </div>
                          )
                        })}
                    </div>
                  ) : null
                }
              />
              {series.map((s, i) => (
                <Line
                  key={s.nome}
                  dataKey={`s${i}`}
                  stroke={CORES[i]}
                  strokeWidth={2}
                  dot={{ r: 3, fill: CORES[i], stroke: "var(--card)", strokeWidth: 2 }}
                  activeDot={{ r: 5, stroke: "var(--card)", strokeWidth: 2 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ChartContainer>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Matriz do ano · {info.rotulo}</CardTitle>
          <CardDescription>
            Quanto mais forte o fundo, maior o valor · “Ano” soma só os meses fechados · passe o mouse para ver o volume
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="overflow-x-auto rounded-lg border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="sticky left-0 z-10 min-w-56 bg-card">{rotuloNivel}</TableHead>
                  {meses.map((m) => (
                    <TableHead
                      key={m}
                      className={`text-right ${emApuracao.includes(m) ? "text-muted-foreground italic" : ""}`}
                      title={emApuracao.includes(m) ? "Em apuração: número parcial" : `Safra ${mesCurto(safra(m))}`}
                    >
                      {mesCurto(m)}
                      {emApuracao.includes(m) ? "*" : ""}
                    </TableHead>
                  ))}
                  <TableHead className="border-l text-right">Ano</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="tabular">
                {linhasTabela.map((r) => {
                  const vAno = valor(r.ano, metrica)
                  return (
                    <TableRow key={r.nome}>
                      <TableCell className="sticky left-0 z-10 max-w-64 truncate bg-card font-medium">{titulo(r.nome)}</TableCell>
                      {meses.map((m) => {
                        const t = r.porMes.get(m)
                        const v = valor(t, metrica)
                        return (
                          <TableCell
                            key={m}
                            className="text-right"
                            style={{ background: fundo(v) }}
                            title={t ? `${num(t.get.n)} M2 GET · ${num(t.conta.n)} M2 Conta` : "Sem M2 neste mês"}
                          >
                            {formatar(v, metrica)}
                          </TableCell>
                        )
                      })}
                      <TableCell
                        className={`border-l text-right font-semibold ${
                          metrica === "tGet" && vAno !== null && vAno >= REGUA_GET ? "text-texto-bom" : ""
                        }`}
                        title={`${num(r.ano.get.n)} M2 GET · ${num(r.ano.conta.n)} M2 Conta nos meses fechados`}
                      >
                        {formatar(vAno, metrica)}
                      </TableCell>
                    </TableRow>
                  )
                })}
                {linhasTabela.length === 0 && (
                  <TableRow>
                    <TableCell colSpan={meses.length + 2} className="py-10 text-center text-muted-foreground">
                      Nada encontrado com esses filtros.
                    </TableCell>
                  </TableRow>
                )}
              </TableBody>
            </Table>
          </div>
          <p className="mt-2 text-xs text-muted-foreground">
            * mês em apuração. O histórico usa o coordenador e o supervisor gravados em cada registro da Producao. Filtre um
            coordenador para ver os supervisores dele, ou um supervisor para ver os consultores.
          </p>
        </CardContent>
      </Card>
    </div>
  )
}
