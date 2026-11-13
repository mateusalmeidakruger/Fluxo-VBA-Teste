"""Glossário do Comparativo v2: textos, botão (?) acessível e seção 'Como ler este boletim'."""
import itertools
import os
from html import escape

from jinja2 import Environment, FileSystemLoader

from .render import fmt_int

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'templates')

TERMOS = {
    'proj': ('Proj. mês',
             'Média por dia útil do mês atual × dias úteis do mês, comparada com o mês anterior '
             'fechado. Responde: vou fechar acima ou abaixo?'),
    'ritmo': ('Var. ritmo',
              'Compara os mesmos N dias úteis nos dois meses. Mostra se o ritmo está melhor, '
              'não como o mês vai fechar.'),
    'empate': ('Margem de empate',
               'Quanto o ritmo diário precisa superar a média do mês anterior para empatar, '
               'quando os meses têm dias úteis diferentes (ex.: 19 × 21 → +10,5%).'),
    'falta': ('Falta / além',
              'Diferença em unidades nos mesmos dias úteis: quantas faltam para igualar o mês '
              'anterior naquele ponto, ou quantas já passaram.'),
    'dias_uteis': ('Dias úteis',
                   'Segunda a sexta, sem contar feriados nacionais. Feriados estaduais e '
                   'municipais não são descontados.'),
    'indicacoes': ('Indicações',
                   'CNPJs indicados no FVE (Parceiro Santander), pela data de indicação. '
                   'Nunca conta o dia de hoje.'),
    'contas': ('Contas abertas',
               'Indicações com status Conta Aberta no FVE, pela data da última atualização.'),
    'cred': ('Credenciamento',
             'Credenciamentos (Digitado, Repescagem e Validado) do Portal AK, pela data de '
             'credenciamento. Atualiza com atraso, por isso tem janela própria.'),
    'status_fve': ('Status do FVE',
                   'Situação atual de cada indicação: Conta Aberta, Resp. Banco, Resp. AK, '
                   'Em Abertura Web ou Derivada/Negada.'),
    'totais': ('Por que os totais podem não bater',
               'A produção pessoal de quem lidera e a de desligados entram nos totais, mas '
               'não viram linha na lista. Por isso o número de linhas pode ser menor que o '
               'de consultores ativos no cabeçalho, que conta a equipe inteira. Nas visões '
               'de coordenação e empresa, a lista mostra supervisores, não consultores.'),
}

_contador = itertools.count(1)


def glossario_botao(chave):
    titulo, definicao = TERMOS[chave]
    tip_id = f'v2-q-{chave}-{next(_contador)}'
    return (f'<button type="button" class="v2-q" aria-expanded="false" aria-controls="{tip_id}" '
            f'aria-label="{escape("O que é " + titulo + "?", quote=True)}">?</button>'
            f'<span role="tooltip" id="{tip_id}" class="v2-tip" hidden>{escape(definicao)}</span>')


def secao_glossario_html(exemplo):
    env = Environment(loader=FileSystemLoader(TEMPLATES_DIR), autoescape=True)
    ex = dict(exemplo)
    for k in ('du_mes', 'du_ant', 'atual', 'n', 'proj', 'cheio'):
        ex[k] = fmt_int(ex[k])
    return env.get_template('comparativo_v2/_glossario.html').render(
        termos=list(TERMOS.values()), ex=ex)
