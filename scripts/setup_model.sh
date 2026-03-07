#!/bin/bash
# VoiceForge AI - Model Setup Script
# Automates the process of downloading and configuring AI models

set -e

echo "========================================="
echo "VoiceForge AI - Model Setup"
echo "========================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_info() {
    echo -e "ℹ $1"
}

# Check prerequisites
echo "Checking prerequisites..."
echo ""

# Check Python version
if ! command -v python &> /dev/null; then
    print_error "Python not found. Please install Python 3.10+"
    exit 1
fi

PYTHON_VERSION=$(python -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
print_success "Python $PYTHON_VERSION found"

# Check pip
if ! command -v pip &> /dev/null; then
    print_error "pip not found. Please install pip"
    exit 1
fi
print_success "pip found"

# Check disk space
AVAILABLE_SPACE=$(df -BG . | tail -1 | awk '{print $4}' | sed 's/G//')
if [ "$AVAILABLE_SPACE" -lt 20 ]; then
    print_warning "Low disk space: ${AVAILABLE_SPACE}GB available (20GB+ recommended)"
else
    print_success "Disk space: ${AVAILABLE_SPACE}GB available"
fi

# Check GPU
echo ""
echo "Checking GPU availability..."
if python -c "import torch; exit(0 if torch.cuda.is_available() else 1)" 2>/dev/null; then
    GPU_NAME=$(python -c "import torch; print(torch.cuda.get_device_name(0))" 2>/dev/null)
    print_success "GPU found: $GPU_NAME"
    USE_GPU=true
else
    print_warning "No GPU found. Will use CPU (slower inference)"
    USE_GPU=false
fi

echo ""
echo "========================================="
echo "Choose Integration Method"
echo "========================================="
echo ""
echo "1) Mock Mode (No setup required, already working)"
echo "2) Llama-2-7b-chat (Recommended for testing, ~13GB download)"
echo "3) OpenAI API (Requires API key, no download)"
echo "4) Exit"
echo ""
read -p "Enter your choice (1-4): " choice

case $choice in
    1)
        echo ""
        print_success "Mock mode is already configured!"
        echo ""
        echo "To start the backend:"
        echo "  cd Backend/orchestrator"
        echo "  uvicorn app.main:app --reload"
        echo ""
        echo "To start the frontend:"
        echo "  cd clients/web"
        echo "  npm run dev"
        echo ""
        exit 0
        ;;
    2)
        echo ""
        echo "========================================="
        echo "Llama-2-7b-chat Setup"
        echo "========================================="
        echo ""
        
        # Check if huggingface-cli is installed
        if ! command -v huggingface-cli &> /dev/null; then
            print_info "Installing Hugging Face CLI..."
            pip install huggingface-hub
            print_success "Hugging Face CLI installed"
        else
            print_success "Hugging Face CLI already installed"
        fi
        
        # Check if logged in
        echo ""
        print_info "Checking Hugging Face authentication..."
        if ! huggingface-cli whoami &> /dev/null; then
            print_warning "Not logged in to Hugging Face"
            echo ""
            echo "Please login to Hugging Face:"
            echo "1. Get your token from: https://huggingface.co/settings/tokens"
            echo "2. Run: huggingface-cli login"
            echo "3. Paste your token when prompted"
            echo ""
            read -p "Press Enter after logging in..."
        else
            HF_USER=$(huggingface-cli whoami | head -1)
            print_success "Logged in as: $HF_USER"
        fi
        
        # Check license acceptance
        echo ""
        print_warning "Important: You must accept the Llama-2 license"
        echo "Visit: https://huggingface.co/meta-llama/Llama-2-7b-chat-hf"
        echo "Click 'Agree and access repository'"
        echo ""
        read -p "Have you accepted the license? (y/n): " accepted
        
        if [ "$accepted" != "y" ]; then
            print_error "License not accepted. Please accept the license and try again."
            exit 1
        fi
        
        # Create models directory
        echo ""
        print_info "Creating models directory..."
        mkdir -p models
        print_success "Models directory created"
        
        # Download model
        echo ""
        print_info "Downloading Llama-2-7b-chat (~13GB, this will take 10-30 minutes)..."
        echo ""
        
        if huggingface-cli download meta-llama/Llama-2-7b-chat-hf \
            --local-dir models/personaplex-7b-v1 \
            --local-dir-use-symlinks False; then
            print_success "Model downloaded successfully"
        else
            print_error "Model download failed"
            exit 1
        fi
        
        # Install dependencies
        echo ""
        print_info "Installing model dependencies..."
        
        if [ "$USE_GPU" = true ]; then
            print_info "Installing PyTorch with CUDA support..."
            pip install torch>=2.0.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
        else
            print_info "Installing PyTorch CPU version..."
            pip install torch>=2.0.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu
        fi
        
        pip install transformers>=4.30.0 accelerate>=0.20.0 sentencepiece>=0.1.99
        print_success "Dependencies installed"
        
        # Create .env file
        echo ""
        print_info "Creating model server configuration..."
        
        cat > Backend/model-server/llm/.env << EOF
# Model Configuration
VOICEFORGE_MODEL_LLM_BACKEND=personaplex_transformers
VOICEFORGE_MODEL_LLM_MODEL_PATH=models/personaplex-7b-v1
VOICEFORGE_MODEL_LLM_MODEL_ID=personaplex-7b-v1

# Performance
VOICEFORGE_MODEL_LLM_TIMEOUT_SECONDS=60

# Logging
VOICEFORGE_MODEL_LLM_LOG_LEVEL=INFO

# CORS (for local development)
VOICEFORGE_MODEL_LLM_CORS_ALLOW_ORIGINS=http://localhost:5173,http://localhost:3000

# Rate Limiting
VOICEFORGE_MODEL_LLM_RATE_LIMIT_RPS=8.0
EOF
        
        print_success "Model server configuration created"
        
        # Update orchestrator .env
        echo ""
        print_info "Updating orchestrator configuration..."
        
        if [ -f Backend/orchestrator/.env ]; then
            # Update existing file
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*/VOICEFORGE_CONVERSATION_INFERENCE_MODE=api/' Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http:\/\/localhost:8001/' Backend/orchestrator/.env
            rm Backend/orchestrator/.env.bak
        else
            # Create new file
            cp Backend/orchestrator/.env.example Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*/VOICEFORGE_CONVERSATION_INFERENCE_MODE=api/' Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http:\/\/localhost:8001/' Backend/orchestrator/.env
            rm Backend/orchestrator/.env.bak
        fi
        
        print_success "Orchestrator configuration updated"
        
        # Success message
        echo ""
        echo "========================================="
        print_success "Setup Complete!"
        echo "========================================="
        echo ""
        echo "Next steps:"
        echo ""
        echo "1. Start the model server (Terminal 1):"
        echo "   cd Backend/model-server/llm"
        echo "   python -m voiceforge_model_llm.main"
        echo ""
        echo "2. Start the orchestrator (Terminal 2):"
        echo "   cd Backend/orchestrator"
        echo "   uvicorn app.main:app --reload"
        echo ""
        echo "3. Start the frontend (Terminal 3):"
        echo "   cd clients/web"
        echo "   npm run dev"
        echo ""
        echo "4. Open browser:"
        echo "   http://localhost:5173"
        echo ""
        echo "Note: Model loading takes 1-2 minutes on first start"
        echo ""
        ;;
    3)
        echo ""
        echo "========================================="
        echo "OpenAI API Setup"
        echo "========================================="
        echo ""
        
        read -p "Enter your OpenAI API key: " api_key
        
        if [ -z "$api_key" ]; then
            print_error "API key cannot be empty"
            exit 1
        fi
        
        # Create .env file
        print_info "Creating model server configuration..."
        
        cat > Backend/model-server/llm/.env << EOF
# OpenAI Configuration
VOICEFORGE_MODEL_LLM_BACKEND=openai_compatible
VOICEFORGE_MODEL_LLM_MODEL_ID=gpt-3.5-turbo
VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_BASE_URL=https://api.openai.com/v1
VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_API_KEY=$api_key
VOICEFORGE_MODEL_LLM_OPENAI_COMPATIBLE_CHAT_PATH=/chat/completions

# Performance
VOICEFORGE_MODEL_LLM_TIMEOUT_SECONDS=30

# Logging
VOICEFORGE_MODEL_LLM_LOG_LEVEL=INFO

# CORS
VOICEFORGE_MODEL_LLM_CORS_ALLOW_ORIGINS=http://localhost:5173,http://localhost:3000
EOF
        
        print_success "Model server configuration created"
        
        # Update orchestrator .env
        print_info "Updating orchestrator configuration..."
        
        if [ -f Backend/orchestrator/.env ]; then
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*/VOICEFORGE_CONVERSATION_INFERENCE_MODE=api/' Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http:\/\/localhost:8001/' Backend/orchestrator/.env
            rm Backend/orchestrator/.env.bak
        else
            cp Backend/orchestrator/.env.example Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_MODE=.*/VOICEFORGE_CONVERSATION_INFERENCE_MODE=api/' Backend/orchestrator/.env
            sed -i.bak 's/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=.*/VOICEFORGE_CONVERSATION_INFERENCE_BASE_URL=http:\/\/localhost:8001/' Backend/orchestrator/.env
            rm Backend/orchestrator/.env.bak
        fi
        
        print_success "Orchestrator configuration updated"
        
        # Success message
        echo ""
        echo "========================================="
        print_success "Setup Complete!"
        echo "========================================="
        echo ""
        echo "Next steps:"
        echo ""
        echo "1. Start the model server (Terminal 1):"
        echo "   cd Backend/model-server/llm"
        echo "   python -m voiceforge_model_llm.main"
        echo ""
        echo "2. Start the orchestrator (Terminal 2):"
        echo "   cd Backend/orchestrator"
        echo "   uvicorn app.main:app --reload"
        echo ""
        echo "3. Start the frontend (Terminal 3):"
        echo "   cd clients/web"
        echo "   npm run dev"
        echo ""
        echo "4. Open browser:"
        echo "   http://localhost:5173"
        echo ""
        ;;
    4)
        echo "Exiting..."
        exit 0
        ;;
    *)
        print_error "Invalid choice"
        exit 1
        ;;
esac
