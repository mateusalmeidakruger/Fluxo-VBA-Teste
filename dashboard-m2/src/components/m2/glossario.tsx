import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { REGUA_GET, mesCurto, pct, safra } from "@/lib/m2"

type Termo = { termo: string; oque: string; calculo?: string; fonte?: string; atencao?: string; onde?: string }

const SECOES: { titulo: string; descricao: string; termos: Termo[] }[] = [
  {
    titulo: "Conceitos",
    descricao: "O que é o M2 e como o mês é contado",
    termos: [
      {
        termo: "M2",
        oque: "Reavaliação feita pelo banco 2 meses-calendário depois da abertura da conta. Confere se a conta (e o credenciamento, se houver) continua ativa.",
        fonte: "Produto = CONTA_CORRENTE_PJ_M2 ou CREDENCIAMENTO_M2",
        atencao: "M2 Conta existe para toda conta aberta; M2 GET só existe se a conta foi credenciada. Por isso os volumes são diferentes.",
      },
      {
        termo: "Mês do M2 e safra",
        oque: "O mês do M2 é a DataBase do registro. A safra é o mês em que a conta abriu, sempre 2 meses antes.",
        calculo: "safra = mês do M2 − 2",
        fonte: "DataBase · DataAberturaConta",
        onde: "Gráfico de reativação por mês (a dica mostra a safra)",
      },
      {
        termo: "Mês em apuração",
        oque: "Mês em que o banco ainda não mandou o fechamento: a maior parte do M2 está como DIGITADO e os números ainda mudam.",
        calculo: "mais de 50% dos registros M2 do mês com Status = DIGITADO",
        atencao: "O período padrão usa só meses fechados para não comparar número parcial com número final.",
        onde: "Aviso no topo e área sombreada no gráfico",
      },
      {
        termo: "Canal",
        oque: "Tipo do consultor que vendeu. Presencial e Remoto são sempre analisados separados.",
        fonte: "Tipo_Consultor",
        atencao: "Remoto Brasil = equipe remota sob coordenadores presenciais. Não definido = matrícula que não está mais na Usuarios (comum em meses antigos).",
      },
    ],
  },
  {
    titulo: "Indicadores de reativação",
    descricao: "O coração do painel: quanto do M2 ficou ativo",
    termos: [
      {
        termo: "Reativação · M2 Conta",
        oque: "Percentual das contas no M2 que estavam ativas na reavaliação.",
        calculo: "M2 Conta com Conta_Ativa_M2 = SIM ÷ total de M2 Conta",
        fonte: "Conta_Ativa_M2",
        onde: "Visão geral (cards, destaques e Por canal) e Histórico anual",
      },
      {
        termo: "Reativação · M2 GET",
        oque: "Percentual dos credenciamentos no M2 que estavam ativos na reavaliação. É o número que a liderança cobra.",
        calculo: "M2 GET com Get_Ativa_M2 = SIM ÷ total de M2 GET",
        fonte: "Get_Ativa_M2",
        atencao: "Cancelados ficam no denominador: no GET o banco cancela o M2 que não reativou, então tirar os cancelados esconderia a perda.",
      },
      {
        termo: `Régua de ${pct(REGUA_GET, 0)}`,
        oque: "Meta de reativação de GET no M2. Em verde quando a taxa chega nela.",
        calculo: `Reativação GET ≥ ${pct(REGUA_GET, 0)}`,
        atencao: "Régua proposta no diagnóstico de desempenho; ajuste se a liderança usar outra.",
      },
      {
        termo: "Cancelamento · M2 GET",
        oque: "Percentual dos credenciamentos no M2 cancelados pelo banco.",
        calculo: "Status CANCELADO ou ANALISE_CANCELAMENTO ÷ total de M2 GET",
        fonte: "Status",
      },
      {
        termo: "Pendente de reativação",
        oque: "M2 que ainda pode reativar: não está ativo e não foi cancelado. Só faz sentido no mês em apuração; nos meses fechados fica perto de zero.",
        calculo: "Ativa_M2 ≠ SIM e Status fora de CANCELADO / ANALISE_CANCELAMENTO",
        onde: "Aba Pendentes (lista para cobrar) e indicador do topo",
      },
      {
        termo: "Desfecho do M2",
        oque: "Divide o volume de cada mês em Reativou, Pendente e Cancelado.",
        calculo: "Cancelado = total − reativou − pendente",
        atencao: "Um cancelado que já tinha ativado conta como Reativou, para as três partes somarem o total.",
      },
    ],
  },
  {
    titulo: "Pontos",
    descricao: "O que o M2 rende em pontuação",
    termos: [
      {
        termo: "Pontos conquistados no M2",
        oque: "Pontos efetivamente pagos pelo M2 que ativou. Na Visão geral aparecem em dois cards: Conta e Credenciamento.",
        calculo: "Conta = soma de Pontos em CONTA_CORRENTE_PJ_M2 · Credenciamento = soma em CREDENCIAMENTO_M2",
        fonte: "Pontos",
        atencao: "Sem filtro de status: cancelados já vêm com zero. Nunca somar com os pontos de M0/M1.",
      },
      {
        termo: "Oportunidade de pontuação",
        oque: "Pontos que ainda podem entrar pelo M2: inclui os pendentes e também quem já ativou, mas o banco ainda não converteu em ponto. É a mesma regra do card Oportunidade de Pontuação Total do Comparativo.",
        calculo: "soma de OportunidadesDePontos de todo o M2 do período, sem filtro de status (CONTA_CORRENTE_PJ_M2 e CREDENCIAMENTO_M2 separados)",
        fonte: "OportunidadesDePontos",
        atencao: "O banco pode converter só parte da oportunidade (ex.: 8 de oportunidade viram 5 pontos). Na aba Pendentes e no Excel aparece só a oportunidade dos clientes pendentes, por isso o total lá é menor.",
        onde: "Card Oportunidade de pontuação (Conta e GET), destaques Mais oportunidade; por cliente na aba Pendentes",
      },
      {
        termo: "Média de pontos por GET reativado",
        oque: "Quanto cada GET que reativou rendeu em média.",
        calculo: "Pontos do M2 GET ÷ M2 GET reativados",
      },
    ],
  },
  {
    titulo: "Pendentes, máquina e consultor",
    descricao: "O que ajuda a decidir para quem ligar primeiro",
    termos: [
      {
        termo: "Destaques",
        oque: "Na Visão geral, quem passou da régua de reativação no período e quem tem mais oportunidade de pontuação, separado em Conta e Credenciamento, por supervisor ou consultor.",
        calculo: "Na régua = só quem reativou 70% ou mais do M2 no período, ordenado por pontos conquistados (mínimo 10 M2 para supervisor e 3 para consultor) · Mais oportunidade = maior soma de OportunidadesDePontos do M2 no período",
      },
      {
        termo: "Situação da máquina",
        oque: "Lê o faturamento da maquininha desde o credenciamento para saber o quanto o cliente está perto de ativar.",
        calculo: "Movimentando = passou valor no mês atual · Usou e parou = passou antes, nada no mês atual · Só ativou = um único mês com movimento de até R$ 600 · Nunca usou = nenhum real",
        fonte: "Arquivos SAIDA_INFO_FAT_GETNET AK e JGK (Santander), cruzados pelo CNPJ",
        atencao: "Quem nunca usou a máquina tem chance muito pequena de ativar. Quem só passou o valor de ativação provavelmente fez só um Pix para ativar. O mês atual vem parcial.",
        onde: "Aba Pendentes e Sem consultor (cards clicáveis, coluna Máquina e filtro)",
      },
      {
        termo: "TPV médio",
        oque: "Valor médio que o cliente passou na máquina por mês desde o credenciamento, contando também os meses em que não passou nada.",
        calculo: "soma do faturamento (débito + crédito + Pix) ÷ número de meses desde o mês do credenciamento até o mês atual",
        fonte: "Colunas Total Ago … Total Nov do arquivo de faturamento",
        onde: "Coluna TPV médio da aba Pendentes (passe o mouse para ver mês a mês) e CSV",
      },
      {
        termo: "Consultor desligado",
        oque: "O consultor que vendeu não está mais ativo: ninguém vai ligar para esse cliente se o supervisor ou o gerente não assumir.",
        calculo: "matrícula do vendedor com DataDesligamento preenchida, ou que não está mais na Usuarios_Atual",
        fonte: "Usuarios_Atual.xlsx distribuída pela Central (Fluxo Planilhas › Base_Usuarios)",
        onde: "Aba Sem consultor, filtro Consultor da aba Pendentes e marcação “desligado” nos destaques",
      },
      {
        termo: "Status no M0/M1",
        oque: "Como ficou o registro de origem (M0/M1) do mesmo CNPJ e produto: Validado, Repescagem, Digitado ou Cancelado. Quando cancelou no M0/M1, o motivo aparece passando o mouse (na tela) ou na coluna ao lado (no Excel).",
        calculo: "registro CONTA_CORRENTE_PJ (para M2 Conta) ou CREDENCIAMENTO (para M2 GET) do mesmo CNPJ, de preferência com a mesma DataAberturaConta; se houver mais de um, o mais recente",
        fonte: "Status e Substatus (Producao)",
        atencao: "O motivo mais comum de cancelamento no M0/M1 do GET é credenciamento sem domicílio bancário Santander.",
        onde: "Coluna M0/M1 e filtro M0/M1 da aba Pendentes; colunas no Excel e contagem no resumo por supervisor",
      },
      {
        termo: "Telefone",
        oque: "Telefone do cliente cadastrado na produção, para o supervisor já pegar a lista e ligar.",
        fonte: "Telefone (Producao)",
        atencao: "Alguns registros trazem o telefone do consultor no lugar do cliente: quando o mesmo número aparece em 3 ou mais CNPJs da Producao, a lista mostra um alerta ao lado.",
      },
      {
        termo: "Herança de histórico",
        oque: "Quando um coordenador saiu, o histórico dele passa para quem assumiu a equipe.",
        calculo: "Maysa Souza Moreira → Aragon Araujo de Aragao · Marcio Anacleto da Silva → Gustavo Kruger · Antonio Carlos Pereira da Costa conta só nos totais da empresa",
        atencao: "Pedido da Andressa em 10/11/2026. O M2 do Antonio entra só nos cards de pontuação (Pontos conquistados e Oportunidade de pontuação), para os números baterem com o Comparativo. A reativação, as quantidades de M2, os gráficos, a tabela por canal, os rankings, o histórico e as listas usam só os coordenadores ativos.",
      },
    ],
  },
  {
    titulo: "Comparações e filtros",
    descricao: "Como ler as setas e os períodos",
    termos: [
      {
        termo: "Vs. mês ou período anterior",
        oque: "Diferença, em pontos percentuais, para o mês anterior (quando o período é um mês) ou para a janela de mesmo tamanho imediatamente antes.",
        calculo: "taxa do período − taxa da janela anterior (p.p.)",
        atencao: "Ex.: “últimos 3 meses fechados” compara com os 3 meses antes deles.",
      },
      {
        termo: "Períodos",
        oque: "A Visão geral abre no mês atual. Dá para trocar para os últimos 3 ou 6 meses fechados, o ano todo ou outro mês.",
        onde: "Filtro Período no topo da Visão geral (o Histórico anual mostra sempre todos os meses)",
      },
      {
        termo: "Volume mínimo no gráfico",
        oque: "No gráfico por coordenador/supervisor só entra quem tem pelo menos 10 GET no M2: com volume pequeno a taxa oscila demais.",
        atencao: "A matriz do Histórico anual mostra todos.",
      },
    ],
  },
]

function Ciclo() {
  const exemplo = "2026-11"
  const passos = [
    { mes: mesCurto(safra(exemplo)), titulo: "Abertura (M0/M1)", texto: "Conta abre e, se houver, o GET é credenciado. Pontos do M0/M1." },
    { mes: "+1 mês", titulo: "Repescagem", texto: "O que abriu e não ativou é repescado no mês seguinte." },
    { mes: mesCurto(exemplo), titulo: "M2", texto: "Banco reavalia: a conta e o GET continuam ativos? Pontos do M2." },
  ]
  return (
    <Card>
      <CardHeader>
        <CardTitle>O ciclo até o M2</CardTitle>
        <CardDescription>Exemplo: o M2 de {mesCurto(exemplo)} é a safra aberta em {mesCurto(safra(exemplo))}</CardDescription>
      </CardHeader>
      <CardContent>
        <ol className="grid gap-3 md:grid-cols-3">
          {passos.map((p, i) => (
            <li key={p.titulo} className="relative rounded-lg border bg-background/60 p-4">
              <div className="flex items-center gap-2">
                <span className="grid size-6 place-items-center rounded-full bg-foreground text-xs font-semibold text-background">
                  {i + 1}
                </span>
                <span className="text-xs font-medium text-muted-foreground uppercase">{p.mes}</span>
              </div>
              <div className="mt-2 font-medium">{p.titulo}</div>
              <p className="mt-1 text-sm text-muted-foreground">{p.texto}</p>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  )
}

export function Glossario() {
  return (
    <div className="flex flex-col gap-6">
      <Ciclo />
      {SECOES.map((s) => (
        <section key={s.titulo} className="flex flex-col gap-3">
          <div>
            <h2 className="text-lg font-semibold tracking-tight">{s.titulo}</h2>
            <p className="text-sm text-muted-foreground">{s.descricao}</p>
          </div>
          <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
            {s.termos.map((t) => (
              <Card key={t.termo} size="sm">
                <CardHeader>
                  <CardTitle>{t.termo}</CardTitle>
                </CardHeader>
                <CardContent className="flex flex-col gap-3 text-sm">
                  <p className="leading-relaxed">{t.oque}</p>
                  {t.calculo && (
                    <div>
                      <div className="mb-1 text-xs font-medium text-muted-foreground">Como calcula</div>
                      <code className="block rounded-md bg-muted px-2.5 py-1.5 font-mono text-xs leading-relaxed">{t.calculo}</code>
                    </div>
                  )}
                  {t.fonte && (
                    <div className="text-xs text-muted-foreground">
                      <span className="font-medium">Coluna na Producao:</span> {t.fonte}
                    </div>
                  )}
                  {t.atencao && (
                    <p className="border-l-2 border-status-alerta pl-2.5 text-xs leading-relaxed text-muted-foreground">{t.atencao}</p>
                  )}
                  {t.onde && (
                    <div className="text-xs text-muted-foreground">
                      <span className="font-medium">Onde aparece:</span> {t.onde}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
