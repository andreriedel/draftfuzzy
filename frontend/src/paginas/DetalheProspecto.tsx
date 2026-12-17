import { useEffect, useState } from "react";
import { Area, AreaChart, Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type Detalhe, type Etapa, type Faixa, type Time } from "../api";
import { Carregando, SeloFaixa } from "../componentes";
import { escolha, NOME_VARIAVEL, num } from "../util";

export default function DetalheProspecto({ ano, pid }: { ano: number; pid: number }) {
  const [detalhe, setDetalhe] = useState<Detalhe | null>(null);
  const [times, setTimes] = useState<Time[]>([]);
  const [time, setTime] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.times(ano).then(setTimes).catch(() => setTimes([]));
    setTime("");
  }, [ano]);

  useEffect(() => {
    setDetalhe(null);
    api.detalhe(ano, pid, time || undefined).then(setDetalhe).catch((e: Error) => setErro(e.message));
  }, [ano, pid, time]);

  if (erro) return <div className="erro">{erro}</div>;
  if (!detalhe) return <Carregando />;

  const p = detalhe.prospecto;
  const influencias = Object.entries(detalhe.explicacao.influencias).map(([nome, valor]) => ({
    nome: NOME_VARIAVEL[nome] ?? nome,
    valor,
  }));

  return (
    <div>
      <div className="rotulo">Relatório do prospecto · draft {ano}</div>
      <h2>{p.jogador}</h2>
      <p className="meta">
        {p.time} ({p.conf}) · {p.funcao} · {p.classe} · {num(p.idade as number)} anos
      </p>
      <div className="linha-resumo">
        <div>
          <div className="rotulo">Desempenho projetado</div>
          <div className="numero-grande">{num(detalhe.explicacao.desempenho)}</div>
        </div>
        <div>
          <div className="rotulo">Faixa prevista</div>
          <SeloFaixa faixa={p.faixa_prevista as Faixa} />
        </div>
        <div>
          <div className="rotulo">Resultado real</div>
          <SeloFaixa faixa={p.faixa_real as Faixa} /> {escolha(p.escolha_real as number | null)}
          {p.time_draft ? ` (${p.time_draft})` : ""}
        </div>
      </div>

      <label className="campo">
        Projetar para o time
        <select value={time} onChange={(e) => setTime(e.target.value)}>
          <option value="">— neutro (adequação 50) —</option>
          {times.map((t) => (
            <option key={t.time} value={t.time}>{t.time}</option>
          ))}
        </select>
        {time && <span className="discreto"> adequação ao {time}: {num(detalhe.adequacao)}</span>}
      </label>

      <h3>Influência de cada variável</h3>
      <p className="discreto">Variação do desempenho quando a variável é trocada por um valor neutro.</p>
      <ResponsiveContainer width="100%" height={170}>
        <BarChart data={influencias} layout="vertical" margin={{ left: 10, right: 20 }}>
          <XAxis type="number" tickFormatter={(v) => num(Number(v), 1)} />
          <YAxis type="category" dataKey="nome" width={150} />
          <Tooltip formatter={(v) => num(Number(v), 2)} />
          <ReferenceLine x={0} stroke="#1c1b18" />
          <Bar dataKey="valor" name="pontos">
            {influencias.map((i) => (
              <Cell key={i.nome} fill={i.valor >= 0 ? "#3f6f4a" : "#a8321f"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <h3>Etapas da inferência</h3>
      {detalhe.explicacao.etapas.map((etapa) => (
        <CartaoEtapa key={etapa.sistema} etapa={etapa} />
      ))}

      <h3>Estatísticas na NCAA</h3>
      <table className="tabela compacta">
        <tbody>
          {[
            ["Pontos/jogo", p.pts], ["Rebotes/jogo", p.reb], ["Assistências/jogo", p.ast],
            ["TS%", p.ts], ["USG%", p.usg], ["AST%", p.ast_pct], ["STL%", p.stl_pct], ["BLK%", p.blk_pct],
            ["BPM", p.bpm], ["PORPAG", p.porpag], ["% de minutos do time", p.min_pct],
          ].map(([rotulo, valor]) => (
            <tr key={rotulo as string}>
              <td>{rotulo}</td>
              <td className="numero">{num(valor as number)}</td>
            </tr>
          ))}
          {p.vorp_temporada !== null && (
            <tr>
              <td>VORP por temporada na NBA</td>
              <td className="numero">{num(p.vorp_temporada as number, 2)}</td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

function CartaoEtapa({ etapa }: { etapa: Etapa }) {
  const curva = etapa.saida.universo.map((x, i) => ({ x, mu: etapa.saida.agregado[i] }));
  return (
    <div className="etapa">
      <div className="etapa-topo">
        <strong>{NOME_VARIAVEL[etapa.sistema]}</strong>
        <span className="numero">{num(etapa.saida.valor)}</span>
      </div>
      <div className="entradas">
        {Object.entries(etapa.entradas).map(([nome, e]) => (
          <div key={nome}>
            <span className="discreto">{NOME_VARIAVEL[nome] ?? nome} = {num(e.valor)}: </span>
            {Object.entries(e.pertinencias)
              .filter(([, g]) => g > 0.005)
              .map(([termo, g]) => (
                <span key={termo} className="chip">{termo} {num(g, 2)}</span>
              ))}
          </div>
        ))}
      </div>
      <ul className="regras">
        {etapa.regras_ativadas.slice(0, 4).map((r) => (
          <li key={r.regra}>
            <div className="regra-barra" style={{ width: `${Math.min(100, r.ativacao * 100)}%` }} />
            <span>{r.regra}</span> <span className="discreto">({num(r.ativacao, 2)})</span>
          </li>
        ))}
        {etapa.regras_ativadas.length > 4 && (
          <li className="discreto">+ {etapa.regras_ativadas.length - 4} regras com ativação menor</li>
        )}
      </ul>
      <ResponsiveContainer width="100%" height={90}>
        <AreaChart data={curva} margin={{ top: 5, right: 10, bottom: 0, left: -30 }}>
          <XAxis dataKey="x" type="number" domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} />
          <YAxis tick={false} />
          <Area dataKey="mu" stroke="#3a3833" fill="#f6dccb" fillOpacity={1} isAnimationActive={false} />
          <ReferenceLine x={etapa.saida.valor} stroke="#c2410c" strokeWidth={2} strokeDasharray="4 2" />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
