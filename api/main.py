import os
from typing import Optional
from datetime import datetime
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException, logger, Request
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import requests
import json
from pathlib import Path
import asyncio
import time
import logging
from concurrent.futures import TimeoutError
from dynamic_system_prompt import DynamicPromptSystem, PromptCategory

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

# Log seviyesini ayarla
logging.basicConfig(level=logging.WARNING)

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

# Price trajectory service initialize et
trajectory_analyzer = None
try:
    from price_trajectory_service import PriceTrajectoryAnalyzer

    trajectory_analyzer = PriceTrajectoryAnalyzer()
    # Metodun varlığını kontrol et
    if hasattr(trajectory_analyzer, 'analyze_commodity_trajectory') and callable(
            trajectory_analyzer.analyze_commodity_trajectory):
        print(f"✅ Price trajectory analyzer başlatıldı ve {len(trajectory_analyzer.price_data)} aylık veri yüklendi")
    else:
        print("❌ Price trajectory analyzer başlatıldı ancak analyze_commodity_trajectory metodu bulunamadı")
        trajectory_analyzer = None
except Exception as e:
    print(f"❌ Price trajectory service hatası: {e}")
    trajectory_analyzer = None

# Geopolitical collector initialize et
geopolitical_collector = None
enhanced_geo_collector = None
try:
    from geopolitical_service import GeopoliticalDataCollector

    geopolitical_collector = GeopoliticalDataCollector()
    # Metodun varlığını kontrol et
    if hasattr(geopolitical_collector, 'analyze_geopolitical_impact') and callable(
            geopolitical_collector.analyze_geopolitical_impact):
        print("✅ Geopolitical collector başlatıldı")
    else:
        print("❌ Geopolitical collector başlatıldı ancak analyze_geopolitical_impact metodu bulunamadı")
        geopolitical_collector = None

    # Enhanced collector with LLM
    if openrouter_api_key and geopolitical_collector:
        try:
            from llm_enhanced_service import EnhancedGeopoliticalCollector

            enhanced_geo_collector = EnhancedGeopoliticalCollector(openrouter_api_key, BRAVE_API_KEY)
            print("✅ Enhanced geopolitical collector (LLM destekli) başlatıldı")
            if BRAVE_API_KEY:
                print("✅ Brave Search entegrasyonu aktif")
        except Exception as e:
            print(f"❌ Enhanced geopolitical collector hatası: {e}")
            enhanced_geo_collector = None
except Exception as e:
    print(f"❌ Geopolitical collector hatası: {e}")
    geopolitical_collector = None


def should_use_rag(question: str, category) -> bool:
    """RAG sisteminin kullanılıp kullanılmayacağını belirler - Category-aware version"""

    question_lower = question.lower()

    # Debug için
    print(f"🔍 RAG Decision for: '{question}' -> Category: {category}")

    # ===== 1. KATEGORİ BAZLI ÖNCELİKLİ KARARLAR =====
    try:
        category_str = str(category).upper()

        # Bu kategoriler HER ZAMAN RAG kullanır
        if any(cat in category_str for cat in ["GENERAL", "DEFINITION"]):
            print(f"✅ RAG: Category priority -> {category_str} ALWAYS uses RAG")
            return True

        # Bu kategoriler ASLA RAG kullanmaz
        if any(cat in category_str for cat in ["ANALYZE", "PRICE_TRAJECTORY", "RISK_DETECTION", "WEATHER", "MARKET"]):
            print(f"🚫 RAG: Category bypass -> {category_str} NEVER uses RAG")
            return False

    except Exception as e:
        print(f"⚠️ Kategori kontrolünde hata: {e}")

    # ===== 2. GÜÇLÜ RAG İNDİKATÖRLERİ (Category'den bağımsız) =====
    strong_rag_indicators = [
        "nedir", "ne demek", "açıkla", "açıklayın", "tanım", "tanımla",
        "nelerdir", "neledir", "kimdir", "nerelerde",
        "hangi kurumlar", "hangi şirketler", "hangi destekler",
        "türib", "turib", "elüs", "destekler", "destek",
        "çiftçilere verilen", "devlet destekleri", "teşvik", "yardım", "hibe"
    ]

    found_strong_indicators = [kw for kw in strong_rag_indicators if kw in question_lower]
    if found_strong_indicators:
        print(f"✅ RAG: Strong indicators found: {found_strong_indicators}")
        return True

    # ===== 3. GÜÇLÜ ANTI-RAG İNDİKATÖRLERİ =====
    anti_rag_indicators = [
        "fiyat", "fiyatları", "nasıl gidiyor", "piyasa", "analiz",
        "bugün", "şimdi", "güncel", "trend", "yükseliyor", "düşüyor",
        "satış", "alış", "uygun zaman", "kar", "zarar"
    ]

    found_anti_indicators = [kw for kw in anti_rag_indicators if kw in question_lower]
    if found_anti_indicators:
        print(f"🚫 RAG: Anti-RAG indicators found: {found_anti_indicators}")
        return False

    # ===== 4. VARSAYILAN: IRRELEVANT durumunda False, diğerlerinde True =====
    try:
        if "IRRELEVANT" in str(category).upper():
            print(f"🚫 RAG: IRRELEVANT category -> False")
            return False
        else:
            print(f"🎯 RAG: Default for {category} -> True")
            return True
    except:
        print(f"🎯 RAG: Default fallback -> True")
        return True


def get_rag_similarity_threshold(question: str) -> float:
    """Soru tipine göre similarity threshold belirler"""

    question_lower = question.lower()

    # Çok spesifik sorular için düşük threshold (daha esnek)
    if any(word in question_lower for word in
           ["nedir", "ne demek", "açıkla", "nelerdir", "nasıl erişebilirim", "nasıl"]):
        print(f"🎯 Threshold: 0.55 (definition/how-to question)")
        return 0.55

    # Genel bilgi soruları için orta threshold
    if any(word in question_lower for word in ["hakkında", "nasıl çalışır", "destekler", "verilerine"]):
        print(f"🎯 Threshold: 0.50 (general info)")
        return 0.50

    # TÜRİB spesifik sorular için çok düşük threshold
    if any(word in question_lower for word in ["türib", "turib"]):
        print(f"🎯 Threshold: 0.45 (TÜRİB specific)")
        return 0.45

    # Diğer durumlar için orta threshold
    print(f"🎯 Threshold: 0.60 (default)")
    return 0.60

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
    -  📚 Bilgi bankası desteği (RAG)
    **Desteklenen Emtialar:** Buğday, Arpa, Mısır, Soya, Nohut, Pirinç, Pamuk, Domates, Soğan
    """,
    version="2.1.0",
    contact={
        "name": "TÜRİB Borsa Danışmanı",
        "url": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
    },
    timeout=10,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 🆕 Timeout middleware
@app.middleware("http")
async def add_timeout_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(process_time)
    return response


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
    risk_level: Optional[str] = Field(None,
                                      description="Risk seviyesi: Düşük, Orta, Yüksek (sadece risk kategorileri için)")
    analysis_type: str = Field(description="Analiz tipi: market, weather, risk, general")
    commodity_found: Optional[str] = Field(description="Bulunan emtia adı")
    data_summary: Optional[dict] = Field(description="İlgili veri özeti")
    rag_sources: Optional[list] = Field(None, description="RAG kaynaklarından bulunan dökümanlar")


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
        self.commodity_index = {}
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
            # 🆕 Ürün indeksini oluştur
            self._build_commodity_index()
        except Exception as e:
            print(f" Veri yükleme hatası: {e}")

    def _build_commodity_index(self):
        """Ürün indeksi oluştur"""
        self.commodity_index = {}
        all_data = {**self.commodity_data, **self.price_data}

        for filename, df in all_data.items():
            possible_columns = ['Enstrüman Sınıfı', 'enstruman_sinifi', 'commodity', 'product']
            for col in possible_columns:
                if col in df.columns:
                    for idx, row in df.iterrows():
                        commodity_name = str(row[col]).upper()
                        if commodity_name and commodity_name != 'NAN':
                            if commodity_name not in self.commodity_index:
                                self.commodity_index[commodity_name] = []
                            self.commodity_index[commodity_name].append({
                                'filename': filename,
                                'row': row.to_dict(),
                                'column': col
                            })
        print(f"🔍 {len(self.commodity_index)} ürün indekslendi")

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

    def search_commodity_fast(self, commodity_name: str) -> dict:
        """Hızlı ürün arama"""
        search_term = commodity_name.upper()
        results = {}

        if search_term in self.commodity_index:
            for item in self.commodity_index[search_term]:
                filename = item['filename']
                if filename not in results:
                    results[filename] = {
                        "file": filename,
                        "column_used": item['column'],
                        "total_matches": 0,
                        "sample_data": []
                    }
                results[filename]["total_matches"] += 1
                if len(results[filename]["sample_data"]) < 3:
                    results[filename]["sample_data"].append(item['row'])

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
# Groq AI Service with RAG Integration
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
- O bilgiyi DOĞRUDAN, SADE bir şekilde kullanıcıya ilet
- BAŞLIK VE FORMAT KULLANMA (ÖZET, ANALİZ, AÇIKLAMA, BİLGİ vb.)
- Sadece sorulan soruyu yanıtla
- Yanıtın sonuna mutlaka "📚 KAYNAK: Bilgi Bankası" ekle
- Başka hiçbir şey ekleme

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

**GENEL KURALLAR:**
- RAG bilgi bankası bilgileri HER ZAMAN ÖNCELİKLİDİR
- KISA VE SADE cevaplar ver (maksimum 400 kelime)
- Teknik jargondan kaçın, çiftçinin anlayacağı dil kullan
- Praktik, uygulanabilir öneriler sun
- TÜM YANITLAR TÜRKÇE OLMALI
- Yanıtında emoji kullanma"""
        self.cache = {}

    async def generate_response(self, question: str, system_prompt: str, context_data: dict = None,
                                rag_context: str = None) -> str:
        """OpenRouter API ile yanıt üret - Dinamik prompt kullanır"""
        if not self.api_key:
            return """ ÖZET: Sistem şu anda AI bağlantısı olmadan çalışıyor.
     ANALİZ:
    - OpenRouter AI servisi yapılandırılmamış
    - Veri analizi manuel olarak yapılabilir
     TAVSİYE:
    - API yöneticisi ile iletişime geçin
    - Sistem yapılandırmasını kontrol edin
     RİSK: Yüksek - Teknik sorun"""

        try:
            enhanced_question = question

            # RAG context varsa ekle
            if rag_context and rag_context.strip():
                enhanced_question += f"\n\n📚 İlgili Bilgi Bankası Verisi:\n{rag_context}"

            # TÜRİB verilerini ekle
            if context_data:
                context_str = f"\n\nTÜRİB Güncel Veriler:\n{json.dumps(context_data, ensure_ascii=False, indent=2, default=str)}"
                enhanced_question += context_str

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": enhanced_question}
            ]

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
                "X-Title": "Tarim Borsasi Chatbot"
            }

            # Temperature ayarı: RAG context varsa daha düşük, yoksa normal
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


# Import database service
try:
    from database_service import get_db_service, TuribDatabaseService

    db_service = get_db_service()
    USE_DATABASE = db_service.is_connected
    print(f"💾 Database service: {'Connected' if USE_DATABASE else 'Using CSV fallback'}")
except Exception as e:
    print(f"⚠️ Database service error: {e}")
    USE_DATABASE = False
    db_service = None

# Service instance'ları
data_service = TuribDataService()
ai_service = OpenRouterAIService()
prompt_system = DynamicPromptSystem()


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


# 🆕 Zaman aşımı ile fonksiyon çağırma - FIXED ASYNC/SYNC ISSUE
async def call_with_timeout(func, *args, timeout=5, **kwargs):
    """Fonksiyonu zaman aşımı ile çağır - both sync and async functions"""
    try:
        if asyncio.iscoroutinefunction(func):
            # Async function
            return await asyncio.wait_for(func(*args, **kwargs), timeout=timeout)
        else:
            # Sync function - run in executor
            loop = asyncio.get_event_loop()
            return await asyncio.wait_for(
                loop.run_in_executor(None, lambda: func(*args, **kwargs)),
                timeout=timeout
            )
    except asyncio.TimeoutError:
        raise TimeoutError(f"Operation timed out after {timeout} seconds")


# 🆕 Paralel veri getirme - FIXED ASYNC ISSUES
async def get_all_required_data(request, category, found_commodity, is_general_advice):
    """Gerekli verileri paralel olarak getir"""
    tasks = []

    # Veri arama görevi
    try:
        if prompt_system.requires_data_processing(category) and not is_general_advice and found_commodity:
            if USE_DATABASE and db_service:
                tasks.append(("data", call_with_timeout(db_service.search_commodity, found_commodity, timeout=3)))
            else:
                tasks.append(
                    ("data", call_with_timeout(data_service.search_commodity_fast, found_commodity, timeout=3)))
    except Exception as e:
        print(f"⚠️ Data search task error: {e}")

    # Fiyat tahmini görevi - FIXED
    try:
        category_str = str(category).upper()
        if "PRICE_TRAJECTORY" in category_str and trajectory_analyzer and found_commodity:
            if hasattr(trajectory_analyzer, 'analyze_commodity_trajectory') and callable(
                    getattr(trajectory_analyzer, 'analyze_commodity_trajectory')):
                tasks.append(("trajectory",
                              call_with_timeout(trajectory_analyzer.analyze_commodity_trajectory, found_commodity,
                                                timeout=3)))
            else:
                print(f"⚠️ Price trajectory metodunda sorun var, bu analiz atlanıyor")
    except Exception as e:
        print(f"⚠️ Trajectory task error: {e}")

    # Jeopolitik veri görevi - FIXED
    try:
        category_str = str(category).upper()
        if any(cat in category_str for cat in ["GEOPOLITICAL", "RISK_DETECTION"]):
            commodity_for_analysis = found_commodity or "buğday"
            if geopolitical_collector and hasattr(geopolitical_collector, 'analyze_geopolitical_impact') and callable(
                    getattr(geopolitical_collector, 'analyze_geopolitical_impact')):
                tasks.append(("geopolitical",
                              call_with_timeout(geopolitical_collector.analyze_geopolitical_impact,
                                                commodity_for_analysis,
                                                timeout=3)))
            else:
                print(f"⚠️ Geopolitical analiz metodunda sorun var, bu analiz atlanıyor")
    except Exception as e:
        print(f"⚠️ Geopolitical task error: {e}")

    # Tüm görevleri paralel çalıştır
    if tasks:
        # Execute tasks and collect results
        results = []
        for task_name, task_coro in tasks:
            try:
                result = await task_coro
                results.append((task_name, result))
            except Exception as e:
                print(f"Task {task_name} failed: {e}")
                results.append((task_name, None))
    else:
        results = []

    # Sonuçları işle
    context_data = {}

    for task_name, result in results:
        if result is not None:
            if task_name == "data" and found_commodity:
                context_data[found_commodity] = result
            elif task_name == "trajectory":
                try:
                    context_data["price_trajectory"] = {
                        "commodity": result.commodity,
                        "current_price": result.current_price,
                        "predicted_7d": result.predicted_price_7d,
                        "predicted_30d": result.predicted_price_30d,
                        "trend": result.trend_direction.value,
                        "signal": result.signal.value
                    }
                except Exception as e:
                    print(f"⚠️ Trajectory data processing error: {e}")
            elif task_name == "geopolitical":
                context_data["geopolitical"] = result

    return context_data


# =============================================================================
# API Endpoints
# =============================================================================
@app.get("/", tags=["Ana"])
async def root():
    """API ana sayfası"""
    rag_stats = rag_service.get_knowledge_stats() if rag_service else {"rag_available": False}
    return {
        "message": "🌾 TÜRİB Tarımsal Borsa Danışmanı API",
        "description": "Groq AI ve Weather API ile desteklenen tarımsal piyasa analiz sistemi",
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
    # Groq API testi - güvenli hale getirildi
    groq_status = "NOT_CONFIGURED"
    if openrouter_api_key:
        try:
            # Basit test - timeout ile
            test_response = await asyncio.wait_for(
                ai_service.generate_response("Test", "Sen yardımcı bir asistansın."),
                timeout=5.0
            )
            if test_response and "sistem hatası" not in test_response.lower():
                groq_status = "OK"
            else:
                groq_status = "ERROR"
        except asyncio.TimeoutError:
            groq_status = "TIMEOUT"
        except Exception as e:
            print(f"Health check AI test error: {e}")
            groq_status = "ERROR"

    # RAG durumu - güvenli kontrol
    rag_stats = {"rag_available": False}
    try:
        if rag_service:
            rag_stats = rag_service.get_knowledge_stats()
    except Exception as e:
        print(f"Health check RAG stats error: {e}")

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

    # Database health check - güvenli
    database_health = {"status": "not_available"}
    if db_service:
        try:
            database_health = db_service.health_check()
        except Exception as e:
            print(f"Health check DB error: {e}")
            database_health = {"status": "error", "error": str(e)}

    # Data files count - güvenli
    data_files_loaded = 0
    try:
        data_files_loaded = len(data_service.commodity_data) + len(data_service.price_data)
    except Exception as e:
        print(f"Health check data count error: {e}")

    return HealthCheck(
        status="OK",
        timestamp=datetime.now(),
        groq_api_status=groq_status,
        data_files_loaded=data_files_loaded,
        api_version="2.1.0",
        paths_info={**paths_info, "database_health": database_health, "rag_stats": rag_stats}
    )


@app.post("/chat", response_model=ChatResponse, tags=["AI Danışman"])
async def chat_with_advisor(request: ChatRequest):
    """
    Tarımsal borsa danışmanı ile sohbet et - RAG destekli
    """
    start_time = datetime.now()

    try:
        # Process the question with dynamic prompt system
        category, prompt_data = prompt_system.process_question(request.question)
        print(f"🎯 Question: '{request.question}' -> Category: {category}")

        # ===== 🆕 SMART IRRELEVANT HANDLING =====
        if category == PromptCategory.IRRELEVANT:
            print(f"⚠️ IRRELEVANT detected, doing smart analysis...")

            # RAG kullanılabilir mi akıllıca kontrol et
            use_rag_anyway = should_use_rag(request.question, category)

            if use_rag_anyway:
                print(f"✅ IRRELEVANT but RAG-worthy, promoting to GENERAL")
                # Kategoriyi yükselt ama prompt'u basit tut
                category = PromptCategory.GENERAL
                prompt_data = {
                    "system_prompt": """Sen profesyonel bir tarımsal danışmansın. 
Eğer bilgi bankasından ilgili bilgi varsa, o bilgiyi doğrudan ve sade şekilde ver.
Yanıtın sonuna "📚 KAYNAK: Bilgi Bankası" ekle.
Kısa ve net cevaplar ver.""",
                    "response": "Genel tarımsal bilgi sorusu"
                }
            else:
                # Gerçekten irrelevant
                return ChatResponse(
                    answer="Üzgünüm, bu soru tarımsal danışmanlık kapsamında değil. Tarım, hayvancılık, borsa fiyatları veya devlet destekleri hakkında soru sorabilirsiniz.",
                    session_id=request.session_id or f"session_{int(datetime.now().timestamp())}",
                    response_time_ms=int((datetime.now() - start_time).total_seconds() * 1000),
                    risk_level=None,
                    analysis_type="irrelevant",
                    commodity_found=None,
                    data_summary=None,
                    rag_sources=None
                )

        # Session ID oluştur
        session_id = request.session_id or f"session_{int(datetime.now().timestamp())}"

        # Genel tavsiye sorusu mu kontrol et
        is_general_advice = False
        if category == PromptCategory.ANALYZE:
            advice_keywords = ["odaklan", "hangi", "seç", "tavsiye", "ne yapmalıyım", "ürün seç"]
            is_general_advice = any(keyword in request.question.lower() for keyword in advice_keywords)

        # Extract commodity from question using prompt system
        found_commodity = prompt_system.extract_product_from_question(request.question)
        if found_commodity:
            found_commodity = found_commodity.upper()

        # ===== RAG INTEGRATION - İYİLEŞTİRİLMİŞ =====
        rag_context = ""
        rag_sources = []
        is_direct_answer = False

        # RAG kullanılacak mı karar ver
        use_rag = should_use_rag(request.question, category)
        print(f"🎯 RAG Kullanım Kararı: {use_rag} (Kategori: {category.value})")
        if use_rag and rag_service and rag_service.is_initialized:
            try:
                print(f"🔍 RAG araması başlatılıyor: '{request.question}'")

                # Bilgi bankasından ilgili dökümanları ara
                search_results = rag_service.search_knowledge(request.question, top_k=3)
                print(f"🔍 RAG search returned {len(search_results) if search_results else 0} results")

                if search_results:
                    # Dinamik threshold kullan
                    threshold = get_rag_similarity_threshold(request.question)
                    best_similarity = search_results[0].get('similarity_score', 0)

                    print(f"🔍 RAG Arama: En iyi benzerlik={best_similarity:.3f}, Threshold={threshold}")

                    if best_similarity >= threshold:
                        is_direct_answer = True
                        rag_context = rag_service.create_context_for_ai(request.question, max_context_length=1500)

                        # RAG sources
                        rag_sources = [
                            {
                                "source": result.get("source", "Unknown"),
                                "similarity": round(result.get("similarity_score", 0), 2),
                                "doc_type": result.get("doc_type", "general")
                            }
                            for result in search_results[:3]
                            if result.get("similarity_score", 0) >= threshold
                        ]
                        print(f"✅ RAG Kullanılıyor: {len(rag_sources)} kaynak, Context length: {len(rag_context)}")
                    else:
                        print(f"🚫 RAG Benzerlik Yetersiz: {best_similarity:.3f} < {threshold}")
                else:
                    print("🚫 RAG Sonuç Bulunamadı")

            except Exception as e:
                print(f"❌ RAG Search Error: {e}")
                import traceback
                print(f"RAG Traceback: {traceback.format_exc()}")
                # RAG hatası olsa da devam et - sistem çökmesin
                use_rag = False
        else:
            if not use_rag:
                print("🚫 RAG Bypass: Soru tipi uygun değil")
            else:
                print("🚫 RAG Servisi Kullanılamıyor")

        # Paralel veri getirme
        print("📊 Paralel veri getirme başlatılıyor...")
        context_data = await get_all_required_data(request, category, found_commodity, is_general_advice)
        print(f"📊 Context data keys: {list(context_data.keys())}")

        # AI yanıt üretimi için son prompt ve context verisini hazırla
        print("🤖 AI response generation başlatılıyor...")

        if is_direct_answer and rag_context:
            # Eğer direkt RAG cevabı gerekiyorsa
            final_system_prompt = """Sen profesyonel bir tarımsal borsa danışmanısın. Sadece aşağıdaki bilgi bankası verisindeki bilgiyi kullanarak, kullanıcı sorusuna doğrudan, sade ve kısa bir cevap ver. Başka bir format veya analiz yapma. Yanıtın sonuna `📚 KAYNAK: Bilgi Bankası` ekle."""

            ai_response = await ai_service.generate_response(
                request.question,
                system_prompt=final_system_prompt,
                context_data=None,
                rag_context=rag_context,
            )
            print("✅ Direct RAG response generated")
        else:
            # Eğer genel format veya analiz cevabı gerekiyorsa
            final_system_prompt = prompt_data["system_prompt"]
            enhanced_context = {
                "date": datetime.now().strftime("%Y-%m-%d"),
                "location": request.user_location,
                "product": found_commodity,
                "price_data": context_data.get("price_trajectory", {}),
                "geopolitical_data": context_data.get("geopolitical", {})
            }
            final_system_prompt = prompt_system.enhance_prompt_with_context(
                final_system_prompt,
                enhanced_context
            )

            ai_response = await ai_service.generate_response(
                request.question,
                system_prompt=final_system_prompt,
                context_data=context_data,
                rag_context=rag_context
            )
            print("✅ Standard AI response generated")

        # Yanıt süresi
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)

        # Risk seviyesi çıkarımı
        risk_level = None
        if prompt_system.requires_risk_analysis(category):
            risk_level = "Orta"
            response_upper = ai_response.upper()
            if any(word in response_upper for word in ["YÜKSEK", "TEHLİKE", "DİKKAT", "UYARI"]):
                risk_level = "Yüksek"
            elif any(word in response_upper for word in ["ORTA", "DİKKATLİ", "TEMKİNLİ"]):
                risk_level = "Orta"
            else:
                risk_level = "Düşük"

        # Analiz tipini belirle
        if is_general_advice:
            analysis_type = "advice"
        else:
            category_to_analysis_type = {
                PromptCategory.GENERAL: "general",
                PromptCategory.MARKET: "market",
                PromptCategory.ANALYZE: "technical",
                PromptCategory.RISK_DETECTION: "risk",
                PromptCategory.NEWS: "news",
                PromptCategory.PRICE_TRAJECTORY: "trajectory",
                PromptCategory.GEOPOLITICAL: "geopolitical"
            }
            analysis_type = category_to_analysis_type.get(category, "general")

        # Veri özeti - genel tavsiyelerde atla
        data_summary = None
        if not is_general_advice and context_data and prompt_system.requires_data_processing(category):
            total_matches = 0
            for key, commodity_data in context_data.items():
                if key not in ["geopolitical", "llm_enhanced", "category", "system_prompt",
                               "response_format"] and isinstance(commodity_data, dict):
                    for file_data in commodity_data.values():
                        if isinstance(file_data, dict) and "total_matches" in file_data:
                            total_matches += file_data.get("total_matches", 0)

            data_summary = {
                "total_files_searched": len([k for k in context_data.keys() if
                                             k not in ["geopolitical", "llm_enhanced", "category", "system_prompt",
                                                       "response_format"]]),
                "total_matches_found": total_matches,
                "search_successful": total_matches > 0,
                "category_detected": category.value
            }

        print(f"✅ Chat response completed in {response_time}ms")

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
        error_msg = f"Chat endpoint hatası: {e}"
        print(f"❌ {error_msg}")
        print(f"Error type: {type(e)}")
        print(f"Traceback: {traceback.format_exc()}")

        # Emergency response - sadece bir kere!
        response_time = int((datetime.now() - start_time).total_seconds() * 1000)
        return ChatResponse(
            answer=f"Özür dilerim, teknik bir sorun yaşandı. Lütfen sorunuzu yeniden deneyin. Hata: {str(e)[:100]}",
            session_id=request.session_id or f"session_{int(datetime.now().timestamp())}",
            response_time_ms=response_time,
            risk_level=None,
            analysis_type="error",
            commodity_found=None,
            data_summary=None,
            rag_sources=None
        )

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
    if not weather_collector:
        raise HTTPException(status_code=503, detail="Weather API yapılandırılmamış")

    start_time = datetime.now()
    print(f"🌤️ Weather analysis started: {request.question}")

    try:
        # 1. Şehir ve ürün tespiti
        detected_city = request.city
        detected_crop = request.crop

        if not detected_city:
            cities = ["istanbul", "ankara", "konya", "izmir", "adana", "antalya", "bursa"]
            for city in cities:
                if city.lower() in request.question.lower():
                    detected_city = city.title()
                    break

        if not detected_crop:
            crops = ["buğday", "arpa", "mısır", "pirinç", "pamuk", "domates", "soğan", "soya", "nohut"]
            for crop in crops:
                if crop.lower() in request.question.lower():
                    detected_crop = crop
                    break

        if not detected_city:
            detected_city = "Istanbul"
        if not detected_crop:
            detected_crop = "buğday"

        print(f"🔍 Detected: City={detected_city}, Crop={detected_crop}")

        # 2. Analiz tipi belirleme
        analysis_type = request.analysis_type
        if analysis_type == "auto":
            if any(keyword in request.question.lower() for keyword in ["bölge", "türkiye", "genel"]):
                analysis_type = "regional"
            elif detected_city and detected_crop:
                analysis_type = "single"
            else:
                analysis_type = "chat"

        print(f"📊 Analysis type: {analysis_type}")

        # 3. Hava durumu verileri
        weather_data = {}
        regional_data = {}
        weather_context = ""

        if request.include_weather:
            try:
                if analysis_type == "regional" and detected_crop:
                    cities = AGRICULTURAL_REGIONS.get(detected_crop.lower(), MAJOR_AGRICULTURAL_CITIES[:6])
                    print(f"🌍 Getting regional data for: {cities}")
                    regional_data = await call_with_timeout(weather_collector.get_regional_weather_data, cities,
                                                            timeout=10)
                    weather_context = f"Bölgesel hava durumu analizi - {len(cities)} şehir"
                elif detected_city:
                    print(f"🏙️ Getting weather for: {detected_city}")
                    weather_data = await call_with_timeout(weather_collector.get_current_weather, detected_city,
                                                           timeout=5)
                    if weather_data:
                        weather_context = weather_collector.format_weather_for_ai(weather_data, detected_city)
            except Exception as e:
                print(f"❌ Weather data error: {e}")
                weather_context = f"Hava durumu verisi alınamadı: {str(e)}"

        # 4. Piyasa verileri
        market_context = {}
        if detected_crop:
            try:
                print(f"💹 Searching market data for: {detected_crop}")
                search_results = await call_with_timeout(data_service.search_commodity_fast, detected_crop.upper(),
                                                         timeout=5)
                if search_results:
                    market_context = {detected_crop: search_results}
                    print(f"✅ Market data found for {detected_crop}")
            except Exception as e:
                print(f"❌ Market data error: {e}")

        # 5. AI Prompt oluşturma
        prompt = ""
        try:
            if analysis_type == "regional" and regional_data:
                prompt = weather_collector.create_regional_risk_analysis_prompt(regional_data, detected_crop)
            elif analysis_type == "single" and weather_data and detected_crop:
                prompt = weather_collector.create_risk_analysis_prompt(weather_data, detected_crop, detected_city)
            else:
                prompt = f"""
                Kullanıcı Sorusu: {request.question}
                Şehir: {detected_city}
                Ürün: {detected_crop}
                Hava Durumu: {weather_context}
                Piyasa Verileri: {json.dumps(market_context, ensure_ascii=False) if market_context else 'Veri yok'}

                Kısa bir analiz yap.
                """
        except Exception as e:
            print(f"❌ Prompt creation error: {e}")
            prompt = f"Analiz için yeterli veri yok. Hata: {str(e)}"

        # 6. AI Analizi
        ai_analysis = ""
        if openrouter_api_key:
            try:
                headers = {
                    "Authorization": f"Bearer {openrouter_api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
                    "X-Title": "Tarim Borsasi Chatbot"
                }

                system_content = "Sen tarımsal hava durumu uzmanısın. Kısa ve öz cevaplar ver."

                print("🤖 Calling AI API...")
                ai_response = await call_with_timeout(
                    requests.post,
                    "https://openrouter.ai/api/v1/chat/completions",
                    timeout=15,
                    headers=headers,
                    json={
                        "messages": [
                            {"role": "system", "content": system_content},
                            {"role": "user", "content": prompt}
                        ],
                        "model": "meta-llama/llama-3.1-70b-instruct",
                        "temperature": 0.5,
                        "max_tokens": 300
                    }
                )
                ai_response.raise_for_status()
                ai_analysis = ai_response.json()['choices'][0]['message']['content']
                print("✅ AI analysis completed")
            except Exception as e:
                print(f"❌ AI API error: {e}")
                ai_analysis = f"AI analizi yapılamadı: {str(e)}"
        else:
            ai_analysis = "AI servisi yapılandırılmamış"

        # 7. Yanıt hazırlama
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

        print(f"✅ Weather analysis completed in {response_time}ms")
        return response_data

    except HTTPException:
        raise
    except requests.exceptions.RequestException as e:
        print(f"❌ API request error: {str(e)}")
        raise HTTPException(status_code=502, detail=f"API isteği hatası: {str(e)}")
    except TimeoutError as e:
        print(f"❌ Timeout error: {str(e)}")
        raise HTTPException(status_code=504, detail=f"Zaman aşımı: {str(e)}")
    except Exception as e:
        import traceback
        print(f"❌ Unexpected error: {str(e)}")
        print(f"Traceback: {traceback.format_exc()}")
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


@app.get("/database/stats", tags=["Database"])
async def get_database_statistics():
    """Get database statistics"""
    if not db_service:
        raise HTTPException(status_code=503, detail="Database service not available")

    try:
        stats = await call_with_timeout(db_service.get_summary_stats, timeout=5)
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
        prices = await call_with_timeout(db_service.get_latest_prices, commodity, days, timeout=5)
        stats = await call_with_timeout(db_service.get_price_statistics, commodity, days, timeout=3)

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
            "rag_integration": "ChromaDB + Sentence Transformers"
        },
        "system_status": {
            "openrouter_api": "Connected" if openrouter_api_key else "Not configured",
            "weather_api": "Connected" if weather_collector else "Not configured",
            "rag_service": "Available" if rag_stats.get("rag_available", False) else "Not configured",
            "data_loaded": stats["commodity_files"] + stats["price_files"] > 0,
            "env_file_loaded": ENV_FILE.exists(),
            "groq_key_set": bool(os.getenv("GROQ_API_KEY")),
            "openrouter_key_set": bool(os.getenv("OPENROUTER_API_KEY")),
            "weather_key_set": bool(OPENWEATHER_API_KEY)
        },
        "rag_statistics": rag_stats,
        "paths": {
            "api_directory": str(CURRENT_DIR),
            "project_root": str(PROJECT_ROOT),
            "env_file": str(ENV_FILE),
            "data_directory": str(DATA_PATH),
            "knowledge_base_directory": str(KNOWLEDGE_BASE_PATH)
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
        response = await ai_service.generate_response(test_question, "Sen yardımcı bir asistansın.")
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


# ===== 🆕 RAG DEBUG ENDPOINTS =====
@app.get("/debug/rag-search/{query}", tags=["Debug"])
async def debug_rag_search(query: str, top_k: int = 5):
    """RAG arama debug endpoint'i"""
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
        "knowledge_base_path": str(KNOWLEDGE_BASE_PATH),
        "knowledge_base_exists": KNOWLEDGE_BASE_PATH.exists(),
        "environment_variables": {
            "GROQ_API_KEY": "Set" if os.getenv("GROQ_API_KEY") else "Not set",
            "OPENWEATHER_API_KEY": "Set" if os.getenv("OPENWEATHER_API_KEY") else "Not set",
            "API_HOST": os.getenv("API_HOST", "Not set"),
            "API_PORT": os.getenv("API_PORT", "Not set"),
            "DATA_PATH": os.getenv("DATA_PATH", "Not set")
        },
        "csv_files_found": list(DATA_PATH.glob("*.csv")) if DATA_PATH.exists() else [],
        "knowledge_base_files": list(KNOWLEDGE_BASE_PATH.glob("*.md")) if KNOWLEDGE_BASE_PATH.exists() else [],
        "weather_service_status": "Active" if weather_collector else "Inactive",
        "rag_service_status": "Available" if rag_service else "Not configured"
    }


# ===== RAG Decision Debug Endpoint =====
@app.get("/debug/rag-decision/{question}", tags=["Debug"])
async def debug_rag_decision(question: str):
    """RAG kullanım kararını test et"""

    try:
        # Kategori belirle
        category, prompt_data = prompt_system.process_question(question)

        # RAG kararı
        use_rag = should_use_rag(question, category)
        threshold = get_rag_similarity_threshold(question)

        return {
            "question": question,
            "category": category.value if hasattr(category, 'value') else str(category),
            "should_use_rag": use_rag,
            "similarity_threshold": threshold,
            "reason": {
                "has_market_keywords": any(word in question.lower() for word in
                                           ["fiyat", "piyasa", "analiz", "trend"]),
                "has_definition_keywords": any(word in question.lower() for word in
                                               ["nedir", "açıkla", "tanım"]),
                "category_name": str(category)
            }
        }
    except Exception as e:
        import traceback
        return {
            "error": f"Debug endpoint error: {str(e)}",
            "traceback": traceback.format_exc(),
            "question": question
        }


@app.on_event("startup")
async def startup_event():
    """Uygulama başlatılırken çalışır"""
    print("\n🌾 TÜRİB Tarımsal Borsa Danışmanı API Başlatılıyor...")
    print(f"📁 API klasörü: {CURRENT_DIR}")
    print(f"📁 Proje klasörü: {PROJECT_ROOT}")
    print(f"📄 .env dosyası: {ENV_FILE} ({' Var' if ENV_FILE.exists() else ' Yok'})")
    print(f"📊 Veri klasörü: {DATA_PATH} ({' Var' if DATA_PATH.exists() else ' Yok'})")
    if KNOWLEDGE_BASE_PATH.exists():
        kb_files = list(KNOWLEDGE_BASE_PATH.glob("*.md"))
        print(f"📚 Bilgi bankası dosya sayısı: {len(kb_files)}")
        if kb_files:
            print("📚 Bilgi bankası dosyaları:")
            for f in kb_files[:5]:
                print(f"   - {f.name}")
        else:
            print("⚠️ Bilgi bankası boş!")
    else:
        print("⚠️ Bilgi bankası klasörü bulunamadı!")
    print(f"📈 {len(data_service.commodity_data)} emtia dosyası")
    print(f"📈 {len(data_service.price_data)} fiyat dosyası")
    print(f"🤖 OpenRouter AI: {' Bağlı' if openrouter_api_key else ' Yapılandırılmamış'}")
    print(f"🌤️ Weather API: {' Bağlı' if weather_collector else ' Yapılandırılmamış'}")
    print(f"📚 RAG Service: {' Kullanılabilir' if RAG_AVAILABLE else ' Kullanılamıyor'}")
    print(f"💾 Database: {' PostgreSQL Bağlı' if USE_DATABASE else ' CSV Modu'}")

    if weather_collector:
        print(f"🌍 Desteklenen ürünler: {', '.join(list(AGRICULTURAL_REGIONS.keys())[:5])}...")

    # RAG İNİTİALİZATİON
    if rag_service:
        print("🔄 RAG servisi başlatılıyor...")
        try:
            success = await rag_service.initialize(force_reload=False)
            if not success:
                print("⚠️ Normal başlatma başarısız, force reload deneniyor...")
                success = await rag_service.initialize(force_reload=True)

            if success:
                print("✅ RAG servisi başarıyla başlatıldı")
                stats = rag_service.get_knowledge_stats()
                print(f"📊 RAG İstatistikleri: {stats}")
            else:
                print("❌ RAG servisi başlatılamadı")
        except Exception as e:
            print(f"❌ RAG başlatma hatası: {e}")
            import traceback
            print(traceback.format_exc())

    print("📚 Swagger UI: http://localhost:8000/docs")
    print("📖 ReDoc: http://localhost:8000/redoc")
    print("🔧 Debug: http://localhost:8000/debug/paths")
    print("🌤️ Weather Test: http://localhost:8000/test/weather")
    print("📚 RAG Test: http://localhost:8000/test/rag")
    print("🚀 Sistem hazır!\n")


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("API_HOST", "127.0.0.1"),
        port=int(os.getenv("API_PORT", 8000)),
        reload=os.getenv("DEBUG", "False").lower() == "true",
        log_level="info"
    )