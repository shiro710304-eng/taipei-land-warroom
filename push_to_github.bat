@echo off
cd /d "%~dp0"
title Taipei Land Warroom - GitHub Push

set "REPO_URL=https://github.com/shiro710304-eng/taipei-land-warroom.git"

echo ========================================================
echo  Folder: %cd%
echo  Target: %REPO_URL%
echo ========================================================
echo.

if not exist ".git" (
    echo [Init] Creating local Git repository...
    git init
    git branch -M main
    git remote add origin "%REPO_URL%"
) else (
    git remote set-url origin "%REPO_URL%"
)

echo [1/3] Adding all files...
git add .

echo.
set /p "COMMIT_MSG=Commit message (Press Enter for default 'Update files'): "
if "%COMMIT_MSG%"=="" set "COMMIT_MSG=Update files"

echo.
echo [2/3] Committing changes...
git commit -m "%COMMIT_MSG%"

echo.
echo [3/3] Pushing to GitHub...
git push -u origin main

echo.
echo ========================================================
echo  Done! Check above for any errors.
echo ========================================================
pause