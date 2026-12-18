@echo off
rem Exportador diario MT5 -> Mesa (v1.00). Chamado pelo Agendador de Tarefas.
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 exportar_diario.py %*
) else (
  python exportar_diario.py %*
)
