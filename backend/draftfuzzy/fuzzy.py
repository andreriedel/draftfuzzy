# Motor de inferência fuzzy Mamdani (NumPy, vetorizado), com operadores configuráveis.

from dataclasses import dataclass, field

import numpy as np


# --- Funções de pertinência ---

def triangular(x, a, b, c):
    x = np.asarray(x, dtype=float)
    subida = (x - a) / (b - a) if b > a else (x >= b).astype(float)
    descida = (c - x) / (c - b) if c > b else (x <= b).astype(float)
    return np.clip(np.minimum(subida, descida), 0.0, 1.0)


def trapezoidal(x, a, b, c, d):
    x = np.asarray(x, dtype=float)
    subida = (x - a) / (b - a) if b > a else (x >= b).astype(float)
    descida = (d - x) / (d - c) if d > c else (x <= c).astype(float)
    return np.clip(np.minimum(np.minimum(subida, 1.0), descida), 0.0, 1.0)


def gaussiana(x, c, sigma):
    x = np.asarray(x, dtype=float)
    return np.exp(-((x - c) ** 2) / (2.0 * sigma ** 2))


_FUNCOES = {"tri": triangular, "trap": trapezoidal, "gauss": gaussiana}


@dataclass
class Termo:
    nome: str
    tipo: str          # "tri", "trap" ou "gauss"
    parametros: tuple

    def pertinencia(self, x):
        return _FUNCOES[self.tipo](x, *self.parametros)


@dataclass
class Variavel:
    nome: str
    minimo: float
    maximo: float
    termos: list
    rotulo: str = ""

    def termo(self, nome):
        for t in self.termos:
            if t.nome == nome:
                return t
        raise KeyError(f"Termo '{nome}' inexistente na variável '{self.nome}'")

    def fuzzificar(self, x):
        # Graus de pertinência de x (escalar ou vetor) em cada termo.
        x = np.clip(np.asarray(x, dtype=float), self.minimo, self.maximo)
        return {t.nome: t.pertinencia(x) for t in self.termos}


@dataclass
class Regra:
    antecedentes: list   # [(variavel, termo), ...] ligados por E
    consequente: str     # termo da variável de saída
    peso: float = 1.0

    def texto(self, saida):
        se = " E ".join(f"{v} é {t}" for v, t in self.antecedentes)
        return f"SE {se} ENTÃO {saida} é {self.consequente}"


@dataclass
class SistemaMamdani:
    nome: str
    entradas: list
    saida: Variavel
    regras: list
    resolucao: int = 201
    conectivo_e: str = "min"
    implicacao: str = "min"
    agregacao: str = "max"
    _universo: np.ndarray = field(init=False, repr=False)
    _mu_saida: dict = field(init=False, repr=False)

    def __post_init__(self):
        for valor, opcoes in ((self.conectivo_e, ("min", "produto")), (self.implicacao, ("min", "produto")),
                              (self.agregacao, ("max", "soma"))):
            if valor not in opcoes:
                raise ValueError(f"Operador '{valor}' inválido; opções: {opcoes}")
        nomes = {v.nome for v in self.entradas}
        for r in self.regras:
            for v, t in r.antecedentes:
                if v not in nomes:
                    raise ValueError(f"Regra usa variável desconhecida: {v}")
                self._entrada(v).termo(t)
            self.saida.termo(r.consequente)
        self._universo = np.linspace(self.saida.minimo, self.saida.maximo, self.resolucao)
        self._mu_saida = {t.nome: t.pertinencia(self._universo) for t in self.saida.termos}

    def _entrada(self, nome):
        return next(v for v in self.entradas if v.nome == nome)

    @property
    def universo(self):
        return self._universo

    def ativacoes(self, valores):
        # Grau de ativação de cada regra: matriz (n_amostras, n_regras).
        graus = {v.nome: v.fuzzificar(valores[v.nome]) for v in self.entradas}
        n = np.atleast_1d(np.asarray(valores[self.entradas[0].nome], dtype=float)).shape[0]
        e = np.minimum if self.conectivo_e == "min" else np.multiply
        alfa = np.ones((n, len(self.regras)))
        for j, regra in enumerate(self.regras):
            for v, t in regra.antecedentes:
                alfa[:, j] = e(alfa[:, j], np.atleast_1d(graus[v][t]))
            alfa[:, j] *= regra.peso
        return alfa

    def agregar(self, alfa):
        # Conjunto de saída agregado: matriz (n_amostras, resolucao).
        implica = np.minimum if self.implicacao == "min" else np.multiply
        agrega = np.maximum if self.agregacao == "max" else np.add
        agregado = np.zeros((alfa.shape[0], self.resolucao))
        for j, regra in enumerate(self.regras):
            limitado = implica(alfa[:, j:j + 1], self._mu_saida[regra.consequente][None, :])
            agregado = agrega(agregado, limitado)
        return agregado

    def defuzzificar(self, agregado):
        # Centroide pela regra do trapézio (meio do universo se o conjunto for vazio).
        pesos = np.ones(self.resolucao)
        pesos[[0, -1]] = 0.5
        area = agregado @ pesos
        momento = agregado @ (pesos * self._universo)
        meio = (self.saida.minimo + self.saida.maximo) / 2.0
        return np.where(area > 1e-12, momento / np.maximum(area, 1e-12), meio)

    def inferir(self, valores):
        # Valor nítido de saída para cada amostra (vetor).
        return self.defuzzificar(self.agregar(self.ativacoes(valores)))

    def explicar(self, valores):
        # Detalhamento da inferência de uma única amostra (para a interface).
        unico = {k: np.atleast_1d(np.asarray(v, dtype=float))[:1] for k, v in valores.items()}
        alfa = self.ativacoes(unico)
        agregado = self.agregar(alfa)
        return {
            "sistema": self.nome,
            "entradas": {
                v.nome: {"valor": float(unico[v.nome][0]),
                         "pertinencias": {t: float(g[0]) for t, g in v.fuzzificar(unico[v.nome]).items()}}
                for v in self.entradas
            },
            "regras_ativadas": sorted(
                [{"regra": r.texto(self.saida.nome), "consequente": r.consequente, "ativacao": float(alfa[0, j])}
                 for j, r in enumerate(self.regras) if alfa[0, j] > 1e-6],
                key=lambda r: -r["ativacao"]),
            "saida": {"variavel": self.saida.nome, "valor": float(self.defuzzificar(agregado)[0]),
                      "universo": self._universo.tolist(), "agregado": agregado[0].tolist()},
        }
