# Modelo do draft: três SIF Mamdani encadeados (27 + 15 + 15 regras).

import numpy as np

from .fuzzy import Regra, SistemaMamdani, Termo, Variavel

F3 = ["baixa", "média", "alta"]
M3 = ["baixo", "médio", "alto"]
F5 = ["muito baixa", "baixa", "média", "alta", "muito alta"]
M5 = ["muito baixo", "baixo", "médio", "alto", "muito alto"]

# Valores neutros (entrada desconhecida e cálculo da influência)
NEUTRO = {"ofensiva": 50.0, "defensiva": 50.0, "impacto": 50.0, "idade": 21.0, "adequacao": 50.0}


def _particao(nome, nomes_termos, minimo=0.0, maximo=100.0, rotulo=""):
    # Partição uniforme: o primeiro e o último termo são ombros (trapézios).
    centros = np.linspace(minimo, maximo, len(nomes_termos))
    passo = centros[1] - centros[0]
    termos = []
    for i, (t, c) in enumerate(zip(nomes_termos, centros)):
        if i == 0:
            termos.append(Termo(t, "trap", (minimo, minimo, c, c + passo)))
        elif i == len(nomes_termos) - 1:
            termos.append(Termo(t, "trap", (c - passo, c, maximo, maximo)))
        else:
            termos.append(Termo(t, "tri", (c - passo, c, c + passo)))
    return Variavel(nome, minimo, maximo, termos, rotulo)


def variaveis():
    return {
        "ofensiva": _particao("ofensiva", F3, rotulo="Eficiência ofensiva (percentil)"),
        "defensiva": _particao("defensiva", F3, rotulo="Capacidade defensiva (percentil)"),
        "impacto": _particao("impacto", M3, rotulo="Impacto geral (percentil)"),
        "idade": Variavel("idade", 18.0, 26.0, [
            Termo("baixa", "trap", (18.0, 18.0, 19.5, 21.0)),
            Termo("média", "tri", (19.5, 21.0, 22.5)),
            Termo("alta", "trap", (21.0, 22.5, 26.0, 26.0)),
        ], "Idade no dia do draft (anos)"),
        "adequacao": _particao("adequacao", F3, rotulo="Adequação ao time (necessidade na posição)"),
        "qualidade": _particao("qualidade", F5, rotulo="Qualidade estatística"),
        "valor": _particao("valor", M5, rotulo="Valor de draft"),
        "desempenho": _particao("desempenho", M5, rotulo="Desempenho projetado"),
    }


# Base de regras 1: (impacto, ofensiva, defensiva) -> qualidade
REGRAS_QUALIDADE = [
    ("baixo", "baixa", "baixa", "muito baixa"),
    ("baixo", "baixa", "média", "muito baixa"),
    ("baixo", "baixa", "alta", "baixa"),
    ("baixo", "média", "baixa", "baixa"),
    ("baixo", "média", "média", "baixa"),
    ("baixo", "média", "alta", "baixa"),
    ("baixo", "alta", "baixa", "baixa"),
    ("baixo", "alta", "média", "média"),
    ("baixo", "alta", "alta", "média"),
    ("médio", "baixa", "baixa", "baixa"),
    ("médio", "baixa", "média", "baixa"),
    ("médio", "baixa", "alta", "média"),
    ("médio", "média", "baixa", "média"),
    ("médio", "média", "média", "média"),
    ("médio", "média", "alta", "média"),
    ("médio", "alta", "baixa", "média"),
    ("médio", "alta", "média", "alta"),
    ("médio", "alta", "alta", "alta"),
    ("alto", "baixa", "baixa", "média"),
    ("alto", "baixa", "média", "média"),
    ("alto", "baixa", "alta", "alta"),
    ("alto", "média", "baixa", "alta"),
    ("alto", "média", "média", "alta"),
    ("alto", "média", "alta", "alta"),
    ("alto", "alta", "baixa", "alta"),
    ("alto", "alta", "média", "muito alta"),
    ("alto", "alta", "alta", "muito alta"),
]

# Base de regras 2: (qualidade, idade) -> valor de draft
REGRAS_VALOR = [
    ("muito baixa", "baixa", "baixo"), ("muito baixa", "média", "muito baixo"), ("muito baixa", "alta", "muito baixo"),
    ("baixa", "baixa", "médio"), ("baixa", "média", "baixo"), ("baixa", "alta", "muito baixo"),
    ("média", "baixa", "alto"), ("média", "média", "médio"), ("média", "alta", "muito baixo"),
    ("alta", "baixa", "muito alto"), ("alta", "média", "alto"), ("alta", "alta", "baixo"),
    ("muito alta", "baixa", "muito alto"), ("muito alta", "média", "muito alto"), ("muito alta", "alta", "médio"),
]

# Base de regras 3: (valor de draft, adequação) -> desempenho projetado
REGRAS_DESEMPENHO = [
    ("muito baixo", "baixa", "muito baixo"), ("muito baixo", "média", "muito baixo"), ("muito baixo", "alta", "baixo"),
    ("baixo", "baixa", "muito baixo"), ("baixo", "média", "baixo"), ("baixo", "alta", "médio"),
    ("médio", "baixa", "baixo"), ("médio", "média", "médio"), ("médio", "alta", "alto"),
    ("alto", "baixa", "médio"), ("alto", "média", "alto"), ("alto", "alta", "muito alto"),
    ("muito alto", "baixa", "alto"), ("muito alto", "média", "muito alto"), ("muito alto", "alta", "muito alto"),
]


# Produto/produto/soma: saída monótona (com min/min/max, não)
OPERADORES = {"conectivo_e": "produto", "implicacao": "produto", "agregacao": "soma"}


class ModeloDraft:
    # Os três SIF encadeados e as operações usadas pela API e pela avaliação.

    def __init__(self, usar_idade=True, resolucao=201, operadores=None):
        v = variaveis()
        self.variaveis = v
        self.usar_idade = usar_idade
        self.operadores = dict(OPERADORES, **(operadores or {}))
        op = self.operadores
        self.sif_qualidade = SistemaMamdani(
            "qualidade", [v["impacto"], v["ofensiva"], v["defensiva"]], v["qualidade"],
            [Regra([("impacto", i), ("ofensiva", o), ("defensiva", d)], q) for i, o, d, q in REGRAS_QUALIDADE],
            resolucao, **op)
        self.sif_valor = SistemaMamdani(
            "valor", [v["qualidade"], v["idade"]], v["valor"],
            [Regra([("qualidade", q), ("idade", i)], s) for q, i, s in REGRAS_VALOR], resolucao, **op)
        self.sif_desempenho = SistemaMamdani(
            "desempenho", [v["valor"], v["adequacao"]], v["desempenho"],
            [Regra([("valor", s), ("adequacao", a)], d) for s, a, d in REGRAS_DESEMPENHO], resolucao, **op)
        self._superficie = None

    @property
    def sistemas(self):
        return [self.sif_qualidade, self.sif_valor, self.sif_desempenho]

    def _idade(self, idade):
        idade = np.atleast_1d(np.asarray(idade, dtype=float))
        return idade if self.usar_idade else np.full_like(idade, NEUTRO["idade"])

    def valor_draft(self, ofensiva, defensiva, impacto, idade):
        # Etapas 1 e 2 (independem do time): devolve (qualidade, valor).
        qualidade = self.sif_qualidade.inferir({"impacto": impacto, "ofensiva": ofensiva, "defensiva": defensiva})
        valor = self.sif_valor.inferir({"qualidade": qualidade, "idade": self._idade(idade)})
        return qualidade, valor

    def desempenho(self, valor, adequacao):
        # Etapa 3: desempenho projetado dado o valor de draft e a adequação.
        valor = np.atleast_1d(np.asarray(valor, dtype=float))
        adequacao = np.broadcast_to(np.asarray(adequacao, dtype=float), valor.shape)
        return self.sif_desempenho.inferir({"valor": valor, "adequacao": adequacao})

    def avaliar(self, df, adequacao=NEUTRO["adequacao"]):
        # Desempenho projetado de cada prospecto (linhas de um DataFrame).
        qualidade, valor = self.valor_draft(df["ofensiva"].values, df["defensiva"].values,
                                            df["impacto"].values, df["idade"].values)
        return {"qualidade": qualidade, "valor": valor, "desempenho": self.desempenho(valor, adequacao)}

    def superficie_desempenho(self, passos=101):
        # Etapa 3 pré-calculada numa grade (valor x adequação) para a simulação.
        if self._superficie is None:
            grade = np.linspace(0.0, 100.0, passos)
            vv, aa = np.meshgrid(grade, grade, indexing="ij")
            z = self.desempenho(vv.ravel(), aa.ravel()).reshape(passos, passos)
            self._superficie = (grade, z)
        return self._superficie

    def desempenho_rapido(self, valor, adequacao):
        # Interpolação bilinear na superfície pré-calculada da etapa 3.
        grade, z = self.superficie_desempenho()
        passo = grade[1] - grade[0]
        x = np.clip(np.asarray(valor, dtype=float), 0.0, 100.0) / passo
        y = np.clip(np.asarray(adequacao, dtype=float), 0.0, 100.0) / passo
        i = np.minimum(x.astype(int), len(grade) - 2)
        j = np.minimum(y.astype(int), len(grade) - 2)
        fx, fy = x - i, y - j
        return (z[i, j] * (1 - fx) * (1 - fy) + z[i + 1, j] * fx * (1 - fy)
                + z[i, j + 1] * (1 - fx) * fy + z[i + 1, j + 1] * fx * fy)

    def explicar(self, ofensiva, defensiva, impacto, idade, adequacao=NEUTRO["adequacao"]):
        # Detalhamento das três etapas e influência de cada variável.
        entradas = {"ofensiva": ofensiva, "defensiva": defensiva, "impacto": impacto,
                    "idade": idade, "adequacao": adequacao}

        def projetar(e):
            _, valor = self.valor_draft(e["ofensiva"], e["defensiva"], e["impacto"], e["idade"])
            return float(self.desempenho(valor, e["adequacao"])[0])

        resultado = projetar(entradas)
        influencias = {}
        for nome in entradas:
            if nome == "idade" and not self.usar_idade:
                continue
            neutro = dict(entradas, **{nome: NEUTRO[nome]})
            influencias[nome] = round(resultado - projetar(neutro), 2)

        qualidade, valor = self.valor_draft(ofensiva, defensiva, impacto, idade)
        return {
            "desempenho": resultado,
            "influencias": influencias,
            "etapas": [
                self.sif_qualidade.explicar({"impacto": impacto, "ofensiva": ofensiva, "defensiva": defensiva}),
                self.sif_valor.explicar({"qualidade": qualidade, "idade": self._idade(idade)}),
                self.sif_desempenho.explicar({"valor": valor, "adequacao": adequacao}),
            ],
        }

    def regras_texto(self):
        return {s.nome: [r.texto(s.saida.nome) for r in s.regras] for s in self.sistemas}

    def descrever_variaveis(self):
        return {
            nome: {"rotulo": v.rotulo, "minimo": v.minimo, "maximo": v.maximo,
                   "termos": [{"nome": t.nome, "tipo": t.tipo, "parametros": list(t.parametros)} for t in v.termos]}
            for nome, v in self.variaveis.items()
        }
