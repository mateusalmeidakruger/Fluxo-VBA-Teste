const estado = {
  modelos: [],
  niveis: [],
  coordenadores: [],
  modelo: 'zerados',
  nivel: 'supervisor',
  filtro: 'Todos',
  dadosProntos: false,
  rodando: false,
  poller: null,
};

const NIVEL_LABEL_DESTINO = {
  supervisor: 'Enviar para os supervisores',
  coordenador: 'Enviar para os coordenadores',
  empresa: 'Enviar para os destinatários da empresa',
};

const ICONE_TAG = { ok: '✓', erro: '✕', aviso: '!', info: 'i', dim: '·' };
const tally = { ok: 0, aviso: 0, erro: 0 };
const ANEL_CIRCUNFERENCIA = 2 * Math.PI * 45;

function el(id) { return document.getElementById(id); }

async function api(caminho, opcoes) {
  const resp = await fetch(caminho, opcoes);
  const dados = await resp.json().catch(() => ({}));
  return { ok: resp.ok, status: resp.status, dados };
}

// ── Acompanhamento ao vivo (SSE) — feed de atividade, não terminal ──

function limparMensagem(msg) {
  return msg.replace(/^[\s✓✗🎯🏆•·\-!]+/, '').trim();
}

function zerarFeed() {
  tally.ok = 0; tally.aviso = 0; tally.erro = 0;
  el('tally-ok').textContent = '0';
  el('tally-aviso').textContent = '0';
  el('tally-erro').textContent = '0';
  el('log').innerHTML = '';
  el('info-relevante').innerHTML = '';
  el('resultados').hidden = true;
  atualizarAnel(0, false);
}

function atualizarAnel(pct, completo) {
  const anel = el('anel-frente');
  const offset = ANEL_CIRCUNFERENCIA * (1 - Math.max(0, Math.min(100, pct)) / 100);
  anel.style.strokeDashoffset = offset;
  anel.classList.toggle('completo', !!completo);
  el('progresso-hero-pct').textContent = `${Math.round(pct)}%`;
}

function conectarEventos() {
  const fonte = new EventSource('/api/eventos');
  fonte.onmessage = (ev) => {
    const evento = JSON.parse(ev.data);
    if (evento.tipo === 'log') {
      adicionarItemFeed(evento.msg, evento.tag || 'dim');
    } else if (evento.tipo === 'progresso') {
      atualizarAnel(evento.pct, false);
      el('progresso-label').textContent = evento.label;
    } else if (evento.tipo === 'status') {
      el('status-texto').textContent = evento.texto;
    }
  };
  fonte.onerror = () => console.warn('Conexão de eventos perdida, tentando reconectar...');
}

function adicionarItemFeed(msgBruta, tag) {
  const texto = limparMensagem(msgBruta);
  if (!texto) return;

  if (tag in tally) {
    tally[tag] += 1;
    el(`tally-${tag}`).textContent = tally[tag];
  }

  const item = document.createElement('div');
  item.className = `item tag-${tag}`;
  const selo = document.createElement('span');
  selo.className = 'selo';
  selo.textContent = ICONE_TAG[tag] || '·';
  const span = document.createElement('span');
  span.className = 'texto';
  span.textContent = texto;
  item.appendChild(selo);
  item.appendChild(span);

  const logDiv = el('log');
  logDiv.appendChild(item);
  logDiv.scrollTop = logDiv.scrollHeight;
}

// ── Carregamento inicial ──────────────────────────────────

async function carregarConfig() {
  const { dados } = await api('/api/config');
  estado.modelos = dados.modelos;
  estado.niveis = dados.niveis;
  renderModelos();
  renderNiveis();
}

function renderModelos() {
  const grade = el('grade-modelos');
  grade.innerHTML = '';
  for (const m of estado.modelos) {
    const div = document.createElement('div');
    div.className = 'chip' + (m.chave === estado.modelo ? ' selecionado' : '');
    div.textContent = m.label;
    div.title = m.hint;
    div.onclick = () => { estado.modelo = m.chave; onModeloAlterado(); };
    grade.appendChild(div);
  }
}

function renderNiveis() {
  const grade = el('grade-niveis');
  grade.innerHTML = '';
  for (const n of estado.niveis) {
    const div = document.createElement('div');
    div.className = 'seg-item' + (n.chave === estado.nivel ? ' selecionado' : '');
    div.textContent = n.label;
    div.title = n.hint;
    div.onclick = () => { estado.nivel = n.chave; onNivelAlterado(); };
    grade.appendChild(div);
  }
}

function onModeloAlterado() {
  renderModelos();
  el('btn-snapshot').hidden = estado.modelo !== 'producao' || !estado.dadosProntos;
}

function onNivelAlterado() {
  renderNiveis();
  const selectFiltro = el('select-filtro');
  selectFiltro.disabled = estado.nivel === 'empresa';
}

function popularFiltro(coordenadores) {
  const select = el('select-filtro');
  select.innerHTML = '';
  for (const nome of ['Todos', ...coordenadores]) {
    const opt = document.createElement('option');
    opt.value = nome;
    opt.textContent = nome;
    select.appendChild(opt);
  }
  select.onchange = () => { estado.filtro = select.value; };
}

async function atualizarStatusDados() {
  const { dados } = await api('/api/status-dados');
  if (dados.erro) {
    el('status-periodo').textContent = 'Falha ao carregar dados — reinicie o Menu_Principal.py.';
    el('progresso-label').textContent = dados.erro;
    return;
  }
  if (!dados.pronto) {
    setTimeout(atualizarStatusDados, 800);
    return;
  }
  estado.dadosProntos = true;
  estado.coordenadores = dados.coordenadores;
  el('status-periodo').textContent =
    `${dados.mes_nome} ${dados.ano} · ${dados.n_supervisores} supervisores ativos ` +
    `(${dados.n_presencial} Presencial, ${dados.n_remoto} Remoto) · ${dados.coordenadores.length} coordenadores`;
  popularFiltro(dados.coordenadores);
  el('progresso-label').textContent = 'Pronto para gerar.';
  el('btn-gerar').disabled = false;
  onModeloAlterado();
}

// ── Gerar / Cancelar ──────────────────────────────────────

function marcarRodando(rodando) {
  estado.rodando = rodando;
  const btn = el('btn-gerar');
  btn.disabled = false;
  el('indicador-live').hidden = !rodando;
  if (rodando) {
    btn.textContent = 'Cancelar';
    btn.classList.remove('btn-primario');
    btn.classList.add('btn-perigo');
  } else {
    btn.textContent = 'Gerar Boletins';
    btn.classList.remove('btn-perigo');
    btn.classList.add('btn-primario');
  }
}

async function onCliqueGerar() {
  if (estado.rodando) {
    await api('/api/cancelar', { method: 'POST' });
    return;
  }
  const corpo = { modelo: estado.modelo, nivel: estado.nivel, filtro: estado.filtro };
  // Limpa o feed e já marca "rodando" ANTES de disparar o POST — a
  // geração roda numa thread em background que começa a empilhar
  // mensagens imediatamente, e pra um lote pequeno (1 coordenador, por
  // exemplo) isso pode terminar rápido o bastante pra chegar por SSE
  // antes de o `await` abaixo resolver. Limpar depois apagaria essas
  // mensagens já renderizadas.
  marcarRodando(true);
  el('painel-acoes').hidden = true;
  el('painel-resumo').hidden = true;
  zerarFeed();
  const { ok, dados } = await api('/api/gerar', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo),
  });
  if (!ok) {
    alert(dados.erro || 'Falha ao iniciar geração.');
    marcarRodando(false);
    return;
  }
  iniciarPollingLote();
}

function iniciarPollingLote() {
  if (estado.poller) clearInterval(estado.poller);
  estado.poller = setInterval(async () => {
    const { dados } = await api('/api/lote');
    if (!dados.running) {
      clearInterval(estado.poller);
      estado.poller = null;
      marcarRodando(false);
      mostrarPainelAcoes(dados);
    }
  }, 700);
}

function mostrarPainelAcoes(lote) {
  el('resultados').hidden = false;
  atualizarAnel(100, true);
  el('progresso-label').textContent = 'Concluído.';
  renderInfoRelevante(lote.modelo_gerado === 'zerados' ? lote.zero_zerados : null);

  if (lote.count === 0) {
    el('painel-acoes').hidden = true;
    return;
  }
  el('painel-acoes').hidden = false;
  const nivelTxt = { supervisor: 'supervisor(es)', coordenador: 'coordenador(es)', empresa: 'empresa' }[lote.nivel_gerado] || '';
  el('lote-resumo').textContent = `${lote.count} boletim(ns) · nível ${nivelTxt}` +
    (lote.blocos_presentes.length ? ` · blocos: ${lote.blocos_presentes.join(', ')}` : '');
  el('btn-enviar').onclick = () => abrirModalEnviar(lote);
  el('btn-excluir').onclick = onCliqueExcluir;
}

async function onCliqueExcluir() {
  const { ok, dados } = await api('/api/excluir', { method: 'POST' });
  if (!ok) { alert(dados.erro || 'Falha ao excluir.'); return; }
  el('painel-acoes').hidden = true;
}

// ── Enviar (modal com escolha de bloco) ──────────────────

function abrirModalEnviar(lote) {
  const blocos = lote.blocos_presentes;
  const destinoTxtPadrao = NIVEL_LABEL_DESTINO[lote.nivel_gerado] || 'Enviar para os destinatários';
  const destinoTxt = blocos.length > 1 ? 'Enviar tudo (Presencial + Remoto)' : destinoTxtPadrao;

  const botoes = [{ texto: destinoTxt, modo: 'todos', classe: 'btn-primario' }];
  if (blocos.length > 1) {
    if (blocos.includes('Presencial')) botoes.push({ texto: 'Enviar só Presencial', modo: 'presencial', classe: 'btn-fantasma' });
    if (blocos.includes('Remoto')) botoes.push({ texto: 'Enviar só Remoto', modo: 'remoto', classe: 'btn-fantasma' });
  }

  const caixa = el('modal-caixa');
  caixa.innerHTML = `<h3>Opções de Envio</h3><p>${lote.count} boletim(ns) · nível ${lote.nivel_gerado}</p>`;
  for (const b of botoes) {
    const btn = document.createElement('button');
    btn.className = `btn ${b.classe}`;
    btn.textContent = b.texto;
    btn.onclick = () => onConfirmarEnvio(b.modo);
    caixa.appendChild(btn);
  }
  el('modal-fundo').hidden = false;
}

async function onConfirmarEnvio(modo) {
  fecharModal();
  const { ok, dados } = await api('/api/enviar', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ modo }),
  });
  if (!ok) { alert(dados.erro || 'Falha ao enviar.'); return; }
  marcarRodando(true);
  if (estado.poller) clearInterval(estado.poller);
  estado.poller = setInterval(async () => {
    const { dados: loteDados } = await api('/api/lote');
    if (!loteDados.running) {
      clearInterval(estado.poller);
      estado.poller = null;
      marcarRodando(false);
      mostrarPainelAcoes(loteDados);
      await carregarResumoDisparo();
    }
  }, 700);
}

// ── Modal genérico de confirmação ────────────────────────

function abrirModalConfirmar(titulo, texto, aoConfirmar) {
  const caixa = el('modal-caixa');
  caixa.innerHTML = `<h3>${titulo}</h3><p>${texto}</p>`;
  const btnConfirmar = document.createElement('button');
  btnConfirmar.className = 'btn btn-primario';
  btnConfirmar.textContent = 'Confirmar';
  btnConfirmar.onclick = aoConfirmar;
  const btnCancelar = document.createElement('button');
  btnCancelar.className = 'btn btn-fantasma';
  btnCancelar.textContent = 'Cancelar';
  btnCancelar.onclick = fecharModal;
  caixa.appendChild(btnConfirmar);
  caixa.appendChild(btnCancelar);
  el('modal-fundo').hidden = false;
}

function fecharModal() {
  el('modal-fundo').hidden = true;
}

// ── Snapshot Produção (ação independente, sem gerar) ─────

async function onCliqueSnapshot() {
  marcarRodando(true);
  el('btn-gerar').disabled = true;
  zerarFeed();
  const { ok, dados } = await api('/api/snapshot-producao', { method: 'POST' });
  if (!ok) {
    alert(dados.erro || 'Falha ao salvar snapshot.');
    marcarRodando(false);
    return;
  }
  iniciarPollingLote();
}

// ── Equipes em dia (aviso ao vivo, logo após gerar Zerados) ─

function linhaLista(nome, extra) {
  return `<li><span>${nome}</span>${extra ? `<span class="tag-nivel">${extra}</span>` : ''}</li>`;
}

function grupoDetalhe(titulo, itens, montaLinha) {
  const aberto = itens.length <= 5 ? ' open' : '';
  return `<details class="grupo-detalhe"${aberto}>
    <summary>${titulo} (${itens.length})</summary>
    <div class="lista-scroll"><ul class="lista-resumo">${itens.map(montaLinha).join('')}</ul></div>
  </details>`;
}

function renderInfoRelevante(zz) {
  const alvo = el('info-relevante');
  const zi = (zz && zz.zero_indicacao) || [];
  const ziab = (zz && zz.zero_indicacao_e_aberta) || [];
  if (!zi.length && !ziab.length) {
    alvo.innerHTML = '';
    return;
  }
  const partes = [];
  if (zi.length) {
    partes.push(grupoDetalhe('Sem nenhum zerado de indicação', zi, it => linhaLista(it.nome, it.nivel)));
  }
  if (ziab.length) {
    partes.push(grupoDetalhe('Indicação e conta aberta em 100% da equipe', ziab, it => linhaLista(it.nome, it.nivel)));
  }
  alvo.innerHTML = `<div class="painel"><h3>Equipes em dia</h3>${partes.join('')}</div>`;
}

// ── Resumo do disparo (pós-envio) ─────────────────────────

async function carregarResumoDisparo() {
  const { dados } = await api('/api/resumo-disparo');
  if (!dados.resumo) return;
  renderResumoDisparo(dados.resumo);
}

function renderResumoDisparo(r) {
  const painel = el('painel-resumo');
  painel.hidden = false;
  const partes = [];

  partes.push(`
    <div class="stat-linha">
      <div class="stat"><div class="v">${r.total}</div><div class="l">Destinatários</div></div>
      <div class="stat"><div class="v">${r.ok}</div><div class="l">Enviados</div></div>
      <div class="stat"><div class="v">${r.falhas.length}</div><div class="l">Falhas</div></div>
      <div class="stat"><div class="v">${r.pulados.length}</div><div class="l">Pulados</div></div>
    </div>
  `);

  if (r.selos_conquistados && r.selos_conquistados.length) {
    partes.push(grupoDetalhe('Selo Conta Aberta conquistado', r.selos_conquistados, n => linhaLista(n)));
  }

  if (r.falhas.length) {
    partes.push(grupoDetalhe('Falhas', r.falhas,
      ([nome, erro]) => linhaLista(nome, null) + `<div class="muted" style="font-size:11px;margin-top:-4px">${erro}</div>`));
  }

  if (r.pulados.length) {
    partes.push(grupoDetalhe('Pulados na geração', r.pulados, pItem => linhaLista(pItem.nome, pItem.motivo)));
  }

  el('resumo-conteudo').innerHTML = partes.join('');
}

// ── Boot ──────────────────────────────────────────────────

el('btn-gerar').onclick = onCliqueGerar;
el('btn-snapshot').onclick = onCliqueSnapshot;
el('modal-fundo').addEventListener('click', (ev) => {
  if (ev.target.id === 'modal-fundo') fecharModal();
});

carregarConfig();
atualizarStatusDados();
conectarEventos();
