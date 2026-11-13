"use client"

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { TODOS } from "@/lib/m2"

export type Opcao = { value: string; label: string }

export function Filtro({
  rotulo,
  valor,
  opcoes,
  onChange,
  largura = "w-56",
}: {
  rotulo: string
  valor: string
  opcoes: Opcao[]
  onChange: (v: string) => void
  largura?: string
}) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-xs font-medium text-muted-foreground">{rotulo}</span>
      <Select items={opcoes} value={valor} onValueChange={(v) => onChange((v as string | null) ?? TODOS)}>
        <SelectTrigger className={`${largura} max-w-full bg-card`}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent alignItemWithTrigger={false} align="start" className="max-h-80">
          {opcoes.map((o) => (
            <SelectItem key={o.value} value={o.value}>
              {o.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </label>
  )
}
