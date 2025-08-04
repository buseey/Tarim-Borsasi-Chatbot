#!/bin/bash

# Database setup script for Tarim Borsasi Chatbot

echo "💾 Database Setup for Tarim Borsasi Chatbot"
echo "=========================================="

# Check if virtual environment is active
if [[ "$VIRTUAL_ENV" == "" ]]; then
    echo "⚠️  Virtual environment not active!"
    echo "   Activating venv..."
    source venv/bin/activate
fi

# Install database dependencies
echo "📦 Installing database dependencies..."
pip install psycopg2-binary sqlalchemy

# Check PostgreSQL connection
echo ""
echo "🔍 Checking PostgreSQL connection..."
python -c "
import sys
sys.path.insert(0, '.')
from database_manager import DATABASE_CONFIG
print(f'Host: {DATABASE_CONFIG[\"host\"]}')
print(f'Port: {DATABASE_CONFIG[\"port\"]}')
print(f'Database: {DATABASE_CONFIG[\"database\"]}')
print(f'User: {DATABASE_CONFIG[\"user\"]}')
"

echo ""
echo "📊 Testing database connection..."
python -c "
import sys
sys.path.insert(0, '.')
try:
    from database_service import get_db_service
    db = get_db_service()
    if db.is_connected:
        print('✅ Database connection successful!')
        stats = db.get_summary_stats()
        print(f'   Data source: {stats[\"data_source\"]}')
        print(f'   Total records: {stats[\"total_records\"]}')
    else:
        print('❌ Database connection failed - using CSV fallback')
except Exception as e:
    print(f'❌ Error: {e}')
"

echo ""
echo "🏗️  Create database tables? (y/n)"
read -r response
if [[ "$response" =~ ^[Yy]$ ]]; then
    echo "Creating database tables..."
    python -c "
import sys
sys.path.insert(0, '.')
from database_manager import DatabaseManager
try:
    db = DatabaseManager()
    db.create_tables()
    print('✅ Database tables created successfully!')
except Exception as e:
    print(f'❌ Error creating tables: {e}')
"
fi

echo ""
echo "✅ Database setup complete!"
echo ""
echo "Next steps:"
echo "1. Make sure PostgreSQL is running"
echo "2. Update database credentials in root/.env if needed"
echo "3. Run ./start.sh to start the API with database support"