"use client"

import { useState } from "react"
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, type ChartConfig } from "@/components/ui/chart"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { mesCurto, num, pct, type ParTotais, type Produto } from "@/lib/m2"

const config = {
  ativa: { label: "Reativou", color: "var(--status-bom)" },
  pend: { label: "Pendente", color: "var(--status-alerta)" },
  canc: { label: "Cancelado", color: "var(--status-critico)" },
} satisfies ChartConfig

const CHAVES = ["ativa", "pend", "canc"] as const

type Barra = { mes: string; ativa: number; pend: number; canc: number; n: number }

function Dica({ active, payload }: { active?: boolean; payload?: { payload: Barra }[] }) {
  if (!active || !payload?.length) return null
  const b = payload[0].payload
  return (
    <div className="grid min-w-44 gap-1.5 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="font-medium">
        {mesCurto(b.mes)} <span className="font-normal text-muted-foreground">· {num(b.n)} no M2</span>
      </div>
      {CHAVES.map((k) => (
        <div key={k} className="flex items-center gap-2">
          <span className="size-2.5 rounded-sm" style={{ background: config[k].color }} />
          <span className="text-muted-foreground">{config[k].label}</span>
          <span className="tabular ml-auto font-medium">{num(b[k])}</span>
          <span className="tabular w-12 text-right text-muted-foreground">{pct(b.n ? b[k] / b.n : null, 0)}</span>
        </div>
      ))}
    </div>
  )
}

export function GraficoComposicao({ meses, porMes }: { meses: string[]; porMes: Map<string, ParTotais> }) {
  const [produto, setProduto] = useState<Produto>("get")
  const dados: Barra[] = meses.map((m) => {
    const t = porMes.get(m)?.[produto]
    const n = t?.n ?? 0
    const ativa = t?.ativa ?? 0
    const pend = t?.pend ?? 0
    // cancelado que já tinha ativado conta como "reativou"; o resto do total é cancelado
    const canc = Math.max(n - ativa - pend, 0)
    return { mes: m, ativa, pend, canc, n }
  })

  return (
    <Card className="h-full">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="grid gap-1.5">
          <CardTitle>Desfecho do M2</CardTitle>
          <CardDescription>Volume por mês e o que aconteceu com ele</CardDescription>
        </div>
        <Tabs value={produto} onValueChange={(v) => setProduto(v as Produto)}>
          <TabsList>
            <TabsTrigger value="get">GET</TabsTrigger>
            <TabsTrigger value="conta">Conta</TabsTrigger>
          </TabsList>
        </Tabs>
      </CardHeader>
      <CardContent>
        <div className="mb-3 flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
          {CHAVES.map((k) => (
            <span key={k} className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-sm" style={{ background: config[k].color }} />
              {config[k].label}
            </span>
          ))}
        </div>
        <ChartContainer config={config} className="aspect-auto h-72 w-full">
          <BarChart data={dados} margin={{ top: 8, right: 0, left: 0, bottom: 0 }} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke="var(--grade)" />
            <XAxis dataKey="mes" tickFormatter={mesCurto} tickLine={false} axisLine={false} tickMargin={8} interval="preserveStartEnd" />
            <YAxis tickFormatter={(v) => num(v)} tickLine={false} axisLine={false} width={44} />
            <Tooltip content={<Dica />} cursor={{ fill: "var(--muted)", opacity: 0.6 }} />
            {CHAVES.map((k, i) => (
              <Bar
                key={k}
                dataKey={k}
                stackId="a"
                fill={config[k].color}
                stroke="var(--card)"
                strokeWidth={1}
                radius={i === CHAVES.length - 1 ? [4, 4, 0, 0] : 0}
                isAnimationActive={false}
              />
            ))}
          </BarChart>
        </ChartContainer>
      </CardContent>
    </Card>
  )
}
