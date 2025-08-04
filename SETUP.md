# 🚀 TÜRİB Tarımsal Borsa Danışmanı - Setup Guide

## Prerequisites

### System Requirements
- **Python**: 3.10 or higher
- **PostgreSQL**: 14+ (optional, system works with CSV files)
- **RAM**: Minimum 4GB recommended
- **Disk Space**: 2GB free space

### Required API Keys
You'll need to obtain the following API keys:

1. **OpenRouter API Key** (for AI capabilities)
   - Sign up at [OpenRouter](https://openrouter.ai/)
   - Add credits to your account
   - Copy your API key

2. **OpenWeatherMap API Key** (for weather data)
   - Sign up at [OpenWeatherMap](https://openweathermap.org/api)
   - Free tier is sufficient
   - Copy your API key

3. **Brave Search API Key** (for news aggregation)
   - Sign up at [Brave Search API](https://api.search.brave.com/)
   - Free tier provides 2000 queries/month
   - Copy your API key

## Installation Steps

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/Tarim-Borsasi-Chatbot.git
cd Tarim-Borsasi-Chatbot
```

### 2. Configure Environment Variables

Create the environment file from the template:
```bash
cp root/.env.example root/.env
```

Edit `root/.env` and add your API keys:
```env
# AI Configuration
OPENROUTER_API_KEY=your_openrouter_key_here
OPENWEATHER_API_KEY=your_openweather_key_here
BRAVE_API_KEY=your_brave_api_key_here

# Database Configuration (Optional)
DB_HOST=localhost
DB_PORT=5432
DB_NAME=dbchatbot
DB_USER=postgres
DB_PASSWORD=your_secure_password

# API Configuration
API_HOST=127.0.0.1
API_PORT=8000
DEBUG=True
```

### 3. Install the API Service

```bash
cd api
./setup.sh
```

This script will:
- Create a Python virtual environment
- Install all required dependencies
- Verify the installation

If you prefer manual installation:
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 4. (Optional) Setup PostgreSQL Database

If you want to use PostgreSQL instead of CSV files:

#### Install PostgreSQL
- **macOS**: `brew install postgresql`
- **Ubuntu**: `sudo apt-get install postgresql postgresql-contrib`
- **Windows**: Download from [PostgreSQL website](https://www.postgresql.org/download/)

#### Create Database
```bash
sudo -u postgres psql
CREATE DATABASE dbchatbot;
CREATE USER postgres WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE dbchatbot TO postgres;
\q
```

#### Test Database Connection
```bash
cd api
./setup_database.sh
```

### 5. Start the API Server

```bash
cd api
./start.sh
```

The API will be available at `http://localhost:8000`

You can verify it's running by visiting:
- API Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 6. Setup the Frontend

The frontend is a static web application that can be served in multiple ways:

#### Option 1: Python HTTP Server
```bash
cd frontend
python -m http.server 8080
```

#### Option 2: Live Server (VS Code)
- Install the "Live Server" extension in VS Code
- Right-click on `frontend/index.html`
- Select "Open with Live Server"

#### Option 3: Direct File Access
- Simply open `frontend/index.html` in your web browser

## Data Setup

### Initial Data
The system comes with sample normalized data in `scrapper-automation/data/normalized_data/`. This includes:
- Monthly commodity prices
- Trading volumes
- Market instruments

### Updating Data
To update with fresh data from TÜRİB:

```bash
cd scrapper-automation
python monthly-data-scrapper.py
```

## Verification

### 1. Test API Endpoints
```bash
cd api
python test_enhanced_api.py
```

### 2. Test Price Trajectory
```bash
python test_trajectory.py
```

### 3. Test Database (if configured)
```bash
python test_database.py
```

### 4. Test Chat Interface
- Open the frontend in your browser
- Type a test message like "Buğday fiyatları nasıl?"
- You should receive a comprehensive response

## Troubleshooting

### Port Already in Use
If port 8000 is already in use:
```bash
# Find the process using port 8000
lsof -i :8000  # On macOS/Linux
netstat -ano | findstr :8000  # On Windows

# Kill the process or use a different port
# Edit root/.env and change API_PORT=8001
```

### Virtual Environment Not Found
```bash
cd api
rm -rf venv
./setup.sh
```

### Database Connection Failed
1. Verify PostgreSQL is running:
   ```bash
   psql -U postgres -h localhost -l
   ```

2. Check credentials in `root/.env`

3. The system will automatically fall back to CSV files if database is unavailable

### API Key Errors
1. Verify all API keys are correctly set in `root/.env`
2. Check API key quotas/credits
3. Ensure no extra spaces or quotes in the .env file

### Python 3.13 Compatibility
If using Python 3.13, ensure feedparser is updated:
```bash
pip install --upgrade feedparser>=6.0.11
```

## Development Setup

### Code Formatting
```bash
cd api
source venv/bin/activate
black .
flake8 .
```

### Running Tests
```bash
pytest -v
```

### Adding Dependencies
```bash
pip install new-package
pip freeze > requirements.txt
```

## Production Deployment

### Using Docker (Coming Soon)
```bash
docker-compose up -d
```

### Manual Deployment
1. Use a production ASGI server:
   ```bash
   pip install gunicorn
   gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker
   ```

2. Setup reverse proxy (Nginx)
3. Configure SSL certificates
4. Set `DEBUG=False` in production
5. Use environment-specific .env files

## Security Checklist

- [ ] Change all default passwords
- [ ] Set `DEBUG=False` in production
- [ ] Use HTTPS in production
- [ ] Implement rate limiting
- [ ] Regular security updates
- [ ] Backup database regularly
- [ ] Monitor API usage

## Getting Help

- **Documentation**: See `/docs` endpoint when API is running
- **Issues**: Open an issue on GitHub
- **Email**: support@turib-advisor.com

## Next Steps

1. Explore the API documentation at http://localhost:8000/docs
2. Try different commodity queries in the chat interface
3. Check price predictions for various commodities
4. Customize the system for your specific needs