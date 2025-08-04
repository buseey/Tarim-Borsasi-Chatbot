#!/bin/bash

# Start script for Tarim Borsasi Chatbot API

echo "🌾 TÜRİB Tarımsal Borsa Danışmanı API Başlatılıyor..."
echo "===================================================="

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment bulunamadı!"
    echo "📦 Önce kurulum scriptini çalıştırın: ./setup.sh"
    exit 1
fi

# Activate virtual environment
echo "🔄 Virtual environment aktifleştiriliyor..."
source venv/bin/activate

# Check if dependencies are installed
if ! python -c "import fastapi" 2>/dev/null; then
    echo "❌ Gerekli paketler yüklü değil!"
    echo "📦 Kurulum scriptini çalıştırın: ./setup.sh"
    exit 1
fi

# Start the API
echo "🚀 API başlatılıyor..."
echo "📍 Adres: http://localhost:8000"
echo "📚 Dokümantasyon: http://localhost:8000/docs"
echo "🛑 Durdurmak için: Ctrl+C"
echo ""

python main.py