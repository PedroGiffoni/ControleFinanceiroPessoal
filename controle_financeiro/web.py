"""Interface HTTP de uso pessoal para a base operacional do Conta Certa."""

import os
import re
from calendar import monthrange
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock
from time import monotonic, time
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, send_file

from .cartoes import compras_e_parcelas, faturas, ratear_principal, registrar_compra, registrar_pagamento, salvar_cartao
from .dados import Abertura, Repositorio
from .fluxo import adicionar_lancamento, lancamentos_mes, registrar_baixa, resumo_mes

PUBLICO = Path(__file__).resolve().parents[1] / "web" / "public"


def _texto(dados, campo, *, obrigatorio=True, limite=200):
    valor = dados.get(campo, "")
    if not isinstance(valor, str) or len(valor) > limite or (obrigatorio and not valor.strip()):
        raise ValueError(f"Preencha o campo {campo} corretamente.")
    return valor.strip()


def _numero(dados, campo, minimo=1, maximo=99_999_999_999, *, padrao=None):
    valor = dados.get(campo, padrao)
    if type(valor) is not int or not minimo <= valor <= maximo:
        raise ValueError(f"Informe um valor válido para {campo}.")
    return valor


def _data(dados, campo):
    valor = _texto(dados, campo, limite=10)
    try:
        resultado = date.fromisoformat(valor)
        if resultado.isoformat() == valor and 1900 <= resultado.year <= 9998:
            return resultado
    except ValueError:
        pass
    raise ValueError(f"Informe uma data válida para {campo}.")


def _essencial(dados):
    valor = dados.get("essencial")
    if valor is not None and type(valor) is not bool:
        raise ValueError("Classifique a despesa como essencial ou não essencial.")
    return valor


def _lancamento(item):
    return {
        "id": item.id, "tipo": item.tipo, "descricao": item.descricao, "categoria": item.categoria,
        "data": item.data.isoformat(), "status": item.status, "previsto": item.previsto_liquido_centavos,
        "realizado": item.realizado_centavos,
        "pode_baixar": not (item.cartao_id or item.data_baixa or item.cancelado)
        and (not item.renegociado_centavos
             or (item.realizado_centavos is None and (item.previsto_liquido_centavos or 0) > 0)),
    }


def _fatura(item, compras):
    pagos = ratear_principal(item)
    coberturas = item.coberturas
    parcelas = [{
        "id": p.id, "descricao": compras[p.compra_id].descricao, "numero": p.numero,
        "quantidade": compras[p.compra_id].quantidade_parcelas, "valor": p.valor_centavos,
        "pago": pagos[p.id], "saldo": p.valor_centavos - pagos[p.id] - coberturas.get(p.id, 0),
    } for p in item.parcelas]
    return {
        "cartao_id": item.cartao_id, "vencimento": item.vencimento.isoformat(), "status": item.status,
        "total": item.total_centavos, "pago": item.principal_pago_centavos, "saldo": item.saldo_centavos,
        "parcelas": parcelas,
        "pagamentos": [{
            "data": p.data_pagamento.isoformat(), "total": p.total_centavos, "principal": p.principal_centavos,
            "parcela_id": p.parcela_id,
        } for p in sorted(item.pagamentos, key=lambda p: p.data_pagamento, reverse=True)],
    }


def criar_app(caminho=None, chave=None):
    chave = chave if chave is not None else os.environ.get("CONTA_CERTA_CHAVE", "")
    if not 32 <= len(chave) <= 512 or not chave.isascii() or not chave.isprintable() or any(c.isspace() for c in chave):
        raise RuntimeError("Configure CONTA_CERTA_CHAVE com um segredo aleatório de 32 a 512 caracteres ASCII.")

    repositorio = Repositorio(Path(caminho or os.environ.get("CONTA_CERTA_BASE", "dados/conta-certa-web.xlsx")))
    url_banco = os.environ.get("CONTA_CERTA_DATABASE_URL") if caminho is None else None
    if caminho is None and os.environ.get("RENDER") == "true" and not url_banco:
        raise RuntimeError("Configure CONTA_CERTA_DATABASE_URL antes de iniciar o Conta Certa no Render.")

    @contextmanager
    def abrir_local():
        with repositorio.bloqueio():
            yield repositorio

    if url_banco:
        from .base_postgres import abrir_postgres

        abrir_base = abrir_postgres(url_banco)
    else:
        abrir_base = abrir_local
    app = Flask(__name__, static_folder=str(PUBLICO), static_url_path="")
    app.config["MAX_CONTENT_LENGTH"] = 16_384
    trava = Lock()
    fuso = ZoneInfo("America/Sao_Paulo")
    usuario = os.environ.get("CONTA_CERTA_USUARIO", "admin")
    cookie = "conta_certa_sessao"
    seguro = os.environ.get("RENDER") == "true"
    duracao = 8 * 60 * 60
    sessoes = {}
    trava_sessoes = Lock()
    senha_teste = os.environ.get("CONTA_CERTA_SENHA_TESTE", "")
    teste_ate = int(os.environ.get("CONTA_CERTA_TESTE_ATE", "0"))
    tentativas_teste = []

    @app.before_request
    def autenticar():
        if not request.path.startswith("/api/"):
            return
        if request.method == "POST" and not request.is_json:
            return jsonify(erro="Envie os dados em JSON."), 415
        if request.path in {"/api/login", "/api/logout"}:
            return
        token = request.cookies.get(cookie, "")
        with trava_sessoes:
            expira = sessoes.get(token, 0)
            if expira <= monotonic():
                sessoes.pop(token, None)
                return jsonify(erro="Entre na sua conta para continuar."), 401

    @app.post("/api/login")
    def login():
        dados = request.get_json(silent=True)
        if not isinstance(dados, dict):
            return jsonify(erro="Informe o usuário e a senha."), 400
        nome = dados.get("usuario")
        senha = dados.get("senha")
        if not isinstance(nome, str) or not isinstance(senha, str):
            return jsonify(erro="Informe o usuário e a senha."), 400
        nome_valido = compare_digest(nome.encode(), usuario.encode())
        senha_valida = compare_digest(senha.encode(), chave.encode())
        validade = duracao
        agora = monotonic()
        restante = int(teste_ate - time())
        if nome_valido and not senha_valida and usuario == "admin" and senha_teste and restante > 0:
            with trava_sessoes:
                tentativas_teste[:] = [instante for instante in tentativas_teste if agora - instante < 60]
                if len(tentativas_teste) < 10:
                    senha_valida = compare_digest(senha.encode(), senha_teste.encode())
                    tentativas_teste.append(agora)
                    validade = min(restante, duracao)
        if not (nome_valido and senha_valida):
            return jsonify(erro="Usuário ou senha inválidos."), 401
        token = token_urlsafe(32)
        with trava_sessoes:
            for anterior in tuple(sessoes):
                if sessoes[anterior] <= agora:
                    del sessoes[anterior]
            sessoes.pop(request.cookies.get(cookie, ""), None)
            sessoes[token] = agora + validade
        resposta = jsonify(ok=True)
        resposta.set_cookie(cookie, token, max_age=validade, httponly=True, secure=seguro or request.is_secure,
                            samesite="Strict")
        return resposta

    @app.post("/api/logout")
    def logout():
        with trava_sessoes:
            sessoes.pop(request.cookies.get(cookie, ""), None)
        resposta = jsonify(ok=True)
        resposta.delete_cookie(cookie, httponly=True, secure=seguro or request.is_secure, samesite="Strict")
        return resposta

    @app.after_request
    def proteger_resposta(resposta):
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["Referrer-Policy"] = "no-referrer"
        resposta.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        if request.path.startswith("/api/"):
            resposta.headers["Cache-Control"] = "private, no-store"
        return resposta

    @app.errorhandler(ValueError)
    def valor_invalido(erro):
        return jsonify(erro=str(erro)), 400

    @app.errorhandler(OSError)
    def base_indisponivel(erro):
        app.logger.error("Falha de acesso à base operacional", exc_info=erro)
        return jsonify(erro="A base está indisponível. Tente novamente."), 503

    @app.get("/")
    @app.get("/login")
    @app.get("/conta")
    def inicio():
        return app.send_static_file("index.html")

    @app.get("/healthz")
    def saude():
        return jsonify(status="ok")

    @app.get("/api/mes")
    def consultar_mes():
        hoje = datetime.now(fuso).date()
        mes = _data({"competência": request.args.get("mes", hoje.strftime("%Y-%m")) + "-01"}, "competência")
        fim = mes.replace(day=monthrange(mes.year, mes.month)[1])
        with trava, abrir_base() as banco:
            base = banco.carregar()
        compras, _ = compras_e_parcelas(base, fim)
        return jsonify(
            mes=mes.strftime("%Y-%m"), hoje=hoje.isoformat(),
            resumo=asdict(resumo_mes(base, mes.year, mes.month, hoje)),
            abertura={"data": base.abertura.data.isoformat(), "valor": base.abertura.saldo_centavos}
            if base.abertura else None,
            lancamentos=[_lancamento(item) for item in lancamentos_mes(base, mes.year, mes.month, hoje)],
            cartoes=[{"id": c.id, "nome": c.nome} for c in base.cartoes],
            faturas=[_fatura(item, compras) for item in faturas(base, horizonte=fim) if mes <= item.vencimento <= fim],
        )

    @app.post("/api/<operacao>")
    def gravar(operacao):
        colecoes = {
            "lancamentos": "lancamentos", "cartoes": "cartoes", "compras": "compras",
            "pagamentos": "pagamentos_fatura",
        }
        if operacao not in colecoes and operacao not in {"baixas", "abertura"}:
            return jsonify(erro="Operação desconhecida."), 404
        dados = request.get_json(silent=True)
        if not isinstance(dados, dict):
            raise ValueError("Envie os dados do formulário em JSON.")
        identificador = _texto(dados, "envio", limite=36)
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", identificador):
            raise ValueError("Identificador de envio inválido.")
        identificador = f"web-{operacao}-{identificador}"
        colecao = colecoes.get(operacao)

        with trava, abrir_base() as banco:
            base = banco.carregar()
            if colecao and any(item.id == identificador for item in getattr(base, colecao)):
                return jsonify(salvo=True)
            if operacao == "lancamentos":
                adicionar_lancamento(
                    base, tipo=_texto(dados, "tipo"), descricao=_texto(dados, "descrição"),
                    data=_data(dados, "vencimento"), valor_centavos=_numero(dados, "valor"),
                    categoria=_texto(dados, "categoria", obrigatorio=False), essencial=_essencial(dados),
                )
            elif operacao == "cartoes":
                base = salvar_cartao(base, _texto(dados, "nome"), _numero(dados, "fechamento", 1, 31),
                                     _numero(dados, "vencimento", 1, 31))
            elif operacao == "compras":
                base = registrar_compra(
                    base, cartao_id=_texto(dados, "cartão"), descricao=_texto(dados, "descrição"),
                    data_compra=_data(dados, "data da compra"), valor_centavos=_numero(dados, "valor"),
                    quantidade_parcelas=_numero(dados, "parcelas", 1, 120), compra_id=identificador,
                    categoria=_texto(dados, "categoria", obrigatorio=False),
                )
            elif operacao == "pagamentos":
                base = registrar_pagamento(
                    base, cartao_id=_texto(dados, "cartão"), vencimento=_data(dados, "vencimento"),
                    parcela_id=_texto(dados, "parcela", obrigatorio=False),
                    data_pagamento=_data(dados, "data efetiva"), principal_centavos=_numero(dados, "valor"),
                    juros_centavos=_numero(dados, "juros", 0, padrao=0),
                    multa_centavos=_numero(dados, "multa", 0, padrao=0),
                    desconto_centavos=_numero(dados, "desconto", 0, padrao=0),
                    motivo=_texto(dados, "motivo", obrigatorio=False),
                )
            elif operacao == "baixas":
                registrar_baixa(
                    base, _texto(dados, "lançamento"), _data(dados, "data efetiva"), _numero(dados, "valor", 0),
                    _texto(dados, "motivo", obrigatorio=False), _numero(dados, "juros", 0, padrao=0),
                )
            else:
                base = replace(base, abertura=Abertura(
                    _data(dados, "data de referência"), _numero(dados, "valor", -99_999_999_999),
                ))
            if operacao in {"lancamentos", "cartoes", "pagamentos"}:
                registros = getattr(base, colecao)
                registros[-1] = replace(registros[-1], id=identificador)
            banco.salvar(base)
        return jsonify(salvo=True), 201

    @app.get("/api/backup")
    def baixar_base():
        with trava, abrir_base() as banco:
            if not banco.caminho.is_file():
                return jsonify(erro="Ainda não há uma base gravada."), 404
            arquivo = BytesIO(banco.caminho.read_bytes())
        return send_file(
            arquivo, as_attachment=True, download_name="Conta Certa.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    return app
