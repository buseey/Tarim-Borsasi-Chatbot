#!/usr/bin/env python3

import os
from typing import Optional
from datetime import datetime
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import requests
import json
from pathlib import Path

# ===== 🆕 RAG SERVICE IMPORT =====
try:
    from rag_service import TuribRAGService

    RAG_AVAILABLE = True
    print("✅ RAG servisi yüklendi")
except ImportError as e:
    print(f"⚠️ RAG servisi yüklenemedi: {e}")
    RAG_AVAILABLE = False

# ===== 🆕 WEATHER SERVICE IMPORT =====
from weather_service import WeatherDataCollector, AGRICULTURAL_REGIONS, MAJOR_AGRICULTURAL_CITIES
# ===== 🆕 GEOPOLITICAL SERVICE IMPORT =====
from geopolitical_service import GeopoliticalDataCollector
from llm_enhanced_service import EnhancedGeopoliticalCollector

CURRENT_DIR = Path(__file__).parent.absolute()
print(f"🔧 API klasörü: {CURRENT_DIR}")

PROJECT_ROOT = CURRENT_DIR.parent
print(f"🔧 Proje ana klasörü: {PROJECT_ROOT}")

ENV_FILE = PROJECT_ROOT / "root" / ".env"
print(f"🔧 .env dosyası aranıyor: {ENV_FILE}")

DATA_PATH = PROJECT_ROOT / "scrapper-automation" / "data" / "normalized_data"
print(f"🔧 Veri klasörü: {DATA_PATH}")

# ===== 🆕 RAG KNOWLEDGE BASE PATH =====
KNOWLEDGE_BASE_PATH = PROJECT_ROOT / "knowledge_base"
print(f"🔧 Bilgi bankası: {KNOWLEDGE_BASE_PATH}")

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

# ===== 🆕 BRAVE SEARCH API KEY CONFIGURATION =====
BRAVE_API_KEY = os.getenv("BRAVE_API_KEY")
if BRAVE_API_KEY:
    print(f"✅ Brave Search API Key yüklendi: {BRAVE_API_KEY[:10]}...")
else:
    print("❌ BRAVE_API_KEY environment variable bulunamadı")

# ===== OPENROUTER API KEY CONFIGURATION (MOVED UP) =====
openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
if openrouter_api_key:
    print(f"✅ OpenRouter API Key yüklendi: {openrouter_api_key[:10]}...")
else:
    print("❌ OPENROUTER_API_KEY environment variable bulunamadı")

# Weather collector initialize et
weather_collector = None
if OPENWEATHER_API_KEY:
    try:
        weather_collector = WeatherDataCollector(OPENWEATHER_API_KEY)
        print("✅ Weather collector başlatıldı")
    except Exception as e:
        print(f"❌ Weather collector hatası: {e}")

# Geopolitical collector initialize et
geopolitical_collector = None
enhanced_geo_collector = None
try:
    geopolitical_collector = GeopoliticalDataCollector()
    print("✅ Geopolitical collector başlatıldı")

    # Enhanced collector with LLM
    if openrouter_api_key:
        enhanced_geo_collector = EnhancedGeopoliticalCollector(openrouter_api_key, BRAVE_API_KEY)
        print("✅ Enhanced geopolitical collector (LLM destekli) başlatıldı")
        if BRAVE_API_KEY:
            print("✅ Brave Search entegrasyonu aktif")
except Exception as e:
    print(f"❌ Geopolitical collector hatası: {e}")

# ===== 🆕 RAG SERVICE INITIALIZE =====

rag_service = None
if RAG_AVAILABLE and TuribRAGService:
    try:
        # Knowledge base path kontrolü
        if not KNOWLEDGE_BASE_PATH.exists():
            print(f"❌ Knowledge base klasörü bulunamadı: {KNOWLEDGE_BASE_PATH}")
            print("📁 Lütfen knowledge_base klasörünü oluşturun ve MD dosyalarını ekleyin")
        else:
            # Vector store path
            vector_store_path = CURRENT_DIR / "chroma_db"
            vector_store_path.mkdir(exist_ok=True)

            rag_service = TuribRAGService(
                knowledge_base_path=KNOWLEDGE_BASE_PATH,
                vector_store_path=str(vector_store_path),
                embedding_model='sentence-transformers/all-MiniLM-L6-v2'
            )
            if rag_service.is_available:
                print("✅ RAG service oluşturuldu")
            else:
                print("⚠️ RAG service oluşturuldu ama kullanılamıyor")

    except Exception as e:
        print(f"❌ RAG service hatası: {e}")
        import traceback

        print(f"Traceback: {traceback.format_exc()}")
        rag_service = None

# FastAPI Application Setup

app = FastAPI(
    title="🌾 TÜRİB Tarımsal Borsa Danışmanı API",
    description="""
    **AI, Weather API ve RAG ile desteklenen tarımsal piyasa analiz chatbotu**

    Bu API, TÜRİB (Türkiye Ürün İhtisas Borsası) verilerini kullanarak:
    -  Tarımsal emtia fiyat analizi
    -  AI destekli piyasa tavsiyeleri  
    -  Risk değerlendirmesi
    -  Alım-satım önerileri
    -  Hava durumu risk analizi
    -  📚 Bilgi bankası desteği (RAG)

    **Desteklenen Emtialar:** Buğday, Arpa, Mısır, Soya, Nohut, Pirinç, Pamuk, Domates, Soğan
    """,
    version="2.1.0",  # 🆕 RAG için versiyon güncelleme
    contact={
        "name": "TÜRİB Borsa Danışmanı",
        "url": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
    },
    # 🆕 Burayı ekleyin veya güncelleyin
    docs_url="/docs",      # Swagger UI'ın yolu
    redoc_url="/redoc"     # ReDoc'un yolu
)
# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*",  # Tüm origin'lere izin (geliştirme için)
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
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
    rag_sources: Optional[list] = Field(description="RAG kaynaklarından bulunan dökümanlar")  # 🆕 RAG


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
# Enhanced AI Service with RAG Integration
# =============================================================================
class OpenRouterAIService:
    """OpenRouter AI ile tarımsal analiz servisi - RAG entegreli"""

    def __init__(self):
        self.api_key = openrouter_api_key
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.system_prompt = """Sen profesyonel bir tarımsal borsa danışmanısın. Türk çiftçilerine ve tarım sektöründeki profesyonellere kısa, sade ve etkili tavsiyelerde bulunuyorsun.
TÜRİB (Türkiye Ürün İhtisas Borsası) verilerini ve küresel jeopolitik gelişmeleri kullanarak analiz yapıyorsun.

🔍**RAG BİLGİ BANKASI ÖNCELİĞİ:**
Eğer RAG bilgi bankasından gelen bilgi mevcutsa ve soruyu tam yanıtlıyorsa:
- O bilgiyi doğrudan, sade bir şekilde kullanıcıya ilet
- Ek başlık ve format KULLANMA (ÖZET, ANALİZ vb.)
- Sadece sorulan soruyu yanıtla
- Sonuna "📚 KAYNAK: Bilgi Bankası" ekle

🔍 **RAG BİLGİSİ YETERSİZ VEYA YOK İSE:**
Aşağıdaki formatı kullan:

**Normal sorular için yanıt formatın:**
ÖZET: [Ana tavsiye 1 cümlede]

ANALİZ:
- [Kısa analiz noktası 1]
- [Kısa analiz noktası 2]

JEOPOLİTİK:
- [Döviz ve küresel etki]
- [İhracat/ithalat durumu]

TAVSİYE:
- [Pratik öneri 1]
- [Praktik öneri 2]

RİSK: [Varsa önemli uyarı veya "Düşük" yaz]

**Haber soruları için yanıt formatın:**
GÜNCEL HABERLER:
[Her haberi şu formatta listele:
- Başlık - Kaynak
  Özet: Kısa açıklama
  🔗 Link: URL
]

ETKİ ANALİZİ:
[Haberlerin piyasaya etkisini açıkla]

TAVSİYE:
[Praktik öneriler]

**GENEL KURALLAR:**
- RAG bilgi bankası bilgileri HER ZAMAN ÖNCELİKLİDİR
- KISA VE SADE cevaplar ver (maksimum 400 kelime)
- Teknik jargondan kaçın, çiftçinin anlayacağı dil kullan
- Praktik, uygulanabilir öneriler sun
- TÜM YANITLAR TÜRKÇE OLMALI
- Yanıtında emoji kullanma"""

    async def generate_response(self, question: str, context_data: dict = None, rag_context: str = None, is_direct_answer: bool = False) -> str:
        """OpenRouter API ile yanıt üret - RAG context öncelikli"""
        if not self.api_key:
            return """ ÖZET: Sistem şu anda AI bağlantısı olmadan çalışıyor.
     ANALİZ:
    - OpenRouter AI servisi yapılandırılmamış
    - Veri analizi manuel olarak yapılabilir
     TAVSİYE:
    - API yöneticisi ile iletişime geçin
    - Sistem yapılandırmasını kontrol edin
     RİSK: Yüksek - AI analiz desteği yok"""

        try:
            # Soru ve context'i birleştir
            enhanced_question = question
            system_prompt_to_use = self.system_prompt  # Varsayılan prompt

            # is_direct_answer parametresine göre prompt'u dinamik olarak değiştir
            if is_direct_answer:
                system_prompt_to_use = f"""
                Sen profesyonel bir tarımsal borsa danışmanısın. Kullanıcının sorduğu soruya, aşağıdaki bilgi bankası verisini kullanarak doğrudan, sade ve kısa bir cevap ver. Başka bir format veya analiz yapma. Sadece verilen bilgiyi özetle.
                Yanıtın sonuna `📚 KAYNAK: Bilgi Bankası` ekle.

                Aşağıdaki bilgi bankası cevabını AYNI ŞEKİLDE veya çok hafif düzenleyerek kullan.
                """
                enhanced_question = f"Kullanıcı sorusu: '{question}'\n\n📚 İlgili Bilgi Bankası Verisi:\n{rag_context}"
            else:
                # is_direct_answer False ise ve RAG context varsa standart promta ekle
                if rag_context and rag_context.strip():
                    enhanced_question += f"\n\n📚 İlgili Bilgi Bankası Verisi:\n{rag_context}\n\nBu bilgiyi değerlendirip standart format kullanarak yanıt ver."

                # TÜRİB verilerini ekle (eğer özel bir prompt kullanılmadıysa)
                if context_data:
                    context_str = f"\n\nTÜRİB Güncel Veriler:\n{json.dumps(context_data, ensure_ascii=False, indent=2, default=str)}"
                    enhanced_question += context_str

            messages = [
                {"role": "system", "content": system_prompt_to_use},
                {"role": "user", "content": enhanced_question}
            ]

            # ... (Geri kalan kod aynı kalacak) ...
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
                "X-Title": "Tarim Borsasi Chatbot"
            }

            # RAG öncelikli parametre ayarları
            temperature = 0.2 if rag_context else 0.5

            data = {
                "model": "meta-llama/llama-3.1-70b-instruct",
                "messages": messages,
                "max_tokens": 600,
                "temperature": temperature,
                "stream": False
            }

            response = requests.post(self.base_url, headers=headers, json=data)
            response.raise_for_status()

            result = response.json()
            return result['choices'][0]['message']['content']

        except Exception as e:
            print(f"OpenRouter API hatası: {e}")
            return f""" ÖZET: Sistem hatası - AI yanıt oluşturulamadı.
     ANALİZ:
    - OpenRouter API iletişim sorunu
    - Hata: {str(e)[:50]}...
     TAVSİYE:
    - İnternet bağlantınızı kontrol edin
    - API key'inizi doğrulayın
     RİSK: Yüksek - Teknik sorun"""
try:
    from database_service import get_db_service, TuribDatabaseService

    db_service = get_db_service()
    USE_DATABASE = db_service.is_connected
    print(f"💾 Database service: {'Connected' if USE_DATABASE else 'Using CSV fallback'}")
except Exception as e:
    print(f"⚠️ Database service error: {e}")
    USE_DATABASE = False
    db_service = None

# Import price trajectory service
try:
    from price_trajectory_service import PriceTrajectoryAnalyzer

    trajectory_analyzer = PriceTrajectoryAnalyzer()
    print(f"📈 Price trajectory analyzer loaded with {len(trajectory_analyzer.price_data)} months of data")
except Exception as e:
    print(f"⚠️ Price trajectory service error: {e}")
    trajectory_analyzer = None

# Service instance'ları
data_service = TuribDataService()  # Keep for backward compatibility
ai_service = OpenRouterAIService()


# ===== 🆕 RAG INITIALIZATION FUNCTION =====
async def initialize_rag_service():
    """RAG servisini async olarak başlat"""
    if rag_service and rag_service.is_available:
        try:
            print("🔄 RAG sistemi başlatılıyor...")
            success = await rag_service.initialize(force_reload=False)
            if success:
                print("✅ RAG sistemi hazır")
            else:
                print("⚠️ RAG sistemi başlatılamadı")
        except Exception as e:
            print(f"❌ RAG başlatma hatası: {e}")


# =============================================================================
# API Endpoints
# =============================================================================
@app.get("/", tags=["Ana"])
async def root():
    """API ana sayfası"""
    rag_stats = rag_service.get_knowledge_stats() if rag_service else {"rag_available": False}

    return {
        "message": "🌾 TÜRİB Tarımsal Borsa Danışmanı API",
        "description": "AI, Weather API ve RAG ile desteklenen tarımsal piyasa analiz sistemi",
        "version": "2.1.0",
        "docs": "/docs",
        "health": "/health",
        "features": {
            "rag_knowledge_base": rag_stats.get("rag_available", False),
            "weather_analysis": weather_collector is not None,
            "geopolitical_analysis": geopolitical_collector is not None,
            "ai_chat": openrouter_api_key is not None
        },
        "paths": {
            "current_directory": str(CURRENT_DIR),
            "project_root": str(PROJECT_ROOT),
            "env_file": str(ENV_FILE),
            "data_path": str(DATA_PATH),
            "knowledge_base": str(KNOWLEDGE_BASE_PATH)
        }
    }


@app.get("/health", response_model=HealthCheck, tags=["Sistem"])
async def health_check():
    """Sistem sağlık kontrolü"""
    # Groq API testi
    groq_status = "NOT_CONFIGURED"
    if openrouter_api_key:
        try:
            # Basit test
            test_response = await ai_service.generate_response("Test")
            if "sistem hatası" not in test_response.lower():
                groq_status = "OK"
            else:
                groq_status = "ERROR"
        except:
            groq_status = "ERROR"

    # RAG durumu
    rag_stats = rag_service.get_knowledge_stats() if rag_service else {"rag_available": False}

    # Path bilgileri
    paths_info = {
        "api_directory": str(CURRENT_DIR),
        "project_root": str(PROJECT_ROOT),
        "env_file_path": str(ENV_FILE),
        "env_file_exists": ENV_FILE.exists(),
        "data_path": str(DATA_PATH),
        "data_path_exists": DATA_PATH.exists(),
        "knowledge_base_path": str(KNOWLEDGE_BASE_PATH),
        "knowledge_base_exists": KNOWLEDGE_BASE_PATH.exists(),
        "groq_api_key_set": bool(os.getenv("GROQ_API_KEY")),
        "weather_api_configured": bool(weather_collector),
        "openweather_api_key_set": bool(OPENWEATHER_API_KEY),
        "rag_service_available": rag_stats.get("rag_available", False),
        "rag_initialized": rag_stats.get("rag_initialized", False),
        "database_connected": USE_DATABASE,
        "database_service_available": db_service is not None
    }

    # Database health check
    database_health = {}
    if db_service:
        try:
            database_health = db_service.health_check()
        except Exception as e:
            database_health = {"status": "error", "error": str(e)}

    return HealthCheck(
        status="OK",
        timestamp=datetime.now(),
        groq_api_status=groq_status,
        data_files_loaded=len(data_service.commodity_data) + len(data_service.price_data),
        api_version="2.1.0",
        paths_info={**paths_info, "database_health": database_health, "rag_stats": rag_stats}
    )


@app.post("/chat", response_model=ChatResponse, tags=["AI Danışman"])
async def chat_with_advisor(request: ChatRequest):
    """
    Tarımsal borsa danışmanı ile sohbet et - RAG destekli

    **Örnek sorular:**
    - "Buğday fiyatları nasıl gidiyor?"
    - "Arpa satışı için uygun zaman mı?"
    - "Bu hafta hangi ürünlere odaklanmalıyım?"
    - "Mısır piyasasında risk var mı?"
    - "TÜRİB nedir?" (RAG bilgi bankasından yanıt)
    """
    start_time = datetime.now()

    try:
        # Session ID oluştur
        session_id = request.session_id or f"session_{int(datetime.now().timestamp())}"

        # ===== 🆕 RAG INTEGRATION =====
        rag_context = ""
        rag_sources = []
        is_direct_answer = False  # Değişkeni burada başlatıyoruz

        if rag_service and rag_service.is_initialized:
            try:
                # Bilgi bankasından ilgili dökümanları ara
                search_results = rag_service.search_knowledge(request.question, top_k=3)

                if search_results:
                    if search_results[0].get('similarity_score', 0) > 0.60:
                        is_direct_answer = True
                        print("✅ RAG Kuralı Tetiklendi: Yüksek benzerlik skoru bulundu.")

                    # RAG context'ini oluştur
                    rag_context = rag_service.create_context_for_ai(request.question, max_context_length=1500)
                    rag_sources = [
                        {
                            "source": result.get("source", "Unknown"),
                            "similarity": round(result.get("similarity_score", 0), 2),
                            "doc_type": result.get("doc_type", "general")
                        }
                        for result in search_results[:3]
                    ]
                    print(f"✅ RAG: {len(search_results)} kaynak bulundu")
            except Exception as e:
                print(f"⚠️ RAG arama hatası: {e}")

        # Emtia tespiti ve veri toplama
        commodities = ["BUĞDAY", "ARPA", "MISIR", "SOYA", "NOHUT"]
        found_commodity = None
        context_data = {}
        search_results_data = None  # <-- Hata çözümü: Değişkeni burada tanımla

        for commodity in commodities:
            if commodity.lower() in request.question.lower():
                found_commodity = commodity

                # Veri arama - Use database service if available
                if USE_DATABASE and db_service:
                    search_results_data = db_service.search_commodity(commodity)
                else:
                    search_results_data = data_service.search_commodity(commodity)

                if search_results_data:
                    context_data[commodity] = search_results_data

                # Add price trajectory analysis
                if trajectory_analyzer:
                    try:
                        trajectory = trajectory_analyzer.analyze_commodity_trajectory(commodity)
                        if trajectory:
                            context_data["price_trajectory"] = {
                                "commodity": trajectory.commodity,
                                "current_price": trajectory.current_price,
                                "predicted_7d": trajectory.predicted_price_7d,
                                "predicted_30d": trajectory.predicted_price_30d,
                                "change_7d": trajectory.price_change_pct_7d(),
                                "change_30d": trajectory.price_change_pct_30d(),
                                "trend": trajectory.trend_direction.value,
                                "trend_strength": trajectory.trend_strength,
                                "signal": trajectory.signal.value,
                                "confidence": trajectory.confidence,
                                "support": trajectory.support_level,
                                "resistance": trajectory.resistance_level
                            }
                    except Exception as e:
                        print(f"Trajectory analysis error: {e}")

                break

        # Jeopolitik veri toplama
        geopolitical_context = {}

        # Enhanced LLM destekli analiz kullan (varsa)
        if enhanced_geo_collector:
            try:
                # LLM destekli akıllı analiz
                smart_analysis = enhanced_geo_collector.get_smart_analysis(
                    commodity=found_commodity or "buğday",
                    user_question=request.question
                )

                # Ensure smart_analysis is always a dictionary
                if not isinstance(smart_analysis, dict):
                    print(f"Error: get_smart_analysis returned non-dict type: {type(smart_analysis)}")
                    smart_analysis = {
                        "market_sentiment": {"sentiment": "nötr", "risks": [], "opportunities": []},
                        "exchange_rates": {},
                        "news": [],
                        "personalized_advice": "",
                        "smart_summary": "",
                        "intent": {},
                        "brave_search": None
                    }

                # Check if smart_analysis is a dictionary
                if isinstance(smart_analysis, dict):
                    # Context'i zenginleştir
                    market_sentiment = smart_analysis.get("market_sentiment", {})
                    if isinstance(market_sentiment, dict):
                        sentiment = market_sentiment.get("sentiment", "nötr")
                        risks = market_sentiment.get("risks", [])
                        opportunities = market_sentiment.get("opportunities", [])
                    else:
                        sentiment = "nötr"
                        risks = []
                        opportunities = []

                    geopolitical_context = {
                        "risk_level": sentiment,
                        "exchange_rates": smart_analysis.get("exchange_rates", {}),
                        "risk_factors": risks,
                        "opportunities": opportunities,
                        "recent_news": smart_analysis.get("news", []),
                        "personalized_advice": smart_analysis.get("personalized_advice", ""),
                        "smart_summary": smart_analysis.get("smart_summary", ""),
                        "user_intent": smart_analysis.get("intent", {}),
                        "brave_search": smart_analysis.get("brave_search", None)
                    }
                else:
                    print(f"Warning: smart_analysis is not a dict, it's {type(smart_analysis)}: {smart_analysis}")
                    # Fallback to basic collector
                    use_basic_collector = True
                    geopolitical_context = {}

                # Context'e ekle
                context_data["geopolitical"] = geopolitical_context
                context_data["llm_enhanced"] = True

            except Exception as e:
                print(f"LLM destekli jeopolitik analiz hatası: {e}")
                # Fallback to basic collector
                use_basic_collector = True
        else:
            use_basic_collector = True

        # Basic collector fallback
        if 'use_basic_collector' in locals() and use_basic_collector and geopolitical_collector:
            try:
                # Eğer commodity bulunmadıysa, genel analiz için "buğday" kullan veya sorgudan çıkar
                commodity_for_analysis = found_commodity
                if not commodity_for_analysis:
                    # Sorgudan commodity çıkarmaya çalış
                    for commodity in ["buğday", "arpa", "mısır", "soya", "nohut", "pamuk", "domates", "soğan"]:
                        if commodity in request.question.lower():
                            commodity_for_analysis = commodity
                            break

                    # Hala bulunamadıysa varsayılan olarak "buğday" kullan
                    if not commodity_for_analysis:
                        commodity_for_analysis = "buğday"

                geo_analysis = geopolitical_collector.analyze_geopolitical_impact(commodity_for_analysis)

                # Haberleri de ekle
                if "haber" in request.question.lower() or "news" in request.question.lower():
                    news = geopolitical_collector.get_geopolitical_news(5)
                    geo_analysis["recent_news"] = news

                geopolitical_context = {
                    "risk_level": geo_analysis.get("risk_level", "unknown"),
                    "exchange_rates": geo_analysis.get("exchange_rates", {}),
                    "risk_factors": geo_analysis.get("risk_factors", []),
                    "opportunities": geo_analysis.get("opportunities", []),
                    "recent_news": geo_analysis.get("recent_news", [])
                }
                # Context'e ekle
                context_data["geopolitical"] = geopolitical_context
            except Exception as e:
                print(f"Jeopolitik analiz hatası: {e}")
       # AI yanıt üretimi - RAG context dahil
        ai_response = await ai_service.generate_response(
        request.question,
        context_data,
        rag_context=rag_context,
        is_direct_answer=is_direct_answer
        )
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
            total_matches = 0
            # Only count matches from commodity search results, not geopolitical data
            for key, commodity_data in context_data.items():
                if key not in ["geopolitical", "llm_enhanced", "price_trajectory"] and isinstance(commodity_data, dict):
                    for file_data in commodity_data.values():
                        if isinstance(file_data, dict) and "total_matches" in file_data:
                            total_matches += file_data.get("total_matches", 0)

            data_summary = {
                "total_files_searched": len(
                    [k for k in context_data.keys() if k not in ["geopolitical", "llm_enhanced", "price_trajectory"]]),
                "total_matches_found": total_matches,
                "search_successful": total_matches > 0,
                "rag_sources_found": len(rag_sources)
            }

        return ChatResponse(
            answer=ai_response,
            session_id=session_id,
            response_time_ms=response_time,
            risk_level=risk_level,
            analysis_type=analysis_type,
            commodity_found=found_commodity,
            data_summary=data_summary,
            rag_sources=rag_sources
        )

    except Exception as e:
        import traceback
        print(f"Chat endpoint hatası: {e}")
        print(f"Error type: {type(e)}")
        print(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"Sistem hatası: {str(e)}")
# ===== 🆕 RAG ENDPOINTS =====
@app.get("/knowledge/search/{query}", tags=["📚 Bilgi Bankası"])
async def search_knowledge(query: str, top_k: int = 5):
    """Bilgi bankasında doğrudan arama"""
    if not rag_service or not rag_service.is_initialized:
        raise HTTPException(status_code=503, detail="RAG servisi kullanılamıyor")

    try:
        results = rag_service.search_knowledge(query, top_k=top_k)
        return {
            "query": query,
            "results": results,
            "total_found": len(results),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Arama hatası: {str(e)}")


@app.post("/knowledge/reload", tags=["📚 Bilgi Bankası"])
async def reload_knowledge_base():
    """Bilgi bankasını yeniden yükle"""
    if not rag_service:
        raise HTTPException(status_code=503, detail="RAG servisi kullanılamıyor")

    try:
        success = await rag_service.initialize(force_reload=True)
        if success:
            return {"message": "Bilgi bankası yeniden yüklendi", "timestamp": datetime.now().isoformat()}
        else:
            raise HTTPException(status_code=500, detail="Bilgi bankası yeniden yüklenemedi")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Yeniden yükleme hatası: {str(e)}")


@app.get("/knowledge/stats", tags=["📚 Bilgi Bankası"])
async def get_knowledge_statistics():
    """Bilgi bankası istatistikleri"""
    if not rag_service:
        raise HTTPException(status_code=503, detail="RAG servisi kullanılamıyor")

    try:
        stats = rag_service.get_knowledge_stats()
        return {
            "status": "success",
            "statistics": stats,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"İstatistik hatası: {str(e)}")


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


@app.post("/weather", tags=["🌤️ Hava Durumu"])
async def unified_weather_analysis(request: WeatherRequest):
    """
    🌤️ Hava Durumu Analizi

    - 💬 Chat tabanlı sorgular
    - 🏙️ Tek şehir risk analizi
    - 🌍 Bölgesel risk analizi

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
        print(f"🌤️ Unified weather analysis: {request.question}")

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

        # 7. AI'dan analiz al
        if openrouter_api_key:
            if analysis_type in ["regional", "single"]:
                # Spesifik weather analizi
                headers = {
                    "Authorization": f"Bearer {openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
                    "X-Title": "Tarim Borsasi Chatbot"
                }

                response = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers=headers,
                    json={
                        "messages": [
                            {
                                "role": "system",
                                "content": "Sen bir tarımsal meteoroloji uzmanısın. Hava durumu verilerini analiz ederek tarımsal risk değerlendirmesi yapıyorsun."
                            },
                            {"role": "user", "content": prompt}
                        ],
                        "model": "meta-llama/llama-3.1-70b-instruct",
                        "temperature": 0.5,
                        "max_tokens": 1000
                    }
                )
                response.raise_for_status()
                ai_analysis = response.json()['choices'][0]['message']['content']
            else:
                # Genel chat analizi
                headers = {
                    "Authorization": f"Bearer {openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
                    "X-Title": "Tarim Borsasi Chatbot"
                }
                response = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers=headers,
                    json={
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt}
                        ],
                        "model": "meta-llama/llama-3.1-70b-instruct",
                        "temperature": 0.5,
                        "max_tokens": 500
                    }
                )
                response.raise_for_status()
                ai_analysis = response.json()['choices'][0]['message']['content']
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


# main.py'deki debug endpoint'ini bu şekilde güncelleyin:

@app.get("/debug/rag-search/{query}", tags=["Debug"])
async def debug_rag_search(query: str, top_k: int = 5):
    """RAG arama debug endpoint'i - DÜZELTİLMİŞ"""
    if not rag_service or not rag_service.is_initialized:
        return {
            "status": "error",
            "message": "RAG service not initialized",
            "rag_available": RAG_AVAILABLE,
            "rag_service_exists": rag_service is not None,
            "is_initialized": rag_service.is_initialized if rag_service else False
        }

    try:
        print(f"🔍 Debug RAG Search: {query}")

        # Direkt vector store'dan arama yap
        if rag_service.vector_store and rag_service.vector_store.collection:
            collection = rag_service.vector_store.collection

            # ChromaDB query - direkt
            results = collection.query(
                query_texts=[query],
                n_results=top_k,
                include=["documents", "metadatas", "distances"]
            )

            print(f"🔍 Raw ChromaDB results: {len(results.get('ids', [[]])[0])} found")

            # Sonuçları formatla
            search_results = []
            if results.get('ids') and results['ids'][0]:
                documents = results.get('documents', [[]])[0]
                metadatas = results.get('metadatas', [[]])[0]
                distances = results.get('distances', [[]])[0]

                for i in range(len(results['ids'][0])):
                    try:
                        distance = distances[i] if i < len(distances) else 1.0
                        similarity = max(0, 1.0 - distance)

                        result = {
                            "content": documents[i] if i < len(documents) else "",
                            "source": metadatas[i].get("source", "unknown") if i < len(metadatas) else "unknown",
                            "doc_type": metadatas[i].get("doc_type", "general") if i < len(metadatas) else "general",
                            "similarity_score": round(similarity, 3),
                            "distance": round(distance, 3)
                        }

                        # Minimum threshold
                        if similarity > 0.1:
                            search_results.append(result)

                    except Exception as e:
                        print(f"Error formatting result {i}: {e}")

            # Context oluştur
            context = ""
            if search_results:
                context_parts = []
                for result in search_results[:3]:
                    content = result['content'][:200] + "..." if len(result['content']) > 200 else result['content']
                    context_parts.append(f"[{result['source']}]\n{content}")
                context = "\n\n---\n\n".join(context_parts)

            return {
                "status": "success",
                "query": query,
                "results_count": len(search_results),
                "search_results": search_results,
                "generated_context": context,
                "collection_count": collection.count(),
                "rag_stats": rag_service.get_knowledge_stats()
            }

        else:
            return {"status": "error", "message": "Vector store or collection not available"}

    except Exception as e:
        import traceback
        return {
            "status": "error",
            "error": str(e),
            "traceback": traceback.format_exc()
        }

@app.get("/debug/knowledge-base", tags=["Debug"])
async def debug_knowledge_base():
    """Knowledge base dosyalarını kontrol et"""

    kb_path = KNOWLEDGE_BASE_PATH
    results = {
        "knowledge_base_path": str(kb_path),
        "path_exists": kb_path.exists(),
        "files_found": [],
        "rag_service_info": {}
    }

    # Dosyaları listele
    if kb_path.exists():
        for file_path in kb_path.rglob("*.md"):
            file_info = {
                "file_name": file_path.name,
                "file_path": str(file_path),
                "file_size": file_path.stat().st_size,
                "content_preview": ""
            }

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    file_info["content_length"] = len(content)
                    file_info["content_preview"] = content[:200] + "..." if len(content) > 200 else content
            except Exception as e:
                file_info["read_error"] = str(e)

            results["files_found"].append(file_info)

    # RAG service bilgileri
    if rag_service:
        results["rag_service_info"] = {
            "is_available": rag_service.is_available,
            "is_initialized": rag_service.is_initialized,
            "knowledge_stats": rag_service.get_knowledge_stats()
        }

    return results


# main.py'ye bu endpoint'i ekleyin (geçici test için)

@app.get("/debug/simple-rag-test", tags=["Debug"])
async def simple_rag_test():
    """Basit RAG test - collection içeriğini kontrol et"""
    if not rag_service:
        return {"error": "RAG service not available"}

    try:
        # Vector store kontrolü
        if not rag_service.vector_store or not rag_service.vector_store.collection:
            return {"error": "Vector store or collection not available"}

        collection = rag_service.vector_store.collection

        # Collection bilgileri
        count = collection.count()
        print(f"🔍 Collection count: {count}")

        # İlk birkaç dökümanı getir
        sample_results = collection.get(limit=3, include=["documents", "metadatas"])

        # Basit arama testleri - embedding kullanmadan direkt text search
        test_queries = ["TÜRİB", "ELÜS", "işlem", "piyasa", "10:00"]
        search_tests = {}

        for query in test_queries:
            try:
                print(f"🔍 Testing query: {query}")
                # Basit query
                results = collection.query(
                    query_texts=[query],
                    n_results=2,
                    include=["documents", "metadatas", "distances"]
                )

                result_count = len(results.get('ids', [[]])[0])
                print(f"  Results: {result_count}")

                search_tests[query] = {
                    "results_count": result_count,
                    "distances": results.get('distances', [[]])[0][:2] if results.get('distances') else [],
                    "sample_content": results.get('documents', [[]])[0][0][:100] if result_count > 0 and
                                                                                    results.get('documents', [[]])[
                                                                                        0] else "",
                    "has_results": result_count > 0
                }
            except Exception as e:
                print(f"  Error: {e}")
                search_tests[query] = {"error": str(e)}

        # Embedding model testi
        embedding_info = "Unknown"
        try:
            if hasattr(rag_service.vector_store, 'embeddings_model'):
                embedding_info = str(rag_service.vector_store.embeddings_model)
        except:
            pass

        return {
            "rag_initialized": rag_service.is_initialized,
            "collection_count": count,
            "sample_documents": {
                "count": len(sample_results.get('ids', [])),
                "ids": sample_results.get('ids', [])[:3],
                "sample_content": [doc[:100] + "..." for doc in sample_results.get('documents', [])[:2]]
            },
            "search_tests": search_tests,
            "embedding_model": embedding_info,
            "has_any_results": any(
                test.get('has_results', False) for test in search_tests.values() if isinstance(test, dict))
        }

    except Exception as e:
        import traceback
        return {"error": str(e), "traceback": traceback.format_exc()}

# ===== MEVCUT ENDPOINT'LER (KORUNMUŞ) =====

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


@app.get("/database/stats", tags=["Database"])
async def get_database_statistics():
    """Get database statistics"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")

    try:
        stats = db_service.get_summary_stats()
        return {
            "status": "success",
            "statistics": stats,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/database/commodities/{commodity}/prices", tags=["Database"])
async def get_commodity_prices(commodity: str, days: int = 30):
    """Get recent prices for a commodity"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")

    try:
        prices = db_service.get_latest_prices(commodity, limit=days)
        stats = db_service.get_price_statistics(commodity, days=days)

        return {
            "status": "success",
            "commodity": commodity,
            "period_days": days,
            "statistics": stats,
            "price_count": len(prices),
            "prices": prices.head(10).to_dict('records') if not prices.empty else [],
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")


@app.get("/trajectory/{commodity}", tags=["📈 Price Trajectory"])
async def get_price_trajectory(commodity: str):
    """
    Get price trajectory analysis for a commodity

    Provides:
    - Current price and predictions
    - Trend analysis
    - Trading signals
    - Support/resistance levels
    """
    if not trajectory_analyzer:
        raise HTTPException(status_code=503, detail="Price trajectory service not available")

    try:
        trajectory = trajectory_analyzer.analyze_commodity_trajectory(commodity.upper())

        if not trajectory:
            raise HTTPException(status_code=404, detail=f"No price data found for {commodity}")

        return {
            "status": "success",
            "commodity": trajectory.commodity,
            "current_price": trajectory.current_price,
            "predictions": {
                "7_days": {
                    "price": trajectory.predicted_price_7d,
                    "change_pct": trajectory.price_change_pct_7d()
                },
                "30_days": {
                    "price": trajectory.predicted_price_30d,
                    "change_pct": trajectory.price_change_pct_30d()
                }
            },
            "analysis": {
                "trend": trajectory.trend_direction.value,
                "trend_strength": trajectory.trend_strength,
                "signal": trajectory.signal.value,
                "confidence": trajectory.confidence
            },
            "levels": {
                "support": trajectory.support_level,
                "resistance": trajectory.resistance_level
            },
            "volatility": trajectory.volatility,
            "analysis_date": trajectory.analysis_date.isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")


@app.get("/trajectory/all/summary", tags=["📈 Price Trajectory"])
async def get_all_trajectories_summary():
    """Get trajectory summary for all available commodities"""
    if not trajectory_analyzer:
        raise HTTPException(status_code=503, detail="Price trajectory service not available")

    try:
        commodities = trajectory_analyzer.get_all_commodities()
        summaries = []

        for commodity in commodities:
            try:
                trajectory = trajectory_analyzer.analyze_commodity_trajectory(commodity)
                if trajectory:
                    summaries.append({
                        "commodity": commodity,
                        "current_price": trajectory.current_price,
                        "7d_change": trajectory.price_change_pct_7d(),
                        "30d_change": trajectory.price_change_pct_30d(),
                        "trend": trajectory.trend_direction.value,
                        "signal": trajectory.signal.value
                    })
            except Exception as e:
                print(f"Error analyzing {commodity}: {e}")

        return {
            "status": "success",
            "count": len(summaries),
            "commodities": summaries,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")


@app.get("/trajectory/{commodity}/chart-data", tags=["📈 Price Trajectory"])
async def get_price_chart_data(commodity: str):
    """Get price history data for charting"""
    if not trajectory_analyzer:
        raise HTTPException(status_code=503, detail="Price trajectory service not available")

    try:
        # Get historical data
        history = trajectory_analyzer.get_commodity_price_history(commodity.upper())

        if history.empty:
            raise HTTPException(status_code=404, detail=f"No price data found for {commodity}")

        # Group by month and prepare chart data
        monthly_data = history.groupby('month').agg({
            'Ağırlıklı Ortalama Fiyat': 'mean',
            'En Düşük Fiyat': 'min',
            'En Yüksek Fiyat': 'max',
            'İşlem Miktarı [KG]': 'sum',
            'İşlem Hacmi [TL]': 'sum'
        }).reset_index()

        # Calculate moving averages
        prices = monthly_data['Ağırlıklı Ortalama Fiyat']
        ma_dict = trajectory_analyzer.calculate_moving_averages(prices)

        # Prepare chart data
        chart_data = []
        for idx, row in monthly_data.iterrows():
            month = row['month']
            data_point = {
                "month": f"2025-{month:02d}",
                "avg_price": row['Ağırlıklı Ortalama Fiyat'],
                "min_price": row['En Düşük Fiyat'],
                "max_price": row['En Yüksek Fiyat'],
                "volume_kg": row['İşlem Miktarı [KG]'],
                "volume_tl": row['İşlem Hacmi [TL]']
            }

            # Add moving averages
            for ma_key, ma_series in ma_dict.items():
                if idx < len(ma_series):
                    data_point[ma_key] = ma_series.iloc[idx]

            chart_data.append(data_point)

        # Get trajectory for predictions
        trajectory = trajectory_analyzer.analyze_commodity_trajectory(commodity.upper())

        # Add future predictions
        if trajectory:
            # Add 7-day prediction
            current_month = max(monthly_data['month'])
            chart_data.append({
                "month": f"2025-{current_month:02d}+7d",
                "predicted_price": trajectory.predicted_price_7d,
                "is_prediction": True
            })

            # Add 30-day prediction
            next_month = current_month + 1
            chart_data.append({
                "month": f"2025-{next_month:02d}",
                "predicted_price": trajectory.predicted_price_30d,
                "is_prediction": True
            })

        return {
            "status": "success",
            "commodity": commodity.upper(),
            "chart_data": chart_data,
            "indicators": {
                "support": trajectory.support_level if trajectory else None,
                "resistance": trajectory.resistance_level if trajectory else None,
                "current_trend": trajectory.trend_direction.value if trajectory else None
            },
            "timestamp": datetime.now().isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chart data error: {str(e)}")


@app.get("/stats", tags=["Veri"])
async def get_statistics():
    """Sistem istatistikleri"""
    stats = data_service.get_summary_stats()

    # RAG istatistikleri ekle
    rag_stats = rag_service.get_knowledge_stats() if rag_service else {"rag_available": False}

    return {
        "data_summary": stats,
        "api_info": {
            "ai_model": "meta-llama/llama-3.1-70b-instruct",
            "supported_commodities": ["BUĞDAY", "ARPA", "MISIR", "SOYA", "NOHUT"],
            "data_source": "TÜRİB (Türkiye Ürün İhtisas Borsası)",
            "weather_integration": "OpenWeatherMap API",
            "rag_integration": "ChromaDB + Sentence Transformers"  # 🆕 RAG bilgisi
        },
        "system_status": {
            "openrouter_api": "Connected" if openrouter_api_key else "Not configured",
            "weather_api": "Connected" if weather_collector else "Not configured",
            "rag_service": "Available" if rag_stats.get("rag_available", False) else "Not configured",  # 🆕 RAG durumu
            "data_loaded": stats["commodity_files"] + stats["price_files"] > 0,
            "env_file_loaded": ENV_FILE.exists(),
            "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
            "openrouter_key_set": bool(os.getenv("OPENROUTER_API_KEY")),
            "weather_key_set": bool(OPENWEATHER_API_KEY)
        },
        "rag_statistics": rag_stats,  # 🆕 RAG istatistikleri
        "paths": {
            "api_directory": str(CURRENT_DIR),
            "project_root": str(PROJECT_ROOT),
            "env_file": str(ENV_FILE),
            "data_directory": str(DATA_PATH),
            "knowledge_base_directory": str(KNOWLEDGE_BASE_PATH)  # 🆕 RAG bilgi bankası yolu
        }
    }


@app.get("/test/groq", tags=["Test"])
async def test_groq_connection():
    """Groq API bağlantı testi"""
    if not openrouter_api_key:
        return {
            "status": "error",
            "message": "OpenRouter not configured",
            "openrouter_api_key": "Not set" if not os.getenv("OPENROUTER_API_KEY") else "Set but invalid",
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
            "message": "OpenRouter API bağlantısı başarılı",
            "test_question": test_question,
            "response_preview": response[:100] + "..." if len(response) > 100 else response,
            "response_time_ms": response_time,
            "model": "meta-llama/llama-3.1-70b-instruct"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"OpenRouter API hatası: {str(e)}"
        }


# ===== 🆕 RAG TEST ENDPOINT =====
@app.get("/test/rag", tags=["Test"])
async def test_rag_connection():
    """RAG sistemi bağlantı testi"""
    if not rag_service:
        return {
            "status": "error",
            "message": "RAG service not configured",
            "rag_available": RAG_AVAILABLE,
            "knowledge_base_path": str(KNOWLEDGE_BASE_PATH),
            "knowledge_base_exists": KNOWLEDGE_BASE_PATH.exists()
        }

    try:
        test_query = "TÜRİB nedir?"
        start_time = datetime.now()

        # RAG sistemi başlatılmış mı kontrol et
        if not rag_service.is_initialized:
            await rag_service.initialize()

        # Test araması yap
        search_results = rag_service.search_knowledge(test_query, top_k=2)
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        return {
            "status": "success",
            "message": "RAG sistemi bağlantısı başarılı",
            "test_query": test_query,
            "results_found": len(search_results),
            "sample_results": search_results[:1] if search_results else [],
            "response_time_ms": response_time,
            "statistics": rag_service.get_knowledge_stats()
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"RAG sistemi hatası: {str(e)}"
        }


# ===== 🆕 GEOPOLITICAL ENDPOINTS =====

@app.get("/geopolitical/exchange-rates", tags=["🌍 Jeopolitik"])
async def get_exchange_rates():
    """Güncel döviz kurlarını getir"""
    if not geopolitical_collector:
        raise HTTPException(status_code=503, detail="Jeopolitik servis yapılandırılmamış")

    try:
        rates = geopolitical_collector.get_exchange_rates("TRY")
        if rates:
            return {
                "status": "success",
                "data": rates,
                "timestamp": datetime.now().isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail="Döviz kurları alınamadı")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Hata: {str(e)}")


@app.get("/geopolitical/news", tags=["🌍 Jeopolitik"])
async def get_geopolitical_news(limit: int = 10):
    """Tarımsal ticaret ile ilgili jeopolitik haberleri getir"""
    if not geopolitical_collector:
        raise HTTPException(status_code=503, detail="Jeopolitik servis yapılandırılmamış")

    try:
        news = geopolitical_collector.get_geopolitical_news(limit)
        return {
            "status": "success",
            "count": len(news),
            "news": news,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Haber servisi hatası: {str(e)}")


@app.get("/geopolitical/analysis/{commodity}", tags=["🌍 Jeopolitik"])
async def get_commodity_geopolitical_analysis(commodity: str):
    """Belirli bir ürün için jeopolitik risk analizi"""
    if not geopolitical_collector:
        raise HTTPException(status_code=503, detail="Jeopolitik servis yapılandırılmamış")

    try:
        analysis = geopolitical_collector.analyze_geopolitical_impact(commodity)
        return {
            "status": "success",
            "commodity": commodity,
            "analysis": analysis,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analiz hatası: {str(e)}")


@app.get("/geopolitical/report", tags=["🌍 Jeopolitik"])
async def get_geopolitical_report():
    """Genel jeopolitik durum raporu"""
    if not geopolitical_collector:
        raise HTTPException(status_code=503, detail="Jeopolitik servis yapılandırılmamış")

    try:
        report = geopolitical_collector.create_geopolitical_report()
        return {
            "status": "success",
            "report": report,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Rapor oluşturma hatası: {str(e)}")


@app.post("/geopolitical/smart-analysis", tags=["🌍 Jeopolitik"])
async def get_smart_geopolitical_analysis(request: ChatRequest):
    """LLM destekli akıllı jeopolitik analiz"""
    if not enhanced_geo_collector:
        raise HTTPException(status_code=503, detail="LLM destekli jeopolitik servis yapılandırılmamış")

    try:
        # Sorudan commodity çıkar veya varsayılan kullan
        analysis = enhanced_geo_collector.get_smart_analysis(
            commodity=request.question.split()[0] if any(
                c in request.question.lower() for c in ["buğday", "arpa", "mısır"]) else "buğday",
            user_question=request.question
        )

        return {
            "status": "success",
            "question": request.question,
            "analysis": analysis,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Akıllı analiz hatası: {str(e)}")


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
        "knowledge_base_path": str(KNOWLEDGE_BASE_PATH),  # 🆕 RAG
        "knowledge_base_exists": KNOWLEDGE_BASE_PATH.exists(),  # 🆕 RAG
        "environment_variables": {
            "GROQ_API_KEY": "Set" if os.getenv("GROQ_API_KEY") else "Not set",
            "OPENWEATHER_API_KEY": "Set" if os.getenv("OPENWEATHER_API_KEY") else "Not set",
            "API_HOST": os.getenv("API_HOST", "Not set"),
            "API_PORT": os.getenv("API_PORT", "Not set"),
            "DATA_PATH": os.getenv("DATA_PATH", "Not set")
        },
        "csv_files_found": list(DATA_PATH.glob("*.csv")) if DATA_PATH.exists() else [],
        "knowledge_base_files": list(KNOWLEDGE_BASE_PATH.glob("*.md")) if KNOWLEDGE_BASE_PATH.exists() else [],
        # 🆕 RAG
        "weather_service_status": "Active" if weather_collector else "Inactive",
        "rag_service_status": "Available" if rag_service else "Not configured"  # 🆕 RAG
    }


@app.on_event("startup")
async def startup_event():
    """Uygulama başlatılırken çalışır"""
    print("\n🌾 TÜRİB Tarımsal Borsa Danışmanı API Başlatılıyor...")
    print(f"📁 API klasörü: {CURRENT_DIR}")
    print(f"📁 Proje klasörü: {PROJECT_ROOT}")
    print(f"📄 .env dosyası: {ENV_FILE} ({' Var' if ENV_FILE.exists() else ' Yok'})")
    print(f"📊 Veri klasörü: {DATA_PATH} ({' Var' if DATA_PATH.exists() else ' Yok'})")
    print(f"📚 Bilgi bankası: {KNOWLEDGE_BASE_PATH} ({' Var' if KNOWLEDGE_BASE_PATH.exists() else ' Yok'})")  # 🆕 RAG
    print(f"📈 {len(data_service.commodity_data)} emtia dosyası")
    print(f"📈 {len(data_service.price_data)} fiyat dosyası")
    print(f"🤖 OpenRouter AI: {' Bağlı' if openrouter_api_key else ' Yapılandırılmamış'}")
    print(f"🌤️ Weather API: {' Bağlı' if weather_collector else ' Yapılandırılmamış'}")
    print(f"📚 RAG Service: {' Kullanılabilir' if RAG_AVAILABLE else ' Kullanılamıyor'}")  # 🆕 RAG
    print(f"💾 Database: {' PostgreSQL Bağlı' if USE_DATABASE else ' CSV Modu'}")
    if weather_collector:
        print(f"🌍 Desteklenen ürünler: {', '.join(list(AGRICULTURAL_REGIONS.keys())[:5])}...")

    # 🆕 RAG İNİTİALİZATİON
    if rag_service:
        await initialize_rag_service()

    print("📚 Swagger UI: http://localhost:8000/docs")
    print("📖 ReDoc: http://localhost:8000/redoc")
    print("🔧 Debug: http://localhost:8000/debug/paths")
    print("🌤️ Weather Test: http://localhost:8000/test/weather")
    print("📚 RAG Test: http://localhost:8000/test/rag")  # 🆕 RAG
    print("🚀 Sistem hazır!\n")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", 8000)),
        reload=os.getenv("DEBUG", "False").lower() == "true",
        log_level="info"
    )