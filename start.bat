@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

cd /d "%~dp0"
title AI Cost Control Expert

:: ── 检测虚拟环境 ──
if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    set "PYTHON=python"
)

:menu
cls
echo.
echo   ╔══════════════════════════════════════════════╗
echo   ║       AI Cost Control Expert                 ║
echo   ║       成本控制专家系统                        ║
echo   ╚══════════════════════════════════════════════╝
echo.
echo   [1] 快速启动 (API + Dashboard)
echo   [2] 开发模式 (API + Dashboard + 前端)
echo   [3] 仅启动 API (http://localhost:8000)
echo   [4] 仅启动 Dashboard (http://localhost:8501)
echo   [5] 仅启动前端 (http://localhost:5173)
echo   [6] 运行成本分析
echo   [7] 生成 PDF 报告
echo   [8] 查看项目状态
echo   [9] Docker 启动 (api + dashboard + analyzer)
echo   [C] 清理所有缓存
echo   [Q] 退出
echo.
set /p choice="  请选择 [1-9/C/Q]: "

if /i "%choice%"=="1" goto quick
if /i "%choice%"=="2" goto dev
if /i "%choice%"=="3" goto api
if /i "%choice%"=="4" goto dashboard
if /i "%choice%"=="5" goto frontend
if /i "%choice%"=="6" goto analyze
if /i "%choice%"=="7" goto report
if /i "%choice%"=="8" goto status
if /i "%choice%"=="9" goto docker
if /i "%choice%"=="c" goto clean
if /i "%choice%"=="q" goto end
goto menu

:quick
cls
echo.
echo   AI Cost Control Expert - 快速启动
echo   ==================================
call :clean_pycache
call :launch_api_dashboard
goto end

:dev
cls
echo.
echo   AI Cost Control Expert - 开发模式
echo   ==================================
call :clean_pycache

echo   [启动] API + Dashboard...
start "AI Cost Control - API" "%PYTHON%" app.py --api
start "AI Cost Control - Dashboard" "%PYTHON%" app.py --dashboard

if exist "frontend\package.json" (
    echo   [启动] 前端开发服务器...
    start "AI Cost Control - Frontend" cmd /c "cd /d frontend && npm run dev"
)

echo.
echo   ──────────────────────────────────
echo     API:       http://localhost:8000
echo     Swagger:   http://localhost:8000/docs
echo     Dashboard: http://localhost:8501
echo     前端:       http://localhost:5173
echo   ──────────────────────────────────
echo.
echo   按任意键返回菜单...
pause >nul
goto menu

:api
cls
echo.
echo   AI Cost Control Expert - API
echo   =============================
echo.
call :clean_pycache
echo   API      -^> http://localhost:8000
echo   Swagger  -^> http://localhost:8000/docs
echo.
"%PYTHON%" app.py --api
goto end

:dashboard
cls
echo.
echo   AI Cost Control Expert - Dashboard
echo   ===================================
echo.
call :clean_pycache
echo   Dashboard -^> http://localhost:8501
echo.
"%PYTHON%" app.py --dashboard
goto end

:frontend
cls
echo.
echo   AI Cost Control Expert - 前端
echo   ==============================
echo.
if not exist "frontend\package.json" (
    echo   [错误] frontend\package.json 不存在
    echo   按任意键返回...
    pause >nul
    goto menu
)
if not exist "frontend\node_modules" (
    echo   [安装] 前端依赖...
    cd /d frontend
    call npm install
    cd /d "%~dp0"
)
echo   [启动] Vite 开发服务器...
echo   前端 -^> http://localhost:5173
echo.
cd /d frontend
call npm run dev
cd /d "%~dp0"
goto end

:analyze
cls
echo.
echo   AI Cost Control Expert - 成本分析
echo   ==================================
echo.
call :clean_pycache
"%PYTHON%" app.py --analyze
echo.
echo   按任意键返回菜单...
pause >nul
goto menu

:report
cls
echo.
echo   AI Cost Control Expert - 生成报告
echo   ==================================
echo.
call :clean_pycache
"%PYTHON%" app.py --report
echo.
echo   报告已生成到 data/reports/ 目录
echo   按任意键返回菜单...
pause >nul
goto menu

:status
cls
echo.
call :clean_pycache
"%PYTHON%" app.py --status
echo.
echo   按任意键返回菜单...
pause >nul
goto menu

:docker
cls
echo.
echo   AI Cost Control Expert - Docker 启动
echo   =====================================
echo.
if not exist "docker-compose.yml" (
    echo   [错误] docker-compose.yml 不存在
    pause
    goto menu
)
echo   [启动] Docker 容器 (api + dashboard + analyzer)...
echo.
docker compose up --build
echo.
echo   按任意键返回菜单...
pause >nul
goto menu

:clean
cls
echo.
echo   清理所有缓存...
echo   =================
echo.
call :clean_pycache
if exist ".mypy_cache" (rd /s /q ".mypy_cache" 2>nul && echo   [OK] .mypy_cache)
if exist ".ruff_cache" (rd /s /q ".ruff_cache" 2>nul && echo   [OK] .ruff_cache)
if exist ".pytest_cache" (rd /s /q ".pytest_cache" 2>nul && echo   [OK] .pytest_cache)
if exist "frontend\dist" (rd /s /q "frontend\dist" 2>nul && echo   [OK] frontend\dist)
if exist "frontend\node_modules\.vite" (rd /s /q "frontend\node_modules\.vite" 2>nul && echo   [OK] frontend\.vite)
if exist "data\cost_control.db-shm" (del /q "data\cost_control.db-shm" 2>nul && echo   [OK] DB WAL)
if exist "data\cost_control.db-wal" (del /q "data\cost_control.db-wal" 2>nul && echo   [OK] DB SHM)
echo.
echo   清理完成！按任意键返回菜单...
pause >nul
goto menu

:launch_api_dashboard
echo   [启动] API + Dashboard...
start "AI Cost Control - API" "%PYTHON%" app.py --api
start "AI Cost Control - Dashboard" "%PYTHON%" app.py --dashboard
echo.
echo   ──────────────────────────────────
echo     API:       http://localhost:8000
echo     Swagger:   http://localhost:8000/docs
echo     Dashboard: http://localhost:8501
echo   ──────────────────────────────────
echo.
exit /b

:clean_pycache
for /d /r "%~dp0" %%i in (__pycache__) do @if exist "%%i" rd /s /q "%%i" 2>nul
del /s /q "%~dp0*.pyc" 2>nul
exit /b

:end
endlocal
