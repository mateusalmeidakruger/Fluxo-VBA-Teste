"use client"

import { useState } from "react"
import { BookOpenIcon, CalendarRangeIcon, LayoutDashboardIcon, ListTodoIcon, MenuIcon, MoonIcon, SunIcon, UserXIcon, XIcon } from "lucide-react"
import { cn } from "@/lib/utils"

export type Aba = "visao" | "historico" | "pendentes" | "desligados" | "glossario"

export const ABAS: { id: Aba; rotulo: string; descricao: string; icone: typeof UserXIcon }[] = [
  { id: "visao", rotulo: "Visão geral", descricao: "Como está o M2 no mês: reativação, pontos e oportunidades", icone: LayoutDashboardIcon },
  { id: "historico", rotulo: "Histórico anual", descricao: "Mês a mês ao longo do ano, por coordenador e supervisor", icone: CalendarRangeIcon },
  { id: "pendentes", rotulo: "Pendentes", descricao: "M2 do mês que ainda pode reativar: a lista para cobrar", icone: ListTodoIcon },
  { id: "desligados", rotulo: "Sem consultor", descricao: "Pendentes de consultores desligados: supervisor ou gerente precisa assumir", icone: UserXIcon },
  { id: "glossario", rotulo: "Glossário", descricao: "O que cada métrica significa e de onde vem", icone: BookOpenIcon },
]

function alternarTema() {
  const escuro = document.documentElement.classList.toggle("dark")
  try {
    localStorage.setItem("tema", escuro ? "dark" : "light")
  } catch {}
}

function Links({ aba, onChange, contagem }: { aba: Aba; onChange: (a: Aba) => void; contagem: Partial<Record<Aba, number>> }) {
  return (
    <ul className="flex flex-col gap-1">
      {ABAS.map(({ id, rotulo, icone: Icone }) => {
        const ativo = aba === id
        return (
          <li key={id}>
            <button
              onClick={() => onChange(id)}
              aria-current={ativo ? "page" : undefined}
              className={cn(
                "relative flex min-h-10 w-full items-center gap-3 rounded-md px-3 text-left text-sm font-medium text-[var(--side-text)] hover:bg-[var(--side-hover)] hover:text-[var(--side-strong)]",
                ativo &&
                  "bg-[var(--side-active)] text-[var(--side-strong)] before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-[#3987e5] hover:bg-[var(--side-active)]",
              )}
            >
              <Icone className="size-4 shrink-0" aria-hidden />
              <span className="flex-1">{rotulo}</span>
              {contagem[id] !== undefined && (
                <span className="tabular rounded-full bg-[var(--side-hover)] px-2 py-0.5 text-xs text-[var(--side-text)]">
                  {contagem[id]!.toLocaleString("pt-BR")}
                </span>
              )}
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function Marca({ subtitulo }: { subtitulo?: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid size-8 place-items-center rounded-md bg-[#2a78d6] text-xs font-semibold text-white">M2</span>
      <div className="leading-tight">
        <p className="text-sm font-semibold text-[var(--side-strong)]">Painel M2</p>
        <p className="text-xs text-[var(--side-muted)]">{subtitulo ?? "Almeida Kruger"}</p>
      </div>
    </div>
  )
}

function BotaoTema() {
  return (
    <button
      onClick={alternarTema}
      className="flex min-h-9 w-full items-center gap-3 rounded-md px-3 text-sm text-[var(--side-text)] hover:bg-[var(--side-hover)] hover:text-[var(--side-strong)]"
    >
      <SunIcon className="hidden size-4 dark:block" aria-hidden />
      <MoonIcon className="size-4 dark:hidden" aria-hidden />
      <span className="dark:hidden">Tema escuro</span>
      <span className="hidden dark:inline">Tema claro</span>
    </button>
  )
}

type Props = {
  aba: Aba
  onChange: (a: Aba) => void
  rodape: React.ReactNode
  contagem: Partial<Record<Aba, number>>
  subtitulo?: string
}

export function Sidebar({ aba, onChange, rodape, contagem, subtitulo }: Props) {
  return (
    <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col bg-[var(--side)] text-[var(--side-text)] lg:flex">
      <div className="flex h-16 items-center border-b border-[var(--side-line)] px-4">
        <Marca subtitulo={subtitulo} />
      </div>
      <nav aria-label="Principal" className="flex-1 p-3">
        <p className="px-3 pt-1 pb-2 text-xs font-medium tracking-[0.06em] text-[var(--side-muted)] uppercase">Análises</p>
        <Links aba={aba} onChange={onChange} contagem={contagem} />
      </nav>
      <div className="border-t border-[var(--side-line)] p-3">
        <BotaoTema />
      </div>
      <div className="border-t border-[var(--side-line)] p-4 text-xs leading-5 text-[var(--side-muted)]">{rodape}</div>
    </aside>
  )
}

export function MobileBar({ aba, onChange, rodape, contagem, subtitulo }: Props) {
  const [aberto, setAberto] = useState(false)
  return (
    <header className="sticky top-0 z-40 flex h-14 items-center gap-2 bg-[var(--side)] px-2 text-[var(--side-strong)] lg:hidden">
      <button
        className="grid size-11 place-items-center rounded-md hover:bg-[var(--side-hover)]"
        aria-label="Abrir menu"
        onClick={() => setAberto(true)}
      >
        <MenuIcon className="size-5" aria-hidden />
      </button>
      <span className="text-sm font-semibold">{ABAS.find((a) => a.id === aba)?.rotulo}</span>
      {aberto && (
        <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-black/40" onClick={() => setAberto(false)} />
          <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-[var(--side)] text-[var(--side-text)]">
            <div className="flex h-14 items-center justify-between border-b border-[var(--side-line)] pr-2 pl-4">
              <Marca subtitulo={subtitulo} />
              <button
                className="grid size-11 place-items-center rounded-md text-[var(--side-strong)] hover:bg-[var(--side-hover)]"
                aria-label="Fechar menu"
                onClick={() => setAberto(false)}
              >
                <XIcon className="size-5" aria-hidden />
              </button>
            </div>
            <nav aria-label="Principal" className="flex-1 p-3">
              <Links
                aba={aba}
                contagem={contagem}
                onChange={(a) => {
                  onChange(a)
                  setAberto(false)
                }}
              />
            </nav>
            <div className="border-t border-[var(--side-line)] p-3">
              <BotaoTema />
            </div>
            <div className="border-t border-[var(--side-line)] p-4 text-xs leading-5 text-[var(--side-muted)]">{rodape}</div>
          </div>
        </div>
      )}
    </header>
  )
}
