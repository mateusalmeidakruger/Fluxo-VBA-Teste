"use client"

import { CartesianGrid, Line, LineChart, ReferenceArea, ReferenceLine, Tooltip, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, type ChartConfig } from "@/components/ui/chart"
import { REGUA_GET, mesCurto, num, pct, safra, taxa, type ParTotais } from "@/lib/m2"

const config = {
  conta: { label: "M2 Conta", color: "var(--serie-conta)" },
  get: { label: "M2 GET", color: "var(--serie-get)" },
} satisfies ChartConfig

type Ponto = { mes: string; conta: number | null; get: number | null; nConta: number; nGet: number; apuracao: boolean }

function Dica({ active, payload }: { active?: boolean; payload?: { payload: Ponto }[] }) {
  if (!active || !payload?.length) return null
  const p = payload[0].payload
  return (
    <div className="grid min-w-48 gap-1.5 rounded-lg border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="font-medium">
        {mesCurto(p.mes)} <span className="font-normal text-muted-foreground">· safra {mesCurto(safra(p.mes))}</span>
      </div>
      {(["conta", "get"] as const).map((k) => (
        <div key={k} className="flex items-center gap-2">
          <span className="size-2.5 rounded-full" style={{ background: config[k].color }} />
          <span className="text-muted-foreground">{config[k].label}</span>
          <span className="tabular ml-auto font-medium">{pct(p[k])}</span>
          <span className="tabular w-14 text-right text-muted-foreground">{num(k === "conta" ? p.nConta : p.nGet)}</span>
        </div>
      ))}
      {p.apuracao && <div className="text-muted-foreground">Em apuração: o banco ainda não fechou o mês.</div>}
    </div>
  )
}

export function GraficoReativacao({
  meses,
  porMes,
  emApuracao,
}: {
  meses: string[]
  porMes: Map<string, ParTotais>
  emApuracao: string[]
}) {
  const dados: Ponto[] = meses.map((m) => {
    const t = porMes.get(m)
    return {
      mes: m,
      conta: t ? taxa(t.conta) : null,
      get: t ? taxa(t.get) : null,
      nConta: t?.conta.n ?? 0,
      nGet: t?.get.n ?? 0,
      apuracao: emApuracao.includes(m),
    }
  })
  const ultimo = dados.at(-1)

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>Reativação no M2 por mês</CardTitle>
        <CardDescription>% do M2 que estava ativo · cada mês corresponde à safra aberta 2 meses antes</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="mb-3 flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
          {(["conta", "get"] as const).map((k) => (
            <span key={k} className="flex items-center gap-1.5">
              <span className="h-0.5 w-4 rounded" style={{ background: config[k].color }} />
              {config[k].label}
            </span>
          ))}
          <span className="flex items-center gap-1.5">
            <span className="w-4 border-t border-dashed border-foreground/60" />
            Régua GET {pct(REGUA_GET, 0)}
          </span>
          {emApuracao.length > 0 && (
            <span className="flex items-center gap-1.5">
              <span className="h-3 w-4 rounded-sm bg-muted" />
              Em apuração
            </span>
          )}
        </div>
        <ChartContainer config={config} className="aspect-auto h-72 w-full">
          <LineChart data={dados} margin={{ top: 8, right: 64, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--grade)" />
            {emApuracao.length > 0 && (
              <ReferenceArea x1={emApuracao[0]} x2={emApuracao.at(-1)} fill="var(--muted)" fillOpacity={0.9} ifOverflow="extendDomain" />
            )}
            <XAxis dataKey="mes" tickFormatter={mesCurto} tickLine={false} axisLine={false} tickMargin={8} padding={{ left: 12, right: 12 }} />
            <YAxis
              domain={[0, 1]}
              ticks={[0, 0.25, 0.5, 0.75, 1]}
              tickFormatter={(v) => pct(v, 0)}
              tickLine={false}
              axisLine={false}
              width={44}
            />
            <ReferenceLine y={REGUA_GET} stroke="var(--foreground)" strokeOpacity={0.5} strokeDasharray="4 4" />
            <Tooltip content={<Dica />} cursor={{ stroke: "var(--border)", strokeWidth: 1 }} />
            {(["conta", "get"] as const).map((k) => (
              <Line
                key={k}
                dataKey={k}
                stroke={config[k].color}
                strokeWidth={2}
                dot={{ r: 3.5, fill: config[k].color, stroke: "var(--card)", strokeWidth: 2 }}
                activeDot={{ r: 5, stroke: "var(--card)", strokeWidth: 2 }}
                connectNulls
                isAnimationActive={false}
                label={(props: { x?: number | string; y?: number | string; index?: number; value?: unknown }) =>
                  props.index === dados.length - 1 && typeof props.value === "number" ? (
                    <text
                      key={k}
                      x={Number(props.x) + 10}
                      y={Number(props.y) + 4}
                      className="fill-foreground text-xs font-medium"
                    >
                      {pct(props.value, 0)}
                    </text>
                  ) : (
                    <g key={`${k}-${props.index}`} />
                  )
                }
              />
            ))}
          </LineChart>
        </ChartContainer>
        {ultimo && (
          <p className="mt-2 text-xs text-muted-foreground">
            Rótulo à direita = {mesCurto(ultimo.mes)}
            {ultimo.apuracao ? " (parcial)" : ""}.
          </p>
        )}
      </CardContent>
    </Card>
  )
}
