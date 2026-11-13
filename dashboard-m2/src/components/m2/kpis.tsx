import { ArrowDownRightIcon, ArrowUpRightIcon, CheckCircle2Icon, AlertTriangleIcon } from "lucide-react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { REGUA_GET, mesCurto, num, pct, pts, taxa, type ParTotais, type Pendente } from "@/lib/m2"

function Delta({ atual, anterior, rotulo }: { atual: number | null; anterior: number | null; rotulo: string }) {
  if (atual === null || anterior === null) return null
  const pp = (atual - anterior) * 100
  if (Math.abs(pp) < 0.05) return <span className="text-xs text-muted-foreground">estável vs. {rotulo}</span>
  const sobe = pp > 0
  const Icone = sobe ? ArrowUpRightIcon : ArrowDownRightIcon
  return (
    <span className={`inline-flex items-center gap-0.5 text-xs font-medium ${sobe ? "text-texto-bom" : "text-texto-critico"}`}>
      <Icone className="size-3.5" />
      {sobe ? "+" : ""}
      {pp.toLocaleString("pt-BR", { maximumFractionDigits: 1 })} p.p.
      <span className="font-normal text-muted-foreground">&nbsp;vs. {rotulo}</span>
    </span>
  )
}

function Marcador({ cor }: { cor: string }) {
  return <span className="size-2.5 rounded-full" style={{ background: cor }} aria-hidden />
}

export function Kpis({
  atual,
  pontuacao,
  anterior,
  rotuloAnterior,
  mesAtual,
  pendentes,
}: {
  atual: ParTotais
  // totais de pontos e oportunidade: incluem quem conta só nos totais, para bater com o Comparativo
  pontuacao: ParTotais
  anterior: ParTotais | null
  rotuloAnterior: string
  mesAtual: string
  pendentes: Pendente[]
}) {
  const tConta = taxa(atual.conta)
  const tGet = taxa(atual.get)
  const naRegua = tGet !== null && tGet >= REGUA_GET
  // oportunidade de pontuação = OportunidadesDePontos de todo o M2 do período, sem filtro de status
  // (mesma regra do card "Oportunidade de Pontuação Total" do Comparativo)
  const opGet = pontuacao.get.op
  const opConta = pontuacao.conta.op
  const pendGet = pendentes.filter((p) => p.produto === "get").length
  const pendConta = pendentes.length - pendGet

  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-5">
      <Card>
        <CardHeader>
          <CardDescription className="flex items-center gap-2">
            <Marcador cor="var(--serie-conta)" /> Reativação · M2 Conta
          </CardDescription>
          <CardTitle className="text-4xl font-semibold tracking-tight">{pct(tConta)}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-1">
          <span className="text-sm text-muted-foreground">
            {num(atual.conta.ativa)} ativas de {num(atual.conta.n)} contas
          </span>
          <Delta atual={tConta} anterior={anterior ? taxa(anterior.conta) : null} rotulo={rotuloAnterior} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardDescription className="flex items-center gap-2">
            <Marcador cor="var(--serie-get)" /> Reativação · M2 GET
          </CardDescription>
          <CardTitle className="flex flex-wrap items-baseline gap-x-3 text-4xl font-semibold tracking-tight">
            {pct(tGet)}
            <span
              className={`inline-flex items-center gap-1 text-xs font-medium ${naRegua ? "text-texto-bom" : "text-texto-critico"}`}
            >
              {naRegua ? <CheckCircle2Icon className="size-3.5" /> : <AlertTriangleIcon className="size-3.5" />}
              {naRegua ? "na régua" : "abaixo da régua"}
            </span>
          </CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-2">
          <div className="relative">
            <Progress value={(tGet ?? 0) * 100} className="[&_[data-slot=progress-indicator]]:bg-serie-get" />
            <span
              className="absolute -top-1 h-4 w-0.5 rounded bg-foreground"
              style={{ left: `${REGUA_GET * 100}%` }}
              title="Régua de 70%"
            />
          </div>
          <span className="text-sm text-muted-foreground">
            {num(atual.get.ativa)} de {num(atual.get.n)} credenciamentos · régua {pct(REGUA_GET, 0)}
          </span>
          <Delta atual={tGet} anterior={anterior ? taxa(anterior.get) : null} rotulo={rotuloAnterior} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardDescription className="flex items-center gap-2">
            <Marcador cor="var(--serie-conta)" /> Pontos conquistados · Conta
          </CardDescription>
          <CardTitle className="text-4xl font-semibold tracking-tight">{pts(pontuacao.conta.pts)}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-1 text-sm text-muted-foreground">
          <span>
            Média de {pts(atual.conta.ativa ? atual.conta.pts / atual.conta.ativa : 0)} pts por conta ativa
          </span>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardDescription className="flex items-center gap-2">
            <Marcador cor="var(--serie-get)" /> Pontos conquistados · Credenciamento
          </CardDescription>
          <CardTitle className="text-4xl font-semibold tracking-tight">{pts(pontuacao.get.pts)}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-1 text-sm text-muted-foreground">
          <span>Média de {pts(atual.get.ativa ? atual.get.pts / atual.get.ativa : 0)} pts por GET reativado</span>
        </CardContent>
      </Card>

      <Card className="ring-status-alerta/60 sm:col-span-2 lg:col-span-1">
        <CardHeader>
          <CardDescription>Oportunidade de pontuação · M2</CardDescription>
          <CardTitle className="text-4xl font-semibold tracking-tight">{pts(opGet + opConta)}</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-2 text-sm">
          <div className="col-span-2 -mt-1 text-sm text-muted-foreground">
            {num(pendentes.length)} pendentes de reativação em {mesCurto(mesAtual)}
          </div>
          <div className="rounded-md bg-muted/60 px-2.5 py-1.5">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Marcador cor="var(--serie-get)" /> GET
            </div>
            <div className="tabular font-medium">{pts(opGet)} pts</div>
            <div className="tabular text-xs text-muted-foreground">{num(pendGet)} pendentes</div>
          </div>
          <div className="rounded-md bg-muted/60 px-2.5 py-1.5">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Marcador cor="var(--serie-conta)" /> Conta
            </div>
            <div className="tabular font-medium">{pts(opConta)} pts</div>
            <div className="tabular text-xs text-muted-foreground">{num(pendConta)} pendentes</div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
