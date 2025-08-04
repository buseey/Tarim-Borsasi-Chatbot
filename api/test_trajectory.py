#!/usr/bin/env python3
"""
Test price trajectory features
"""

import requests
import json
from datetime import datetime

# API base URL
API_URL = "http://localhost:8000"

def test_trajectory_analysis(commodity="BUĞDAY"):
    """Test single commodity trajectory analysis"""
    print(f"\n📈 Testing Price Trajectory for {commodity}...")
    
    try:
        response = requests.get(f"{API_URL}/trajectory/{commodity}")
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Trajectory analysis successful!")
            
            print(f"\n💰 Current Price: {data['current_price']:.2f} TL")
            
            print("\n🎯 Predictions:")
            pred_7d = data['predictions']['7_days']
            pred_30d = data['predictions']['30_days']
            print(f"   7 days: {pred_7d['price']:.2f} TL ({pred_7d['change_pct']:+.1f}%)")
            print(f"   30 days: {pred_30d['price']:.2f} TL ({pred_30d['change_pct']:+.1f}%)")
            
            print("\n📊 Analysis:")
            analysis = data['analysis']
            print(f"   Trend: {analysis['trend']}")
            print(f"   Trend Strength: {analysis['trend_strength']:.0f}/100")
            print(f"   Signal: {analysis['signal']}")
            print(f"   Confidence: {analysis['confidence']:.0f}%")
            
            print("\n📏 Levels:")
            levels = data['levels']
            print(f"   Support: {levels['support']:.2f} TL")
            print(f"   Resistance: {levels['resistance']:.2f} TL")
            
        else:
            print(f"❌ Error: {response.status_code}")
            print(response.json())
            
    except Exception as e:
        print(f"❌ Connection error: {e}")

def test_all_commodities_summary():
    """Test trajectory summary for all commodities"""
    print("\n📊 Testing All Commodities Summary...")
    
    try:
        response = requests.get(f"{API_URL}/trajectory/all/summary")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Found {data['count']} commodities with trajectory data!")
            
            print("\n📈 Summary:")
            for commodity in data['commodities']:
                signal_emoji = {
                    "strong_buy": "💚💚",
                    "buy": "💚",
                    "hold": "⏸️",
                    "sell": "❤️",
                    "strong_sell": "❤️❤️"
                }.get(commodity['signal'], "❓")
                
                print(f"\n{commodity['commodity']}:")
                print(f"   Price: {commodity['current_price']:.2f} TL")
                print(f"   7d: {commodity['7d_change']:+.1f}%")
                print(f"   30d: {commodity['30d_change']:+.1f}%")
                print(f"   Trend: {commodity['trend']}")
                print(f"   Signal: {signal_emoji} {commodity['signal']}")
                
        else:
            print(f"❌ Error: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Connection error: {e}")

def test_chart_data(commodity="ARPA"):
    """Test chart data endpoint"""
    print(f"\n📊 Testing Chart Data for {commodity}...")
    
    try:
        response = requests.get(f"{API_URL}/trajectory/{commodity}/chart-data")
        
        if response.status_code == 200:
            data = response.json()
            print(f"✅ Chart data retrieved!")
            
            chart_data = data['chart_data']
            print(f"\n📈 Historical Data Points: {len([d for d in chart_data if not d.get('is_prediction', False)])}")
            print(f"🔮 Prediction Points: {len([d for d in chart_data if d.get('is_prediction', False)])}")
            
            # Show recent data
            print("\n📊 Recent Price History:")
            for point in chart_data[-5:]:
                if point.get('is_prediction'):
                    print(f"   {point['month']}: {point['predicted_price']:.2f} TL (Prediction)")
                else:
                    print(f"   {point['month']}: {point.get('avg_price', 'N/A'):.2f} TL")
            
            # Show indicators
            indicators = data['indicators']
            if indicators['support']:
                print(f"\n📏 Support: {indicators['support']:.2f} TL")
                print(f"📏 Resistance: {indicators['resistance']:.2f} TL")
                print(f"📈 Current Trend: {indicators['current_trend']}")
                
        else:
            print(f"❌ Error: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Connection error: {e}")

def test_chat_with_trajectory():
    """Test chat endpoint with trajectory integration"""
    print("\n💬 Testing Chat with Trajectory Analysis...")
    
    test_payload = {
        "question": "Buğday fiyatları ne durumda? Gelecek ay ne olur?",
        "session_id": "test_trajectory_session",
        "user_location": "Türkiye"
    }
    
    try:
        response = requests.post(f"{API_URL}/chat", json=test_payload)
        
        if response.status_code == 200:
            data = response.json()
            print("✅ Chat response with trajectory received!")
            
            # Check if trajectory was included
            answer = data.get('answer', '')
            if 'FİYAT TAHMİNİ' in answer:
                print("\n✅ Price trajectory included in response!")
            else:
                print("\n⚠️  Price trajectory not included in response")
            
            print(f"\n📝 Response preview:")
            print(answer[:500] + "..." if len(answer) > 500 else answer)
            
        else:
            print(f"❌ Error: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Connection error: {e}")

def main():
    print("🌾 TÜRİB Price Trajectory Test")
    print("=" * 50)
    print("⚠️  Make sure the API is running: ./start.sh")
    print("=" * 50)
    
    # Test individual commodity
    test_trajectory_analysis("BUĞDAY")
    
    # Test all commodities summary
    test_all_commodities_summary()
    
    # Test chart data
    test_chart_data("ARPA")
    
    # Test chat integration
    test_chat_with_trajectory()
    
    print("\n✅ All trajectory tests completed!")

if __name__ == "__main__":
    main()