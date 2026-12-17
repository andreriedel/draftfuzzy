// Componentes visuais reutilizados pelas páginas

import { useId, type ReactNode } from "react";
import type { Faixa } from "./api";
import { COR_FAIXA } from "./util";

/** Ícone "i" com um texto explicativo que aparece ao passar o mouse, focar ou tocar. */
export function Dica({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  const id = useId();
  return (
    <span className="dica">
      <button type="button" className="dica-botao" aria-label={rotulo} aria-describedby={id}>i</button>
      <span role="tooltip" id={id} className="dica-texto">{children}</span>
    </span>
  );
}

export function SeloFaixa({ faixa }: { faixa: Faixa }) {
  return (
    <span className={`selo ${faixa === "não selecionado" ? "vazado" : ""}`} style={{ background: COR_FAIXA[faixa] }}>
      {faixa}
    </span>
  );
}

export function BarraPercentil({ valor }: { valor: number }) {
  return (
    <div className="barra" title={`percentil ${valor.toFixed(1)}`}>
      <span className="barra-valor">{Math.round(valor)}</span>
      <div className="barra-trilho">
        <div className={`barra-cheia ${valor >= 80 ? "alto" : ""}`}
          style={{ width: `${Math.max(0, Math.min(100, valor))}%` }} />
      </div>
    </div>
  );
}

export function BarraFaixas({ prob }: { prob: Record<Faixa, number> }) {
  const faixas = Object.keys(COR_FAIXA) as Faixa[];
  return (
    <div className="barra-faixas" role="img"
      aria-label={faixas.map((f) => `${f}: ${Math.round(prob[f] * 100)}%`).join(", ")}>
      {faixas.map((f) =>
        prob[f] > 0 ? (
          <div key={f} style={{ width: `${prob[f] * 100}%`, background: COR_FAIXA[f] }}
            title={`${f}: ${Math.round(prob[f] * 100)}%`} />
        ) : null,
      )}
    </div>
  );
}

export function Legenda() {
  return (
    <div className="legenda">
      {(Object.keys(COR_FAIXA) as Faixa[]).map((f) => (
        <span key={f}>
          <i style={{ background: COR_FAIXA[f] }} /> {f}
        </span>
      ))}
    </div>
  );
}

export function Cartao({ titulo, valor, nota }: { titulo: string; valor: string; nota?: string }) {
  return (
    <div className="cartao">
      <div className="cartao-titulo">{titulo}</div>
      <div className="cartao-valor">{valor}</div>
      {nota && <div className="cartao-nota">{nota}</div>}
    </div>
  );
}

export function Carregando() {
  return <div className="carregando">Carregando…</div>;
}
