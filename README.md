# DraftFuzzy

Sistema de inferência fuzzy que estima a faixa e a posição de seleção de jogadores universitários
da NCAA no draft da NBA. Desenvolvido no Trabalho de Conclusão de Curso *Predição de Desempenho no
Draft da NBA por Meio da Lógica Fuzzy* (Engenharia de Computação, UTFPR, campus Toledo), de André
Zambroni Riedel.

O modelo combina cinco entradas (eficiência ofensiva, capacidade defensiva, impacto geral, idade e
adequação ao time) em três sistemas Mamdani encadeados, com 57 regras. A interface web mostra a
nota de cada prospecto e como ela foi obtida, simula o draft e compara o modelo com regressão
linear, Random Forest e um sistema Takagi-Sugeno.

- `backend/`: Python (FastAPI): coleta dos dados, montagem da base, modelo fuzzy, simulação,
  avaliação e API.
- `frontend/`: React + TypeScript (Vite, Recharts).

## Como executar

Requer Python 3.11+ e Node 20+.

No Windows, basta dar dois cliques em `iniciar.bat`: ele instala o que faltar, sobe a API e o
frontend e abre o navegador em http://localhost:5173.

Pelo terminal:

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m draftfuzzy servidor   # API em http://127.0.0.1:8000/docs

# Frontend, em outro terminal
cd frontend
npm install
npm run dev                                     # http://localhost:5173
```

Outros comandos (`python -m draftfuzzy <comando>`):

| Comando | O que faz |
|---|---|
| `coletar` | baixa os dados das fontes para `data/raw/` |
| `base` | monta a base em `data/processed/` |
| `avaliar` | gera `data/processed/avaliacao.json` (cerca de 1,5 min) |
| `tudo` | `coletar`, `base` e `avaliar` |

Testes: `.\.venv\Scripts\python -m pytest` (backend) e `npm test` (frontend).

## Dados

Drafts de 2022 a 2026. Estatísticas da NCAA do [Barttorvik](https://barttorvik.com), drafts e
estatísticas da NBA do [Basketball Reference](https://www.basketball-reference.com) e lista de
inscritos dos comunicados oficiais da [NBA](https://www.nba.com). A base já montada está em
`backend/data/processed/`; os arquivos baixados não fazem parte do repositório.

## Resultado

No teste com o draft de 2026 (calibração com 2022 a 2025), o modelo errou a posição de escolha em
10,9 posições, em média, e obteve correlação de Spearman de 0,802 entre a ordem prevista e a real.

## Licença

O código está sob a licença MIT (arquivo `LICENSE`). Os dados de `backend/data/processed/` derivam
das fontes citadas acima e seguem os termos de uso de cada uma.
