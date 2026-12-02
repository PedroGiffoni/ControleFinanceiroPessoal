const $ = (id) => document.getElementById(id);
const brl = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const fmtMes = new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric", timeZone: "UTC" });
let dados;
let requisicao;
let envio;
let operacao;
let contexto;
let faturasAbertas = new Set();

const moeda = (valor) => valor == null ? "—" : brl.format(valor / 100);
const dataBR = (data) => data.split("-").reverse().join("/");
const idFatura = (fatura) => fatura.cartao_id + "/" + fatura.vencimento;

function elemento(tag, texto = "", classe = "") {
  const node = document.createElement(tag);
  node.textContent = texto;
  node.className = classe;
  return node;
}

function botao(texto, acao) {
  const node = elemento("button", texto, "botao");
  node.type = "button";
  node.addEventListener("click", acao);
  return node;
}

async function api(path, { body, signal, arquivo = false } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  const resposta = await fetch(`/api/${path}`, {
    headers, signal, cache: "no-store", method: body ? "POST" : "GET",
    body: body ? JSON.stringify(body) : undefined,
  });
  if (resposta.ok && arquivo) return resposta.blob();
  const resultado = await resposta.json().catch(() => null);
  if (!resposta.ok || !resultado) {
    if (resposta.status === 401 && dados && path !== "login") mostrarLogin(true);
    throw new Error(resultado?.erro || "Não foi possível acessar o serviço. Tente novamente.");
  }
  return resultado;
}

function mostrarLogin(expirou = false) {
  requisicao?.abort();
  dados = undefined;
  contexto = undefined;
  faturasAbertas.clear();
  for (const id of ["resumo", "lancamentos", "faturas", "cartao", "campos"]) $(id).replaceChildren();
  $("mes").value = "";
  $("estado").textContent = "";
  if ($("editor").open) $("editor").close();
  $("aplicacao").hidden = $("sair").hidden = $("topo-conta").hidden = true;
  $("acesso").hidden = false;
  document.body.classList.add("pagina-login");
  document.title = "Entrar · Conta Certa";
  history.replaceState(null, "", "/login");
  $("erro-acesso").textContent = expirou ? "Sua sessão terminou. Entre novamente." : "";
}

function mostrarConta() {
  $("acesso").hidden = true;
  $("aplicacao").hidden = $("sair").hidden = $("topo-conta").hidden = false;
  document.body.classList.remove("pagina-login");
  document.title = "Minha conta · Conta Certa";
  history.replaceState(null, "", "/conta");
}

async function carregar(mes = "") {
  requisicao?.abort();
  const controller = new AbortController();
  requisicao = controller;
  $("estado").textContent = "Carregando…";
  $("aplicacao").setAttribute("aria-busy", "true");
  try {
    const resposta = await api(mes ? `mes?mes=${encodeURIComponent(mes)}` : "mes", { signal: controller.signal });
    if (controller.signal.aborted) return;
    if (dados?.mes !== resposta.mes) faturasAbertas.clear();
    dados = resposta;
    renderizar();
    $("estado").textContent = "";
  } catch (erro) {
    if (controller.signal.aborted) return;
    if (!dados) throw erro;
    $("mes").value = dados.mes;
    $("estado").textContent = erro.message;
  } finally {
    if (requisicao === controller) $("aplicacao").removeAttribute("aria-busy");
  }
}

$("entrar").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const submit = $("confirmar-login");
  const credenciais = { usuario: form.elements.usuario.value.trim(), senha: form.elements.senha.value };
  form.elements.senha.value = "";
  $("senha").type = "password";
  $("ver-senha").textContent = "Mostrar";
  submit.disabled = true;
  $("erro-acesso").textContent = "";
  try {
    await api("login", { body: credenciais });
    await carregar();
    mostrarConta();
    $("titulo-mes").tabIndex = -1;
    $("titulo-mes").focus();
  } catch (erro) {
    $("erro-acesso").textContent = erro.message;
    form.elements.senha.focus();
  } finally {
    submit.disabled = false;
  }
});

$("ver-senha").addEventListener("click", () => {
  const visivel = $("senha").type === "password";
  $("senha").type = visivel ? "text" : "password";
  $("ver-senha").textContent = visivel ? "Ocultar" : "Mostrar";
});

$("sair").addEventListener("click", async () => {
  $("sair").disabled = true;
  try {
    await api("logout", { body: {} });
    mostrarLogin();
    $("entrar").elements.usuario.focus();
  } catch (erro) {
    $("estado").textContent = erro.message;
  } finally {
    $("sair").disabled = false;
  }
});
$("mes").addEventListener("change", (event) => {
  if (event.target.value && event.target.checkValidity()) carregar(event.target.value);
});
function deslocarMes(delta) {
  const [ano, mes] = dados.mes.split("-").map(Number);
  const data = new Date(Date.UTC(ano, mes - 1 + delta, 1));
  const novo = data.toISOString().slice(0, 7);
  if (novo >= "1900-01" && novo <= "9998-12") carregar(novo);
}
$("mes-anterior").addEventListener("click", () => deslocarMes(-1));
$("mes-seguinte").addEventListener("click", () => deslocarMes(1));

for (const aba of document.querySelectorAll("[data-secao]")) {
  aba.addEventListener("click", () => {
    $("fluxo").hidden = aba.dataset.secao !== "fluxo";
    $("cartoes").hidden = aba.dataset.secao !== "cartoes";
    for (const controle of document.querySelectorAll("[data-secao]")) {
      controle.setAttribute("aria-pressed", String(controle === aba));
    }
  });
}

function renderizar() {
  $("mes").value = dados.mes;
  $("titulo-mes").textContent = fmtMes.format(new Date(dados.mes + "-01T00:00:00Z"));
  const indicadores = [
    ["Saldo disponível", dados.resumo.saldo_disponivel], ["Caixa projetado", dados.resumo.projecao],
    ["Recebido no mês", dados.resumo.entradas_realizadas], ["Pago no mês", dados.resumo.saidas_realizadas],
  ];
  $("resumo").replaceChildren(...indicadores.map(([rotulo, valor], i) => {
    const painel = elemento("div", "", "painel indicador" + (i === 0 ? " destaque" : ""));
    painel.append(elemento("p", rotulo, "rotulo"), elemento("strong", moeda(valor)));
    return painel;
  }));

  $("lancamentos").replaceChildren();
  for (const item of dados.lancamentos) {
    const linha = elemento("article", "", "item");
    const info = elemento("div");
    info.append(elemento("h3", item.descricao), elemento("p",
      [dataBR(item.data), item.categoria || item.tipo, item.status].join(" · "), "meta"));
    linha.append(info, elemento("p", moeda(item.realizado ?? item.previsto), `valor ${item.tipo === "Receita" ? "receita" : ""}`));
    if (item.pode_baixar) {
      const acoes = elemento("div", "", "acoes");
      const acao = botao("Dar baixa", () => abrir("baixas", item));
      acao.setAttribute("aria-label", `Dar baixa em ${item.descricao}`);
      acoes.append(acao);
      linha.append(acoes);
    }
    $("lancamentos").append(linha);
  }
  if (!dados.lancamentos.length) $("lancamentos").append(elemento("p", "Nenhum lançamento neste mês.", "painel"));

  const cartao = $("cartao");
  const selecionado = cartao.value;
  cartao.replaceChildren(new Option("Todos os cartões", ""), ...dados.cartoes.map((c) => new Option(c.nome, c.id)));
  if (dados.cartoes.some((c) => c.id === selecionado)) cartao.value = selecionado;
  $("nova-compra").disabled = !dados.cartoes.length;
  $("filtro-cartao").hidden = !dados.cartoes.length;
  renderizarFaturas();
}

function renderizarFaturas() {
  const selecionado = $("cartao").value;
  const faturas = dados.faturas.filter((f) => !selecionado || f.cartao_id === selecionado);
  const nomes = new Map(dados.cartoes.map((c) => [c.id, c.nome]));
  $("faturas").replaceChildren();
  for (const fatura of faturas) {
    const detalhes = elemento("details", "", "fatura");
    detalhes.open = faturasAbertas.has(idFatura(fatura));
    detalhes.addEventListener("toggle", () => {
      if (detalhes.open) faturasAbertas.add(idFatura(fatura));
      else faturasAbertas.delete(idFatura(fatura));
    });
    const resumo = elemento("summary");
    resumo.append(elemento("strong", nomes.get(fatura.cartao_id) || "Cartão"), document.createTextNode(
      `${dataBR(fatura.vencimento)} · ${moeda(fatura.saldo)} em aberto`));
    const conteudo = elemento("div");
    const topo = elemento("div", "", "secao-topo");
    topo.append(elemento("p", `${fatura.status} · Total ${moeda(fatura.total)} · Principal pago ${moeda(fatura.pago)}`, "meta"));
    if (fatura.saldo > 0) topo.append(botao("Pagar fatura", () => abrir("pagamentos", { fatura })));
    const lista = elemento("div", "", "lista");
    for (const parcela of fatura.parcelas) {
      const linha = elemento("article", "", "item");
      const info = elemento("div");
      info.append(elemento("h3", parcela.descricao), elemento("p",
        `Parcela ${parcela.numero}/${parcela.quantidade} · Valor ${moeda(parcela.valor)} · Pago ${moeda(parcela.pago)}`, "meta"));
      linha.append(info, elemento("p", moeda(parcela.saldo), "valor"));
      if (parcela.saldo > 0) {
        const acoes = elemento("div", "", "acoes");
        const pagar = botao("Pagar parcela", () => abrir("pagamentos", { fatura, parcela }));
        pagar.setAttribute("aria-label", `Pagar parcela de ${parcela.descricao}`);
        acoes.append(pagar);
        linha.append(acoes);
      }
      lista.append(linha);
    }
    conteudo.append(topo, lista);
    if (fatura.pagamentos.length) {
      const historico = elemento("details", "", "historico");
      const itens = elemento("ul");
      for (const p of fatura.pagamentos) {
        const parcela = fatura.parcelas.find((item) => item.id === p.parcela_id);
        itens.append(elemento("li", `${dataBR(p.data)} · ${moeda(p.total)} · ${parcela?.descricao || "Fatura"}`));
      }
      historico.append(elemento("summary", "Histórico de pagamentos"), itens);
      conteudo.append(historico);
    }
    detalhes.append(resumo, conteudo);
    $("faturas").append(detalhes);
  }
  if (!faturas.length) $("faturas").append(elemento("p",
    dados.cartoes.length ? "Nenhuma fatura neste mês para a seleção." : "Cadastre um cartão para começar.", "painel"));
}

$("cartao").addEventListener("change", renderizarFaturas);

function campo(nome, opcoes = {}) {
  const rotulo = elemento("label", nome[0].toUpperCase() + nome.slice(1));
  const { lista, valor, ...atributos } = opcoes;
  const entrada = elemento(lista ? "select" : "input");
  entrada.name = nome;
  Object.assign(entrada, { required: true, maxLength: 200, ...atributos });
  if (lista) entrada.append(...lista.map(([id, label]) => new Option(label, id)));
  if (valor != null) entrada.value = valor;
  rotulo.append(entrada);
  $("campos").append(rotulo);
  return rotulo;
}

const decimal = (valor) => (valor / 100).toFixed(2).replace(".", ",");
function campoValor(nome = "valor", valor, required = true) {
  campo(nome, { inputMode: "decimal", maxLength: 22, valor: valor == null ? "" : decimal(valor), required });
}

function abrir(tipo, alvo = {}) {
  operacao = tipo;
  contexto = alvo;
  envio = crypto.randomUUID();
  $("campos").replaceChildren();
  $("erro-editor").textContent = "";
  const titulos = {
    lancamentos: "Novo lançamento", baixas: "Registrar baixa", cartoes: "Novo cartão", compras: "Nova compra",
    pagamentos: alvo.parcela ? "Pagar parcela" : "Pagar fatura", abertura: "Saldo inicial",
  };
  $("titulo-editor").textContent = titulos[tipo];
  const hoje = dados.hoje;
  if (tipo === "lancamentos") {
    const rotulo = campo("tipo", { lista: [["Despesa", "Despesa"], ["Receita", "Receita"]] });
    campo("descrição");
    campo("vencimento", { type: "date", valor: dados.mes === hoje.slice(0, 7) ? hoje : dados.mes + "-01" });
    campoValor();
    campo("categoria", { required: false });
    const essencial = campo("essencial", { lista: [["", "Selecione"], ["true", "Sim"], ["false", "Não"]] });
    rotulo.querySelector("select").addEventListener("change", (event) => {
      essencial.hidden = event.target.value === "Receita";
      essencial.querySelector("select").disabled = essencial.hidden;
    });
  } else if (tipo === "cartoes") {
    campo("nome");
    campo("fechamento", { type: "number", min: 1, max: 31 });
    campo("vencimento", { type: "number", min: 1, max: 31 });
  } else if (tipo === "compras") {
    campo("cartão", { lista: dados.cartoes.map((c) => [c.id, c.nome]), valor: $("cartao").value || dados.cartoes[0].id });
    campo("descrição");
    campo("data da compra", { type: "date", valor: hoje });
    campoValor();
    campo("parcelas", { type: "number", min: 1, max: 120, valor: 1 });
    campo("categoria", { required: false });
  } else if (tipo === "abertura") {
    $("campos").append(elemento("p", "Informe o saldo antes dos movimentos da data de referência.", "meta"));
    campo("data de referência", { type: "date", valor: dados.abertura?.data || hoje });
    campoValor("valor", dados.abertura?.valor);
  } else {
    const pagamento = tipo === "pagamentos";
    const saldo = alvo.parcela?.saldo ?? alvo.fatura?.saldo;
    $("campos").append(elemento("p", pagamento
      ? `${alvo.parcela?.descricao || "Fatura de " + dataBR(alvo.fatura.vencimento)} · Saldo ${moeda(saldo)}`
      : alvo.descricao, "meta"));
    campo("data efetiva", { type: "date", valor: hoje });
    campoValor("valor", pagamento ? (alvo.parcela ? null : saldo) : alvo.realizado ?? alvo.previsto);
    campoValor("juros", null, false);
    if (pagamento) {
      campoValor("multa", null, false);
      campoValor("desconto", null, false);
    }
    campo("motivo", { required: false });
  }
  $("editor").showModal();
}

$("novo-lancamento").addEventListener("click", () => abrir("lancamentos"));
$("novo-cartao").addEventListener("click", () => abrir("cartoes"));
$("nova-compra").addEventListener("click", () => abrir("compras"));
$("saldo-inicial").addEventListener("click", () => abrir("abertura"));
$("fechar").addEventListener("click", () => $("editor").close());
$("editor").addEventListener("cancel", (event) => {
  if ($("salvar").disabled) event.preventDefault();
});

function centavos(texto, nome) {
  if (!texto && nome !== "valor") return 0;
  const match = /^(-?)(\d+)(?:[,.](\d{1,2}))?$/.exec(texto.trim());
  if (!match || (match[1] && operacao !== "abertura")) throw new Error(`Informe um valor válido para ${nome}, como 40,50.`);
  const valor = Number(match[2]) * 100 + Number((match[3] || "").padEnd(2, "0"));
  if (valor > 99_999_999_999) throw new Error(`O campo ${nome} excede o limite de valor.`);
  if (match[1]) return -valor;
  return valor;
}

$("formulario").addEventListener("submit", async (event) => {
  event.preventDefault();
  if ($("salvar").disabled) return;
  $("erro-editor").textContent = "";
  $("salvar").disabled = $("fechar").disabled = true;
  $("salvar").textContent = "Salvando…";
  try {
    const body = Object.fromEntries(new FormData(event.currentTarget));
    body.envio = envio;
    for (const nome of ["valor", "juros", "multa", "desconto"]) {
      if (nome in body) body[nome] = centavos(body[nome], nome);
    }
    for (const nome of ["parcelas", "fechamento", "vencimento"]) {
      if (nome in body && (nome !== "vencimento" || operacao === "cartoes")) body[nome] = Number(body[nome]);
    }
    if ("essencial" in body) body.essencial = body.essencial === "true";
    if (operacao === "pagamentos") {
      const { fatura, parcela } = contexto;
      body["cartão"] = fatura.cartao_id;
      body["vencimento"] = fatura.vencimento;
      body["parcela"] = parcela?.id || "";
      if (body.valor > (parcela?.saldo ?? fatura.saldo)) throw new Error("O valor supera o saldo em aberto.");
    }
    if (operacao === "baixas") body["lançamento"] = contexto.id;
    await api(operacao, { body });
    $("editor").close();
    await carregar(dados.mes);
    if (!$("estado").textContent) $("estado").textContent = "Registro salvo.";
  } catch (erro) {
    $("erro-editor").textContent = erro.message;
  } finally {
    $("salvar").disabled = $("fechar").disabled = false;
    $("salvar").textContent = "Salvar";
  }
});

$("backup").addEventListener("click", async () => {
  $("backup").disabled = true;
  try {
    const blob = await api("backup", { arquivo: true });
    if (!dados) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "Conta Certa.xlsx";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  } catch (erro) {
    if (dados) $("estado").textContent = erro.message;
  } finally {
    $("backup").disabled = false;
  }
});

window.addEventListener("pagehide", (event) => {
  if (event.persisted && dados) $("aplicacao").hidden = true;
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted && location.pathname === "/conta") location.reload();
});

if (location.pathname !== "/login") {
  $("confirmar-login").disabled = true;
  try {
    await carregar();
    mostrarConta();
  } catch {
    mostrarLogin();
  } finally {
    $("confirmar-login").disabled = false;
  }
}
