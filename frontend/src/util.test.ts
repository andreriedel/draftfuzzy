import { describe, expect, it } from "vitest";
import { curvas, dadosDistribuicao, escolha, faixaDaPosicao, num, pertinencia } from "./util";

describe("pertinencia", () => {
  it("triangular", () => {
    const t = { nome: "média", tipo: "tri" as const, parametros: [0, 50, 100] };
    expect(pertinencia(t, 25)).toBeCloseTo(0.5);
    expect(pertinencia(t, 50)).toBeCloseTo(1);
    expect(pertinencia(t, 120)).toBe(0);
  });

  it("trapezoidal com ombro esquerdo", () => {
    const t = { nome: "baixa", tipo: "trap" as const, parametros: [0, 0, 0, 50] };
    expect(pertinencia(t, 0)).toBe(1);
    expect(pertinencia(t, 25)).toBeCloseTo(0.5);
    expect(pertinencia(t, 60)).toBe(0);
  });

  it("partição uniforme soma 1 (igual ao backend)", () => {
    const termos = [
      { nome: "baixa", tipo: "trap" as const, parametros: [0, 0, 0, 50] },
      { nome: "média", tipo: "tri" as const, parametros: [0, 50, 100] },
      { nome: "alta", tipo: "trap" as const, parametros: [50, 100, 100, 100] },
    ];
    for (const linha of curvas(termos, 0, 100, 21)) {
      expect(linha["baixa"] + linha["média"] + linha["alta"]).toBeCloseTo(1, 3);
    }
  });
});

describe("distribuição de posições", () => {
  it("recorta o intervalo com frequência e acrescenta não selecionado", () => {
    const dist = Array(61).fill(0);
    dist[2] = 0.2; // posição 3
    dist[4] = 0.5; // posição 5
    dist[60] = 0.3;
    const dados = dadosDistribuicao(dist);
    expect(dados.map((d) => d.posicao)).toEqual(["3", "4", "5", "NS"]);
    expect(dados[0].faixa).toBe("loteria");
    expect(dados[3].faixa).toBe("não selecionado");
  });

  it("faixa da posição", () => {
    expect([1, 14, 15, 30, 31, 60, null].map(faixaDaPosicao)).toEqual([
      "loteria", "loteria", "primeira rodada", "primeira rodada", "segunda rodada", "segunda rodada", "não selecionado",
    ]);
  });
});

describe("formatação", () => {
  it("números em pt-BR e escolhas", () => {
    expect(num(3.14159, 2)).toBe("3,14");
    expect(num(null)).toBe("—");
    expect(escolha(7)).toBe("#7");
    expect(escolha(null)).toBe("—");
  });
});
