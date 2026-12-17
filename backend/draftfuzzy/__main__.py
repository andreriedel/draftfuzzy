# Linha de comando do protótipo.

import sys

import pandas as pd

AJUDA = "\n".join([
    "Linha de comando do protótipo.",
    "",
    "python -m draftfuzzy coletar    baixa as fontes de dados (com cache)",
    "python -m draftfuzzy base       monta data/processed a partir dos dados brutos",
    "python -m draftfuzzy avaliar    avalia o sistema e os baselines",
    "python -m draftfuzzy tudo       as três etapas acima",
    "python -m draftfuzzy servidor   inicia a API em http://127.0.0.1:8000",
])


def main(argv):
    comando = argv[0] if argv else "ajuda"
    pd.set_option("display.width", 200)
    if comando in ("coletar", "tudo"):
        from . import coleta
        coleta.baixar_tudo()
    if comando in ("base", "tudo"):
        from . import base
        print(base.construir())
    if comando in ("avaliar", "tudo"):
        from . import avaliacao
        tab, _ = avaliacao.executar()
        principais = ["acuracia_balanceada", "mae_escolha", "spearman_escolha"]
        print("\n== Teste no draft de 2026 (calibração/treino em 2022-2025)\n", tab["holdout"].round(3).to_string())
        print("\n== Intervalos de confiança de 95% no teste de 2026 (bootstrap, escolhidos)\n",
              tab["bootstrap"].round(3).to_string())
        print("\n== Diferença de MAE em relação ao Mamdani (positiva = Mamdani melhor)\n",
              tab["bootstrap_diferencas"].round(3).to_string())
        print("\n== Validação cruzada por ano (média dos 5 drafts)\n", tab["cv"].round(3).to_string())
        print("\n== Validação cruzada: desvio-padrão entre os anos\n", tab["cv_desvio"][principais].round(3).to_string())
        print("\n== Validação cruzada: MAE em cada ano de teste\n", tab["mae_por_ano"].round(1).to_string())
        print("\n== Combinações de operadores (validação por ano em 2022-2025)\n",
              tab["operadores"][["conectivo_e", "implicacao", "agregacao", "adotado", "maior_queda", *principais]]
              .round(3).to_string(index=False))
        print("\n== Correlação com o VORP por temporada na NBA (drafts 2022-2025)\n", tab["nba"].round(3).to_string())
        print("\n== Simulação do draft (média dos 5 drafts)\n", tab["simulacao"].round(3).to_string())
        print("\n== Efeito da lista de prospectos (vazamento do resultado do draft)\n",
              tab["listas"].set_index(["protocolo", "modelo", "lista"]).sort_index()
                    [["prospectos", *principais]].round(3).to_string())
    if comando == "servidor":
        import uvicorn
        uvicorn.run("draftfuzzy.api:app", host="127.0.0.1", port=8000)
    if comando not in ("coletar", "base", "avaliar", "tudo", "servidor"):
        print(AJUDA)


if __name__ == "__main__":
    main(sys.argv[1:])
