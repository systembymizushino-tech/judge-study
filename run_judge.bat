@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set FIXBENCH_DIR=%~dp0..\fixbench
set GEMINI_MODEL=gemini-3.5-flash-lite
set GEMINI_PAUSE=4
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
echo Judging 52 candidate fixes with %GEMINI_MODEL% (about 25 minutes)...
%PY% -u -m judge_study judge --max-pairs 6 > results\judge_log.txt 2>&1
%PY% -u -m judge_study analyze >> results\judge_log.txt 2>&1
echo finished >> results\judge_log.txt
type results\judge_log.txt | more
pause
