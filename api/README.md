# TÜRİB Tarımsal Borsa Danışmanı API

## 🆕 Database Support
The API now supports PostgreSQL database for better performance and scalability. It automatically falls back to CSV files if the database is unavailable.

### Database Setup
```bash
# Install database dependencies and test connection
./setup_database.sh

# Test database integration
python test_database.py
```

## 🚀 Hızlı Başlangıç

### İlk Kurulum (Sadece bir kere)
```bash
./setup.sh
```

### API'yi Başlatma
```bash
./start.sh
```

## 📋 Manuel Kurulum

### 1. Virtual Environment Oluşturma
```bash
python3 -m venv venv
```

### 2. Virtual Environment'ı Aktifleştirme
```bash
# macOS/Linux:
source venv/bin/activate

# Windows:
venv\Scripts\activate
```

### 3. Bağımlılıkları Yükleme
```bash
pip install -r requirements.txt
```

### 4. API'yi Çalıştırma
```bash
python main.py
```

## 🔧 Yapılandırma

API key'lerinizi `../root/.env` dosyasına ekleyin:

```env
OPENROUTER_API_KEY=your_openrouter_key
OPENWEATHER_API_KEY=your_openweather_key
BRAVE_API_KEY=your_brave_search_key

# Database Configuration (Optional)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=dbchatbot
DB_USER=postgres
DB_PASSWORD=database-password
```

## 📚 API Dokümantasyonu

API çalıştıktan sonra:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 🆕 Database Endpoints
- `/database/stats` - Database statistics
- `/database/commodities/{commodity}/prices` - Get commodity prices
- `/health` - Health check with database status

### 📈 Price Trajectory Endpoints
- `/trajectory/{commodity}` - Get price predictions and trend analysis
- `/trajectory/all/summary` - Summary of all commodities with signals
- `/trajectory/{commodity}/chart-data` - Historical data for charting

## 🛠️ Sorun Giderme

### Virtual Environment Bulunamadı Hatası
```bash
./setup.sh  # Kurulumu yeniden çalıştırın
```

### Port 8000 Kullanımda Hatası
```bash
# Başka bir port kullanmak için .env dosyasına ekleyin:
API_PORT=8001
```

### Python 3.13 Uyumluluk Sorunu
Feedparser güncel sürümünü kullandığınızdan emin olun:
```bash
pip install --upgrade feedparser
```

## 🔄 Güncellemeler

Yeni bir bağımlılık ekledikten sonra requirements.txt'i güncelleyin:
```bash
source venv/bin/activate
pip freeze > requirements.txt
```