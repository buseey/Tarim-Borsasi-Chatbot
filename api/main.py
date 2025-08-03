#!/usr/bin/env python3

import os
from typing import Optional
from datetime import datetime
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from groq import Groq
import json
from pathlib import Path

# ===== 🆕 WEATHER SERVICE IMPORT =====
from weather_service import WeatherDataCollector, AGRICULTURAL_REGIONS, MAJOR_AGRICULTURAL_CITIES

CURRENT_DIR = Path(__file__).parent.absolute()
print(f"🔧 API klasörü: {CURRENT_DIR}")


PROJECT_ROOT = CURRENT_DIR.parent
print(f"🔧 Proje ana klasörü: {PROJECT_ROOT}")


ENV_FILE = PROJECT_ROOT / "root" / ".env"
print(f"🔧 .env dosyası aranıyor: {ENV_FILE}")


DATA_PATH = PROJECT_ROOT / "scrapper-automation" / "data" / "normalized_data"
print(f"🔧 Veri klasörü: {DATA_PATH}")


if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
    print(f"✅ .env dosyası yüklendi: {ENV_FILE}")
else:
    print(f"❌ .env dosyası bulunamadı: {ENV_FILE}")
    print("📝 Lütfen root/.env dosyasını oluşturun")

# ===== 🆕 WEATHER API KEY CONFIGURATION =====
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")
if OPENWEATHER_API_KEY:
    print(f"✅ OpenWeather API Key yüklendi: {OPENWEATHER_API_KEY[:10]}...")
else:
    print("❌ OPENWEATHER_API_KEY environment variable bulunamadı")

# Weather collector initialize et
weather_collector = None
if OPENWEATHER_API_KEY:
    try:
        weather_collector = WeatherDataCollector(OPENWEATHER_API_KEY)
        print("✅ Weather collector başlatıldı")
    except Exception as e:
        print(f"❌ Weather collector hatası: {e}")

# =============================================================================
# FastAPI Application Setup
# =============================================================================
app = FastAPI(
    title="🌾 TÜRİB Tarımsal Borsa Danışmanı API",
    description="""
    **Groq AI ve Weather API ile desteklenen tarımsal piyasa analiz chatbotu**

    Bu API, TÜRİB (Türkiye Ürün İhtisas Borsası) verilerini kullanarak:
    -  Tarımsal emtia fiyat analizi
    -  AI destekli piyasa tavsiyeleri  
    -  Risk değerlendirmesi
    -  Alım-satım önerileri
    -  Hava durumu risk analizi

    **Desteklenen Emtialar:** Buğday, Arpa, Mısır, Soya, Nohut, Pirinç, Pamuk, Domates, Soğan
    """,
    version="2.0.0",  # 🆕 GÜNCELLEME
    contact={
        "name": "TÜRİB Borsa Danışmanı",
        "url": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
    },
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


groq_api_key = os.getenv("GROQ_API_KEY")
if groq_api_key:
    try:
        # Doğru başlatma yöntemi - sadece api_key parametresi ile
        groq_client = Groq(api_key=groq_api_key)
        print(f"✅ Groq API client başlatıldı (Key: {groq_api_key[:10]}...)")
    except Exception as e:
        print(f"❌ Groq API client hatası: {e}")
        groq_client = None
else:
    print("❌ GROQ_API_KEY environment variable bulunamadı")
    print("📝 root/.env dosyasında GROQ_API_KEY ayarlayın")
    groq_client = None


from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Tarımsal piyasa ile ilgili sorunuz",
        example="Buğday fiyatları nasıl gidiyor?"
    )
    session_id: Optional[str] = Field(
        None,
        description="Session ID (otomatik oluşturulur)",
        example="session_123456"
    )
    user_location: Optional[str] = Field(
        "Türkiye",
        description="Kullanıcının bulunduğu konum",
        example="İstanbul"
    )


class ChatResponse(BaseModel):
    answer: str = Field(description="AI tarafından üretilen yanıt")
    session_id: str = Field(description="Session ID")
    response_time_ms: int = Field(description="Yanıt süresi (milisaniye)")
    risk_level: str = Field(description="Risk seviyesi: Düşük, Orta, Yüksek")
    analysis_type: str = Field(description="Analiz tipi: market, weather, risk, general")
    commodity_found: Optional[str] = Field(description="Bulunan emtia adı")
    data_summary: Optional[dict] = Field(description="İlgili veri özeti")


# ===== 🆕 WEATHER MODEL =====
class WeatherAnalysisRequest(BaseModel):
    city: str = Field(
        ...,
        description="Şehir adı",
        example="İstanbul"
    )
    crop: str = Field(
        ...,
        description="Ürün adı",
        example="buğday"
    )
    analysis_type: str = Field(
        "single",
        description="Analiz tipi: single veya regional",
        example="single"
    )


class ChatWithWeatherRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Hava durumu ile ilgili tarımsal soru",
        example="İstanbul'da buğday için hava durumu riski var mı?"
    )
    city: Optional[str] = Field(
        None,
        description="Şehir adı (isteğe bağlı)",
        example="İstanbul"
    )
    crop: Optional[str] = Field(
        None,
        description="Ürün adı (isteğe bağlı)",
        example="buğday"
    )
    include_weather: bool = Field(
        True,
        description="Hava durumu bilgilerini dahil et"
    )


class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    groq_api_status: str
    data_files_loaded: int
    api_version: str
    paths_info: dict


class TuribDataService:
    """TÜRİB CSV verilerini okuma ve analiz servisi"""

    def __init__(self):
        self.data_path = DATA_PATH
        self.commodity_data = {}
        self.price_data = {}
        self.load_all_data()

    def load_all_data(self):
        """Tüm CSV dosyalarını yükle"""
        try:
            if not self.data_path.exists():
                print(f" Veri klasörü bulunamadı: {self.data_path}")
                print(" Lütfen scrapper-automation/data/normalized_data/ klasörünü oluşturun")
                return

            print(f" Veri klasörü kontrol ediliyor: {self.data_path}")

            # Tüm CSV dosyalarını bul
            all_csv_files = list(self.data_path.glob("*.csv"))
            print(f" Toplam {len(all_csv_files)} CSV dosyası bulundu")

            # Enstrüman dosyaları (isminde "enstruman" geçen)
            instrument_files = [f for f in all_csv_files if "enstruman" in f.name.lower()]
            # İşlem verileri dosyaları (isminde "islem" geçen)
            price_files = [f for f in all_csv_files if "islem" in f.name.lower()]

            print(f" {len(instrument_files)} enstrüman dosyası bulundu")
            print(f" {len(price_files)} fiyat dosyası bulundu")

            # Debug: Dosya isimlerini göster
            if all_csv_files:
                print(" Bulunan CSV dosyaları:")
                for f in all_csv_files:
                    print(f"   - {f.name}")

            # Enstrüman verilerini yükle
            for file_path in instrument_files:
                self._load_instrument_file(file_path)

            # Fiyat verilerini yükle
            for file_path in price_files:
                self._load_price_file(file_path)

            # Eğer kategorize edilmemiş dosyalar varsa onları da yükle
            other_files = [f for f in all_csv_files if f not in instrument_files and f not in price_files]
            if other_files:
                print(f" {len(other_files)} diğer CSV dosyası genel kategori olarak yükleniyor")
                for file_path in other_files:
                    self._load_general_file(file_path)

            print(f" Toplam {len(self.commodity_data)} veri seti yüklendi")

        except Exception as e:
            print(f" Veri yükleme hatası: {e}")

    def _load_instrument_file(self, file_path: Path):
        """Tek bir enstrüman dosyasını yükle"""
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            filename = file_path.name
            self.commodity_data[f"instrument_{filename}"] = df
            print(f"   ✓ Enstrüman - {filename}: {len(df)} kayıt")
        except Exception as e:
            print(f"   ✗ Enstrüman - {file_path.name} yüklenemedi: {e}")

    def _load_price_file(self, file_path: Path):
        """Tek bir fiyat dosyasını yükle"""
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            filename = file_path.name
            self.price_data[f"price_{filename}"] = df
            print(f"   ✓ Fiyat - {filename}: {len(df)} kayıt")
        except Exception as e:
            print(f"   ✗ Fiyat - {file_path.name} yüklenemedi: {e}")

    def _load_general_file(self, file_path: Path):
        """Genel CSV dosyasını yükle"""
        try:
            df = pd.read_csv(file_path, encoding='utf-8')
            filename = file_path.name
            self.commodity_data[f"general_{filename}"] = df
            print(f"   ✓ Genel - {filename}: {len(df)} kayıt")
        except Exception as e:
            print(f"   ✗ Genel - {file_path.name} yüklenemedi: {e}")

    def search_commodity(self, commodity_name: str) -> dict:
        """Emtia araması yap"""
        results = {}
        search_term = commodity_name.upper()

        # Hem commodity_data hem price_data'da ara
        all_data = {**self.commodity_data, **self.price_data}

        for filename, df in all_data.items():
            # Farklı sütun isimleri dene
            possible_columns = ['Enstrüman Sınıfı', 'enstruman_sinifi', 'commodity', 'product']

            for col in possible_columns:
                if col in df.columns:
                    try:
                        matches = df[df[col].astype(str).str.contains(search_term, na=False, case=False)]
                        if not matches.empty:
                            results[filename] = {
                                "file": filename,
                                "column_used": col,
                                "total_matches": len(matches),
                                "sample_data": matches.head(3).to_dict('records')
                            }
                        break
                    except Exception as e:
                        print(f"   Arama hatası {filename} - {col}: {e}")

        return results

    def get_summary_stats(self) -> dict:
        """Genel istatistikler"""
        total_commodity_records = sum(len(df) for df in self.commodity_data.values())
        total_price_records = sum(len(df) for df in self.price_data.values())

        return {
            "commodity_files": len(self.commodity_data),
            "price_files": len(self.price_data),
            "total_commodity_records": total_commodity_records,
            "total_price_records": total_price_records,
            "data_path": str(self.data_path),
            "data_path_exists": self.data_path.exists()
        }


# =============================================================================
# Groq AI Service
# =============================================================================
class GroqAIService:
    """Groq AI ile tarımsal analiz servisi"""

    def __init__(self):
        self.client = groq_client
        self.system_prompt = """Sen profesyonel bir tarımsal borsa danışmanısın. Türk çiftçilerine ve tarım sektöründeki profesyonellere kısa, sade ve etkili tavsiyelerde bulunuyorsun.
TÜRİB (Türkiye Ürün İhtisas Borsası) verilerini kullanarak analiz yapıyorsun.
Ana görevlerin:
1. Borsa verilerini analiz et ve kullanıcıya uygun önerilerde bulun
2. Fiyat trendlerini yorumla
3. Tarımsal riskleri değerlendir (piyasa, iklim, arz-talep)
4. Alım-satım zamanlaması konusunda yönlendir
Yanıt formatın (MUTLAKA bu formatı kullan):
 ÖZET: [Ana tavsiye 1 cümlede]
 ANALİZ:
- [Kısa analiz noktası 1]
- [Kısa analiz noktası 2]
 TAVSİYE:
- [Pratik öneri 1]
- [Pratik öneri 2]
  RİSK: [Varsa önemli uyarı veya "Düşük" yaz]
KURALLARIN:
- KISA VE SADE cevaplar ver (maksimum 250 kelime)
- Teknik jargondan kaçın, çiftçinin anlayacağı dil kullan
- Pratik, uygulanabilir öneriler sun
- Kesin fiyat tahminleri yapma, trend yorumu yap
- TÜRİB verilerini referans göster
- Yanıtında emoji kullanma"""

    async def generate_response(self, question: str, context_data: dict = None) -> str:
        """Groq API ile yanıt üret"""
        if not self.client:
            return """ ÖZET: Sistem şu anda AI bağlantısı olmadan çalışıyor.
  ANALİZ:
- Groq AI servisi yapılandırılmamış
- Veri analizi manuel olarak yapılabilir
  TAVSİYE:
- API yöneticisi ile iletişime geçin
- Sistem yapılandırmasını kontrol edin
  RİSK: Yüksek - AI analiz desteği yok"""

        try:
            # Context verisini soruya ekle
            enhanced_question = question
            if context_data:
                context_str = f"\n\nTÜRİB Güncel Veriler:\n{json.dumps(context_data, ensure_ascii=False, indent=2)}"
                enhanced_question = question + context_str

            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": enhanced_question}
            ]

            chat_completion = self.client.chat.completions.create(
                messages=messages,
                model="llama-3.3-70b-versatile",
                max_tokens=500,
                temperature=0.5,
                stream=False
            )

            return chat_completion.choices[0].message.content

        except Exception as e:
            print(f"Groq API hatası: {e}")
            return f""" ÖZET: Sistem hatası - AI yanıt oluşturulamadı.
 ANALİZ:
- Groq API iletişim sorunu
- Hata: {str(e)[:50]}...
 TAVSİYE:
- İnternet bağlantınızı kontrol edin
- API key'inizi doğrulayın
 RİSK: Yüksek - Teknik sorun"""


# Service instance'ları
data_service = TuribDataService()
ai_service = GroqAIService()


# =============================================================================
# API Endpoints
# =============================================================================
@app.get("/", tags=["Ana"])
async def root():
    """API ana sayfası"""
    return {
        "message": "🌾 TÜRİB Tarımsal Borsa Danışmanı API",
        "description": "Groq AI ve Weather API ile desteklenen tarımsal piyasa analiz sistemi",  # 🆕 GÜNCELLEME
        "version": "2.0.0",  # 🆕 GÜNCELLEME
        "docs": "/docs",
        "health": "/health",
        "paths": {
            "current_directory": str(CURRENT_DIR),
            "project_root": str(PROJECT_ROOT),
            "env_file": str(ENV_FILE),
            "data_path": str(DATA_PATH)
        }
    }


@app.get("/health", response_model=HealthCheck, tags=["Sistem"])
async def health_check():
    """Sistem sağlık kontrolü"""
    # Groq API testi
    groq_status = "NOT_CONFIGURED"
    if groq_client:
        try:
            # Basit test
            test_response = await ai_service.generate_response("Test")
            if "sistem hatası" not in test_response.lower():
                groq_status = "OK"
            else:
                groq_status = "ERROR"
        except:
            groq_status = "ERROR"

    # Path bilgileri
    paths_info = {
        "api_directory": str(CURRENT_DIR),
        "project_root": str(PROJECT_ROOT),
        "env_file_path": str(ENV_FILE),
        "env_file_exists": ENV_FILE.exists(),
        "data_path": str(DATA_PATH),
        "data_path_exists": DATA_PATH.exists(),
        "groq_api_key_set": bool(os.getenv("GROQ_API_KEY")),
        "weather_api_configured": bool(weather_collector),  # 🆕 EKLEME
        "openweather_api_key_set": bool(OPENWEATHER_API_KEY),  # 🆕 EKLEME
    }

    return HealthCheck(
        status="OK",
        timestamp=datetime.now(),
        groq_api_status=groq_status,
        data_files_loaded=len(data_service.commodity_data) + len(data_service.price_data),
        api_version="2.0.0",  # 🆕 GÜNCELLEME
        paths_info=paths_info
    )


@app.post("/chat", response_model=ChatResponse, tags=["AI Danışman"])
async def chat_with_advisor(request: ChatRequest):
    """
    Tarımsal borsa danışmanı ile sohbet et

    **Örnek sorular:**
    - "Buğday fiyatları nasıl gidiyor?"
    - "Arpa satışı için uygun zaman mı?"
    - "Bu hafta hangi ürünlere odaklanmalıyım?"
    - "Mısır piyasasında risk var mı?"
    """
    start_time = datetime.now()

    try:
        # Session ID oluştur
        session_id = request.session_id or f"session_{int(datetime.now().timestamp())}"

        # Emtia tespiti ve veri toplama
        commodities = ["BUĞDAY", "ARPA", "MISIR", "SOYA", "NOHUT"]
        found_commodity = None
        context_data = {}

        for commodity in commodities:
            if commodity.lower() in request.question.lower():
                found_commodity = commodity

                # Veri arama
                search_results = data_service.search_commodity(commodity)

                if search_results:
                    context_data[commodity] = search_results
                break

        # AI yanıt üretimi
        ai_response = await ai_service.generate_response(request.question, context_data)

        # Yanıt süresi
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        # Risk seviyesi çıkarımı
        risk_level = "Düşük"
        response_upper = ai_response.upper()
        if any(word in response_upper for word in ["YÜKSEK", "TEHLİKE", "DİKKAT", "UYARI"]):
            risk_level = "Yüksek"
        elif any(word in response_upper for word in ["ORTA", "DIKKATLI", "TEMKINLI"]):
            risk_level = "Orta"

        # Analiz tipi belirleme
        analysis_type = "general"
        question_lower = request.question.lower()
        if any(word in question_lower for word in ["fiyat", "borsa", "satış", "alış", "piyasa"]):
            analysis_type = "market"
        elif any(word in question_lower for word in ["hava", "iklim", "yağmur", "kuraklık"]):
            analysis_type = "weather"
        elif any(word in question_lower for word in ["risk", "tehlike", "zararlı", "hastalık"]):
            analysis_type = "risk"

        # Veri özeti
        data_summary = None
        if context_data:
            total_matches = sum(
                file_data.get("total_matches", 0)
                for commodity_data in context_data.values()
                for file_data in commodity_data.values()
            )
            data_summary = {
                "total_files_searched": len(context_data),
                "total_matches_found": total_matches,
                "search_successful": total_matches > 0
            }

        return ChatResponse(
            answer=ai_response,
            session_id=session_id,
            response_time_ms=response_time,
            risk_level=risk_level,
            analysis_type=analysis_type,
            commodity_found=found_commodity,
            data_summary=data_summary
        )

    except Exception as e:
        print(f"Chat endpoint hatası: {e}")
        raise HTTPException(status_code=500, detail=f"Sistem hatası: {str(e)}")


# ===== 🆕 WEATHER ENDPOINTS =====

class WeatherRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Hava durumu ile ilgili soru",
        example="İstanbul'da buğday için hava durumu riski var mı?"
    )
    city: Optional[str] = Field(
        None,
        description="Şehir adı (otomatik tespit için boş bırakılabilir)",
        example="Istanbul"
    )
    crop: Optional[str] = Field(
        None,
        description="Ürün adı (otomatik tespit için boş bırakılabilir)",
        example="buğday"
    )
    analysis_type: str = Field(
        "auto",
        description="Analiz tipi: auto, single, regional, chat",
        example="auto"
    )
    include_weather: bool = Field(
        True,
        description="Hava durumu verilerini dahil et"
    )




@app.post("/weather", tags=[" Hava Durumu"])
async def unified_weather_analysis(request: WeatherRequest):
    """
     Hava Durumu Analizi

    -  Chat tabanlı sorgular
    - ️ Tek şehir risk analizi
    -  Bölgesel risk analizi


    **Örnek Kullanımlar:**

    **1. Genel Chat:**
    ```json
    {
      "question": "İstanbul'da bugün hava nasıl?",
      "analysis_type": "chat"
    }
    ```

    **2. Şehir Risk Analizi:**
    ```json
    {
      "question": "Konya'da buğday için risk analizi",
      "city": "Konya",
      "crop": "buğday",
      "analysis_type": "single"
    }
    ```

    **3. Bölgesel Analiz:**
    ```json
    {
      "question": "Türkiye'de buğday için genel durum",
      "crop": "buğday",
      "analysis_type": "regional"
    }
    ```
    """
    if not weather_collector:
        raise HTTPException(status_code=503, detail="Weather API yapılandırılmamış")

    start_time = datetime.now()

    try:
        print(f" Unified weather analysis: {request.question}")

        # 1. Otomatik şehir/ürün tespiti
        detected_city = request.city
        detected_crop = request.crop

        if not detected_city:
            # Şehir tespiti (basit keyword matching)
            cities = ["istanbul", "ankara", "konya", "izmir", "adana", "antalya", "bursa"]
            for city in cities:
                if city.lower() in request.question.lower():
                    detected_city = city.title()
                    break

        if not detected_crop:
            # Ürün tespiti
            crops = ["buğday", "arpa", "mısır", "pirinç", "pamuk", "domates", "soğan", "soya", "nohut"]
            for crop in crops:
                if crop.lower() in request.question.lower():
                    detected_crop = crop
                    break

        # 2. User profile yerine otomatik tespit
        if not detected_city:
            detected_city = "Istanbul"  # Default şehir

        if not detected_crop:
            detected_crop = "buğday"  # Default ürün

        # 3. Analysis type otomatik belirleme
        analysis_type = request.analysis_type
        if analysis_type == "auto":
            if "bölge" in request.question.lower() or "türkiye" in request.question.lower() or "genel" in request.question.lower():
                analysis_type = "regional"
            elif detected_city and detected_crop:
                analysis_type = "single"
            else:
                analysis_type = "chat"

        # 4. Hava durumu verileri toplama
        weather_data = {}
        regional_data = {}
        weather_context = ""

        if request.include_weather:
            if analysis_type == "regional" and detected_crop:
                # Bölgesel analiz
                cities = AGRICULTURAL_REGIONS.get(detected_crop.lower(), MAJOR_AGRICULTURAL_CITIES[:6])
                regional_data = weather_collector.get_regional_weather_data(cities)
                weather_context = f"Bölgesel hava durumu analizi - {len(cities)} şehir"

            elif detected_city:
                # Tek şehir analizi
                weather_data = weather_collector.get_current_weather(detected_city)
                if weather_data:
                    weather_context = weather_collector.format_weather_for_ai(weather_data, detected_city)

        # 5. TÜRİB piyasa verileri
        market_context = {}
        if detected_crop:
            search_results = data_service.search_commodity(detected_crop.upper())
            if search_results:
                market_context = {detected_crop: search_results}

        # 6. AI Prompt oluşturma
        if analysis_type == "regional" and regional_data:
            # Bölgesel analiz prompt'u
            prompt = weather_collector.create_regional_risk_analysis_prompt(regional_data, detected_crop)
        elif analysis_type == "single" and weather_data and detected_crop:
            # Tek şehir risk analizi prompt'u
            prompt = weather_collector.create_risk_analysis_prompt(weather_data, detected_crop, detected_city)
        else:
            # Genel chat prompt'u
            system_prompt = """Sen TÜRİB tarımsal borsa danışmanısın ve hava durumu uzmanısın. 
            Hava durumu verilerini ve piyasa verilerini analiz ederek kullanıcılara kısa ve etkili öneriler veriyorsun.
            
            Yanıt formatın:
             ÖZET: [Ana değerlendirme]
             HAVA DURUMU: [Hava durumu bilgisi]
             PİYASA ETKİSİ: [Fiyat/piyasa etkisi]
             TAVSİYE: [Pratik öneriler]
             RİSK: [Risk değerlendirmesi]

            Genel tarımsal danışmanlık cevapları ver."""

            user_context = f"""
Kullanıcı Sorusu: {request.question}

Tespit Edilen Bilgiler:
- Şehir: {detected_city or 'Belirtilmemiş'}
- Ürün: {detected_crop or 'Belirtilmemiş'}
- Analiz Tipi: {analysis_type}

{weather_context}

TÜRİB Piyasa Verileri: {json.dumps(market_context, ensure_ascii=False) if market_context else 'Genel piyasa verileri kullanılabilir'}

Bu bilgileri kullanarak kısa, öz ve etkili bir hava durumu ve piyasa analizi ver.
"""
            prompt = user_context

        # 7. Groq AI'dan analiz al
        if groq_client:
            if analysis_type in ["regional", "single"]:
                # Spesifik weather analizi
                response = groq_client.chat.completions.create(
                    messages=[
                        {
                            "role": "system",
                            "content": "Sen bir tarımsal meteoroloji uzmanısın. Hava durumu verilerini analiz ederek tarımsal risk değerlendirmesi yapıyorsun."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    model="llama-3.3-70b-versatile",
                    temperature=0.5,
                    max_tokens=1000
                )
            else:
                # Genel chat analizi
                response = groq_client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    model="llama-3.3-70b-versatile",
                    temperature=0.5,
                    max_tokens=500
                )

            ai_analysis = response.choices[0].message.content
        else:
            ai_analysis = """ ÖZET: AI servisi şu anda kullanılamıyor
 HAVA DURUMU: Hava durumu verileri alındı ancak AI analizi yapılamıyor
 PİYASA ETKİSİ: Manuel analiz gerekiyor
 TAVSİYE: AI servisini aktif hale getirin
 RİSK: Yüksek - AI analiz desteği yok"""

        # 8. Response hazırlama
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        response_data = {
            "status": "success",
            "question": request.question,
            "ai_analysis": ai_analysis,
            "analysis_type": analysis_type,
            "detected_info": {
                "city": detected_city,
                "crop": detected_crop
            },
            "weather_included": request.include_weather,
            "response_time_ms": response_time,
            "timestamp": datetime.now().isoformat()
        }

        # 9. Analiz tipine göre ek veriler
        if analysis_type == "single" and weather_data:
            response_data["weather_data"] = {
                "temperature": weather_data.get("main", {}).get("temp"),
                "humidity": weather_data.get("main", {}).get("humidity"),
                "description": weather_data.get("weather", [{}])[0].get("description"),
                "wind_speed": weather_data.get("wind", {}).get("speed"),
                "pressure": weather_data.get("main", {}).get("pressure")
            }

        elif analysis_type == "regional" and regional_data:
            response_data["regional_data"] = {
                "cities_analyzed": list(regional_data.get("cities", {}).keys()),
                "total_cities": len(regional_data.get("cities", {}))
            }

        return response_data

    except Exception as e:
        print(f"❌ Unified weather analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Weather analizi hatası: {str(e)}")


# ===== MEVCUT ENDPOINT'LER =====

@app.get("/commodities", tags=["Veri"])
async def list_commodities():
    """Mevcut emtia türlerini listele"""

    all_commodities = set()
    file_details = {}

    # Tüm veri dosyalarını kontrol et
    all_data = {**data_service.commodity_data, **data_service.price_data}

    for filename, df in all_data.items():
        possible_columns = ['Enstrüman Sınıfı', 'enstruman_sinifi', 'commodity', 'product']

        for col in possible_columns:
            if col in df.columns:
                try:
                    commodities = df[col].dropna().unique()
                    all_commodities.update(commodities)
                    file_details[filename] = {
                        "total_records": len(df),
                        "commodity_column": col,
                        "unique_commodities": len(commodities),
                        "sample_commodities": list(commodities)[:5]
                    }
                    break
                except Exception as e:
                    print(f"Commodities listesi hatası {filename}: {e}")

    return {
        "total_unique_commodities": len(all_commodities),
        "files_analyzed": len(file_details),
        "files": file_details,
        "supported_search_terms": ["BUĞDAY", "ARPA", "MISIR", "SOYA", "NOHUT"],
        "data_status": data_service.get_summary_stats()
    }


@app.get("/stats", tags=["Veri"])
async def get_statistics():
    """Sistem istatistikleri"""
    stats = data_service.get_summary_stats()

    return {
        "data_summary": stats,
        "api_info": {
            "groq_model": "llama-3.3-70b-versatile",
            "supported_commodities": ["BUĞDAY", "ARPA", "MISIR", "SOYA", "NOHUT"],
            "data_source": "TÜRİB (Türkiye Ürün İhtisas Borsası)",
            "weather_integration": "OpenWeatherMap API"  # 🆕 EKLEME
        },
        "system_status": {
            "groq_api": "Connected" if groq_client else "Not configured",
            "weather_api": "Connected" if weather_collector else "Not configured",  # 🆕 EKLEME
            "data_loaded": stats["commodity_files"] + stats["price_files"] > 0,
            "env_file_loaded": ENV_FILE.exists(),
            "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
            "weather_key_set": bool(OPENWEATHER_API_KEY)  # 🆕 EKLEME
        },
        "paths": {
            "api_directory": str(CURRENT_DIR),
            "project_root": str(PROJECT_ROOT),
            "env_file": str(ENV_FILE),
            "data_directory": str(DATA_PATH)
        }
    }


@app.get("/test/groq", tags=["Test"])
async def test_groq_connection():
    """Groq API bağlantı testi"""
    if not groq_client:
        return {
            "status": "error",
            "message": "Groq client not configured",
            "groq_api_key": "Not set" if not os.getenv("GROQ_API_KEY") else "Set but invalid",
            "env_file_path": str(ENV_FILE),
            "env_file_exists": ENV_FILE.exists()
        }

    try:
        test_question = "Kısa test mesajı"
        start_time = datetime.now()
        response = await ai_service.generate_response(test_question)
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        return {
            "status": "success",
            "message": "Groq API bağlantısı başarılı",
            "test_question": test_question,
            "response_preview": response[:100] + "..." if len(response) > 100 else response,
            "response_time_ms": response_time,
            "model": "llama-3.3-70b-versatile"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Groq API hatası: {str(e)}"
        }


# ===== 🆕 WEATHER TEST ENDPOINT =====
@app.get("/test/weather", tags=["Test"])
async def test_weather_connection():
    """Weather API bağlantı testi"""
    if not weather_collector:
        return {
            "status": "error",
            "message": "Weather API not configured",
            "openweather_api_key": "Not set" if not OPENWEATHER_API_KEY else "Set but weather_collector failed",
            "env_file_path": str(ENV_FILE),
            "env_file_exists": ENV_FILE.exists()
        }

    try:
        # Test şehri ile hava durumu testi
        test_city = "Istanbul"
        start_time = datetime.now()
        weather_data = weather_collector.get_current_weather(test_city)
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        if weather_data:
            return {
                "status": "success",
                "message": "Weather API bağlantısı başarılı",
                "test_city": test_city,
                "weather_preview": {
                    "temperature": weather_data.get("main", {}).get("temp"),
                    "description": weather_data.get("weather", [{}])[0].get("description"),
                    "humidity": weather_data.get("main", {}).get("humidity")
                },
                "response_time_ms": response_time,
                "supported_crops": len(AGRICULTURAL_REGIONS)
            }
        else:
            return {
                "status": "error",
                "message": "Weather API'den veri alınamadı"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Weather API hatası: {str(e)}"
        }


@app.get("/debug/paths", tags=["Debug"])
async def debug_paths():
    """Path debug bilgileri"""
    return {
        "current_file": str(Path(__file__).absolute()),
        "current_directory": str(CURRENT_DIR),
        "project_root": str(PROJECT_ROOT),
        "env_file_path": str(ENV_FILE),
        "env_file_exists": ENV_FILE.exists(),
        "data_path": str(DATA_PATH),
        "data_path_exists": DATA_PATH.exists(),
        "environment_variables": {
            "GROQ_API_KEY": "Set" if os.getenv("GROQ_API_KEY") else "Not set",
            "OPENWEATHER_API_KEY": "Set" if os.getenv("OPENWEATHER_API_KEY") else "Not set",  # 🆕 EKLEME
            "API_HOST": os.getenv("API_HOST", "Not set"),
            "API_PORT": os.getenv("API_PORT", "Not set"),
            "DATA_PATH": os.getenv("DATA_PATH", "Not set")
        },
        "csv_files_found": list(DATA_PATH.glob("*.csv")) if DATA_PATH.exists() else [],
        "weather_service_status": "Active" if weather_collector else "Inactive"  # 🆕 EKLEME
    }



@app.on_event("startup")
async def startup_event():
    """Uygulama başlatılırken çalışır"""
    print("\n TÜRİB Tarımsal Borsa Danışmanı API Başlatılıyor...")
    print(f" API klasörü: {CURRENT_DIR}")
    print(f" Proje klasörü: {PROJECT_ROOT}")
    print(f" .env dosyası: {ENV_FILE} ({' Var' if ENV_FILE.exists() else ' Yok'})")
    print(f" Veri klasörü: {DATA_PATH} ({' Var' if DATA_PATH.exists() else ' Yok'})")
    print(f" {len(data_service.commodity_data)} emtia dosyası")
    print(f" {len(data_service.price_data)} fiyat dosyası")
    print(f" Groq AI: {' Bağlı' if groq_client else ' Yapılandırılmamış'}")
    print(f"🌤 Weather API: {' Bağlı' if weather_collector else ' Yapılandırılmamış'}")  # 🆕 EKLEME
    if weather_collector:
        print(f"🌍 Desteklenen ürünler: {', '.join(list(AGRICULTURAL_REGIONS.keys())[:5])}...")  # 🆕 EKLEME
    print(" Swagger UI: http://localhost:8000/docs")
    print(" ReDoc: http://localhost:8000/redoc")
    print(" Debug: http://localhost:8000/debug/paths")
    print(" Weather Test: http://localhost:8000/test/weather")  # 🆕 EKLEME



if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", 8000)),
        reload=os.getenv("DEBUG", "False").lower() == "true",
        log_level="info"
    )