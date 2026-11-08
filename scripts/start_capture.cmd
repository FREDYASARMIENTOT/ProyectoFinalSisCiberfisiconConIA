@echo off
chcp 65001 >nul
cd /d "D:\Proyectos\ProyectoFinalSisCiberfisiconConIA"
".venv\Scripts\python.exe" "src\captura_facial.py" --port COM11 --shots 5 --verbose
pause
