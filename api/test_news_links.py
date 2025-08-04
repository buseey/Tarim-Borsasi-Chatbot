#!/usr/bin/env python3
"""
Test news links functionality
"""

import requests
import json

# API endpoint
API_URL = "http://localhost:8000/chat"

# Test request for wheat news
test_payload = {
    "question": "buğday ile ilgili son haberler nelerdir? linkleriyle birlikte göster",
    "session_id": "test_session_123",
    "user_location": "Türkiye"
}

print("🌾 Testing Wheat News with Links...")
print("=" * 50)
print(f"Request: {test_payload['question']}")
print("=" * 50)

try:
    response = requests.post(API_URL, json=test_payload)
    
    if response.status_code == 200:
        data = response.json()
        print("\n✅ Success!")
        print("\n📰 AI Response:")
        print("-" * 50)
        print(data.get("answer", "No answer"))
        print("-" * 50)
        
        # Additional info
        print(f"\n📊 Analysis Type: {data.get('analysis_type')}")
        print(f"⚠️  Risk Level: {data.get('risk_level')}")
        print(f"🌾 Commodity: {data.get('commodity_found')}")
        
    else:
        print(f"\n❌ Error: {response.status_code}")
        print(response.json())
        
except Exception as e:
    print(f"\n❌ Connection Error: {e}")
    print("Make sure the API is running: ./start.sh")