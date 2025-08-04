#!/bin/bash

# Setup script for Tarim Borsasi Chatbot API

echo "🌾 TÜRİB Tarımsal Borsa Danışmanı - Kurulum Scripti"
echo "=================================================="

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 bulunamadı. Lütfen Python 3.10 veya üzeri yükleyin."
    exit 1
fi

echo "✅ Python sürümü: $(python3 --version)"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "📦 Virtual environment oluşturuluyor..."
    python3 -m venv venv
    echo "✅ Virtual environment oluşturuldu"
else
    echo "✅ Virtual environment mevcut"
fi

# Activate virtual environment
echo "🔄 Virtual environment aktifleştiriliyor..."
source venv/bin/activate

# Upgrade pip
echo "📦 pip güncelleniyor..."
pip install --upgrade pip

# Install requirements
echo "📦 Gerekli paketler yükleniyor..."
pip install -r requirements.txt

# Check if .env file exists
ENV_PATH="../root/.env"
if [ ! -f "$ENV_PATH" ]; then
    echo ""
    echo "⚠️  UYARI: $ENV_PATH dosyası bulunamadı!"
    echo "📝 Lütfen root/.env dosyasını oluşturun ve şu API key'leri ekleyin:"
    echo "   - OPENROUTER_API_KEY"
    echo "   - OPENWEATHER_API_KEY"
    echo "   - BRAVE_API_KEY"
    echo ""
    echo "Örnek .env dosyası:"
    echo "OPENROUTER_API_KEY=your_key_here"
    echo "OPENWEATHER_API_KEY=your_key_here"
    echo "BRAVE_API_KEY=your_key_here"
else
    echo "✅ .env dosyası mevcut"
fi

echo ""
echo "✅ Kurulum tamamlandı!"
echo ""
echo "🚀 API'yi başlatmak için:"
echo "   ./start.sh"
echo ""
echo "veya manuel olarak:"
echo "   source venv/bin/activate"
echo "   python main.py"