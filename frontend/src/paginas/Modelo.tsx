import { Fragment, useEffect, useState } from "react";
import { Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type ModeloInfo } from "../api";
import { Carregando } from "../componentes";
import { curvas, NOME_VARIAVEL, num } from "../util";

const CORES_3 = ["#a8321f", "#c98a1b", "#3f6f4a"];
const CORES_5 = ["#a8321f", "#c98a1b", "#8a847a", "#3f6f4a", "#1e3a5f"];
const cor = (i: number, total: number) => (total === 3 ? CORES_3 : CORES_5)[i];
const CADEIA = [
  { id: "qualidade", nome: "Qualidade estatística", entradas: "impacto geral, eficiência ofensiva, capacidade defensiva" },
  { id: "valor", nome: "Valor de draft", entradas: "qualidade estatística, idade" },
  { id: "desempenho", nome: "Desempenho projetado", entradas: "valor de draft, adequação ao time" },
];
const ORDEM = ["ofensiva", "defensiva", "impacto", "idade", "adequacao", "qualidade", "valor", "desempenho"];

export default function Modelo() {
  const [modelo, setModelo] = useState<ModeloInfo | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.modelo().then(setModelo).catch((e: Error) => setErro(e.message));
  }, []);

  if (erro) return <div className="erro">{erro}</div>;
  if (!modelo) return <Carregando />;

  return (
    <div>
      <section className="painel">
        <h2>Estrutura do sistema</h2>
        <p className="discreto">Três sistemas de inferência Mamdani encadeados; a saída de cada um é entrada do seguinte.</p>
        <div className="cadeia">
          {CADEIA.map((etapa, i) => (
            <Fragment key={etapa.nome}>
              {i > 0 && <span className="cadeia-seta" aria-hidden="true">→</span>}
              <div className="cadeia-etapa">
                <div className="rotulo">SIF {i + 1} · {modelo.regras[etapa.id]?.length ?? "?"} regras</div>
                <strong>{etapa.nome}</strong>
                <span>{etapa.entradas}</span>
              </div>
            </Fragment>
          ))}
        </div>
        <p className="discreto">Limiares da faixa de seleção, calibrados com os drafts de 2022–2025:</p>
        <div className="limiares">
          {Object.entries(modelo.limiares_faixa).map(([f, v]) => (
            <span key={f}>{f} ≥ {num(v)}</span>
          ))}
        </div>
      </section>
      <div className="grade-variaveis">
        {ORDEM.filter((n) => modelo.variaveis[n]).map((nome) => {
          const v = modelo.variaveis[nome];
          return (
            <section key={nome} className="painel">
              <h3>{NOME_VARIAVEL[nome]}</h3>
              <p className="discreto">{v.rotulo}</p>
              <ResponsiveContainer width="100%" height={160}>
                <LineChart data={curvas(v.termos, v.minimo, v.maximo)} margin={{ left: -25, right: 10 }}>
                  <XAxis dataKey="x" type="number" domain={[v.minimo, v.maximo]} />
                  <YAxis domain={[0, 1]} ticks={[0, 0.5, 1]} />
                  <Tooltip formatter={(val) => num(Number(val), 2)} />
                  <Legend itemSorter={(item) => v.termos.findIndex((t) => t.nome === item.value)} />
                  {v.termos.map((t, i) => (
                    <Line key={t.nome} dataKey={t.nome} dot={false} stroke={cor(i, v.termos.length)}
                      strokeWidth={2} isAnimationActive={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </section>
          );
        })}
      </div>
      {Object.entries(modelo.regras).map(([sistema, regras]) => (
        <section key={sistema} className="painel">
          <details>
            <summary>
              <strong>Base de regras: {NOME_VARIAVEL[sistema]}</strong> ({regras.length} regras)
            </summary>
            <ol className="regras-lista">
              {regras.map((r) => <li key={r}>{r}</li>)}
            </ol>
          </details>
        </section>
      ))}
    </div>
  );
}
