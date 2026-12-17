import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const PROSPECTOS = [
  {
    pid: 1, jogador: "Jogador Alfa", time: "Duke", conf: "ACC", grupo: "ala", funcao: "Wing F", classe: "Fr",
    idade: 19.2, ofensiva: 95, defensiva: 70, impacto: 98, qualidade: 85, valor: 90, desempenho: 82.5,
    faixa_prevista: "loteria", escolha_prevista: 1, escolha_real: 2, faixa_real: "loteria", time_draft: "WAS",
    vorp_temporada: null,
  },
  {
    pid: 2, jogador: "Jogador Beta", time: "Gonzaga", conf: "WCC", grupo: "pivô", funcao: "C", classe: "Sr",
    idade: 23.1, ofensiva: 40, defensiva: 60, impacto: 55, qualidade: 45, valor: 20, desempenho: 21.0,
    faixa_prevista: "não selecionado", escolha_prevista: null, escolha_real: 45, faixa_real: "segunda rodada",
    time_draft: "BOS", vorp_temporada: null,
  },
];

function respostas(url: string) {
  if (url.startsWith("/api/anos"))
    return [
      { ano: 2025, prospectos: 2, escolhidos: 2, escolhidos_fora_da_lista: [], teste: false },
      { ano: 2026, prospectos: 2, escolhidos: 2, escolhidos_fora_da_lista: ["Jogador Gama"], teste: true },
    ];
  if (url.startsWith("/api/prospectos?")) return PROSPECTOS;
  throw new Error(`URL não simulada: ${url}`);
}

afterEach(() => vi.restoreAllMocks());

describe("App", () => {
  it("lista os prospectos do draft mais recente com faixa prevista e acerto", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
      new Response(JSON.stringify(respostas(String(url))), { status: 200 }));
    render(<App />);
    expect(await screen.findByText("Jogador Alfa")).toBeInTheDocument();
    expect(screen.getByText("Prospectos de 2026")).toBeInTheDocument();
    expect(screen.getByText(/faixa prevista correta em 1 \(50%\)/)).toBeInTheDocument();
    // A explicação da lista fica numa dica, sem os nomes dos escolhidos fora da lista
    expect(screen.getByRole("button", { name: "Como a lista de prospectos é montada" })).toBeInTheDocument();
    expect(screen.getByRole("tooltip")).toHaveTextContent(/Lista montada só com informação anterior ao draft/);
    expect(screen.queryByText(/Jogador Gama/)).not.toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith("/api/prospectos?ano=2026", undefined);
  });

  it("filtra pela busca", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
      new Response(JSON.stringify(respostas(String(url))), { status: 200 }));
    render(<App />);
    await screen.findByText("Jogador Alfa");
    fireEvent.change(screen.getByPlaceholderText("Buscar jogador…"), { target: { value: "beta" } });
    expect(screen.queryByText("Jogador Alfa")).not.toBeInTheDocument();
    expect(screen.getByText("Jogador Beta")).toBeInTheDocument();
  });

  it("avisa quando o backend está fora do ar", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("Failed to fetch"));
    render(<App />);
    expect(await screen.findByText(/Não foi possível falar com o backend/)).toBeInTheDocument();
  });
});
