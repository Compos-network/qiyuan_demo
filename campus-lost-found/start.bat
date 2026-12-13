@echo off
chcp 65001 >nul
setlocal
title 校园失物招领 - 一键启动
cd /d "%~dp0"

echo.
echo ============================================
echo    校园失物招领   本地一键启动
echo ============================================
echo.

rem ---------- 1. 检查 Node.js ----------
where node >nul 2>nul
if errorlevel 1 (
    echo [出错] 这台电脑没找到 Node.js。
    echo        请先到 https://nodejs.org/ 安装，装完重新双击本脚本。
    echo.
    pause
    exit /b 1
)
for /f "delims=" %%v in ('node -v') do set "NODE_VER=%%v"
echo [1/5] Node.js 已安装：%NODE_VER%

rem ---------- 2. 检查 MySQL 服务 ----------
sc query MySQL80 >nul 2>nul
if errorlevel 1 (
    echo [警告] 没找到名为 MySQL80 的服务，请确认本机 MySQL 的服务名。
) else (
    sc query MySQL80 | find "RUNNING" >nul
    if errorlevel 1 (
        echo [2/5] MySQL80 没在运行，正在尝试启动...
        net start MySQL80 >nul 2>nul
        if errorlevel 1 (
            echo [警告] MySQL80 启动失败，请右键以管理员身份运行本脚本，或手动启动服务。
        ) else (
            echo        MySQL80 已启动
        )
    ) else (
        echo [2/5] MySQL80 正在运行
    )
)

rem ---------- 3. 检查依赖 ----------
if exist "backend\node_modules" (
    echo [3/5] 后端依赖已就绪
) else (
    echo [3/5] 首次运行，正在安装后端依赖，要等一会儿...
    pushd backend
    call npm install
    popd
)

if exist "frontend\node_modules" (
    echo       前端依赖已就绪
) else (
    echo       首次运行，正在安装前端依赖，要等一会儿...
    pushd frontend
    call npm install
    popd
)

rem ---------- 4. 检查数据库和表 ----------
echo [4/5] 检查数据库和表...
pushd backend
node setup.js
if errorlevel 1 (
    echo [警告] 数据库没准备好，后端可能连不上。
    echo        检查一下 MySQL 有没有启动、config.js 里的密码对不对。
)
popd

rem ---------- 已经跑起来的情况 ----------
set "BACK_UP=0"
set "FRONT_UP=0"
netstat -an | findstr ":3001 " | findstr "LISTENING" >nul
if not errorlevel 1 set "BACK_UP=1"
netstat -an | findstr ":21800 " | findstr "LISTENING" >nul
if not errorlevel 1 set "FRONT_UP=1"

if "%BACK_UP%"=="1" if "%FRONT_UP%"=="1" (
    echo.
    echo [提示] 前后端已经在运行，直接帮你打开页面。
    start "" "http://127.0.0.1:21800/"
    echo        想重启就先关掉「失物招领-后端」「失物招领-前端」两个窗口，再运行本脚本。
    echo.
    pause
    exit /b 0
)

rem ---------- 5. 启动前后端 ----------
echo [5/5] 启动后端和前端...
start "失物招领-后端" /d "%~dp0backend" cmd /k "node server.js"
start "失物招领-前端" /d "%~dp0frontend" cmd /k "npm run dev"

echo.
echo 正在等前端起来，最多 30 秒...
set /a COUNT=0

:WAIT_LOOP
netstat -an | findstr ":21800 " | findstr "LISTENING" >nul
if not errorlevel 1 goto READY
set /a COUNT+=1
if %COUNT% GEQ 30 goto TIMEOUT
ping -n 2 127.0.0.1 >nul
goto WAIT_LOOP

:READY
echo 前端已就绪，正在打开浏览器。
start "" "http://127.0.0.1:21800/"
goto DONE

:TIMEOUT
echo [警告] 等了 30 秒前端还没起来。
echo        去看「失物招领-前端」那个窗口，里面会写具体报错。

:DONE
echo.
echo --------------------------------------------
echo  后端：3001    前端：21800
echo  数据：MySQL 的 lost_found 库
echo  用完关掉「失物招领-后端」「失物招领-前端」两个窗口就行。
echo --------------------------------------------
echo.
pause
exit /b 0
