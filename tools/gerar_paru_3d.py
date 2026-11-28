"""Gera os modelos GLB do Paru em coordenadas glTF (Y para cima, frente +Z)."""

import json
import math
import struct
from pathlib import Path


DESTINO = Path(__file__).resolve().parents[1] / "controle_financeiro" / "assets" / "3d"


def elipsoide(rx, ry, rz):
    vertices = []
    faces = []
    for j in range(17):
        v = math.pi * j / 16
        for i in range(24):
            u = math.tau * i / 24
            vertices.append((rx * math.sin(v) * math.cos(u), ry * math.cos(v),
                             rz * math.sin(v) * math.sin(u)))
    for j in range(16):
        for i in range(24):
            a, b = j * 24 + i, j * 24 + (i + 1) % 24
            faces.extend((a, b, a + 24, b, b + 24, a + 24))
    return vertices, faces


def perfil(aneis, lados=32):
    vertices = [(raio * math.cos(i * math.tau / lados), y,
                 raio * profundidade * math.sin(i * math.tau / lados))
                for y, raio, profundidade in aneis for i in range(lados)]
    faces = []
    for j in range(len(aneis) - 1):
        for i in range(lados):
            a, b = j * lados + i, j * lados + (i + 1) % lados
            faces.extend((a, a + lados, b, b, a + lados, b + lados))
    return vertices, faces


def aro(raio, espessura):
    vertices = []
    faces = []
    for i in range(36):
        a = math.tau * i / 36
        for j in range(8):
            b = math.tau * j / 8
            r = raio + espessura * math.cos(b)
            vertices.append((r * math.cos(a), r * math.sin(a), espessura * math.sin(b)))
    for i in range(36):
        for j in range(8):
            a, b = i * 8 + j, i * 8 + (j + 1) % 8
            c, d = (a + 8) % 288, (b + 8) % 288
            faces.extend((a, c, b, b, c, d))
    return vertices, faces


def fita(pontos, largura, fundo):
    """Extruda uma faixa com chanfro perimetral no plano XY."""
    contorno = []
    for lado in (1, -1):
        indices = range(len(pontos)) if lado == 1 else reversed(range(len(pontos)))
        for i in indices:
            anterior, seguinte = pontos[max(i - 1, 0)], pontos[min(i + 1, len(pontos) - 1)]
            dx, dy = seguinte[0] - anterior[0], seguinte[1] - anterior[1]
            fator = lado * largura / (2 * math.hypot(dx, dy))
            x, y = pontos[i]
            contorno.append((x - dy * fator, y + dx * fator))
    n = len(contorno)
    vertices = [(x * escala, y * escala, z) for z, escala in
                ((-fundo / 2, .98), (-fundo * .39, 1), (fundo * .39, 1), (fundo / 2, .98))
                for x, y in contorno]
    faces = []
    for camada in range(3):
        for i in range(n):
            a, b = camada * n + i, camada * n + (i + 1) % n
            faces.extend((a, b, a + n, b, b + n, a + n))
    for i in range(n // 2 - 1):
        j = n - 1 - i
        faces.extend((i, j, i + 1, i + 1, j, j - 1))
        a, b = 3*n + i, 3*n + j
        faces.extend((a, a + 1, b, a + 1, b - 1, b))
    return vertices, faces


class Modelo:
    def __init__(self, champanhe=False):
        casaco = "#dfc49d" if champanhe else "#28304a"
        colete = "#61728c" if champanhe else "#40404a"
        cartola = "#e3cba7" if champanhe else "#292639"
        cores = {
            "Penas": "#fff4e6", "Bico e pés": "#f4a229", "Casaco": casaco,
            "Colete": colete, "Cartola": cartola, "Aba e gravata": "#222840",
            "Camisa": "#e5d8c5", "Ouro": "#dfaa32", "Madeira": "#34282a",
            "Olhos": "#fffaf0", "Pupilas": "#251c1c", "Boca": "#682d24",
        }
        self.materiais = list(cores)
        self.gl = dict(asset={"version": "2.0", "generator": "Conta Certa"},
                       scene=0, scenes=[{"nodes": []}], nodes=[], meshes=[],
                       materials=[], accessors=[], bufferViews=[], animations=[])
        for nome, cor in cores.items():
            srgb = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in srgb]
            self.gl["materials"].append(dict(name=nome, doubleSided=True, pbrMetallicRoughness={
                "baseColorFactor": [*linear, 1], "metallicFactor": .78 if nome == "Ouro" else 0,
                "roughnessFactor": .34 if nome == "Ouro" else .72,
            }))
        self.bin = bytearray()

    def dados(self, valores, tipo, formato, limites=False):
        largura = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[tipo]
        self.bin.extend(b"\0" * (-len(self.bin) % 4))
        inicio = len(self.bin)
        self.bin.extend(struct.pack(f"<{len(valores)}{formato}", *valores))
        views = self.gl["bufferViews"]
        views.append(dict(buffer=0, byteOffset=inicio, byteLength=len(self.bin) - inicio))
        acesso = dict(bufferView=len(views) - 1, componentType=5126 if formato == "f" else 5123,
                      count=len(valores) // largura, type=tipo)
        if limites:
            acesso.update(min=[min(valores[i::largura]) for i in range(largura)],
                          max=[max(valores[i::largura]) for i in range(largura)])
        self.gl["accessors"].append(acesso)
        return len(self.gl["accessors"]) - 1

    def no(self, nome, pos=(0, 0, 0), pai=None, geometria=None, material=None, angulo=0):
        nos = self.gl["nodes"]
        indice = len(nos)
        no = dict(name=nome, translation=pos, rotation=self.rotacao(angulo))
        nos.append(no)
        filhos = self.gl["scenes"][0]["nodes"] if pai is None else nos[pai].setdefault("children", [])
        filhos.append(indice)
        if geometria:
            vertices, faces = geometria
            normais = [[0., 0., 0.] for _ in vertices]
            for j in range(0, len(faces), 3):
                a, b, c = faces[j:j + 3]
                u = [vertices[b][i] - vertices[a][i] for i in range(3)]
                v = [vertices[c][i] - vertices[a][i] for i in range(3)]
                cruz = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
                for k in (a, b, c):
                    normais[k] = [x + y for x, y in zip(normais[k], cruz)]
            unitarias = [x / (math.hypot(*n) or 1) for n in normais for x in n]
            posicoes = self.dados([x for ponto in vertices for x in ponto], "VEC3", "f", True)
            normais = self.dados(unitarias, "VEC3", "f")
            indices = self.dados(faces, "SCALAR", "H")
            no["mesh"] = len(self.gl["meshes"])
            self.gl["meshes"].append(dict(primitives=[dict(
                attributes={"POSITION": posicoes, "NORMAL": normais}, indices=indices,
                material=self.materiais.index(material))]))
        return indice

    def parte(self, nome, pai, pos, dimensoes, material, angulo=0):
        return self.no(nome, pos, pai, elipsoide(*dimensoes), material, angulo)

    @staticmethod
    def rotacao(angulo, eixo=2):
        q = [0., 0., 0., math.cos(angulo / 2)]
        q[eixo] = math.sin(angulo / 2)
        return q

    def animar(self, nome, *canais):
        animacao = dict(name=nome, channels=[], samplers=[])
        for no, caminho, tempos, valores in canais:
            entrada = self.dados(tempos, "SCALAR", "f", True)
            saida = self.dados([x for valor in valores for x in valor],
                               "VEC4" if caminho == "rotation" else "VEC3", "f")
            animacao["channels"].append(dict(sampler=len(animacao["samplers"]),
                                            target=dict(node=no, path=caminho)))
            animacao["samplers"].append(dict(input=entrada, output=saida, interpolation="LINEAR"))
        self.gl["animations"].append(animacao)

    def salvar(self, destino, nome):
        if not self.gl["animations"]:
            del self.gl["animations"]
        self.bin.extend(b"\0" * (-len(self.bin) % 4))
        self.gl["buffers"] = [{"byteLength": len(self.bin)}]
        dados = json.dumps(self.gl, ensure_ascii=False, separators=(",", ":")).encode()
        dados += b" " * (-len(dados) % 4)
        glb = struct.pack("<4sII", b"glTF", 2, 28 + len(dados) + len(self.bin))
        glb += struct.pack("<I4s", len(dados), b"JSON") + dados
        glb += struct.pack("<I4s", len(self.bin), b"BIN\0") + self.bin
        (destino / nome).write_bytes(glb)


def construir_paru(m):
    corpo = m.no("Paru")
    m.parte("Plumagem do corpo", corpo, (0, 1.21, 0), (.40, .59, .34), "Penas")
    m.parte("Casaco", corpo, (0, 1.51, -.065), (.48, .54, .32), "Casaco")
    m.parte("Colete", corpo, (0, 1.55, .23), (.31, .45, .13), "Colete")
    for lado in (-1, 1):
        m.parte("Cauda do casaco", corpo, (lado*.28, 1.04, -.09),
                (.20, .56, .28), "Casaco", lado*.15)
        m.parte("Lapela", corpo, (lado*.20, 1.75, .26), (.09, .26, .085),
                "Casaco", lado*.39)
        m.parte("Pena da cauda", corpo, (lado*.13, 1.14, -.35), (.16, .14, .28), "Penas")
        m.parte("Perna", corpo, (lado*.18, .48, 0), (.073, .34, .076), "Bico e pés")
        m.parte("Pé palmado", corpo, (lado*.19, .12, .16), (.18, .12, .26),
                "Bico e pés", lado*.13)
    m.parte("Camisa", corpo, (0, 1.88, .27), (.16, .16, .09), "Camisa")
    m.parte("Gravata", corpo, (0, 1.81, .35), (.048, .16, .029), "Aba e gravata")
    for y in (1.25, 1.40, 1.55):
        m.parte("Botão", corpo, (-.16, y, .35), (.035, .035, .017), "Ouro")
    m.no("Broche do colete", (.22, 1.66, .35), corpo,
         fita([(-.05, -.005), (-.02, -.04), (.06, .05)], .018, .014), "Ouro")
    bracos = []
    angulo_apoio = 1.28
    for lado in (-1, 1):
        angulo = -.38 if lado == -1 else angulo_apoio
        braco = m.no("Asa esquerda" if lado > 0 else "Asa direita",
                     (lado*.39, 1.77, 0), corpo, angulo=angulo)
        m.parte("Manga superior", braco, (0, -.14, 0), (.135, .23, .135), "Casaco")
        cotovelo = m.no("Cotovelo " + ("esquerdo" if lado > 0 else "direito"),
                        (0, -.34, 0), braco, angulo=-1.17 if lado > 0 else .12)
        m.parte("Antebraço", cotovelo, (0, -.07, 0), (.105, .16, .107), "Casaco")
        m.parte("Punho", cotovelo, (0, -.19, 0), (.10, .058, .099), "Camisa")
        for i in range(3):
            m.parte("Pena da asa", cotovelo, ((i-1)*.054, -.28- .02*(i == 1), .015),
                    (.045, .117, .062), "Penas", (i-1)*.14)
        bracos.append((braco, cotovelo))

    cabeca = m.no("Cabeça", (0, 1.96, 0), corpo)
    m.parte("Pescoço", cabeca, (0, .06, 0), (.18, .27, .19), "Penas")
    m.parte("Crânio", cabeca, (0, .47, 0), (.445, .46, .36), "Penas")
    for lado in (-1, 1):
        for i in range(3):
            m.parte("Mecha lateral", cabeca, (lado*(.35+i*.035), .41+i*.084, -.035),
                    (.16, .059, .12), "Penas", lado*.46)
        m.parte("Olho", cabeca, (lado*.16, .50, .291), (.133, .17, .072), "Olhos")
        m.parte("Pupila", cabeca, (lado*.16+.024, .47, .351), (.05, .086, .028), "Pupilas")
        m.parte("Brilho da pupila", cabeca, (lado*.16+.009, .50, .374), (.017, .023, .011), "Olhos")
        m.parte("Sobrancelha", cabeca, (lado*.16, .68, .27),
                (.116, .035, .041), "Pupilas", lado*-.18)
        m.no("Aro dos óculos", (lado*.151, .423, .402), cabeca, aro(.11, .012), "Ouro")
    m.parte("Ponte dos óculos", cabeca, (0, .427, .406), (.050, .012, .011), "Ouro")
    m.parte("Linha do bico", cabeca, (0, .264, .391), (.265, .031, .224), "Boca")
    m.parte("Bico superior", cabeca, (0, .307, .396), (.275, .068, .23), "Bico e pés")
    bico_pos = (0, .24, .255)
    bico = m.no("Mandíbula", bico_pos, cabeca)
    m.parte("Bico inferior", bico, (0, 0, .143), (.245, .042, .204), "Bico e pés")
    m.no("Aba da cartola", (0, .81, -.022), cabeca,
         perfil([(0, 0, .79), (0, .50, .79), (.055, .50, .79), (.068, 0, .79)]), "Aba e gravata", .08)
    m.no("Copa alargada", (0, .85, -.022), cabeca,
         perfil([(0, 0, .82), (0, .326, .82), (.18, .34, .82), (.41, .445, .82),
                 (.43, .432, .82), (.43, 0, .82)]), "Cartola", .08)
    m.no("Faixa dourada", (0, .85, -.022), cabeca,
         perfil([(.025, .331, .82), (.114, .344, .82)]), "Ouro", .08)
    m.no("Broche da cartola", (.18, .959, .25), cabeca,
         fita([(-.07, 0), (-.019, -.049), (.078, .068)], .025, .025), "Ouro", .15)

    m.animar("repouso", (cabeca, "rotation", [0, 1.9, 3.8],
                          [m.rotacao(a) for a in (0, .035, 0)]))
    m.animar("digitando", (cabeca, "rotation", [0, .26, .95],
                           [m.rotacao(a, 0) for a in (0, .14, .11)]))
    m.animar("ouvindo", (cabeca, "rotation", [0, .35, 1],
                         [m.rotacao(a) for a in (0, -.15, -.12)]))
    m.animar("escrevendo", (cabeca, "rotation", [0, .8, 1.6],
                            [m.rotacao(a, 1) for a in (0, .23, 0)]))
    m.animar("falando", (bico, "rotation", [0, .14, .22, .34, .48],
                         [m.rotacao(a, 0) for a in (0, .28, .07, .20, 0)]))
    m.animar("saudacao", (cabeca, "rotation", [0, .26, .55, .9],
                          [m.rotacao(a, 0) for a in (0, .10, -.035, 0)]))
    ombro, cotovelo = bracos[1]
    tempos = [0, .22, .40, .86, 1.10, 1.44]
    m.animar("interagir", (ombro, "rotation", tempos,
                            [m.rotacao(a) for a in (angulo_apoio, 1.73, 1.52, 1.79, 1.46, angulo_apoio)]),
             (cotovelo, "rotation", tempos,
              [m.rotacao(a) for a in (-1.17, -.40, -.65, -.30, -.72, -1.17)]))


def construir_cifrao(m):
    raiz = m.no("Cifrão")
    # O eixo de giro fica no centro da base do objeto.
    pontos = [(.58, .68), (.38, .84), (.12, .91), (-.19, .90), (-.43, .80),
              (-.57, .61), (-.54, .39), (-.36, .24), (-.10, .13), (.23, .02),
              (.47, -.12), (.57, -.34), (.51, -.58), (.33, -.77), (.07, -.86),
              (-.23, -.84), (-.46, -.72), (-.60, -.56)]
    m.no("Curva em S", (0, 1.17, 0), raiz, fita(pontos, .33, .26), "Ouro")
    m.no("Barra vertical", (0, 1.17, 0), raiz,
         fita([(0, -1.17), (0, 1.17)], .22, .255), "Ouro")
    m.animar("girar", (raiz, "rotation", [0, .23, .47, .69, .91, 1.18],
                       [m.rotacao(a, 1) for a in (0, 0, 1.57, 3.14, 4.71, math.tau)]))
    m.animar("erguer", (raiz, "translation", [0, .42, .8, 1.35],
                        [(0, y, 0) for y in (0, .32, .32, 0)]))


def construir_bengala(m):
    raiz = m.no("Bengala")
    m.no("Haste", (0, 0, 0), raiz,
         perfil([(0, 0, 1), (0, .026, 1), (1.06, .033, 1), (1.06, 0, 1)]), "Madeira")
    m.no("Ponteira", (0, 0, 0), raiz,
         perfil([(0, 0, 1), (0, .031, 1), (.086, .031, 1)]), "Ouro")
    m.no("Cabo em check", (0, 1.08, 0), raiz,
         fita([(-.10, .104), (0, 0), (.23, .225)], .072, .086), "Ouro")


def main(destino=DESTINO):
    destino.mkdir(parents=True, exist_ok=True)
    for nome, construir, champanhe in (
        ("paru-claro.glb", construir_paru, False),
        ("paru-escuro.glb", construir_paru, True),
        ("cifrao.glb", construir_cifrao, False),
        ("bengala.glb", construir_bengala, False),
    ):
        modelo = Modelo(champanhe)
        construir(modelo)
        modelo.salvar(destino, nome)


if __name__ == "__main__":
    main()
