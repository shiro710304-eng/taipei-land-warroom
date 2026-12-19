@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Taipei Land Warroom - Smart GitHub Push

:: ========================================================
:: [CONFIG] Change REPO_URL when migrating to official Gov GitHub
:: ========================================================
set "REPO_URL=https://github.com/shiro710304-eng/taipei-land-warroom.git"

where git >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Git for Windows is not installed!
    echo Please install from https://git-scm.com/download/win
    pause
    exit /b 1
)

echo ========================================================
echo  Folder: %cd%
echo  Target: %REPO_URL%
echo ========================================================

:: 1. Init or Sync Remote
if not exist ".git" (
    echo.
    echo [1/5] First time setup: Initializing local Git repo...
    git init
    git branch -M main
    git remote add origin "%REPO_URL%"
) else (
    git remote set-url origin "%REPO_URL%"
    echo.
    echo [1/5] Syncing latest changes from GitHub...
    git pull --rebase --autostash origin main
    if errorlevel 1 (
        echo [WARN] Pull failed or remote branch is empty. Continuing...
    )
)

:: 2. Optional: Drag-and-drop .zip extraction
set "DEFAULT_MSG=Update warroom files"
if not "%~1"=="" (
    if /I "%~x1"==".zip" (
        echo.
        echo [ZIP] Extracting %~nx1 ...
        powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%~f1' -DestinationPath '%~dp0' -Force"
        if errorlevel 1 (
            echo [ERROR] Failed to extract zip file!
            pause
            exit /b 1
        )
        set "DEFAULT_MSG=Update %~n1"
    ) else (
        echo [ERROR] Only .zip files are supported for drag-and-drop.
        pause
        exit /b 1
    )
)

:: 3. JS Syntax Check (node --check)
echo.
echo [2/5] Checking modified JS files...
where node >nul 2>nul
if errorlevel 1 (
    echo [INFO] Node.js not found, skipping JS syntax check.
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$err = 0; $lines = git -c core.quotepath=false status --porcelain -uall; foreach ($line in $lines) { if ($line.Length -gt 3 -and $line.Substring(0,2) -notmatch 'D') { $p = $line.Substring(3).Trim().Trim([char]34); if ($p -match ' -> ') { $p = ($p -split ' -> ')[-1].Trim([char]34) }; if ($p -like '*.js' -and (Test-Path -LiteralPath $p)) { Write-Host ('  Check: ' + $p); & node --check $p; if ($LASTEXITCODE -ne 0) { $err = 1 } } } }; exit $err"
    if errorlevel 1 (
        echo.
        echo [ERROR] JS syntax check failed! Push aborted.
        pause
        exit /b 1
    )
    echo [OK] JS syntax check passed.
)

:: 4. Security Guard: Block accidental API Key leak to Public Repo
echo.
echo [3/5] Running security check (API key leak guard)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$hit = 0; $files = Get-ChildItem -File -Recurse -Include *.js,*.html,*.json,*.yaml,*.md; foreach ($f in $files) { if ($f.FullName -notmatch '\\.git\\') { $c = Get-Content -Raw -LiteralPath $f.FullName -ErrorAction SilentlyContinue; if ($c -match 'AIzaSy[0-9A-Za-z_-]{30,}') { Write-Host ('  [LEAK] Possible Gemini API Key in: ' + $f.Name); $hit = 1 } } }; exit $hit"
if errorlevel 1 (
    echo.
    echo [BLOCKED] Sensitive API key detected! Push aborted for security.
    pause
    exit /b 1
)
echo [OK] Security check passed.

:: 5. Show Changes & Abort if Clean
echo.
echo [4/5] Changed files:
git status -s

for /f %%i in ('git status --porcelain ^| find /c /v ""') do set "CHG_CNT=%%i"
if "!CHG_CNT!"=="0" (
    echo.
    echo [INFO] Everything is up to date. No changes to push.
    pause
    exit /b 0
)

echo.
set "MSG="
set /p "MSG=Commit message (Press Enter for '!DEFAULT_MSG!'): "
if "!MSG!"=="" set "MSG=!DEFAULT_MSG!"

echo.
echo [5/5] Committing and pushing to GitHub...
git add -A
git commit -m "!MSG!"
if errorlevel 1 (
    echo [ERROR] Commit failed. Make sure git user.name and user.email are configured.
    pause
    exit /b 1
)

git push -u origin main
if errorlevel 1 (
    echo [ERROR] Push failed. Please check your network or GitHub login.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo  SUCCESS! GitHub Pages will update in ~1 minute.
echo ========================================================
pause