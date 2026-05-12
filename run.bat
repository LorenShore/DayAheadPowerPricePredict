@echo off
chcp 65001 >nul
title 日前电价预测系统

echo ========================================
echo   日前电价预测系统启动
echo ========================================
echo.

cd /d "%~dp0"

echo [1/2] 启动后端API服务 (端口 8000)...
start "API服务" cmd /k "python api.py"

echo 等待3秒...
timeout /t 3 /nobreak >nul

echo [2/2] 启动前端服务 (端口 5173)...
cd frontend
start "前端服务" cmd /k "npm run dev"

echo.
echo ========================================
echo   启动完成!
echo   API文档: http://localhost:8000/docs
echo   前端页面: http://localhost:5173
echo ========================================
echo.
echo 关闭此窗口不会停止服务
pause