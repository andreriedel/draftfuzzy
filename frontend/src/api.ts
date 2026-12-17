// Tipos e chamadas da API REST do backend (FastAPI)

export type Faixa = "loteria" | "primeira rodada" | "segunda rodada" | "não selecionado";
export const FAIXAS: Faixa[] = ["loteria", "primeira rodada", "segunda rodada", "não selecionado"];

export interface Ano {
  ano: number;
  prospectos: number;
  escolhidos: number;
  escolhidos_fora_da_lista: string[];
  teste: boolean;
}

export interface Prospecto {
  pid: number;
  jogador: string;
  time: string;
  conf: string;
  grupo: string;
  funcao: string;
  classe: string;
  idade: number;
  ofensiva: number;
  defensiva: number;
  impacto: number;
  qualidade: number;
  valor: number;
  desempenho: number;
  faixa_prevista: Faixa;
  escolha_prevista: number | null;
  escolha_real: number | null;
  faixa_real: Faixa;
  time_draft: string | null;
  vorp_temporada: number | null;
}

export interface Etapa {
  sistema: string;
  entradas: Record<string, { valor: number; pertinencias: Record<string, number> }>;
  regras_ativadas: { regra: string; consequente: string; ativacao: number }[];
  saida: { variavel: string; valor: number; universo: number[]; agregado: number[] };
}

export interface Detalhe {
  prospecto: Record<string, string | number | null>;
  time: string | null;
  adequacao: number;
  explicacao: {
    desempenho: number;
    influencias: Record<string, number>;
    etapas: Etapa[];
  };
}

export interface Time {
  time: string;
  ano: number;
  necessidade_armador: number;
  necessidade_ala: number;
  "necessidade_pivô": number;
}

export interface ParametrosSimulacao {
  ano: number;
  n: number;
  ruido: number;
  usar_adequacao: boolean;
  semente: number;
}

export interface JogadorSimulado {
  pid: number;
  jogador: string;
  time: string;
  grupo: string;
  desempenho: number;
  escolha_esperada: number;
  prob_selecionado: number;
  prob_faixa: Record<Faixa, number>;
  faixa_modal: Faixa;
  distribuicao: number[]; // posições 1..60 e, por último, "não selecionado"
  escolha_real: number | null;
  faixa_real: Faixa;
}

export interface ResultadoSimulacao {
  parametros: ParametrosSimulacao;
  metricas: { acuracia_faixa_modal: number; acuracia_balanceada: number; mae_escolha_esperada: number };
  jogadores: JogadorSimulado[];
}

export interface TermoInfo {
  nome: string;
  tipo: "tri" | "trap" | "gauss";
  parametros: number[];
}

export interface VariavelInfo {
  rotulo: string;
  minimo: number;
  maximo: number;
  termos: TermoInfo[];
}

export interface ModeloInfo {
  variaveis: Record<string, VariavelInfo>;
  regras: Record<string, string[]>;
  limiares_faixa: Record<string, number>;
  grupos: string[];
}

export type LinhaMetricas = Record<string, string | number | null>;

export interface Avaliacao {
  holdout_2026: LinhaMetricas[];
  validacao_cruzada_por_ano: LinhaMetricas[];
  validacao_cruzada_desvio: LinhaMetricas[];
  bootstrap_2026: LinhaMetricas[];
  bootstrap_2026_diferencas: LinhaMetricas[];
  operadores: LinhaMetricas[];
  desempenho_nba: LinhaMetricas[];
  simulacao_resumo: LinhaMetricas[];
  efeito_da_lista: LinhaMetricas[];
  regras_takagi_sugeno: string[];
  n_prospectos: number;
  n_escolhidos_universitarios: number;
  n_escolhidos_fora_da_lista: number;
}

async function pedir<T>(caminho: string, init?: RequestInit): Promise<T> {
  const resposta = await fetch(`/api${caminho}`, init);
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => ({}));
    throw new Error(corpo.detail ? String(corpo.detail) : `Erro ${resposta.status} em ${caminho}`);
  }
  return resposta.json() as Promise<T>;
}

export const api = {
  anos: () => pedir<Ano[]>("/anos"),
  prospectos: (ano: number) => pedir<Prospecto[]>(`/prospectos?ano=${ano}`),
  detalhe: (ano: number, pid: number, time?: string) =>
    pedir<Detalhe>(`/prospectos/${ano}/${pid}${time ? `?time=${encodeURIComponent(time)}` : ""}`),
  times: (ano: number) => pedir<Time[]>(`/times?ano=${ano}`),
  simular: (p: ParametrosSimulacao) =>
    pedir<ResultadoSimulacao>("/simulacao", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(p),
    }),
  modelo: () => pedir<ModeloInfo>("/modelo"),
  avaliacao: () => pedir<Avaliacao>("/avaliacao"),
};
