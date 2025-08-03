#!/usr/bin/env python3

import os
import requests
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json


class WeatherDataCollector:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "http://api.openweathermap.org/data/2.5"
        self.geocoder_url = "http://api.openweathermap.org/geo/1.0"

    def get_coordinates_from_city(self, city_name: str, country_code: str = "TR") -> Optional[Dict]:
        """Şehir adını koordinatlara çevir (Geocoder API)"""
        try:
            url = f"{self.geocoder_url}/direct"
            params = {
                "q": f"{city_name},{country_code}",
                "limit": 1,
                "appid": self.api_key
            }

            response = requests.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            if data:
                return {
                    "name": data[0].get("name"),
                    "lat": data[0].get("lat"),
                    "lon": data[0].get("lon"),
                    "country": data[0].get("country")
                }
            return None

        except requests.RequestException as e:
            print(f"Geocoder API hatası: {e}")
            return None

    def get_current_weather(self, location: str, country_code: str = "TR", use_coordinates: bool = True) -> Dict:
        """Güncel hava durumu verilerini al - şehir adı veya koordinat ile"""
        try:
            url = f"{self.base_url}/weather"

            # Koordinat kullanmayı tercih et (daha doğru)
            if use_coordinates:
                coords = self.get_coordinates_from_city(location, country_code)
                if coords:
                    params = {
                        "lat": coords["lat"],
                        "lon": coords["lon"],
                        "appid": self.api_key,
                        "units": "metric",
                        "lang": "tr"
                    }
                else:

                    params = {
                        "q": f"{location},{country_code}",
                        "appid": self.api_key,
                        "units": "metric",
                        "lang": "tr"
                    }
            else:
                # Doğrudan şehir adı kullan
                params = {
                    "q": f"{location},{country_code}",
                    "appid": self.api_key,
                    "units": "metric",
                    "lang": "tr"
                }

            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            print(f"Hava durumu API hatası: {e}")
            return {}

    def get_weather_forecast(self, location: str, country_code: str = "TR", days: int = 5) -> Dict:
        """5 günlük hava durumu tahminini al"""
        try:
            # 16 günlük daily forecast API'sini kullan
            coords = self.get_coordinates_from_city(location, country_code)

            if coords:
                url = f"{self.base_url}/forecast"
                params = {
                    "lat": coords["lat"],
                    "lon": coords["lon"],
                    "cnt": min(days, 16),  # Maksimum 16 gün
                    "appid": self.api_key,
                    "units": "metric",
                    "lang": "tr"
                }
            else:
                # Fallback: 5-day/3-hour forecast
                url = f"{self.base_url}/forecast"
                params = {
                    "q": f"{location},{country_code}",
                    "appid": self.api_key,
                    "units": "metric",
                    "lang": "tr"
                }

            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json()

        except requests.RequestException as e:
            print(f"Hava durumu tahmin API hatası: {e}")
            return {}

    def get_regional_weather_data(self, cities: List[str]) -> Dict:
        """Birden fazla şehir için hava durumu verilerini topla"""
        regional_data = {
            "timestamp": datetime.now().isoformat(),
            "cities": {},
            "summary": {}
        }

        for city in cities:
            current_weather = self.get_current_weather(city)
            if current_weather:
                regional_data["cities"][city] = {
                    "current": current_weather,
                    "coordinates": {
                        "lat": current_weather.get("coord", {}).get("lat"),
                        "lon": current_weather.get("coord", {}).get("lon")
                    }
                }

        return regional_data

    def format_weather_for_ai(self, weather_data: Dict, city: str = None) -> str:
        """Hava durumu verilerini AI için düzenlenmiş metin formatına dönüştür"""
        if not weather_data:
            return "Hava durumu verisi alınamadı."

        main = weather_data.get("main", {})
        weather = weather_data.get("weather", [{}])[0]
        wind = weather_data.get("wind", {})
        clouds = weather_data.get("clouds", {})
        visibility = weather_data.get("visibility", 0) / 1000  # km cinsinden

        formatted_text = f"""
{'🌍 ' + city + ' ' if city else ''}Hava Durumu Verileri:
🌡️ Sıcaklık: {main.get('temp', 0)}°C (Hissedilen: {main.get('feels_like', 0)}°C)
📊 Minimum: {main.get('temp_min', 0)}°C, Maksimum: {main.get('temp_max', 0)}°C
💧 Nem Oranı: {main.get('humidity', 0)}%
🌀 Atmosfer Basıncı: {main.get('pressure', 0)} hPa
🌤️ Hava Durumu: {weather.get('description', 'Bilinmiyor')}
💨 Rüzgar: {wind.get('speed', 0)} m/s ({(wind.get('speed', 0) * 3.6):.1f} km/h)
🧭 Rüzgar Yönü: {wind.get('deg', 0)}°
☁️ Bulutluluk: {clouds.get('all', 0)}%
👁️ Görüş Mesafesi: {visibility:.1f} km
"""


        if 'rain' in weather_data:
            rain_1h = weather_data['rain'].get('1h', 0)
            rain_3h = weather_data['rain'].get('3h', 0)
            formatted_text += f"🌧️ Yağış: Son 1 saat: {rain_1h}mm, Son 3 saat: {rain_3h}mm\n"

        if 'snow' in weather_data:
            snow_1h = weather_data['snow'].get('1h', 0)
            snow_3h = weather_data['snow'].get('3h', 0)
            formatted_text += f"❄️ Kar: Son 1 saat: {snow_1h}mm, Son 3 saat: {snow_3h}mm\n"

        return formatted_text.strip()

    def format_forecast_for_ai(self, forecast_data: Dict, city: str = None) -> str:
        """5 günlük tahmin verilerini AI için formatla"""
        if not forecast_data or 'list' not in forecast_data:
            return "Hava durumu tahmini alınamadı."

        formatted_text = f"{'🌍 ' + city + ' ' if city else ''}5 Günlük Hava Durumu Tahmini:\n\n"

        # Günlük verileri grupla
        daily_data = {}
        for item in forecast_data['list'][:15]:  # İlk 5 gün
            dt = datetime.fromtimestamp(item['dt'])
            date_key = dt.strftime('%Y-%m-%d')

            if date_key not in daily_data:
                daily_data[date_key] = []
            daily_data[date_key].append(item)

        for date, day_items in list(daily_data.items())[:5]:
            day_name = datetime.strptime(date, '%Y-%m-%d').strftime('%A, %d %B')
            formatted_text += f"📅 {day_name}:\n"

            # Günlük min/max sıcaklık
            temps = [item['main']['temp'] for item in day_items]
            min_temp = min(temps)
            max_temp = max(temps)

            # En yaygın hava durumu
            weather_descriptions = [item['weather'][0]['description'] for item in day_items]
            most_common_weather = max(set(weather_descriptions), key=weather_descriptions.count)

            # Ortalama nem ve rüzgar
            avg_humidity = sum(item['main']['humidity'] for item in day_items) / len(day_items)
            avg_wind = sum(item['wind']['speed'] for item in day_items) / len(day_items)

            formatted_text += f"  🌡️ {min_temp:.1f}°C - {max_temp:.1f}°C\n"
            formatted_text += f"  🌤️ {most_common_weather}\n"
            formatted_text += f"  💧 Nem: {avg_humidity:.0f}%\n"
            formatted_text += f"  💨 Rüzgar: {avg_wind:.1f} m/s\n\n"

        return formatted_text.strip()

    def create_risk_analysis_prompt(self, weather_data: Dict, crop_name: str, city: str = None,
                                    include_forecast: bool = True) -> str:
        """Groq AI için risk analizi prompt'u oluştur"""

        current_weather_text = self.format_weather_for_ai(weather_data, city)

        forecast_text = ""
        if include_forecast and city:
            forecast_data = self.get_weather_forecast(city)
            if forecast_data:
                forecast_text = "\n\n" + self.format_forecast_for_ai(forecast_data, city)

        prompt = f"""
Sen bir tarımsal meteoroloji uzmanısın. Aşağıdaki hava durumu verilerini kullanarak {crop_name} ürünü için  bir risk analizi yap.

{current_weather_text}{forecast_text}

Lütfen aşağıdaki konularda analiz yap:

1. 🎯 **Risk Seviyesi**: Düşük/Orta/Yüksek olarak değerlendir
2. ⚠️ **Tespit Edilen Riskler**: Mevcut ve yakın gelecekteki potansiyel riskler
3. 💰 **Fiyat Etkisi**: Bu hava koşullarının {crop_name} fiyatlarına olası etkisi
4. 🛡️ **Öneriler**: Çiftçiler ve tüccarlar için pratik öneriler
5. 📈 **Piyasa Beklentisi**: Kısa vadeli piyasa tahminleri

**Analiz yaparken dikkate alınacak faktörler:**
- Sıcaklık değişimleri ve ekstrem değerler
- Nem oranı ve yağış durumu
- Rüzgar hızı ve etkisi
- Atmosferik basınç değişimleri
- Görüş mesafesi (hastalık riski için)
- Mevsimsel faktörler
- Türkiye'deki {crop_name} üretim bölgeleri ve zamanlaması

Cevabını Türkçe, etkili ve pratik öneriler içerecek şekilde ver. 
"""
        return prompt

    def create_regional_risk_analysis_prompt(self, regional_weather_data: Dict, crop_name: str) -> str:
        """Bölgesel risk analizi için prompt oluştur"""

        regional_summary = f"🇹🇷 Türkiye Geneli {crop_name.title()} için Hava Durumu Risk Analizi\n"
        regional_summary += f"📅 Tarih: {datetime.now().strftime('%d %B %Y, %H:%M')}\n\n"

        for city, data in regional_weather_data.get("cities", {}).items():
            if data.get("current"):
                weather_text = self.format_weather_for_ai(data["current"], city)
                regional_summary += weather_text + "\n" + "=" * 50 + "\n\n"

        prompt = f"""
Sen bir tarımsal meteoroloji uzmanı ve piyasa analistisin. Aşağıdaki bölgesel hava durumu verilerini kullanarak {crop_name} ürünü için kısa, öz ve etkili  bir risk analizi yap.

{regional_summary}

Lütfen en fazla 200 kelimeyle, aşağıdaki konularda en önemli noktalarıyla analiz yap:

1. 🌍 **Genel Risk Durumu**: Türkiye geneli risk seviyesi değerlendirmesi
2. 🗺️ **Bölgesel Risk Haritası**: Hangi bölgelerde ne tür riskler var
3. 📊 **Üretim Etkisi**: Toplam üretimde beklenen değişiklik yüzdesi
4. 💰 **Fiyat Analizi**: 
   - Kısa vadeli fiyat beklentisi (1-2 hafta)
   - Orta vadeli fiyat trendi (1-3 ay)
   - Risk faktörlerinin fiyata etkisi
5. 🎯 **Strateji Önerileri**:
   - Çiftçiler için
   - Tüccarlar için  
   - Yatırımcılar için
6. ⏰ **Kritik Tarihler**: İzlenmesi gereken önemli dönemler

**Özel dikkat edilecek konular:**
- Türkiye'nin başlıca {crop_name} üretim bölgeleri
- Mevsimsel üretim takvimi
- İhracat-ithalat dengeleri
- Geçmiş yıl karşılaştırmaları
- Küresel piyasa etkileri

Cevabını profesyonel, veri odaklı ve eylem planı içerecek şekilde hazırla.
"""
        return prompt


# Türkiye'nin başlıca tarım şehirleri (ürüne göre özelleştirilebilir)
AGRICULTURAL_REGIONS = {
    "buğday": ["Konya", "Ankara", "Kırşehir", "Eskişehir", "Kayseri", "Yozgat"],
    "arpa": ["Konya", "Ankara", "Kırşehir", "Eskişehir", "Kayseri"],
    "mısır": ["Adana", "Şanlıurfa", "Antalya", "Bursa", "Sakarya"],
    "pirinç": ["Edirne", "Samsun", "Çorum", "Sinop", "Balıkesir"],
    "pamuk": ["Şanlıurfa", "Adana", "İzmir", "Aydın", "Diyarbakır"],
    "domates": ["Antalya", "Mersin", "Adana", "İzmir", "Bursa"],
    "soğan": ["Konya", "Ankara", "Nevşehir", "Karaman", "Afyon"],
    "soya_fasulyesi": ["Adana", "Şanlıurfa", "Samsun", "Ordu", "Bursa"],
    "nohut": ["Ankara", "Konya", "Kırşehir", "Çorum", "Yozgat"]
}

# Genel tarım şehirleri (tüm ürünler için)
MAJOR_AGRICULTURAL_CITIES = [
    "Ankara", "Konya", "İzmir", "Adana", "Antalya",
    "Bursa", "Eskişehir", "Kayseri", "Samsun", "Trabzon",
    "Diyarbakır", "Şanlıurfa", "Gaziantep", "Malatya"
]