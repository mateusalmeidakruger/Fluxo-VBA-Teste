"use client"

import { useState } from "react"
import { TrendingUpIcon, TargetIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { REGUA_GET, num, pct, pts, ranking, taxa, titulo, type Linha, type Pendente, type Produto } from "@/lib/m2"

type Nivel = "sup" | "cons"
const TOP = 5
// abaixo disso a taxa oscila demais para entrar como destaque
const VOLUME_MINIMO: Record<Nivel, number> = { sup: 10, cons: 3 }

function Lista({
  titulo: tituloLista,
  icone: Icone,
  itens,
  vazio,
}: {
  titulo: string
  icone: typeof TargetIcon
  itens: { nome: string; sub: string; valor: string; detalhe: string; destaque?: boolean; desligado?: boolean }[]
  vazio: string
}) {
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground uppercase">
        <Icone className="size-3.5" /> {tituloLista}
      </div>
      <ol className="flex flex-col">
        {itens.map((i, idx) => (
          <li key={i.nome} className="flex items-center gap-3 border-b py-2 last:border-0">
            <span className="tabular w-4 text-xs text-muted-foreground">{idx + 1}</span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                <span className="truncate text-sm font-medium">{titulo(i.nome)}</span>
                {i.desligado && (
                  <Badge variant="outline" className="h-5 shrink-0 px-1.5 text-[11px] text-texto-critico">
                    desligado
                  </Badge>
                )}
              </div>
              <div className="truncate text-xs text-muted-foreground">{titulo(i.sub)}</div>
            </div>
            <div className="text-right">
              <div className={`tabular text-sm font-semibold ${i.destaque ? "text-texto-bom" : ""}`}>{i.valor}</div>
              <div className="tabular text-xs text-muted-foreground">{i.detalhe}</div>
            </div>
          </li>
        ))}
        {itens.length === 0 && <li className="py-4 text-sm text-muted-foreground">{vazio}</li>}
      </ol>
    </div>
  )
}

function QuadroProduto({
  produto,
  linhas,
  meses,
  pendentes,
}: {
  produto: Produto
  linhas: Linha[]
  meses: Set<string>
  pendentes: Pendente[]
}) {
  const [nivel, setNivel] = useState<Nivel>("sup")
  const nomeProduto = produto === "get" ? "Credenciamento (GET)" : "Conta"
  const cor = produto === "get" ? "var(--serie-get)" : "var(--serie-conta)"

  // só quem passou da régua entra como destaque positivo (pedido de 10/11/2026)
  const reativaram = ranking(linhas, meses, nivel)
    .filter((r) => r[produto].n >= VOLUME_MINIMO[nivel] && (taxa(r[produto]) ?? 0) >= REGUA_GET)
    // a medição é em pontos: quem mais trouxe pontos de reativação vem primeiro
    .sort((a, b) => b[produto].pts - a[produto].pts || (taxa(b[produto]) ?? 0) - (taxa(a[produto]) ?? 0))
    .slice(0, TOP)
    .map((r) => {
      const t = taxa(r[produto])
      return {
        nome: r.nome,
        sub: r.pai.split(", ")[0],
        valor: `${pts(r[produto].pts)} pts`,
        detalhe: `${pct(t, 0)} reativado · ${num(r[produto].ativa)}/${num(r[produto].n)}`,
        destaque: true,
      }
    })

  // oportunidade = OportunidadesDePontos de todo o M2 do período (mesma regra do Comparativo)
  const desligados = new Set(pendentes.filter((p) => p.desligado).map((p) => p.cons))
  const oportunidade = ranking(linhas, meses, nivel)
    .filter((r) => r[produto].op > 0)
    .sort((a, b) => b[produto].op - a[produto].op || b[produto].pend - a[produto].pend)
    .slice(0, TOP)
    .map((r) => ({
      nome: r.nome,
      sub: r.pai.split(", ")[0],
      valor: `${pts(r[produto].op)} pts`,
      detalhe: `${num(r[produto].pend)} pendente${r[produto].pend === 1 ? "" : "s"}`,
      desligado: nivel === "cons" && desligados.has(r.nome),
    }))

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div className="grid gap-1.5">
          <CardTitle className="flex items-center gap-2">
            <span className="size-2.5 rounded-full" style={{ background: cor }} /> {nomeProduto}
          </CardTitle>
          <CardDescription>
            Quem passou da régua de reativação e quem tem mais oportunidade de pontuação no período
          </CardDescription>
        </div>
        <Tabs value={nivel} onValueChange={(v) => setNivel(v as Nivel)}>
          <TabsList>
            <TabsTrigger value="sup">Supervisores</TabsTrigger>
            <TabsTrigger value="cons">Consultores</TabsTrigger>
          </TabsList>
        </Tabs>
      </CardHeader>
      <CardContent className="grid gap-6 md:grid-cols-2">
        <Lista
          titulo={`Na régua (≥ ${pct(REGUA_GET, 0)})`}
          icone={TrendingUpIcon}
          itens={reativaram}
          vazio={`Ninguém passou da régua de ${pct(REGUA_GET, 0)} no período (mínimo de ${VOLUME_MINIMO[nivel]} M2).`}
        />
        <Lista titulo="Mais oportunidade" icone={TargetIcon} itens={oportunidade} vazio="Nenhum pendente." />
      </CardContent>
    </Card>
  )
}

export function Destaques({ linhas, meses, pendentes }: { linhas: Linha[]; meses: Set<string>; pendentes: Pendente[] }) {
  return (
    <div className="grid gap-5 2xl:grid-cols-2">
      <QuadroProduto produto="get" linhas={linhas} meses={meses} pendentes={pendentes} />
      <QuadroProduto produto="conta" linhas={linhas} meses={meses} pendentes={pendentes} />
    </div>
  )
}
