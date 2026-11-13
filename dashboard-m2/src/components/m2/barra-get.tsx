import { REGUA_GET, num, pct } from "@/lib/m2"

// barra fina com marca da régua: a taxa de GET é o número que a liderança cobra
export function BarraGet({ t, n }: { t: number | null; n: number }) {
  if (t === null) return <span className="text-muted-foreground">—</span>
  const ok = t >= REGUA_GET
  return (
    <div className="flex items-center justify-end gap-2">
      <div className="relative hidden h-1.5 w-20 overflow-hidden rounded-full bg-muted md:block">
        <div className="h-full rounded-full bg-serie-get" style={{ width: `${t * 100}%` }} />
        <div className="absolute top-0 h-full w-px bg-foreground/70" style={{ left: `${REGUA_GET * 100}%` }} />
      </div>
      <span className={`tabular w-14 text-right font-medium ${ok ? "text-texto-bom" : ""}`} title={`${num(n)} no M2`}>
        {pct(t)}
      </span>
    </div>
  )
}
