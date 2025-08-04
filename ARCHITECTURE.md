# 🏗️ TÜRİB Tarımsal Borsa Danışmanı - Architecture

## Project Structure

```
Tarim-Borsasi-Chatbot/
├── api/                              # Backend API Service
│   ├── main.py                       # FastAPI application entry point
│   ├── price_trajectory_service.py   # Price prediction and analysis engine
│   ├── weather_service.py            # Weather data integration
│   ├── geopolitical_service.py       # Global market and news analysis
│   ├── database_service.py           # Database abstraction layer
│   ├── llm_enhanced_service.py       # AI model integration
│   ├── requirements.txt              # API dependencies
│   ├── setup.sh                      # Setup script
│   ├── start.sh                      # Startup script
│   └── test_*.py                     # Test scripts
│
├── frontend/                         # Web UI
│   ├── index.html                    # Main chat interface
│   ├── script.js                     # Frontend JavaScript logic
│   └── styles.css                    # UI styling
│
├── scrapper-automation/              # Data Collection Service
│   ├── monthly-data-scrapper.py      # TÜRİB data scraper
│   ├── normalizer.py                 # Data normalization
│   └── data/                         # Data storage
│       └── normalized_data/          # Processed CSV files
│
├── database_manager/                 # Database Utilities
│   ├── database_manager.py           # PostgreSQL connection manager
│   ├── csv_to_database.py            # Data migration tool
│   └── __init__.py                   # Module initialization
│
├── root/                             # Configuration
│   └── .env                          # Environment variables
│
├── README.md                         # Project documentation
├── ARCHITECTURE.md                   # This file
├── LICENSE                           # MIT License
├── requirements.txt                  # Root dependencies
└── .gitignore                        # Git ignore rules
```

## System Architecture

### 1. API Layer (FastAPI)

The main API service that handles all requests and orchestrates other services.

**Key Components:**
- **Endpoints**: REST API endpoints for chat, trajectory analysis, weather, and geopolitics
- **Middleware**: CORS, error handling, request validation
- **Services**: Modular services for different functionalities

**Main Endpoints:**
- `/chat` - AI-powered chat interface
- `/trajectory/{commodity}` - Price prediction analysis
- `/weather` - Weather-based risk assessment
- `/geopolitical/*` - Global market analysis

### 2. Data Processing Layer

**Price Trajectory Service:**
- Technical indicators (RSI, Bollinger Bands, Moving Averages)
- Trend detection using linear regression
- Multi-model price predictions (linear, momentum, exponential)
- Trading signal generation

**Weather Service:**
- OpenWeatherMap API integration
- Agricultural risk assessment
- Regional weather analysis for 81 Turkish provinces

**Geopolitical Service:**
- Brave Search API for news aggregation
- RSS feed parsing (Bloomberg, Reuters, etc.)
- Exchange rate monitoring
- AI-enhanced analysis

### 3. AI Layer

**LLM Enhanced Service:**
- OpenRouter API integration
- Llama 3.1 70B model for Turkish language
- Context-aware responses
- Market sentiment analysis

### 4. Data Storage Layer

**Database Service:**
- PostgreSQL primary storage (optional)
- CSV file fallback system
- Automatic failover mechanism
- Connection pooling

**Data Structure:**
- Commodity master data
- Historical price data
- Weather records
- News and analysis cache

### 5. Frontend Layer

**Web Interface:**
- Single-page application
- Real-time chat interface
- Responsive design
- Session management

## Data Flow

1. **User Request** → Frontend → API Gateway
2. **API Processing**:
   - Context gathering (weather, news, prices)
   - Trajectory analysis
   - AI enhancement
3. **Response Generation**:
   - Combine all analyses
   - Format response
   - Include source links
4. **Response** → Frontend → User

## Key Design Decisions

### 1. Modular Architecture
- Each service is independent
- Easy to test and maintain
- Can scale individual components

### 2. Fallback Mechanisms
- Database → CSV fallback
- Multiple weather data sources
- Cached responses for resilience

### 3. AI Integration
- Context-aware prompts
- Domain-specific knowledge
- Turkish language optimization

### 4. Real-time Analysis
- Live price trajectory calculations
- Current weather integration
- Latest news aggregation

## Security Considerations

1. **API Keys**: Stored in environment variables
2. **CORS**: Configured for specific origins
3. **Input Validation**: All inputs sanitized
4. **Rate Limiting**: Planned for production
5. **Data Privacy**: No user data stored without consent

## Performance Optimizations

1. **Caching**:
   - 15-minute cache for web fetches
   - Weather data cached for 10 minutes
   - News cached for 30 minutes

2. **Async Operations**:
   - Non-blocking I/O
   - Concurrent API calls
   - Async database queries

3. **Data Processing**:
   - Pandas for efficient data manipulation
   - NumPy for numerical computations
   - Vectorized operations

## Deployment Architecture

### Development
```
Local Machine
├── API (port 8000)
├── Frontend (port 8080)
└── PostgreSQL (port 5432)
```

### Production (Recommended)
```
Load Balancer
├── API Instances (2+)
│   ├── Instance 1
│   └── Instance 2
├── PostgreSQL (Primary + Replica)
├── Redis Cache
└── CDN (Frontend)
```

## Monitoring and Logging

1. **Application Logs**: Structured JSON logging
2. **Performance Metrics**: Response times, error rates
3. **Health Checks**: `/health` endpoint
4. **Database Monitoring**: Connection pool stats

## Future Enhancements

1. **Microservices**: Split into smaller services
2. **Message Queue**: For async processing
3. **GraphQL**: Alternative API interface
4. **Mobile Apps**: iOS/Android clients
5. **ML Pipeline**: Automated model training