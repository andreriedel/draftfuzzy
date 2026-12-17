import { useEffect, useMemo, useState } from "react";
import { api, type Prospecto } from "../api";
import { BarraPercentil, Carregando, Dica, SeloFaixa } from "../componentes";
import { escolha, num } from "../util";
import DetalheProspecto from "./DetalheProspecto";

const GRUPOS = ["todos", "armador", "ala", "pivô"];

export default function Prospectos({ ano }: { ano: number }) {
  const [lista, setLista] = useState<Prospecto[] | null>(null);
  const [busca, setBusca] = useState("");
  const [grupo, setGrupo] = useState("todos");
  const [selecionado, setSelecionado] = useState<number | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    setLista(null);
    setSelecionado(null);
    api.prospectos(ano).then(setLista).catch((e: Error) => setErro(e.message));
  }, [ano]);

  const filtrados = useMemo(
    () =>
      (lista ?? []).filter(
        (p) =>
          (grupo === "todos" || p.grupo === grupo) &&
          p.jogador.toLowerCase().includes(busca.trim().toLowerCase()),
      ),
    [lista, busca, grupo],
  );

  if (erro) return <div className="erro">{erro}</div>;
  if (!lista) return <Carregando />;

  const acertos = lista.filter((p) => p.faixa_prevista === p.faixa_real).length;

  return (
    <div className="duas-colunas">
      <section className="painel">
        <div className="painel-topo">
          <h2>
            Prospectos de {ano}
            <Dica rotulo="Como a lista de prospectos é montada">
              Lista montada só com informação anterior ao draft: inscritos com elegibilidade restante e os
              melhores veteranos por PORPAG/BPM.
            </Dica>
          </h2>
          <span className="discreto">
            {lista.length} prospectos · faixa prevista correta em {acertos} ({Math.round((100 * acertos) / lista.length)}%)
          </span>
        </div>
        <div className="filtros">
          <input placeholder="Buscar jogador…" value={busca} onChange={(e) => setBusca(e.target.value)} />
          <select value={grupo} onChange={(e) => setGrupo(e.target.value)} aria-label="Posição">
            {GRUPOS.map((g) => (
              <option key={g}>{g}</option>
            ))}
          </select>
        </div>
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th>#</th>
                <th>Jogador</th>
                <th>Idade</th>
                <th>Ofensiva</th>
                <th>Defensiva</th>
                <th>Impacto</th>
                <th title="Desempenho projetado (0-100)">Desemp.</th>
                <th>Faixa prevista</th>
                <th title="Escolha prevista / real">Escolha</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((p) => (
                <tr key={p.pid} onClick={() => setSelecionado(p.pid)}
                  className={selecionado === p.pid ? "selecionada" : ""}>
                  <td className="rank">{lista.indexOf(p) + 1}</td>
                  <td>
                    <strong>{p.jogador}</strong>
                    <div className="meta">{p.time} · {p.conf} · {p.grupo}</div>
                  </td>
                  <td className="numero">{num(p.idade)}</td>
                  <td><BarraPercentil valor={p.ofensiva} /></td>
                  <td><BarraPercentil valor={p.defensiva} /></td>
                  <td><BarraPercentil valor={p.impacto} /></td>
                  <td className="numero">{num(p.desempenho)}</td>
                  <td>
                    <SeloFaixa faixa={p.faixa_prevista} />
                    {p.faixa_prevista === p.faixa_real ? (
                      <span className="acerto" title="Faixa real igual à prevista">✓</span>
                    ) : (
                      <span className="erro-faixa" title={`Faixa real: ${p.faixa_real}`}>✗</span>
                    )}
                  </td>
                  <td className="numero">
                    {escolha(p.escolha_prevista)} / <strong>{escolha(p.escolha_real)}</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <aside className="painel detalhe">
        {selecionado === null ? (
          <div className="vazio">
            <strong>Relatório do prospecto</strong>
            <p className="discreto">Selecione um prospecto para ver como o sistema fuzzy chegou à projeção.</p>
          </div>
        ) : (
          <DetalheProspecto ano={ano} pid={selecionado} />
        )}
      </aside>
    </div>
  );
}
