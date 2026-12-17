import { useState } from "react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type JogadorSimulado, type ParametrosSimulacao, type ResultadoSimulacao } from "../api";
import { BarraFaixas, Cartao, Dica, Legenda, SeloFaixa } from "../componentes";
import { COR_FAIXA, dadosDistribuicao, escolha, num, pct } from "../util";

export default function Simulacao({ ano }: { ano: number }) {
  const [param, setParam] = useState<Omit<ParametrosSimulacao, "ano">>({
    n: 300, ruido: 8, usar_adequacao: true, semente: 0,
  });
  const [resultado, setResultado] = useState<ResultadoSimulacao | null>(null);
  const [rodando, setRodando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [foco, setFoco] = useState<JogadorSimulado | null>(null);

  async function rodar() {
    setRodando(true);
    setErro(null);
    try {
      const r = await api.simular({ ano, ...param });
      setResultado(r);
      setFoco(r.jogadores[0] ?? null);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setRodando(false);
    }
  }

  const atual = resultado && resultado.parametros.ano === ano ? resultado : null;
  const mostrados = atual?.jogadores.filter((j) => j.prob_selecionado >= 0.02) ?? [];

  return (
    <div>
      <section className="painel">
        <h2>
          Simulação do draft de {ano}
          <Dica rotulo="Como a simulação funciona">
            Em cada simulação, as estatísticas recebem um ruído proporcional à incerteza (menos minutos, mais
            incerteza) e os times escolhem, na ordem real das vagas universitárias, o prospecto disponível com
            maior desempenho projetado considerando a adequação ao seu elenco. Notas iguais são desempatadas
            pela maior qualidade estatística.
          </Dica>
        </h2>
        <div className="formulario">
          <label>Simulações
            <input type="number" min={10} max={3000} value={param.n}
              onChange={(e) => setParam({ ...param, n: Number(e.target.value) })} />
          </label>
          <label>Ruído nas estatísticas
            <input type="number" min={0} max={30} step={0.5} value={param.ruido}
              onChange={(e) => setParam({ ...param, ruido: Number(e.target.value) })} />
          </label>
          <label>Semente
            <input type="number" value={param.semente}
              onChange={(e) => setParam({ ...param, semente: Number(e.target.value) })} />
          </label>
          <label className="caixa">
            <input type="checkbox" checked={param.usar_adequacao}
              onChange={(e) => setParam({ ...param, usar_adequacao: e.target.checked })} />
            Considerar adequação ao time
          </label>
          <button className="primario" onClick={rodar} disabled={rodando}>
            {rodando ? "Simulando…" : "Simular"}
          </button>
        </div>
        {erro && <div className="erro">{erro}</div>}
      </section>

      {atual && (
        <>
          <div className="cartoes">
            <Cartao titulo="Acurácia da faixa (modal)" valor={pct(atual.metricas.acuracia_faixa_modal)} />
            <Cartao titulo="Acurácia balanceada" valor={pct(atual.metricas.acuracia_balanceada)}
              nota="média do acerto por faixa" />
            <Cartao titulo="MAE da escolha esperada" valor={num(atual.metricas.mae_escolha_esperada)}
              nota="posições, entre os escolhidos" />
          </div>
          <div className="duas-colunas">
            <section className="painel">
              <div className="painel-topo">
                <h3>Prospectos com chance ≥ 2% de seleção</h3>
                <Legenda />
              </div>
              <div className="tabela-rolagem">
                <table className="tabela">
                  <thead>
                    <tr>
                      <th>Jogador</th>
                      <th>Pos.</th>
                      <th>Escolha esperada</th>
                      <th>P(selecionado)</th>
                      <th style={{ width: "28%" }}>Distribuição por faixa</th>
                      <th>Faixa modal</th>
                      <th>Real</th>
                    </tr>
                  </thead>
                  <tbody>
                    {mostrados.map((j) => (
                      <tr key={j.pid} onClick={() => setFoco(j)} className={foco?.pid === j.pid ? "selecionada" : ""}>
                        <td><strong>{j.jogador}</strong><div className="meta">{j.time}</div></td>
                        <td>{j.grupo}</td>
                        <td className="numero">{num(j.escolha_esperada)}</td>
                        <td className="numero">{pct(j.prob_selecionado)}</td>
                        <td><BarraFaixas prob={j.prob_faixa} /></td>
                        <td><SeloFaixa faixa={j.faixa_modal} /></td>
                        <td className="numero">{escolha(j.escolha_real)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
            <aside className="painel detalhe">
              {foco && <Distribuicao jogador={foco} n={atual.parametros.n} />}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}

function Distribuicao({ jogador, n }: { jogador: JogadorSimulado; n: number }) {
  const dados = dadosDistribuicao(jogador.distribuicao);
  return (
    <div>
      <div className="rotulo">Distribuição das posições</div>
      <h2>{jogador.jogador}</h2>
      <p className="discreto">
        Posições em {n} simulações · escolha esperada {num(jogador.escolha_esperada)} · real {escolha(jogador.escolha_real)}
      </p>
      <ResponsiveContainer width="100%" height={260}>
        <BarChart data={dados} margin={{ left: -20 }}>
          <XAxis dataKey="posicao" interval="preserveStartEnd" />
          <YAxis tickFormatter={(v) => `${Math.round(Number(v) * 100)}%`} />
          <Tooltip formatter={(v) => pct(Number(v), 1)} labelFormatter={(l) => (l === "NS" ? "não selecionado" : `escolha ${l}`)} />
          <Bar dataKey="prob" name="frequência">
            {dados.map((d) => (
              <Cell key={d.posicao} fill={COR_FAIXA[d.faixa]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <BarraFaixas prob={jogador.prob_faixa} />
      <Legenda />
    </div>
  );
}
