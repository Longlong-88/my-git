@echo off
chcp 65001 >nul
title Clean All Caches

echo.
echo   清理 AI Cost Control Expert 所有缓存
echo   ====================================
echo.

cd /d "%~dp0"

echo [1/5] Python __pycache__ 目录...
for /d /r %%i in (__pycache__) do @if exist "%%i" (
    rd /s /q "%%i" 2>nul
)
echo        Done.

echo [2/5] Python .pyc 编译文件...
del /s /q *.pyc 2>nul
echo        Done.

echo [3/5] 工具缓存 (.mypy_cache, .ruff_cache, .pytest_cache)...
if exist .mypy_cache rd /s /q .mypy_cache 2>nul
if exist .ruff_cache rd /s /q .ruff_cache 2>nul
if exist .pytest_cache rd /s /q .pytest_cache 2>nul
echo        Done.

echo [4/5] 前端缓存 + 构建产物...
if exist frontend\dist rd /s /q frontend\dist 2>nul
if exist frontend\node_modules\.vite rd /s /q frontend\node_modules\.vite 2>nul
echo        Done.

echo [5/5] 数据库 WAL/日志/临时文件...
if exist data\cost_control.db-shm del /q data\cost_control.db-shm 2>nul
if exist data\cost_control.db-wal del /q data\cost_control.db-wal 2>nul
if exist data\cost_control.log del /q data\cost_control.log 2>nul
if exist data\openapi_schema.json del /q data\openapi_schema.json 2>nul
if exist test_row.db del /q test_row.db 2>nul
if exist test_row2.db del /q test_row2.db 2>nul
echo        Done.

echo.
echo   ====================================
echo   清理完成！
echo   ====================================
echo.
pause
