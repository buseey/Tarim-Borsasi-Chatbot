# 🌾 TÜRİB Tarımsal Borsa Danışmanı (Agricultural Exchange Advisor)

<div align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python Version">
  <img src="https://img.shields.io/badge/FastAPI-0.104+-green.svg" alt="FastAPI Version">
  <img src="https://img.shields.io/badge/PostgreSQL-Optional-orange.svg" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/AI-Llama%203.1-purple.svg" alt="AI Model">
</div>

## 📋 Overview

TÜRİB Tarımsal Borsa Danışmanı is an AI-powered agricultural commodity trading advisor that provides real-time market analysis, price predictions, and trading recommendations for Turkish farmers and agricultural traders.

### 🌟 Key Features

- **AI-Powered Chat Interface**: Natural language processing for market queries
- **Price Trajectory Analysis**: 7-day and 30-day price predictions using technical indicators
- **Real-time Weather Integration**: Agricultural risk assessment based on weather data
- **Geopolitical Analysis**: Global market impact on local commodity prices
- **Multi-source News Aggregation**: Latest agricultural news with AI analysis
- **Database Support**: PostgreSQL integration with CSV fallback
- **Trading Signals**: BUY/SELL/HOLD recommendations based on technical analysis

## 🏗️ Architecture

```
Tarim-Borsasi-Chatbot/
├── api/                          # FastAPI backend
│   ├── main.py                   # Main API application
│   ├── price_trajectory_service.py # Price prediction engine
│   ├── weather_service.py        # Weather data integration
│   ├── geopolitical_service.py   # Global market analysis
│   ├── database_service.py       # Database abstraction layer
│   └── llm_enhanced_service.py   # AI enhancement services
├── frontend/                     # Web interface
│   ├── index.html               # Chat interface
│   ├── script.js                # Frontend logic
│   └── styles.css               # UI styling
├── scrapper-automation/         # Data collection
│   ├── monthly-data-scrapper.py # TÜRİB data scraper
│   └── data/                    # Normalized CSV data
├── database_manager/            # Database utilities
│   ├── database_manager.py      # PostgreSQL manager
│   └── csv_to_database.py       # Data migration tool
└── root/                        # Configuration
    └── .env                     # API keys and config
```

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- PostgreSQL (optional - system works with CSV files)
- API Keys:
  - OpenRouter API key (for AI)
  - OpenWeather API key (for weather data)
  - Brave Search API key (for news)

### Installation

1. **Clone the repository**
```bash
git clone https://github.com/yourusername/Tarim-Borsasi-Chatbot.git
cd Tarim-Borsasi-Chatbot
```

2. **Set up environment variables**
```bash
cp root/.env.example root/.env
# Edit root/.env and add your API keys
```

3. **Install and run the API**
```bash
cd api
./setup.sh        # Install dependencies
./start.sh        # Start the API server
```

4. **Open the web interface**
```bash
cd ../frontend
# Open index.html in your browser or serve it:
python -m http.server 8080
```

## 📊 API Endpoints

### Core Endpoints
- `POST /chat` - Main chat interface
- `GET /health` - System health check
- `GET /commodities` - List available commodities

### Price Trajectory
- `GET /trajectory/{commodity}` - Price predictions and analysis
- `GET /trajectory/all/summary` - All commodities summary
- `GET /trajectory/{commodity}/chart-data` - Historical price data

### Weather Integration
- `POST /weather` - Weather-based risk analysis

### Geopolitical Analysis
- `GET /geopolitical/exchange-rates` - Currency rates
- `GET /geopolitical/news` - Agricultural news
- `POST /geopolitical/smart-analysis` - AI-enhanced analysis

### Database (Optional)
- `GET /database/stats` - Database statistics
- `GET /database/commodities/{commodity}/prices` - Price history

## 💡 Usage Examples

### Chat Query
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Buğday fiyatları nasıl gidiyor? Satmalı mıyım?",
    "session_id": "user123"
  }'
```

### Price Trajectory
```bash
curl http://localhost:8000/trajectory/BUĞDAY
```

### Weather Risk Analysis
```bash
curl -X POST http://localhost:8000/weather \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Konya'da buğday için hava durumu riski var mı?",
    "city": "Konya",
    "crop": "buğday"
  }'
```

## 🔧 Configuration

### Environment Variables (.env)
```env
# AI Configuration
OPENROUTER_API_KEY=your_openrouter_key
OPENWEATHER_API_KEY=your_weather_key
BRAVE_API_KEY=your_brave_search_key

# Database (Optional)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=dbchatbot
DB_USER=postgres
DB_PASSWORD=your_password

# API Settings
API_HOST=127.0.0.1
API_PORT=8000
DEBUG=True
```

## 📈 Features in Detail

### Price Trajectory Analysis
- **Technical Indicators**: RSI, Bollinger Bands, Moving Averages
- **Trend Detection**: Linear regression with confidence scoring
- **Price Predictions**: Multi-model ensemble (linear, momentum, exponential)
- **Trading Signals**: Combined analysis of multiple factors

### Weather Integration
- Real-time weather data for 81 Turkish provinces
- Agricultural risk assessment
- Crop-specific weather impact analysis
- Regional weather summaries

### Geopolitical Analysis
- Exchange rate monitoring (USD, EUR, RUB, etc.)
- Global agricultural news aggregation
- Trade route analysis (Black Sea corridor)
- Export/Import impact assessment

## 🧪 Testing

```bash
# Test API endpoints
cd api
python test_trajectory.py      # Test price predictions
python test_database.py        # Test database integration
python test_news_links.py      # Test news aggregation
python test_enhanced_api.py    # Test AI features
```

## 📚 Documentation

- API Documentation: http://localhost:8000/docs (Swagger UI)
- Alternative Docs: http://localhost:8000/redoc

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- TÜRİB (Türkiye Ürün İhtisas Borsası) for commodity data
- OpenRouter/Anthropic for AI capabilities
- OpenWeather for weather data
- Brave Search for news aggregation

## 📞 Support

For support, email support@turib-advisor.com or open an issue in the GitHub repository.

---

<div align="center">
Made with ❤️ for Turkish Farmers 🌾
</div>