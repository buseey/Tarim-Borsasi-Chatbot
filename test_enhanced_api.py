#!/usr/bin/env python3

import requests
import json
import time

# Wait a bit for API to start
print("Testing Enhanced API with Brave Search...")
time.sleep(2)

# Test 1: Chat with news request
print("\n1. Testing chat with news request:")
chat_request = {
    "question": "Buğday ile ilgili en son haberleri göster",
    "session_id": "test_session_1"
}

try:
    response = requests.post("http://localhost:8000/chat", json=chat_request)
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Chat response received")
        print(f"Answer preview: {data['answer'][:200]}...")
    else:
        print(f"❌ Error: {response.status_code}")
except Exception as e:
    print(f"❌ Connection error: {e}")

# Test 2: Smart geopolitical analysis
print("\n2. Testing smart geopolitical analysis:")
smart_request = {
    "question": "Buğday fiyatları için güncel durum nedir?",
    "session_id": "test_session_2"
}

try:
    response = requests.post("http://localhost:8000/geopolitical/smart-analysis", json=smart_request)
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Smart analysis received")
        if "analysis" in data and "brave_search" in data["analysis"]:
            print(f"Brave Search integrated: {data['analysis']['brave_search'] is not None}")
    else:
        print(f"❌ Error: {response.status_code}")
except Exception as e:
    print(f"❌ Connection error: {e}")

# Test 3: Exchange rates
print("\n3. Testing exchange rates:")
try:
    response = requests.get("http://localhost:8000/geopolitical/exchange-rates")
    if response.status_code == 200:
        data = response.json()
        print(f"✅ Exchange rates received")
        if "data" in data and "rates" in data["data"]:
            for currency, rate in data["data"]["rates"].items():
                print(f"  - 1 {currency} = {rate:.2f} TRY")
    else:
        print(f"❌ Error: {response.status_code}")
except Exception as e:
    print(f"❌ Connection error: {e}")

print("\n✅ All tests completed!")