@echo off
rem Starts JotAlong. Gets what it needs first, after asking.
rem Anything you add is passed on, for example: "Start on Windows.bat" doctor
setlocal
title JotAlong
cd /d "%~dp0"
set "PATH=%PATH%;%USERPROFILE%\.local\bin"

where uv >nul 2>nul
if not errorlevel 1 goto choose
echo JotAlong needs uv, a free tool from astral.sh that downloads Python and the other parts.
set "answer=y"
set /p "answer=Install uv now? [Y/n] "
if /i "%answer:~0,1%"=="n" (
    echo Nothing was installed.
    goto failed
)
powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex" <nul
where uv >nul 2>nul
if errorlevel 1 (
    echo uv could not be installed. Check your internet connection and try again.
    goto failed
)

:choose
set "choice=1"
if exist .last-choice set /p choice=<.last-choice
if not "%choice%"=="2" set "choice=1"
set "last=%choice%"
echo.
echo How should JotAlong write your notes?
echo   1  Without AI: takes seconds and works on any computer
echo   2  With AI: explains in new words, needs Ollama and a model of about 3 GB
set /p "choice=Type 1 or 2, or press Enter for %last%: "
if not "%choice%"=="1" if not "%choice%"=="2" set "choice=%last%"
>.last-choice echo %choice%

set "listen=n"
if exist .last-listen set /p listen=<.last-listen
if /i not "%listen%"=="y" set "listen=n"
set "last=%listen%"
echo.
echo Captions give the best notes. Should JotAlong also be able to listen to videos that have none?
echo It turns the sound into text on this computer. The first time, it downloads about 250 MB more.
set /p "listen=Type y or n, or press Enter for %last%: "
if /i not "%listen%"=="y" if /i not "%listen%"=="n" set "listen=%last%"
>.last-listen echo %listen%
set "extras=--extra ocr"
if /i "%listen%"=="y" set "extras=--extra ocr --extra whisper"

if "%choice%"=="2" goto ai
set "edition=jotalong-basic"
set "program=jotalong"
goto start

:ai
set "edition=jotalong-ai"
set "program=jotalong-ai"
where ollama >nul 2>nul
if errorlevel 1 (
    echo Install Ollama from https://ollama.com/download and open it. Then start JotAlong again.
    goto failed
)
ollama list >nul 2>nul
if errorlevel 1 (
    echo Ollama is not running. Open it, then start JotAlong again.
    goto failed
)
ollama list | find ":" >nul
if not errorlevel 1 goto start
set "answer=y"
set /p "answer=Download the model qwen3.5:4b, about 3 GB? It needs more than 8 GB of memory. [Y/n] "
if /i "%answer:~0,1%"=="n" (
    echo Choose a model from docs\hardware.md, then start JotAlong again.
    goto failed
)
ollama pull qwen3.5:4b
if errorlevel 1 (
    echo The model could not be downloaded. Try again.
    goto failed
)

:start
echo.
echo Starting. The first time takes a few minutes, because it downloads what it needs.
echo Leave this window open while you watch. Closing it stops JotAlong.
echo.
uv run --package %edition% %extras% %program% %*
if errorlevel 1 (
    echo JotAlong stopped with an error. The lines above say why.
    goto failed
)
exit /b 0

:failed
echo.
pause
exit /b 1
