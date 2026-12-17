import { useEffect, useState } from "react";
import { api, type Avaliacao as Relatorio, type LinhaMetricas } from "../api";
import { Carregando } from "../componentes";
import { num } from "../util";

// Colunas exibidas: [chave, rótulo, melhor é maior?]
const COLUNAS_MODELOS: [string, string, boolean][] = [
  ["acuracia_faixa", "Acurácia da faixa", true],
  ["acuracia_balanceada", "Acurácia balanceada", true],
  ["mae_escolha", "MAE (escolhas)", false],
  ["spearman_escolha", "Spearman", true],
];

const ROTULO_CHAVE: Record<string, string> = { modelo: "Modelo", adequacao_ao_time: "Adequação ao time" };

function Tabela({ linhas, colunas, chave }: { linhas: LinhaMetricas[]; colunas: [string, string, boolean][]; chave: string }) {
  const melhores = Object.fromEntries(
    colunas.map(([c, , maior]) => {
      const valores = linhas.filter((l) => l[chave] !== "Classe majoritária")
        .map((l) => l[c]).filter((v): v is number => typeof v === "number");
      return [c, maior ? Math.max(...valores) : Math.min(...valores)];
    }),
  );
  return (
    <table className="tabela">
      <thead>
        <tr>
          <th>{ROTULO_CHAVE[chave] ?? chave}</th>
          {colunas.map(([c, rotulo]) => <th key={c}>{rotulo}</th>)}
        </tr>
      </thead>
      <tbody>
        {linhas.map((l) => (
          <tr key={String(l[chave])} className={String(l[chave]).startsWith("Mamdani (") ? "destaque" : ""}>
            <td>{String(l[chave])}</td>
            {colunas.map(([c]) => (
              <td key={c} className={`numero ${l[c] === melhores[c] ? "melhor" : ""}`}>
                {typeof l[c] === "number" ? num(l[c] as number, c.startsWith("mae") ? 1 : 3) : "—"}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function Avaliacao() {
  const [rel, setRel] = useState<Relatorio | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.avaliacao().then(setRel).catch((e: Error) => setErro(e.message));
  }, []);

  if (erro) return <div className="erro">{erro}</div>;
  if (!rel) return <Carregando />;

  return (
    <div className="grade-avaliacao">
      <section className="painel">
        <h2>Teste no draft de 2026</h2>
        <p className="discreto">
          Limiares e modelos ajustados com os drafts de 2022–2025. {rel.n_prospectos} prospectos no total,{" "}
          {rel.n_escolhidos_universitarios} universitários escolhidos. A "classe majoritária" (todos como não
          selecionados) mostra por que a acurácia simples engana: por isso a acurácia balanceada.
        </p>
        <Tabela linhas={rel.holdout_2026} colunas={COLUNAS_MODELOS} chave="modelo" />
      </section>
      <section className="painel">
        <h2>Validação cruzada por ano</h2>
        <p className="discreto">Cada draft testado com os outros quatro como treino (média dos cinco).</p>
        <Tabela linhas={rel.validacao_cruzada_por_ano} colunas={COLUNAS_MODELOS} chave="modelo" />
      </section>
      <section className="painel">
        <h2>Incerteza no teste de 2026</h2>
        <p className="discreto">
          Intervalos de confiança de 95% por bootstrap (2.000 reamostragens dos escolhidos). Intervalos que se
          sobrepõem indicam que a diferença entre os modelos não é significativa.
        </p>
        <table className="tabela">
          <thead>
            <tr><th>Modelo</th><th>MAE</th><th>IC 95% do MAE</th><th>Spearman</th><th>IC 95% do Spearman</th></tr>
          </thead>
          <tbody>
            {rel.bootstrap_2026.map((l) => (
              <tr key={String(l.modelo)} className={String(l.modelo).startsWith("Mamdani (") ? "destaque" : ""}>
                <td>{String(l.modelo)}</td>
                <td className="numero">{num(l.mae_escolha as number, 1)}</td>
                <td className="numero">{num(l.mae_ic95_inf as number, 1)} a {num(l.mae_ic95_sup as number, 1)}</td>
                <td className="numero">{num(l.spearman_escolha as number, 3)}</td>
                <td className="numero">
                  {num(l.spearman_ic95_inf as number, 3)} a {num(l.spearman_ic95_sup as number, 3)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="painel">
        <h2>Validação cruzada: variação entre os anos</h2>
        <p className="discreto">Desvio-padrão de cada métrica entre os cinco drafts (menor = mais estável).</p>
        <Tabela
          linhas={rel.validacao_cruzada_desvio.filter((l) => l.modelo !== "Classe majoritária")}
          colunas={COLUNAS_MODELOS.slice(1).map(([c, r]) => [c, r, false] as [string, string, boolean])}
          chave="modelo"
        />
      </section>
      <section className="painel largura-total">
        <h2>Escolha dos operadores fuzzy</h2>
        <p className="discreto">
          As oito combinações de operadores: maior queda da nota quando uma estatística melhora (0 = saída monótona)
          e métricas da validação por ano em 2022–2025.
        </p>
        <table className="tabela">
          <thead>
            <tr>
              <th>E</th><th>Implicação</th><th>Agregação</th><th>Maior queda</th>
              <th>Acurácia balanceada</th><th>MAE (escolhas)</th><th>Spearman</th>
            </tr>
          </thead>
          <tbody>
            {rel.operadores.map((l) => (
              <tr key={`${l.conectivo_e}-${l.implicacao}-${l.agregacao}`} className={l.adotado ? "destaque" : ""}>
                <td>{String(l.conectivo_e)}</td>
                <td>{String(l.implicacao)}</td>
                <td>{String(l.agregacao)}</td>
                <td className="numero">{num(l.maior_queda as number, 2)}</td>
                <td className="numero">{num(l.acuracia_balanceada as number, 3)}</td>
                <td className="numero">{num(l.mae_escolha as number, 1)}</td>
                <td className="numero">{num(l.spearman_escolha as number, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="painel">
        <h2>Relação com o desempenho na NBA</h2>
        <p className="discreto">Spearman entre a nota e o VORP por temporada dos escolhidos (drafts 2022–2025).</p>
        <Tabela linhas={rel.desempenho_nba} colunas={[["spearman_vorp", "Spearman com VORP", true]]} chave="modelo" />
      </section>
      <section className="painel">
        <h2>Simulação do draft</h2>
        <p className="discreto">Média dos cinco drafts, com e sem a adequação ao time.</p>
        <Tabela
          linhas={rel.simulacao_resumo}
          colunas={[
            ["acuracia_faixa_modal", "Acurácia (faixa modal)", true],
            ["acuracia_balanceada", "Acurácia balanceada", true],
            ["mae_escolha_esperada", "MAE (escolhas)", false],
            ["spearman_escolha", "Spearman", true],
          ]}
          chave="adequacao_ao_time"
        />
      </section>
      <section className="painel largura-total">
        <h2>Efeito da lista de prospectos</h2>
        <p className="discreto">
          A lista antiga incluía todos os escolhidos (vazamento) e, como "não escolhidos", jogadores que nem se
          inscreveram no draft. A lista atual usa só informação anterior ao draft; {rel.n_escolhidos_fora_da_lista}{" "}
          escolhidos ficaram fora dela e contam como erro.
        </p>
        <table className="tabela">
          <thead>
            <tr>
              <th>Protocolo</th><th>Modelo</th><th>Lista</th><th>Prospectos</th>
              <th>Acurácia balanceada</th><th>MAE (escolhas)</th><th>Spearman</th>
            </tr>
          </thead>
          <tbody>
            {rel.efeito_da_lista.filter((l) => l.modelo !== "Classe majoritária").map((l) => (
              <tr key={`${l.protocolo}-${l.modelo}-${l.lista}`} className={String(l.lista).startsWith("inscritos") ? "destaque" : ""}>
                <td>{String(l.protocolo)}</td>
                <td>{String(l.modelo)}</td>
                <td>{String(l.lista)}</td>
                <td className="numero">{String(l.prospectos)}</td>
                <td className="numero">{num(l.acuracia_balanceada as number, 3)}</td>
                <td className="numero">{num(l.mae_escolha as number, 1)}</td>
                <td className="numero">{num(l.spearman_escolha as number, 3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section className="painel largura-total">
        <h2>Regras extraídas pelo Takagi-Sugeno (Fuzzy C-Means)</h2>
        <ul className="regras-lista">
          {rel.regras_takagi_sugeno.map((r) => <li key={r}>{r}</li>)}
        </ul>
      </section>
    </div>
  );
}
