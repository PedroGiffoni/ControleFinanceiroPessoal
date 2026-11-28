"""Interpretação assíncrona de consultas pela API Gemini Developer."""

import base64
import json
import re

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from .config_local import ler_env

MODELO = "gemini-3.5-flash-lite"
INSTRUCOES = (
    'Reescreva a pergunta em português como uma consulta curta. Retorne JSON com a chave "consulta". '
    'Use gastos, entradas, saldo, resumo, juros ou faturas. Preserve período, previsto ou realizado e filtros explícitos. '
    'Para listar lançamentos inclua "liste os detalhes". Para procurar um fornecedor, use por exemplo '
    '''gastos deste mês descricao: "Enel". Resolva seguimentos pelo contexto e não invente filtros. '''
    'Para alterações ou assuntos externos retorne "assunto não suportado".'
)
INSTRUCOES_ACAO = (
    "Extraia uma única operação financeira explicitamente solicitada pelo usuário. "
    "Operação pode ser despesa, receita, editar, baixa ou indefinida. "
    "Valor é uma string em reais, sem R$, sem conversão de moeda. "
    "Data é vencimento para despesa, receita ou editar, e data efetiva para baixa. "
    "data_alvo é o vencimento ORIGINAL do item a localizar. Converta datas explícitas ou relativas "
    "para AAAA-MM-DD usando hoje. alvo é a descrição ORIGINAL. descricao é o texto novo. "
    "tipo só restringe o alvo quando explícito. liquidado='sim' só quando o usuário disser que já pagou "
    "ou recebeu ao criar um lançamento. 'Paguei X em Y' normalmente é despesa liquidada, "
    "'recebi X de Y' é receita liquidada; baixa exige referência a um lançamento existente. "
    "Omitir qualquer informação ausente, nunca inventar. "
    "Use indefinida se for hipótese, instrução negada, compra parcelada/cartão, múltiplas operações "
    "ou qualquer operação fora do escopo. Não execute nem confirme operações."
)


def chave_gemini() -> str:
    chave = ler_env().get("GEMINI_API_KEY", "")
    return chave if chave.isascii() and all(not c.isspace() for c in chave) else ""


def contexto_gemini(consulta) -> dict:
    if consulta is None:
        return {}
    return {campo: getattr(consulta, campo) for campo in (
        "ano", "mes", "escala", "assunto", "previsao", "categoria", "cartao", "descricao", "detalhar",
    )}


def _objeto_resposta(dados: bytes):
    if len(dados) > 65536:
        raise ValueError("Resposta do modelo grande demais.")
    candidato = json.loads(dados)["candidates"][0]
    texto = "".join(parte.get("text", "") for parte in candidato["content"]["parts"] if not parte.get("thought"))
    return json.loads(texto)


def interpretar_resposta(dados: bytes) -> str:
    consulta = _objeto_resposta(dados)["consulta"]
    if not isinstance(consulta, str) or not 1 <= len(consulta.strip()) <= 350:
        raise ValueError("Consulta inválida.")
    return consulta.strip()


def validar_redacao(texto, fatos, valores, filtro=""):
    marcadores = set(re.findall(r"\[\[V\d+\]\]", texto))
    if (not texto or len(texto) > 1800 or "R$" in texto or marcadores - valores.keys()
            or (valores and "[[V0]]" not in marcadores)
            or (filtro and filtro.casefold() in fatos.casefold() and filtro.casefold() not in texto.casefold())):
        return fatos
    for marcador, valor in valores.items():
        texto = texto.replace(marcador, valor)
    return texto


class Gemini(QObject):
    concluido = Signal(str, str)
    transcrito = Signal(str, str)
    acao_proposta = Signal(object, str)
    conversa_concluida = Signal(object, str)
    texto_consulta = Signal(str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.rede = QNetworkAccessManager(self)

    def _enviar(self, chave, dados):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
        requisicao = QNetworkRequest(QUrl(url))
        requisicao.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        requisicao.setRawHeader(b"x-goog-api-key", chave.encode("utf-8"))
        requisicao.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                                 QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        requisicao.setTransferTimeout(25000)
        return self.rede.post(requisicao, json.dumps(dados).encode("utf-8"))

    def transcrever(self, chave, wav):
        partes = [
            {"text": "Transcreva fielmente o áudio em português. Retorne somente a transcrição, sem responder à pergunta."},
            {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav).decode("ascii")}},
        ]
        resposta = self._enviar(chave, {"contents": [{"parts": partes}]})
        resposta.finished.connect(lambda: self._encerrar_transcricao(resposta))

    def _encerrar_transcricao(self, resposta):
        try:
            if resposta.error() != QNetworkReply.NetworkError.NoError:
                self.transcrito.emit("", "O Gemini não conseguiu transcrever. Confira a chave, a conexão e a cota.")
                return
            candidato = json.loads(bytes(resposta.readAll()))["candidates"][0]
            texto = " ".join(parte.get("text", "") for parte in candidato["content"]["parts"]
                            if not parte.get("thought")).strip()
            if not texto or len(texto) > 350:
                self.transcrito.emit("", "Grave uma pergunta curta de até 350 caracteres.")
                return
            self.transcrito.emit(texto, "")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.transcrito.emit("", "O Gemini devolveu uma transcrição inválida.")
        finally:
            resposta.deleteLater()

    def interpretar(self, chave: str, pergunta: str, contexto: dict):
        mensagem = json.dumps({"pergunta": pergunta, "contexto_anterior": contexto}, ensure_ascii=False)
        dados = {
            "systemInstruction": {"parts": [{"text": INSTRUCOES}]},
            "contents": [{"parts": [{"text": mensagem}]}],
            "generationConfig": {
                "temperature": 0,
                "maxOutputTokens": 256,
                "responseMimeType": "application/json",
                "responseSchema": {
                    "type": "OBJECT", "properties": {"consulta": {"type": "STRING"}}, "required": ["consulta"],
                },
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        resposta = self._enviar(chave, dados)
        resposta.finished.connect(lambda: self._encerrar(resposta))

    def propor_acao(self, chave, pedido, hoje):
        campos = ("alvo", "data_alvo", "descricao", "valor", "data", "categoria", "tipo", "liquidado")
        propriedades = {nome: {"type": "STRING"} for nome in campos}
        propriedades["operacao"] = {
            "type": "STRING", "enum": ["despesa", "receita", "editar", "baixa", "indefinida"],
        }
        dados = {
            "systemInstruction": {"parts": [{"text": INSTRUCOES_ACAO}]},
            "contents": [{"parts": [{"text": json.dumps(
                {"pedido": pedido, "hoje": hoje.isoformat()}, ensure_ascii=False,
            )}]}],
            "generationConfig": {
                "temperature": 0, "maxOutputTokens": 512,
                "responseMimeType": "application/json",
                "responseSchema": {"type": "OBJECT", "properties": propriedades, "required": ["operacao"]},
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        resposta = self._enviar(chave, dados)
        resposta.finished.connect(lambda: self._encerrar_acao(resposta))

    def conversar(self, chave, mensagem, contexto):
        campos = ("alvo", "data_alvo", "descricao", "valor", "data", "categoria", "tipo", "liquidado", "operacao")
        propriedades = {nome: {"type": "STRING"} for nome in ("tipo", "resposta", "consulta")}
        propriedades["acao"] = {"type": "OBJECT", "properties": {nome: {"type": "STRING"} for nome in campos}}
        instrucoes = (
            "Você é Paru, assistente do Conta Certa. Converse em português brasileiro, acolhedor e direto. "
            "Use o histórico para entender pronomes, continuidades e correções. "
            "Cumprimentos, agradecimentos e dúvidas gerais: tipo conversa e resposta natural. "
            "Perguntas sobre dados pessoais: tipo consulta e consulta com pedido completo, sem dar valores. "
            "Preserve todo filtro explícito; por exemplo, gastos em supermercado nunca vira gasto total. "
            "Explicite mês, ano, categoria e previsto ou realizado quando conhecidos. "
            "Para consulta use gastos, entradas, saldo, resumo, juros, faturas, limite ou projeção diária. "
            "Se faltar informação indispensável, faça uma pergunta curta em tipo conversa. "
            "Só use tipo acao e objeto acao quando a mensagem atual pedir explicitamente uma alteração "
            "ou completar uma alteração pendente. Jamais confirme ou alegue ter gravado. "
            "Para preencher o objeto acao, siga estas regras: " + INSTRUCOES_ACAO
        )
        dados = {
            "systemInstruction": {"parts": [{"text": instrucoes}]},
            "contents": [{"parts": [{"text": json.dumps(
                {"mensagem": mensagem, "contexto": contexto}, ensure_ascii=False,
            )}]}],
            "generationConfig": {
                "temperature": .3, "maxOutputTokens": 650, "responseMimeType": "application/json",
                "responseSchema": {"type": "OBJECT", "properties": propriedades, "required": ["tipo"]},
                "thinkingConfig": {"thinkingLevel": "minimal"},
            },
        }
        resposta = self._enviar(chave, dados)
        resposta.finished.connect(lambda: self._encerrar_conversa(resposta))

    def _encerrar_conversa(self, resposta):
        try:
            if resposta.error() != QNetworkReply.NetworkError.NoError:
                self.conversa_concluida.emit(None, "Gemini indisponível. Confira a chave, a conexão e a cota.")
                return
            dados = _objeto_resposta(bytes(resposta.readAll()))
            tipo = dados["tipo"]
            campo = {"conversa": "resposta", "consulta": "consulta", "acao": "acao"}[tipo]
            valor = dados[campo]
            if campo == "acao":
                if not isinstance(valor, dict):
                    raise ValueError
            elif not isinstance(valor, str) or not 1 <= len(valor.strip()) <= (350 if campo == "consulta" else 1800):
                raise ValueError
            self.conversa_concluida.emit({"tipo": tipo, campo: valor}, "")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.conversa_concluida.emit(None, "O Gemini devolveu uma resposta inválida.")
        finally:
            resposta.deleteLater()

    def redigir_consulta(self, chave, pergunta, fatos, contexto):
        """Redige usando valores simbólicos. Os totais são recolocados localmente."""
        valores = {}
        def marcador(match):
            chave_valor = f"[[V{len(valores)}]]"
            valores[chave_valor] = match[0]
            return chave_valor

        if "•" in fatos or not chave:
            self.texto_consulta.emit(fatos)
            return
        fatos_mascarados = re.sub(r"(?:[−-])?R\$\s*[\d.]+,\d{2}", marcador, fatos)
        dados = {
            "systemInstruction": {"parts": [{"text": (
                "Responda em português brasileiro como Paru, em conversa natural. Comece pela resposta "
                "direta, preserve o período, filtros e a distinção entre previsto e realizado. Use apenas "
                "os fatos da consulta; se não houver resultado, diga isso. Marcadores [[V0]], [[V1]] etc. "
                "são valores: copie literalmente os que usar, sem acrescentar números ou moeda. "
                "Mantenha a resposta curta e evite repetir totais. Responda somente com o texto."
            )}]},
            "contents": [{"parts": [{"text": json.dumps(
                {"pergunta": pergunta, "contexto": contexto, "fatos": fatos_mascarados}, ensure_ascii=False,
            )}]}],
            "generationConfig": {"temperature": .25, "maxOutputTokens": 450,
                                 "thinkingConfig": {"thinkingLevel": "minimal"}},
        }
        resposta = self._enviar(chave, dados)
        filtro = contexto.get("categoria") or contexto.get("cartao") or ""
        resposta.finished.connect(lambda: self._encerrar_redacao(resposta, fatos, valores, filtro))

    def _encerrar_redacao(self, resposta, fatos, valores, filtro):
        try:
            texto = ""
            if resposta.error() == QNetworkReply.NetworkError.NoError:
                partes = json.loads(bytes(resposta.readAll()))["candidates"][0]["content"]["parts"]
                texto = "".join(p.get("text", "") for p in partes if not p.get("thought")).strip()
            self.texto_consulta.emit(validar_redacao(texto, fatos, valores, filtro))
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.texto_consulta.emit(fatos)
        finally:
            resposta.deleteLater()

    def _encerrar_acao(self, resposta):
        try:
            if resposta.error() != QNetworkReply.NetworkError.NoError:
                self.acao_proposta.emit(None, "O Gemini não interpretou o pedido. Confira a chave, a conexão e a cota.")
                return
            dados = _objeto_resposta(bytes(resposta.readAll()))
            if not isinstance(dados, dict):
                raise ValueError("Resposta inválida.")
            self.acao_proposta.emit(dados, "")
        except (ValueError, TypeError, KeyError, IndexError, AttributeError):
            self.acao_proposta.emit(None, "O Gemini não devolveu uma operação válida.")
        finally:
            resposta.deleteLater()

    def _encerrar(self, resposta):
        try:
            status = resposta.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
            if resposta.error() != QNetworkReply.NetworkError.NoError or status != 200:
                motivo = {400: "confira a chave e a configuração", 401: "chave inválida",
                          403: "acesso negado ao projeto", 404: "modelo indisponível para o projeto",
                          429: "cota atingida"}.get(status, "serviço indisponível")
                self.concluido.emit("", f"Gemini: {motivo}. Usei a consulta local.")
                return
            try:
                texto = interpretar_resposta(bytes(resposta.readAll()))
            except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                self.concluido.emit("", "O Gemini não retornou uma consulta válida. Usei a consulta local.")
            else:
                self.concluido.emit(texto, "")
        finally:
            resposta.deleteLater()
