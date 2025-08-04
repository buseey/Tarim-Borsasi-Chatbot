#!/usr/bin/env python3
"""
Test database integration
"""

import requests
import json
from datetime import datetime

# API base URL
API_URL = "http://localhost:8000"

def test_health_check():
    """Test health endpoint with database info"""
    print("🏥 Testing Health Check...")
    try:
        response = requests.get(f"{API_URL}/health")
        if response.status_code == 200:
            data = response.json()
            print("✅ Health check successful!")
            
            # Check database health
            db_health = data.get("paths_info", {}).get("database_health", {})
            if db_health:
                print(f"\n💾 Database Health:")
                print(f"   Status: {db_health.get('status', 'unknown')}")
                print(f"   Available: {db_health.get('database_available', False)}")
                print(f"   Response time: {db_health.get('response_time_ms', 'N/A')} ms")
                print(f"   CSV fallback: {db_health.get('csv_fallback_ready', False)}")
        else:
            print(f"❌ Health check failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Connection error: {e}")

def test_database_stats():
    """Test database statistics endpoint"""
    print("\n📊 Testing Database Statistics...")
    try:
        response = requests.get(f"{API_URL}/database/stats")
        if response.status_code == 200:
            data = response.json()
            stats = data.get("statistics", {})
            print("✅ Database stats retrieved!")
            print(f"   Source: {stats.get('data_source', 'unknown')}")
            print(f"   Connected: {stats.get('is_connected', False)}")
            print(f"   Commodities: {stats.get('commodities_count', 0)}")
            print(f"   Total records: {stats.get('total_records', 0)}")
            print(f"   Latest date: {stats.get('latest_date', 'N/A')}")
        else:
            print(f"❌ Database stats failed: {response.status_code}")
            print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_commodity_prices(commodity="BUĞDAY"):
    """Test commodity prices endpoint"""
    print(f"\n💰 Testing Commodity Prices for {commodity}...")
    try:
        response = requests.get(f"{API_URL}/database/commodities/{commodity}/prices?days=7")
        if response.status_code == 200:
            data = response.json()
            stats = data.get("statistics", {})
            print("✅ Price data retrieved!")
            print(f"   Records: {data.get('price_count', 0)}")
            print(f"   Avg price: {stats.get('avg_price', 'N/A')}")
            print(f"   Min price: {stats.get('min_price', 'N/A')}")
            print(f"   Max price: {stats.get('max_price', 'N/A')}")
            print(f"   Last price: {stats.get('last_price', 'N/A')}")
            print(f"   Price change: {stats.get('price_change', 'N/A')}%")
        else:
            print(f"❌ Price query failed: {response.status_code}")
            print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Error: {e}")

def test_chat_with_database():
    """Test chat endpoint with database integration"""
    print("\n💬 Testing Chat with Database...")
    
    test_payload = {
        "question": "Buğday fiyatları nasıl?",
        "session_id": "test_db_session",
        "user_location": "Türkiye"
    }
    
    try:
        response = requests.post(f"{API_URL}/chat", json=test_payload)
        if response.status_code == 200:
            data = response.json()
            print("✅ Chat response received!")
            print(f"   Analysis type: {data.get('analysis_type')}")
            print(f"   Risk level: {data.get('risk_level')}")
            print(f"   Commodity found: {data.get('commodity_found')}")
            
            # Check if database data was used
            summary = data.get('data_summary', {})
            if summary:
                print(f"\n   Data summary:")
                print(f"   - Files searched: {summary.get('total_files_searched', 0)}")
                print(f"   - Matches found: {summary.get('total_matches_found', 0)}")
        else:
            print(f"❌ Chat request failed: {response.status_code}")
    except Exception as e:
        print(f"❌ Error: {e}")

def main():
    print("🌾 TÜRİB Database Integration Test")
    print("=" * 50)
    print("⚠️  Make sure the API is running: ./start.sh")
    print("=" * 50)
    
    # Run all tests
    test_health_check()
    test_database_stats()
    test_commodity_prices()
    test_chat_with_database()
    
    print("\n✅ All tests completed!")

if __name__ == "__main__":
    main()