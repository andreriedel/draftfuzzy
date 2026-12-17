// Funções auxiliares: pertinência (para os gráficos do modelo) e formatação

import type { Faixa, TermoInfo } from "./api";

export function pertinencia(termo: TermoInfo, x: number): number {
  const p = termo.parametros;
  if (termo.tipo === "gauss") return Math.exp(-((x - p[0]) ** 2) / (2 * p[1] ** 2));
  const [a, b, c, d] = termo.tipo === "tri" ? [p[0], p[1], p[1], p[2]] : p;
  const subida = b > a ? (x - a) / (b - a) : x >= b ? 1 : 0;
  const descida = d > c ? (d - x) / (d - c) : x <= c ? 1 : 0;
  return Math.max(0, Math.min(1, subida, descida));
}

export function curvas(termos: TermoInfo[], minimo: number, maximo: number, pontos = 121) {
  return Array.from({ length: pontos }, (_, i) => {
    const x = minimo + ((maximo - minimo) * i) / (pontos - 1);
    const linha: Record<string, number> = { x: Number(x.toFixed(2)) };
    for (const t of termos) linha[t.nome] = Number(pertinencia(t, x).toFixed(4));
    return linha;
  });
}

export const COR_FAIXA: Record<Faixa, string> = {
  loteria: "#c2410c",
  "primeira rodada": "#1e3a5f",
  "segunda rodada": "#6b8f3e",
  "não selecionado": "#b0b0ad",
};

export const NOME_VARIAVEL: Record<string, string> = {
  ofensiva: "Eficiência ofensiva",
  defensiva: "Capacidade defensiva",
  impacto: "Impacto geral",
  idade: "Idade",
  adequacao: "Adequação ao time",
  qualidade: "Qualidade estatística",
  valor: "Valor de draft",
  desempenho: "Desempenho projetado",
};

export function faixaDaPosicao(posicao: number | null): Faixa {
  if (posicao === null) return "não selecionado";
  return posicao <= 14 ? "loteria" : posicao <= 30 ? "primeira rodada" : "segunda rodada";
}

/** Barras da distribuição de posições: o intervalo contínuo com frequência > 0
 *  (posições 1..60) e, se houver, a barra "NS" (não selecionado). */
export function dadosDistribuicao(distribuicao: number[]) {
  const posicoes = distribuicao.slice(0, 60);
  const primeira = posicoes.findIndex((p) => p > 0);
  const ultima = posicoes.length - 1 - [...posicoes].reverse().findIndex((p) => p > 0);
  const dados: { posicao: string; prob: number; faixa: Faixa }[] =
    primeira < 0
      ? []
      : posicoes.slice(primeira, ultima + 1).map((prob, k) => ({
          posicao: String(primeira + k + 1), prob, faixa: faixaDaPosicao(primeira + k + 1),
        }));
  if (distribuicao[60] > 0) dados.push({ posicao: "NS", prob: distribuicao[60], faixa: "não selecionado" });
  return dados;
}

export function num(valor: number | null | undefined, casas = 1): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "—";
  return valor.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

export function pct(valor: number | null | undefined, casas = 0): string {
  if (valor === null || valor === undefined) return "—";
  return `${num(valor * 100, casas)}%`;
}

export function escolha(valor: number | null | undefined): string {
  return valor === null || valor === undefined ? "—" : `#${Math.round(valor)}`;
}
