@echo off
REM VoiceForge AI - Model Setup Script (Windows)
REM Automates the process of downloading and configuring AI models

setlocal enabledelayedexpansion

echo =========================================
echo VoiceForge AI - Model Setup
echo =========================================
echo.

REM Check prerequisites
echo Checking prerequisites...
echo.

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo [OK] Python %PYTHON_VERSION% found

REM Check pip
pip --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pip not found. Please install pip
    exit /b 1
)
echo [OK] pip found

REM Check GPU
echo.
echo Checking GPU availability...
python -c "import torch; exit(0 if torch.cuda.is_available() else 1)" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] No GPU found. Will use CPU (slower inference)
    set USE_GPU=false
) else (
    for /f "delims=" %%i in ('python -c "import torch; print(torch.cuda.get_device_name(0))"') do set GPU_NAME=%%i
    echo [OK] GPU found: !GPU_NAME!
    set USE_GPU=true
)

echo.
echo =========================================
echo Choose Integration Method
echo =========================================
echo.
echo 1) Mock Mode (No setup required, already working)
echo 2) Llama-2-7b-chat (Recommended for testing, ~13GB download)
echo 3) OpenAI API (Requires API key, no download)
echo 4) Exit
echo.
set /p choice="Enter your choice (1-4): "

if "%choice%"=="1" goto mock_mode
if "%choice%"=="2" goto llama_setup
if "%choice%"=="3" goto openai_setup
if "%choice%"=="4" goto exit_script
echo [ERROR] Invalid choice
exit /b 1

:mock_mode
echo.
echo [OK] Mock mode is already configured!
echo.
echo To start the backend:
echo   cd Backend\orchestrator
echo   uvicorn app.main:app --reload
echo.
echo To start the frontend:
echo   cd clients\web
echo   npm run dev
echo.
goto end

:llama_setup
echo.
echo =========================================
echo Llama-2-7b-chat Setup
echo =========================================
echo.

REM Check if huggingface-cli is installed
huggingface-cli --version >nul 2>&1
if errorlevel 1 (
    echo [INFO] Installing Hugging Face CLI...
    pip install huggingface-hub
    echo [OK] Hugging Face CLI installed
) else (
    echo [OK] Hugging Face CLI already installed
)

REM Check if logged in
echo.
echo [INFO] Checking Hugging Face authentication...
huggingface-cli whoami >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Not logged in to Hugging Face
    echo.
    echo Please login to Hugging Face:
    echo 1. Get your token from: https://huggingface.co/settings/tokens
    echo 2. Run: huggingface-cli login
    echo 3. Paste your token when prompted
    echo.
    pause
) else (
    for /f "delims=" %%i in ('huggingface-cli whoami') do set HF_USER=%%i
    echo [OK] Logged in as: !HF_USER!
)

REM Check license acceptance
echo.
echo [WARNING] Important: You must accept the Llama-2 license
echo Visit: https://huggingface.co/meta-llama/Llama-2-7b-chat-hf
echo Click 'Agree and access repository'
echo.
set /p accepted="Have you accepted the license? (y/n): "

if not "%accepted%"=="y" (
    echo [ERROR] License not accepted. Please accept the license and try again.
    exit /b 1
)

REM Create models directory
echo.
echo [INFO] Creating models directory...
if not exist models mkdir models
echo [OK] Models directory created

REM Download model
echo.
echo [INFO] Downloading Llama-2-7b-chat (~13GB, this will take 10-30 minutes)...
echo.

huggingface-cli download meta-llama/Llama-2-7b-chat-hf --local-dir models\personaplex-7b-v1 --local-dir-use-symlinks False
if errorlevel 1 (
    echo [ERROR] Model download failed
    exit /b 1
)
echo [OK] Model downloaded successfully

REM Install dependencies
echo.
echo [INFO] Installing model dependencies...

if "%USE_GPU%"=="true" (
    echo [INFO] Installing PyTorch with CUDA support...
    pip install torch>=2.0.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
) else (
    echo [INFO] Installing PyTorch CPU version...
    pip install torch>=2.0.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
)

pip install transformers>=4.30.0 accelerate>=0.20.0 sentencepiece>=0.1.99
echo [OK] Dependencies installed

REM Create .env file
echo.
echo [INFO] Creating model server configuration...

if not exist Backend\model-server\llm mkdir Backend\model-server\llm

(
echo # Model Configuration
echo VOICEFORGE_MODEL_LLM_BACKEND=personaplex_transformers
echo VOICEFORGE_MODEL_LLM_MODEL_PATH=models/personaplex-7b-v1
echo VOICEFORGE_MODEL_LLM_MODEL_ID=personaplex-7b-v1
echo.
echo # Performance
echo VOICEFORGE_MODEL_LLM_TIMEOUT_SECONDS=60
echo.
echo # Logging
echo VOICEFORGE_MODEL_LLM_LOG_LEVEL=INFO
echo.
echo # CORS (for local development^)
echo VOICEFORGE_MODEL_LLM_CORS_ALLOW_ORIGINS=http://localhost:5173,http://localhost:3000
echo.
echo # Rate Limiting
echo VOICEFORGE_MODEL_LLM_RATE_LIMIT_RPS=8.0
) > Backend\model-server\llm\.env

echo [OK] Model server configuration created

REM Update orchestrator .env
echo.
echo [INFO] Updating orchestrator configuration...

if exist Backend\orchestrator\.env (
    REM Update existing file
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=api' | Out-File -encoding ASCII Backend\orchestrator\.env"
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://localhost:8001' | Out-File -encoding ASCII Backend\orchestrator\.env"
) else (
    REM Create new file
    copy Backend\orchestrator\.env.example Backend\orchestrator\.env
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=api' | Out-File -encoding ASCII Backend\orchestrator\.env"
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://localhost:8001' | Out-File -encoding ASCII Backend\orchestrator\.env"
)

echo [OK] Orchestrator configuration updated

REM Success message
echo.
echo =========================================
echo [OK] Setup Complete!
echo =========================================
echo.
echo Next steps:
echo.
echo 1. Start the model server (Terminal 1^):
echo    cd Backend\model-server\llm
echo    python -m voiceforge_model_llm.main
echo.
echo 2. Start the orchestrator (Terminal 2^):
echo    cd Backend\orchestrator
echo    uvicorn app.main:app --reload
echo.
echo 3. Start the frontend (Terminal 3^):
echo    cd clients\web
echo    npm run dev
echo.
echo 4. Open browser:
echo    http://localhost:5173
echo.
echo Note: Model loading takes 1-2 minutes on first start
echo.
goto end

:openai_setup
echo.
echo =========================================
echo OpenAI API Setup
echo =========================================
echo.

set /p api_key="Enter your OpenAI API key: "

if "%api_key%"=="" (
    echo [ERROR] API key cannot be empty
    exit /b 1
)

REM Create .env file
echo [INFO] Creating model server configuration...

if not exist Backend\model-server\llm mkdir Backend\model-server\llm

(
echo # OpenAI Configuration
echo VOICEFORGE_MODEL_LLM_BACKEND=openai_compatible
echo VOICEFORGE_MODEL_LLM_MODEL_ID=gpt-3.5-turbo
echo VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_BASE_URL=https://api.openai.com/v1
echo VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_API_KEY=%api_key%
echo VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_CHAT_PATH=/chat/completions
echo.
echo # Performance
echo VOICEFORGE_MODEL_LLM_TIMEOUT_SECONDS=30
echo.
echo # Logging
echo VOICEFORGE_MODEL_LLM_LOG_LEVEL=INFO
echo.
echo # CORS
echo VOICEFORGE_MODEL_LLM_CORS_ALLOW_ORIGINS=http://localhost:5173,http://localhost:3000
) > Backend\model-server\llm\.env

echo [OK] Model server configuration created

REM Update orchestrator .env
echo [INFO] Updating orchestrator configuration...

if exist Backend\orchestrator\.env (
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=api' | Out-File -encoding ASCII Backend\orchestrator\.env"
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://localhost:8001' | Out-File -encoding ASCII Backend\orchestrator\.env"
) else (
    copy Backend\orchestrator\.env.example Backend\orchestrator\.env
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_MODE=api' | Out-File -encoding ASCII Backend\orchestrator\.env"
    powershell -Command "(gc Backend\orchestrator\.env) -replace 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*', 'VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http://localhost:8001' | Out-File -encoding ASCII Backend\orchestrator\.env"
)

echo [OK] Orchestrator configuration updated

REM Success message
echo.
echo =========================================
echo [OK] Setup Complete!
echo =========================================
echo.
echo Next steps:
echo.
echo 1. Start the model server (Terminal 1^):
echo    cd Backend\model-server\llm
echo    python -m voiceforge_model_llm.main
echo.
echo 2. Start the orchestrator (Terminal 2^):
echo    cd Backend\orchestrator
echo    uvicorn app.main:app --reload
echo.
echo 3. Start the frontend (Terminal 3^):
echo    cd clients\web
echo    npm run dev
echo.
echo 4. Open browser:
echo    http://localhost:5173
echo.
goto end

:exit_script
echo Exiting...
exit /b 0

:end
pause
