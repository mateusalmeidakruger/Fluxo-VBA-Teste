"use client"

import { useEffect, useMemo, useState, useSyncExternalStore } from "react"
import { InfoIcon, UsersIcon } from "lucide-react"
import { Destaques } from "@/components/m2/destaques"
import { Filtro, type Opcao } from "@/components/m2/filtros"
import { Glossario } from "@/components/m2/glossario"
import { GraficoComposicao } from "@/components/m2/grafico-composicao"
import { GraficoLideres } from "@/components/m2/grafico-lideres"
import { GraficoReativacao } from "@/components/m2/grafico-reativacao"
import { Historico } from "@/components/m2/historico"
import { Kpis } from "@/components/m2/kpis"
import { ABAS, MobileBar, Sidebar, type Aba } from "@/components/m2/nav"
import { Pendentes } from "@/components/m2/pendentes"
import { PorCanal } from "@/components/m2/por-canal"
import {
  TODOS,
  dataHora,
  filtrarLinhas,
  mesCurto,
  periodoAnterior,
  periodos,
  passaFiltro,
  rotuloCanal,
  titulo,
  totais,
  totaisPorMes,
  type DadosM2,
  type Filtros,
  type Nivel,
} from "@/lib/m2"

const ORDEM_CANAL = ["Presencial", "Remoto", "Remoto_Brasil", "Nao_Definido"]

function opcoes(valores: Iterable<string>, rotuloTodos: string, rotular: (v: string) => string): Opcao[] {
  return [{ value: TODOS, label: rotuloTodos }, ...[...new Set(valores)].map((v) => ({ value: v, label: rotular(v) }))]
}

// a aba fica no #hash da URL: recarregar a página mantém a aba
function abaDaUrl(): Aba {
  const h = window.location.hash.slice(1)
  return ABAS.some((a) => a.id === h) ? (h as Aba) : "visao"
}

function ouvirHash(aviso: () => void) {
  window.addEventListener("hashchange", aviso)
  return () => window.removeEventListener("hashchange", aviso)
}

export function Dashboard() {
  // no HTML avulso (scripts/gerar_html.mjs) os dados já vêm embutidos na página
  const [dados, setDados] = useState<DadosM2 | null>(() =>
    typeof window === "undefined" ? null : ((window as { __M2_DADOS__?: DadosM2 }).__M2_DADOS__ ?? null),
  )
  const [erro, setErro] = useState<string | null>(null)
  const aba = useSyncExternalStore(ouvirHash, abaDaUrl, () => "visao" as Aba)
  const [filtros, setFiltros] = useState<Filtros>({ canal: TODOS, coord: TODOS, sup: TODOS })
  const [periodoId, setPeriodoId] = useState<string | null>(null)

  useEffect(() => {
    if ((window as { __M2_DADOS__?: DadosM2 }).__M2_DADOS__) return
    fetch("/data/m2.json", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setDados)
      .catch((e) => setErro(String(e)))
  }, [])

  function irPara(a: Aba) {
    window.location.hash = a
    window.scrollTo({ top: 0 })
  }

  const d = useMemo(() => {
    if (!dados) return null
    const linhas = dados.linhas
    const canais = ORDEM_CANAL.filter((c) => linhas.some((l) => l[2] === c))
    const soNosTotais = new Set(dados.meta.soNosTotais ?? [])
    const coords = linhas
      .filter((l) => (filtros.canal === TODOS || l[2] === filtros.canal) && !soNosTotais.has(l[3]))
      .map((l) => l[3])
      .sort()
    const sups = linhas
      .filter((l) => (filtros.canal === TODOS || l[2] === filtros.canal) && (filtros.coord === TODOS || l[3] === filtros.coord))
      .map((l) => l[4])
      .sort()
    const lista = periodos(dados.meta)
    // a Visão geral abre no mês atual; o período continua livre no filtro
    const periodo = lista.find((p) => p.id === (periodoId ?? dados.meta.periodoPadrao ?? dados.meta.mesAtual)) ?? lista[0]
    // filtradas = inclui quem conta só nos totais: usada apenas nos cards de pontuação (batem com o Comparativo)
    // detalhe = só coordenadores visíveis: reativação, gráficos, por canal, rankings, histórico e listas
    const filtradas = filtrarLinhas(linhas, filtros)
    const detalhe = filtradas.filter((l) => !soNosTotais.has(l[3]))
    const pendentesVisiveis = dados.pendentes.filter((p) => !soNosTotais.has(p.coord))
    const meses = new Set(periodo.meses)
    const ant = periodoAnterior(dados.meta.meses, periodo.meses)
    return {
      opCanal: opcoes(canais, "Todos os canais", rotuloCanal),
      opCoord: opcoes(coords, "Todos os coordenadores", titulo),
      opSup: opcoes(sups, "Todos os supervisores", titulo),
      opPeriodo: lista.map((p) => ({ value: p.id, label: p.rotulo })),
      periodo,
      filtradas,
      detalhe,
      pendentesVisiveis,
      meses,
      atual: totais(detalhe, meses),
      anterior: ant ? totais(detalhe, new Set(ant)) : null,
      pontuacao: totais(filtradas, meses),
      rotuloAnterior: periodo.meses.length === 1 ? "mês anterior" : "período anterior",
      porMes: totaisPorMes(detalhe),
      pendentes: pendentesVisiveis.filter((p) => passaFiltro(filtros, p.canal, p.coord, p.sup)),
    }
  }, [dados, filtros, periodoId])

  if (erro)
    return (
      <main className="mx-auto max-w-xl p-10 text-sm">
        Não consegui ler <code>public/data/m2.json</code> ({erro}). Rode <code>python scripts/gerar_dados.py</code> e recarregue.
      </main>
    )
  if (!dados || !d)
    return <main className="flex flex-1 items-center justify-center text-sm text-muted-foreground">Carregando M2…</main>

  const { meta } = dados
  const infoAba = ABAS.find((a) => a.id === aba)!
  const equipe = meta.equipe
  const subtitulo = equipe ? `Equipe ${titulo(equipe)}` : undefined
  const nivelLideres: Nivel = filtros.sup !== TODOS ? "cons" : filtros.coord !== TODOS || equipe ? "sup" : "coord"
  const temFiltro = filtros.canal !== TODOS || filtros.coord !== TODOS || filtros.sup !== TODOS
  const contagem = { pendentes: d.pendentesVisiveis.length, desligados: d.pendentesVisiveis.filter((p) => p.desligado).length }

  const fontesFat = Object.entries(meta.faturamento?.fontes ?? {})
  const baseExcel = [
    `Producao de ${dataHora(meta.atualizadoArquivo)}`,
    fontesFat.length
      ? `Faturamento Getnet: ${fontesFat.map(([rede, f]) => `${rede} de ${dataHora(f.atualizado)}`).join(", ")}`
      : "Sem arquivo de faturamento",
    `Gerado em ${new Date().toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`,
  ]

  const rodape = (
    <dl className="grid gap-1">
      <div>
        <dt className="inline">Producao de </dt>
        <dd className="inline text-[var(--side-strong)]">{dataHora(meta.atualizadoArquivo)}</dd>
      </div>
      <div>
        <dt className="inline">Dados gerados em </dt>
        <dd className="inline text-[var(--side-strong)]">{dataHora(meta.geradoEm)}</dd>
      </div>
      {meta.recorte && !equipe && (
        <div className="mt-2">
          <dt>Só coordenadores ativos:</dt>
          <dd className="text-[var(--side-strong)]">{meta.recorte.map(titulo).join(", ")}</dd>
        </div>
      )}
    </dl>
  )

  return (
    <div className="flex min-h-dvh w-full">
      <Sidebar aba={aba} onChange={irPara} rodape={rodape} contagem={contagem} subtitulo={subtitulo} />
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileBar aba={aba} onChange={irPara} rodape={rodape} contagem={contagem} subtitulo={subtitulo} />

        <header className="sticky top-0 z-30 hidden h-16 items-center justify-between gap-4 border-b bg-card/95 px-8 backdrop-blur lg:flex">
          <div className="min-w-0">
            <h1 className="truncate text-lg font-semibold tracking-tight">{infoAba.rotulo}</h1>
            <p className="truncate text-xs text-muted-foreground">{infoAba.descricao}</p>
          </div>
          <div className="flex shrink-0 items-center gap-2 text-xs">
            {equipe && (
              <span className="flex items-center gap-1.5 rounded-md border bg-background px-2.5 py-1.5">
                <UsersIcon className="size-3.5 text-muted-foreground" />
                <span className="text-muted-foreground">Equipe</span>
                <span className="font-medium">{titulo(equipe)}</span>
              </span>
            )}
            {meta.recorte && !equipe && (
              <span
                className="flex items-center gap-1.5 rounded-md border bg-background px-2.5 py-1.5"
                title={`Só coordenadores ativos: ${meta.recorte.map(titulo).join(", ")}`}
              >
                <UsersIcon className="size-3.5 text-muted-foreground" />
                <span className="font-medium">Só coordenadores ativos</span>
                <span className="text-muted-foreground">({meta.recorte.length})</span>
              </span>
            )}
            <span className="flex items-center gap-1.5 rounded-md border bg-background px-2.5 py-1.5">
              <span aria-hidden className="size-1.5 rounded-full bg-status-bom" />
              <span className="text-muted-foreground">Producao de</span>
              <span className="tabular font-medium">{dataHora(meta.atualizadoArquivo)}</span>
            </span>
            {meta.emApuracao.length > 0 && (
              <span
                className="flex items-center gap-1.5 rounded-md border border-dashed px-2.5 py-1.5 text-muted-foreground"
                title="O banco ainda não mandou o fechamento desses meses; os números ainda podem mudar."
              >
                <InfoIcon className="size-3.5" />
                {meta.emApuracao.map(mesCurto).join(" e ")} em apuração
              </span>
            )}
          </div>
        </header>

        <main className="mx-auto flex w-full max-w-[1760px] flex-col gap-5 px-4 py-5 md:px-6 lg:px-8 lg:py-6">
          {(aba === "visao" || aba === "historico") && (
            <section className="flex flex-wrap items-end gap-3 rounded-xl border bg-card p-4">
              {aba !== "historico" && (
                <Filtro rotulo="Período" valor={d.periodo.id} opcoes={d.opPeriodo} onChange={setPeriodoId} largura="w-80" />
              )}
              <Filtro
                rotulo="Canal"
                valor={filtros.canal}
                opcoes={d.opCanal}
                onChange={(canal) => setFiltros({ canal, coord: TODOS, sup: TODOS })}
                largura="w-48"
              />
              {!equipe && (
                <Filtro
                  rotulo="Coordenador"
                  valor={filtros.coord}
                  opcoes={d.opCoord}
                  onChange={(coord) => setFiltros((f) => ({ ...f, coord, sup: TODOS }))}
                  largura="w-72"
                />
              )}
              <Filtro
                rotulo="Supervisor"
                valor={filtros.sup}
                opcoes={d.opSup}
                onChange={(sup) => setFiltros((f) => ({ ...f, sup }))}
                largura="w-72"
              />
              {temFiltro && (
                <button
                  className="h-8 px-2 text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
                  onClick={() => setFiltros({ canal: TODOS, coord: TODOS, sup: TODOS })}
                >
                  Limpar filtros
                </button>
              )}
            </section>
          )}

          {aba === "visao" && (
            <>
              <Kpis
                atual={d.atual}
                pontuacao={d.pontuacao}
                anterior={d.anterior}
                rotuloAnterior={d.rotuloAnterior}
                mesAtual={meta.mesAtual}
                pendentes={d.pendentes}
              />
              <Destaques linhas={d.detalhe} meses={d.meses} pendentes={d.pendentes} />
              {equipe ? (
                <GraficoLideres linhas={d.detalhe} meses={d.meses} nivel={nivelLideres} />
              ) : (
                <div className="grid items-start gap-5 min-[1760px]:grid-cols-12">
                  <div className="min-[1760px]:col-span-7">
                    <GraficoLideres linhas={d.detalhe} meses={d.meses} nivel={nivelLideres} />
                  </div>
                  <div className="min-[1760px]:col-span-5">
                    <PorCanal linhas={d.detalhe} meses={d.meses} total={d.atual} />
                  </div>
                </div>
              )}
            </>
          )}

          {aba === "historico" && (
            <>
              <div className="grid gap-5 xl:grid-cols-12">
                <div className="xl:col-span-7">
                  <GraficoReativacao meses={meta.meses} porMes={d.porMes} emApuracao={meta.emApuracao} />
                </div>
                <div className="xl:col-span-5">
                  <GraficoComposicao meses={meta.meses} porMes={d.porMes} />
                </div>
              </div>
              <Historico linhas={d.detalhe} meses={meta.meses} emApuracao={meta.emApuracao} nivel={nivelLideres} />
            </>
          )}

          {aba === "pendentes" && (
            <Pendentes lista={d.pendentesVisiveis} mesAtual={meta.mesAtual} mesesFat={meta.faturamento?.meses ?? null} equipe={equipe} rodapeExcel={baseExcel} />
          )}

          {aba === "desligados" && (
            <Pendentes
              key="desligados"
              lista={d.pendentesVisiveis}
              mesAtual={meta.mesAtual}
              mesesFat={meta.faturamento?.meses ?? null}
              equipe={equipe}
              rodapeExcel={baseExcel}
              soDesligados
            />
          )}

          {aba === "glossario" && <Glossario />}
        </main>
      </div>
    </div>
  )
}
