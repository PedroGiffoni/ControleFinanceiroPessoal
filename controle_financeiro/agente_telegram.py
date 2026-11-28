"""Comandos privados do Telegram, com confirmação local antes de gravar."""

import re
from dataclasses import replace
from datetime import date, datetime
from .acoes_assistente import pede_acao, preparar

from .assistente import Consulta, _brl, muda_so_periodo, responder
from .cartoes import cartao_na_data, primeiro_vencimento, registrar_compra
from .categorias import CATEGORIAS
from .dashboard import _normalizar
from .dados import Lancamento
from .fluxo import resumo_mes
from .valores import centavos


AJUDA = (
    "Envie: /gasto 47,80 Supermercado\n"
    "Para marcar como pago: Paguei R$ 47,80 no mercado no Pix.\n"
    "Consulte: /saldo, gastos do mês, entradas, juros ou faturas.\n"
    "Cartão: /compra 300,00; Tênis; Nubank; 3; 20/11/2026; Compras pessoais e presentes\n"
    "Use hoje no lugar da data se preferir. Para cancelar um rascunho: /cancelar."
)


class AgenteTelegram:
    def __init__(self, conta: int, bot: str, base_atual, salvar):
        self.conta = conta
        self.bot = bot
        self.base_atual = base_atual
        self.salvar = salvar
        self.rascunho = None
        self.rascunho_compra = None
        self.rascunho_acao = None
        self.pedido_acao = None
        self.anterior = None

    def receber(self, update: dict, hoje: date, interpretar=None, propor=None, conversar=None) -> tuple[int, str] | None:
        mensagem = update.get("message", {})
        chat = mensagem.get("chat", {})
        remetente = mensagem.get("from", {})
        texto = mensagem.get("text", "").strip()
        if chat.get("type") != "private" or not chat.get("id") or chat.get("id") != remetente.get("id") or not texto:
            return None
        if any(campo in mensagem for campo in ("forward_origin", "via_bot", "sender_chat")):
            return None
        if texto == "/id":
            return chat["id"], f"Seu ID do Telegram é {chat['id']}."
        if chat["id"] != self.conta or not self.conta:
            return None
        momento = mensagem.get("date")
        if momento and datetime.fromtimestamp(momento).date() != hoje:
            return chat["id"], "Esta mensagem é de outro dia. Envie o pedido novamente para confirmar a data correta."
        resposta = self._responder(texto[:350], update["update_id"], hoje, interpretar, propor, conversar)
        return (chat["id"], resposta) if resposta is not None else None

    def _responder(self, texto: str, update_id: int, hoje: date, interpretar, propor=None, conversar=None) -> str | None:
        normal = _normalizar(texto)
        if normal in {"/start", "/ajuda", "/help"}:
            return AJUDA
        if normal == "/cancelar":
            self.pedido_acao = None
            self.rascunho = None
            self.rascunho_compra = None
            self.rascunho_acao = None
            return "Rascunho cancelado."
        if normal.startswith("/confirmar"):
            if self.rascunho_acao:
                return self._confirmar_acao(normal, hoje)
            if self.rascunho_compra:
                return self._confirmar_compra(normal, hoje)
            if self.rascunho is None:
                return "Envie um gasto para gerar um rascunho."
            codigo, item = self.rascunho
            if normal != f"/confirmar {codigo}":
                return f"Para confirmar o rascunho atual, envie /confirmar {codigo}."
            base = self.base_atual()
            if any(registro.id == item.id for registro in base.lancamentos):
                self.rascunho = None
                return "Esse gasto já está registrado."
            if not self.salvar(replace(base, lancamentos=[*base.lancamentos, item])):
                return f"Falha ao salvar no Windows. O rascunho continua pendente. /confirmar {codigo}"
            self.rascunho = None
            return f"Registrado: {item.descricao} · {_brl(item.previsto_centavos)}."
        compra_cartao = normal.startswith("comprei ") and bool(
            re.search(r"\b(?:cartao|credito|parcel\w*|\d+\s*x)\b", normal)
        )
        if normal.startswith("/compra ") or compra_cartao or (normal.startswith("comprei ") and not propor):
            self.pedido_acao = None
            self.rascunho_acao = None
            return self._preparar_compra(texto, update_id, hoje)
        if normal.startswith(("/gasto ", "paguei ", "gastei ", "anote ")):
            if propor and not normal.startswith("/gasto "):
                self._solicitar_acao(texto, hoje, update_id, propor)
                return None
            self.rascunho_compra = None
            self.rascunho_acao = None
            self.pedido_acao = None
            return self._preparar(texto, normal, update_id, hoje)
        if pede_acao(texto):
            if not propor:
                return "Defina GEMINI_API_KEY no .env do Conta Certa para registrar, editar ou baixar pelo chat."
            self._solicitar_acao(texto, hoje, update_id, propor)
            return None
        if normal == "/saldo" or re.search(r"\bsaldo\b", normal) and not re.search(r"\b20\d{2}\b|\b(projet\w*|previst\w*)\b", normal):
            resumo = resumo_mes(self.base_atual(), hoje.year, hoje.month, hoje)
            if resumo.saldo_disponivel is None:
                return "O saldo disponível depende do saldo inicial e da data de referência. Confira Configurações no Windows."
            aviso = f" Há {resumo.baixas_sem_data} baixas históricas sem data efetiva e fora do saldo." if resumo.baixas_sem_data else ""
            return f"Saldo registrado até {hoje:%d/%m/%Y}: {_brl(resumo.saldo_disponivel)}.{aviso}"
        if conversar is None and muda_so_periodo(texto, self.anterior):
            return self.consultar(texto, hoje)
        if interpretar is not None:
            interpretar(texto, hoje)
            return None
        if conversar is not None:
            conversar(texto, hoje, update_id)
            return None
        return self.consultar(texto, hoje)

    def consultar(self, texto: str, hoje: date, interpretacao: str = "") -> str:
        base = self.base_atual()
        atual = Consulta(hoje.year, hoje.month)
        resposta, consulta = responder(base, texto, atual, self.anterior)
        if interpretacao and not consulta.detalhar:
            resposta_modelo, consulta_modelo = responder(base, interpretacao, atual, self.anterior, original=texto)
            if consulta_modelo.assunto and not resposta_modelo.startswith("Posso consultar"):
                resposta, consulta = resposta_modelo, consulta_modelo
        if consulta.assunto:
            self.anterior = consulta
        return resposta

    def _solicitar_acao(self, texto, hoje, codigo, propor):
        self.rascunho = self.rascunho_compra = self.rascunho_acao = None
        self.pedido_acao = codigo
        propor(texto, hoje, codigo)

    def propor(self, dados, hoje, codigo):
        if self.pedido_acao != codigo:
            return ""
        self.pedido_acao = None
        try:
            proposta = preparar(self.base_atual(), dados, hoje, f"telegram-{self.bot}-{codigo}")
        except ValueError as erro:
            return str(erro)
        self.rascunho_acao = (str(codigo), hoje, proposta)
        return f"Revise a operação\n{proposta.resumo}\n/confirmar {codigo} ou /cancelar"

    def _confirmar_acao(self, texto, hoje):
        codigo, criada, proposta = self.rascunho_acao
        if hoje != criada:
            self.rascunho_acao = None
            return "O rascunho venceu. Envie o pedido novamente."
        if texto != f"/confirmar {codigo}":
            return f"Para confirmar a operação, envie /confirmar {codigo}."
        try:
            nova = proposta.aplicar(self.base_atual())
        except ValueError as erro:
            self.rascunho_acao = None
            return str(erro)
        if not self.salvar(nova):
            return f"Falha ao salvar. Tente /confirmar {codigo} novamente."
        self.rascunho_acao = None
        resposta = {"receita": "Receita registrada", "despesa": "Despesa registrada",
                    "editar": "Alteração salva", "baixa": "Baixa registrada"}[proposta.operacao]
        return f"{resposta}.\n{proposta.resumo}"

    def _preparar_compra(self, texto, codigo, hoje):
        self.rascunho = self.rascunho_compra = None
        base = self.base_atual()
        dados = [campo.strip() for campo in texto.split(" ", 1)[1].split(";")]
        if len(dados) == 1:
            partes = re.fullmatch(
                r"comprei\s+(.+?)\s+de\s+(?:R\$\s*)?(\d[\d.,]*)\s+em\s+(\d+)\s*x\s+no\s+(.+?)"
                r"(?:\s+(hoje|\d{2}/\d{2}/\d{4}))?", texto, re.I,
            )
            if partes:
                descricao, valor, cartao, parcelas, dia = partes.groups()
                dados = [valor, descricao, cartao, parcelas, dia or "hoje", ""]
        if len(dados) not in (5, 6):
            return "Use /compra 300,00; Tênis; Nubank; 3; hoje; Compras pessoais e presentes"
        valor, descricao, nome_cartao, parcelas, dia, *categoria = dados
        classe = None
        categoria = categoria[0] if categoria else ""
        if categoria:
            opcoes = [(nome, essencial) for essencial, nomes in CATEGORIAS.items() for nome in nomes
                      if _normalizar(nome) == _normalizar(categoria)]
            if len(opcoes) != 1:
                return "Informe uma categoria de despesa sem ambiguidade, como Transporte ou Compras pessoais e presentes."
            categoria, classe = opcoes[0]
        cartao = next((item for item in base.cartoes if _normalizar(item.nome) == _normalizar(nome_cartao)), None)
        if not cartao:
            return "Informe o nome de um cartão cadastrado no Windows."
        try:
            data = hoje if _normalizar(dia) == "hoje" else datetime.strptime(dia, "%d/%m/%Y").date()
            total = centavos(valor)
            quantidade = int(parcelas)
            if not descricao or not 1 <= quantidade <= min(total, 999):
                raise ValueError
            primeira = primeiro_vencimento(cartao_na_data(base, cartao, data), data)
        except (ValueError, OverflowError):
            return "Confira a descrição, a data, o valor e a quantidade de parcelas."
        compra = dict(cartao_id=cartao.id, descricao=descricao, data_compra=data, valor_centavos=total,
                      quantidade_parcelas=quantidade, categoria=categoria, essencial=classe,
                      compra_id=f"telegram-{self.bot}-{codigo}")
        self.rascunho_compra = (str(codigo), hoje, compra)
        valor_parcela, sobra = divmod(total, quantidade)
        detalhe = (f"{quantidade}x de {_brl(valor_parcela)}" if not sobra else
                   f"{sobra}x de {_brl(valor_parcela + 1)} + {quantidade - sobra}x de {_brl(valor_parcela)}")
        return (f"Rascunho · {descricao} · {cartao.nome} · {data:%d/%m/%Y}\n"
                f"{_brl(total)} · {detalhe} · primeira em {primeira:%d/%m/%Y}\n"
                f"Categoria: {categoria or 'Sem categoria'}\n/confirmar {codigo} ou /cancelar")

    def _confirmar_compra(self, texto, hoje):
        codigo, criado, compra = self.rascunho_compra
        if criado != hoje:
            self.rascunho_compra = None
            return "O rascunho venceu. Envie a compra novamente."
        if texto != f"/confirmar {codigo}":
            return f"Para confirmar o rascunho atual, envie /confirmar {codigo}."
        base = self.base_atual()
        if any(item.id == compra["compra_id"] for item in base.compras):
            self.rascunho_compra = None
            return "Essa compra já está registrada."
        try:
            nova = registrar_compra(base, **compra)
        except (ValueError, OverflowError) as erro:
            return f"Confira a compra: {erro}"
        if not self.salvar(nova):
            return f"Falha ao salvar no Windows. Tente /confirmar {codigo} novamente."
        self.rascunho_compra = None
        return f"Compra registrada: {compra['descricao']} · {_brl(compra['valor_centavos'])}."

    def _preparar(self, texto: str, normal: str, update_id: int, hoje: date) -> str:
        self.rascunho = None
        if re.search(r"\b(cartao|parcel\w*|\d+\s*x|credito)\b", normal):
            return "Cadastre compras no cartão ou parceladas pelo formulário do Windows para escolher a fatura correta."
        if re.search(r"\b(ontem|amanha|dia\s+\d+|\d{1,2}/\d{1,2})\b", normal):
            return "Este cadastro aceita gastos de hoje. Para escolher outra data, use o Controle Financeiro no Windows."
        partes = re.fullmatch(r"(?:/gasto|paguei|gastei|anote)\s+(?:R\$\s*)?(\d[\d.,]*)\s+(.+)", texto, re.I)
        if not partes or re.search(r"\d", partes[2]):
            return "Use /gasto 47,80 Supermercado ou Paguei R$ 47,80 no mercado no Pix. Inclua um único valor."
        try:
            valor = centavos(partes[1])
        except ValueError:
            return "Informe o valor em reais, como 47,80."
        if valor <= 0:
            return "Informe um valor positivo."
        descricao = partes[2].strip()
        pago = normal.startswith(("paguei ", "gastei "))
        forma = next((forma for forma in ("Pix", "Dinheiro", "Débito") if re.search(rf"\b{_normalizar(forma)}\b", normal)), "")
        codigo = str(update_id)
        item = Lancamento(f"telegram-{self.bot}-{codigo}", "Despesa", descricao, hoje, valor,
                          valor if pago else None, "Pago" if pago else "Previsto", origem="Telegram",
                          data_baixa=hoje if pago else None, forma=forma)
        self.rascunho = (codigo, item)
        situacao = "pago hoje" if pago else "previsto para hoje"
        return f"Rascunho de {_brl(valor)} · {descricao} · {situacao} ({hoje:%d/%m/%Y}).\n/confirmar {codigo} ou /cancelar"
