#!/usr/bin/env python3

import requests
import json

# Test wheat news query
print("Testing wheat news query...")

request_data = {
    "question": "Buğday ile ilgili son haberleri göster",
    "session_id": "test_wheat_news"
}

try:
    response = requests.post("http://localhost:8000/chat", json=request_data)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("✅ Success! Response received:")
        print(f"- Risk Level: {data.get('risk_level')}")
        print(f"- Analysis Type: {data.get('analysis_type')}")
        print(f"- Response Time: {data.get('response_time_ms')}ms")
        print(f"\nAnswer preview (first 500 chars):")
        print(data.get('answer', '')[:500])
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"Response: {response.text}")
        
except Exception as e:
    print(f"❌ Connection error: {e}")

# Also test the smart analysis endpoint
print("\n\nTesting smart geopolitical analysis...")

try:
    response = requests.post("http://localhost:8000/geopolitical/smart-analysis", json=request_data)
    print(f"Status Code: {response.status_code}")
    
    if response.status_code == 200:
        data = response.json()
        print("✅ Smart analysis successful!")
        if "analysis" in data and "brave_search" in data["analysis"]:
            if data["analysis"]["brave_search"]:
                print("- Brave Search integration: Active")
                if "search_results" in data["analysis"]["brave_search"]:
                    print(f"- Found {len(data['analysis']['brave_search']['search_results'])} search results")
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"Response: {response.text}")
        
except Exception as e:
    print(f"❌ Connection error: {e}")