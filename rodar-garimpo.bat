@echo off
REM Duplo clique para rodar o garimpo no Windows (ou agende no Agendador de Tarefas)
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python robo\garimpo.py
start "" "relatorios\%date:~6,4%-%date:~3,2%-%date:~0,2%\resumo.html"
