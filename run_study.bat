@echo off
setlocal
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set FIXBENCH_DIR=%~dp0..\fixbench
set LOG=results\run_log.txt
if not exist .env (
  echo Missing .env file. Create judge-study\.env containing one line:  GEMINI_API_KEY=your-key
  pause
  exit /b 1
)
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
echo === start %date% %time% > %LOG%
echo [1/5] Installing packages...
%PY% -m pip install -q -r requirements.txt pytest >> %LOG% 2>&1
echo [2/5] Generating candidate fixes with Gemini (slow on the free tier)...
%PY% -u -m judge_study generate T001 T002 T003 --n 2 --temps 0.2,0.8,1.2 >> %LOG% 2>&1 || goto fail
echo [3/5] Labelling candidates with hidden tests...
%PY% -u -m judge_study label >> %LOG% 2>&1 || goto fail
echo [4/5] Judging (slow on the free tier)...
%PY% -u -m judge_study judge >> %LOG% 2>&1 || goto fail
echo [5/5] Analyzing...
%PY% -u -m judge_study analyze >> %LOG% 2>&1 || goto fail
echo === done %date% %time% >> %LOG%
echo Done. Results are in results\results.md
pause
exit /b 0
:fail
echo === FAILED %date% %time% >> %LOG%
echo A step failed. Details are at the end of %LOG%
pause
exit /b 1
