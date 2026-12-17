import { useEffect, useState } from "react";
import { api, type Ano } from "./api";
import Avaliacao from "./paginas/Avaliacao";
import Modelo from "./paginas/Modelo";
import Prospectos from "./paginas/Prospectos";
import Simulacao from "./paginas/Simulacao";

const ABAS = [
  { id: "prospectos", nome: "Prospectos" },
  { id: "simulacao", nome: "Simulação do draft" },
  { id: "avaliacao", nome: "Avaliação" },
  { id: "modelo", nome: "Modelo fuzzy" },
] as const;

type Aba = (typeof ABAS)[number]["id"];

// A aba ativa fica no endereço (ex.: #simulacao), para poder compartilhar links
function abaDoEndereco(): Aba {
  const hash = window.location.hash.slice(1);
  return ABAS.some((a) => a.id === hash) ? (hash as Aba) : "prospectos";
}

export default function App() {
  const [aba, setAbaEstado] = useState<Aba>(abaDoEndereco);
  const setAba = (nova: Aba) => {
    setAbaEstado(nova);
    window.history.replaceState(null, "", `#${nova}`);
  };
  // Acompanha mudanças manuais no endereço (ex.: digitar #avaliacao ou voltar no navegador)
  useEffect(() => {
    const aoMudar = () => setAbaEstado(abaDoEndereco());
    window.addEventListener("hashchange", aoMudar);
    return () => window.removeEventListener("hashchange", aoMudar);
  }, []);
  const [anos, setAnos] = useState<Ano[]>([]);
  const [ano, setAno] = useState<number | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api
      .anos()
      .then((lista) => {
        setAnos(lista);
        setAno(lista[lista.length - 1]?.ano ?? null);
      })
      .catch((e: Error) => setErro(e.message));
  }, []);

  const usaAno = aba === "prospectos" || aba === "simulacao";

  return (
    <div className="app">
      <header className="cabecalho">
        <div>
          <span className="sobretitulo">UTFPR Toledo · Engenharia de Computação · Trabalho de Conclusão de Curso</span>
          <h1>Draft Board <em>Fuzzy</em></h1>
          <p className="sub">
            Faixa e posição de seleção de prospectos da NCAA no draft da NBA, por um sistema de inferência fuzzy
            explicável regra a regra.
          </p>
        </div>
        {usaAno && anos.length > 0 && (
          <label className="seletor-ano">
            <span>Draft</span>
            <select value={ano ?? ""} onChange={(e) => setAno(Number(e.target.value))}>
              {anos.map((a) => (
                <option key={a.ano} value={a.ano}>
                  {a.ano} {a.teste ? "(teste)" : ""}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>

      <nav className="abas" role="tablist">
        {ABAS.map((a, i) => (
          <button key={a.id} role="tab" aria-selected={aba === a.id} className={aba === a.id ? "ativa" : ""}
            onClick={() => setAba(a.id)}>
            <span className="aba-num" aria-hidden="true">{String(i + 1).padStart(2, "0")}</span>
            {a.nome}
          </button>
        ))}
      </nav>

      <main>
        {erro && (
          <div className="erro">
            Não foi possível falar com o backend: {erro}. Ele está rodando em http://127.0.0.1:8000?
          </div>
        )}
        {ano !== null && aba === "prospectos" && (
          <Prospectos ano={ano} />
        )}
        {ano !== null && aba === "simulacao" && <Simulacao ano={ano} />}
        {aba === "avaliacao" && <Avaliacao />}
        {aba === "modelo" && <Modelo />}
      </main>
    </div>
  );
}
