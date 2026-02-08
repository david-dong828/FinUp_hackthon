@echo off
REM FinUp Deployment Script for Windows
REM Run this script after logging in to Railway and Vercel

echo === FinUp Deployment Script ===
echo.

REM Check if logged in
echo Checking authentication...
railway whoami
if %ERRORLEVEL% neq 0 (
    echo Please run: railway login
    exit /b 1
)

vercel whoami
if %ERRORLEVEL% neq 0 (
    echo Please run: vercel login
    exit /b 1
)

echo.
echo === Step 1: Deploy API to Railway ===
echo.

REM Link to existing project or create new one
railway link
if %ERRORLEVEL% neq 0 (
    echo Creating new Railway project...
    railway init
)

echo.
echo Please complete these steps in Railway dashboard:
echo 1. Add a PostgreSQL database (New ^> Database ^> PostgreSQL)
echo 2. Set these environment variables:
echo    - FINUP_LLM_PROVIDER=openai
echo    - FINUP_LLM_MODEL=gpt-4o-mini
echo    - OPENAI_API_KEY=your-key
echo    - ALLOWED_ORIGINS=http://localhost:3000
echo    - FINUP_VERSION=v1
echo.
echo DATABASE_URL will be automatically set when you add PostgreSQL.
echo.
pause

REM Deploy API
echo.
echo Deploying API...
railway up

echo.
echo === Step 2: Deploy Frontend to Vercel ===
echo.

cd apps\web

REM Install dependencies
call npm install

REM Deploy to Vercel
echo Deploying frontend...
vercel --prod

echo.
echo === Deployment Complete ===
echo.
echo Next steps:
echo 1. Set NEXT_PUBLIC_API_URL in Vercel dashboard to your Railway API URL
echo 2. Update ALLOWED_ORIGINS in Railway to include your Vercel URL
echo 3. Test the application
echo.
pause
