"use client"

import { Bar, BarChart, CartesianGrid, LabelList, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, type ChartConfig } from "@/components/ui/chart"
import { REGUA_GET, num, pct, ranking, taxa, titulo, type Linha, type Nivel } from "@/lib/m2"

const config = { t: { label: "Reativação GET", color: "var(--serie-get)" } } satisfies ChartConfig

// abaixo disso a taxa oscila demais para comparar
const VOLUME_MINIMO = 10

const ROTULO: Record<Nivel, string> = { coord: "coordenador", sup: "supervisor", cons: "consultor" }

type Item = { nome: string; t: number; n: number }

function Dica({ active, payload }: { active?: boolean; payload?: { payload: Item }[] }) {
  if (!active || !payload?.length) return null
  const i = payload[0].payload
  return (
    <div className="grid gap-1 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="font-medium">{i.nome}</div>
      <div className="flex gap-3">
        <span className="text-muted-foreground">Reativação GET</span>
        <span className="tabular ml-auto font-medium">{pct(i.t)}</span>
      </div>
      <div className="flex gap-3">
        <span className="text-muted-foreground">M2 GET</span>
        <span className="tabular ml-auto">{num(i.n)}</span>
      </div>
    </div>
  )
}

export function GraficoLideres({ linhas, meses, nivel }: { linhas: Linha[]; meses: Set<string>; nivel: Nivel }) {
  const todos = ranking(linhas, meses, nivel)
  const validos: Item[] = todos
    .filter((r) => r.get.n >= VOLUME_MINIMO)
    .map((r) => ({ nome: titulo(r.nome), t: taxa(r.get) ?? 0, n: r.get.n }))
    .sort((a, b) => b.t - a.t)
  const itens = validos.slice(0, 15)
  const pequenos = todos.length - validos.length
  const cortados = validos.length - itens.length

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reativação de GET por {ROTULO[nivel]}</CardTitle>
        <CardDescription>
          Do maior para o menor · linha tracejada = régua de {pct(REGUA_GET, 0)} · filtre um coordenador para ver os
          supervisores dele
        </CardDescription>
      </CardHeader>
      <CardContent>
        {itens.length === 0 ? (
          <p className="py-10 text-center text-sm text-muted-foreground">Sem volume suficiente com esses filtros.</p>
        ) : (
          <ChartContainer config={config} className="aspect-auto w-full" style={{ height: itens.length * 34 + 36 }}>
            <BarChart data={itens} layout="vertical" margin={{ top: 0, right: 48, left: 0, bottom: 0 }} barCategoryGap={6}>
              <CartesianGrid horizontal={false} stroke="var(--grade)" />
              <XAxis type="number" domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tickFormatter={(v) => pct(v, 0)} tickLine={false} axisLine={false} />
              <YAxis
                type="category"
                dataKey="nome"
                width={240}
                tickLine={false}
                axisLine={false}
                tick={{ fontSize: 12 }}
                tickFormatter={(v: string) => (v.length > 28 ? `${v.slice(0, 27)}…` : v)}
              />
              <ReferenceLine x={REGUA_GET} stroke="var(--foreground)" strokeOpacity={0.5} strokeDasharray="4 4" />
              <Tooltip content={<Dica />} cursor={{ fill: "var(--muted)", opacity: 0.6 }} />
              <Bar dataKey="t" fill="var(--serie-get)" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                <LabelList dataKey="t" position="right" formatter={(v) => pct(Number(v))} className="fill-foreground text-xs" />
              </Bar>
            </BarChart>
          </ChartContainer>
        )}
        {(pequenos > 0 || cortados > 0) && (
          <p className="mt-2 text-xs text-muted-foreground">
            {cortados > 0 && `Mostrando os 15 primeiros de ${validos.length}. `}
            {pequenos > 0 && `${pequenos} com menos de ${VOLUME_MINIMO} GET no M2 não aparecem. `}A lista completa está em
            “Quem está reativando”.
          </p>
        )}
      </CardContent>
    </Card>
  )
}
