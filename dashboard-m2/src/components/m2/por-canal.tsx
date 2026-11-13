import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { BarraGet } from "@/components/m2/barra-get"
import { num, parVazio, pct, rotuloCanal, taxa, taxaCanc, type Linha, type ParTotais } from "@/lib/m2"

const ORDEM = ["Presencial", "Remoto", "Remoto_Brasil", "Nao_Definido"]

export function PorCanal({ linhas, meses, total }: { linhas: Linha[]; meses: Set<string>; total: ParTotais }) {
  const porCanal = new Map<string, ParTotais>()
  for (const l of linhas) {
    if (!meses.has(l[0])) continue
    if (!porCanal.has(l[2])) porCanal.set(l[2], parVazio())
    const t = porCanal.get(l[2])![l[1]]
    t.n += l[6]
    t.ativa += l[7]
    t.canc += l[9]
  }
  const canais = ORDEM.filter((c) => porCanal.has(c))

  const linha = (nome: string, t: ParTotais, destaque = false) => (
    <TableRow key={nome} className={destaque ? "bg-muted/50 font-medium hover:bg-muted/50" : ""}>
      <TableCell>{nome}</TableCell>
      <TableCell className="text-right">{num(t.conta.n)}</TableCell>
      <TableCell className="text-right">{pct(taxa(t.conta))}</TableCell>
      <TableCell className="text-right">{num(t.get.n)}</TableCell>
      <TableCell className="text-right">
        <BarraGet t={taxa(t.get)} n={t.get.n} />
      </TableCell>
      <TableCell className="text-right">{pct(taxaCanc(t.get))}</TableCell>
    </TableRow>
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle>Por canal</CardTitle>
        <CardDescription>Remoto e Presencial sempre separados · “Não definido” = matrícula fora da Usuarios</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Canal</TableHead>
                <TableHead className="text-right">M2 Conta</TableHead>
                <TableHead className="text-right">Reativ. Conta</TableHead>
                <TableHead className="text-right">M2 GET</TableHead>
                <TableHead className="text-right">Reativ. GET</TableHead>
                <TableHead className="text-right">Cancel. GET</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody className="tabular">
              {canais.map((c) => linha(rotuloCanal(c), porCanal.get(c)!))}
              {canais.length > 1 && linha("Total", total, true)}
            </TableBody>
          </Table>
        </div>
      </CardContent>
    </Card>
  )
}
