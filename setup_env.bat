@echo off
echo ============================================
echo Urban Flood Detection System - Setup
echo ============================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

echo [1/5] Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment
    pause
    exit /b 1
)

echo [2/5] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/5] Upgrading pip...
python -m pip install --upgrade pip

echo [4/5] Installing PyTorch with CUDA support...
echo Installing PyTorch for CUDA 12.1 (NVIDIA GPU)...
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

echo [5/5] Installing other dependencies...
pip install -r requirements.txt

echo.
echo ============================================
echo Setup completed successfully!
echo ============================================
echo.
echo To activate the environment, run:
echo   venv\Scripts\activate
echo.
echo To verify GPU support, run:
echo   python -c "import torch; print('CUDA available:', torch.cuda.is_available())"
echo.
pause
