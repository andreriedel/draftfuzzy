@echo off
rem ==========================================================================
rem  DraftFuzzy - inicia o sistema com dois cliques.
rem  1. prepara o que faltar (ambiente Python, pacotes do frontend, base de dados);
rem  2. abre a API (FastAPI) e o frontend (Vite) em janelas proprias;
rem  3. abre o navegador em http://localhost:5173.
rem  Para encerrar, feche as duas janelas ("DraftFuzzy - API" e "DraftFuzzy - Frontend").
rem  Obs.: arquivo sem acentos de proposito (o cmd do Windows le mal UTF-8 em .bat).
rem ==========================================================================
setlocal
title DraftFuzzy - inicializacao
set "RAIZ=%~dp0"
set "BACK=%RAIZ%backend"
set "FRONT=%RAIZ%frontend"
set "PY=%BACK%\.venv\Scripts\python.exe"
set "URL_API=http://127.0.0.1:8000/api/saude"

echo.
echo  DraftFuzzy - Predicao de desempenho no draft da NBA por logica fuzzy
echo  ---------------------------------------------------------------------

rem --- 1. Ambiente Python (so na primeira vez) ----------------------------------
if exist "%PY%" goto python_ok
echo  [1/4] Criando o ambiente Python e instalando os pacotes...
where python >nul 2>nul || goto sem_python
python -m venv "%BACK%\.venv" || goto falha
"%PY%" -m pip install -q -r "%BACK%\requirements.txt" || goto falha
goto passo2
:python_ok
echo  [1/4] Ambiente Python ok.

rem --- 2. Pacotes do frontend (so na primeira vez) ------------------------------
:passo2
if exist "%FRONT%\node_modules" goto node_ok
echo  [2/4] Instalando os pacotes do frontend...
where npm >nul 2>nul || goto sem_node
pushd "%FRONT%"
call npm install --silent
if errorlevel 1 (popd & goto falha)
popd
goto passo3
:node_ok
echo  [2/4] Pacotes do frontend ok.

rem --- 3. Base de dados (coleta + base + avaliacao, so se faltar) --------------
:passo3
pushd "%BACK%"
if not exist "data\processed\prospectos.csv" goto montar_base
if not exist "data\processed\avaliacao.json" goto calcular_avaliacao
echo  [3/4] Base de dados ok.
goto passo4
:montar_base
echo  [3/4] Montando a base de dados (coleta com cache; cerca de 5 min na primeira vez)...
"%PY%" -m draftfuzzy tudo
if errorlevel 1 (popd & goto falha)
goto passo4
:calcular_avaliacao
echo  [3/4] Calculando a avaliacao (cerca de 1,5 min)...
"%PY%" -m draftfuzzy avaliar
if errorlevel 1 (popd & goto falha)

rem --- 4. Servidores -----------------------------------------------------------
:passo4
popd
echo  [4/4] Iniciando a API e o frontend...
curl.exe -s -o nul "%URL_API%" 2>nul
if errorlevel 1 (
    start "DraftFuzzy - API" /D "%BACK%" cmd /k ""%PY%" -m draftfuzzy servidor"
) else (
    echo        A API ja estava rodando; usando a existente.
)
start "DraftFuzzy - Frontend" /D "%FRONT%" cmd /k "npm run dev"

rem Espera a API responder (carregar a base leva alguns segundos), ate 60 s
set /a TENTATIVAS=0
:espera
curl.exe -s -o nul "%URL_API%" 2>nul
if not errorlevel 1 goto pronto
set /a TENTATIVAS+=1
if %TENTATIVAS% geq 60 goto demorou
timeout /t 1 /nobreak >nul
goto espera

:demorou
echo  AVISO: a API demorou a responder; confira a janela "DraftFuzzy - API".
goto abrir
:pronto
echo        API pronta em http://127.0.0.1:8000/docs
:abrir
timeout /t 2 /nobreak >nul
start "" http://localhost:5173
echo.
echo  Sistema aberto no navegador: http://localhost:5173
echo  Para encerrar, feche as janelas "DraftFuzzy - API" e "DraftFuzzy - Frontend".
echo  Esta janela fecha sozinha em 10 s.
timeout /t 10 >nul
exit /b 0

:sem_python
echo  ERRO: Python nao encontrado no PATH. Instale o Python 3.11 ou mais novo.
goto falha
:sem_node
echo  ERRO: Node.js nao encontrado no PATH. Instale o Node 20 ou mais novo.
:falha
echo.
echo  Falha na inicializacao. Leia a mensagem acima.
pause
exit /b 1
