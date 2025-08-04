#!/usr/bin/env python3

import os
import requests
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json
from bs4 import BeautifulSoup
import feedparser

class GeopoliticalDataCollector:
    """
    Geopolitical veri toplama servisi - Ücretsiz kaynaklardan
    """
    
    def __init__(self):
        # Ücretsiz veri kaynakları
        self.exchange_api_base = "https://api.exchangerate-api.com/v4/latest/"
        self.news_rss_feeds = {
            "reuters_world": "https://www.reutersagency.com/feed/?taxonomy=best-regions&post_type=best",
            "bbc_business": "http://feeds.bbci.co.uk/news/business/rss.xml",
            "bloomberg_markets": "https://feeds.bloomberg.com/markets/news.rss",
            "dw_turkey": "https://rss.dw.com/rdf/rss-tur-all",
            "aa_economy": "https://www.aa.com.tr/tr/rss/default?cat=ekonomi"
        }
        
        # Tarımsal emtia ile ilgili anahtar kelimeler
        self.agricultural_keywords = [
            "wheat", "buğday", "grain", "tahıl", "corn", "mısır", 
            "barley", "arpa", "soybean", "soya", "cotton", "pamuk",
            "agriculture", "tarım", "farming", "export", "ihracat",
            "import", "ithalat", "drought", "kuraklık", "harvest", "hasat",
            "fertilizer", "gübre", "food prices", "gıda fiyatları"
        ]
        
        # Jeopolitik anahtar kelimeler
        self.geopolitical_keywords = [
            "sanctions", "yaptırım", "trade war", "ticaret savaşı",
            "embargo", "ambargo", "conflict", "çatışma", "crisis", "kriz",
            "agreement", "anlaşma", "treaty", "antlaşma", "policy", "politika",
            "tariff", "gümrük", "quota", "kota", "restriction", "kısıtlama",
            "ukraine", "ukrayna", "russia", "rusya", "black sea", "karadeniz"
        ]
        
        # Önemli para birimleri
        self.important_currencies = ["USD", "EUR", "RUB", "UAH", "CNY"]
        
    def get_exchange_rates(self, base_currency: str = "TRY") -> Dict:
        """
        Ücretsiz API ile döviz kurlarını al
        """
        try:
            # exchangerate-api.com ücretsiz endpoint
            response = requests.get(f"{self.exchange_api_base}{base_currency}")
            if response.status_code == 200:
                data = response.json()
                
                # Tarımsal ticaret için önemli kurları filtrele
                important_rates = {}
                for currency in self.important_currencies:
                    if currency in data.get("rates", {}):
                        rate = data["rates"][currency]
                        # TRY bazlı ise ters çevir (1 USD = X TRY formatına)
                        if base_currency == "TRY" and rate != 0:
                            important_rates[currency] = 1 / rate
                        else:
                            important_rates[currency] = rate
                
                return {
                    "base": base_currency,
                    "date": data.get("date", datetime.now().strftime("%Y-%m-%d")),
                    "rates": important_rates,
                    "source": "exchangerate-api.com"
                }
            
            return None
            
        except Exception as e:
            print(f"Döviz kuru hatası: {e}")
            return None
    
    def get_commodity_prices_indicators(self) -> Dict:
        """
        Emtia fiyat göstergeleri (Basit web scraping veya sabit göstergeler)
        Gerçek bir uygulamada bu veriler commodity borsalarından alınır
        """
        # Örnek veri - gerçek uygulamada web scraping veya API kullanılabilir
        return {
            "buğday_trendi": "stabil",  # yükseliş, düşüş, stabil
            "küresel_gıda_endeksi": 127.4,  # FAO Food Price Index benzeri
            "enerji_fiyatları": {
                "petrol_wti": 75.2,  # USD/varil
                "doğalgaz": 2.8  # USD/MMBtu
            },
            "gübre_endeksi": 145.2,  # Gübre fiyat endeksi
            "nakliye_endeksi": 1875,  # Baltic Dry Index benzeri
            "son_güncelleme": datetime.now().isoformat()
        }
    
    def get_geopolitical_news(self, limit: int = 10) -> List[Dict]:
        """
        RSS feed'lerden jeopolitik haberleri topla
        """
        all_news = []
        
        for source_name, feed_url in self.news_rss_feeds.items():
            try:
                # RSS feed'i parse et
                feed = feedparser.parse(feed_url)
                
                for entry in feed.entries[:5]:  # Her kaynaktan max 5 haber
                    # Tarımsal veya jeopolitik içerik kontrolü
                    title = entry.title.lower()
                    summary = entry.get('summary', '').lower()
                    full_text = f"{title} {summary}"
                    
                    # İlgili haber mi kontrol et
                    is_relevant = any(
                        keyword in full_text 
                        for keyword in self.agricultural_keywords + self.geopolitical_keywords
                    )
                    
                    if is_relevant:
                        # Başlığı Türkçe'ye çevirmeye çalış (basit anahtar kelime dönüşümü)
                        translated_title = self._translate_news_title(entry.title)
                        
                        news_item = {
                            "title": translated_title,
                            "summary": entry.get('summary', '')[:200] + "...",
                            "link": entry.link,
                            "published": entry.get('published', ''),
                            "source": source_name,
                            "relevance_score": self._calculate_relevance_score(full_text)
                        }
                        all_news.append(news_item)
                
            except Exception as e:
                print(f"Haber toplama hatası ({source_name}): {e}")
                continue
        
        # Relevance score'a göre sırala ve limit uygula
        all_news.sort(key=lambda x: x['relevance_score'], reverse=True)
        return all_news[:limit]
    
    def _translate_news_title(self, title: str) -> str:
        """
        İngilizce haberleri basit şekilde Türkçeleştir
        """
        # Basit kelime değiştirme sözlüğü
        translations = {
            "wheat": "buğday",
            "grain": "tahıl", 
            "corn": "mısır",
            "oil": "petrol",
            "gas": "gaz",
            "price": "fiyat",
            "prices": "fiyatları",
            "rises": "yükseliyor",
            "falls": "düşüyor",
            "slides": "düşüyor",
            "jumps": "yükseliyor",
            "export": "ihracat",
            "import": "ithalat",
            "russia": "Rusya",
            "ukraine": "Ukrayna",
            "turkey": "Türkiye",
            "inflation": "enflasyon",
            "rate": "oran",
            "hike": "artış",
            "supply": "arz",
            "demand": "talep",
            "market": "piyasa",
            "trade": "ticaret",
            "agricultural": "tarımsal",
            "fertilizer": "gübre",
            "energy": "enerji"
        }
        
        # Başlığı küçük harfe çevir ve kelime değiştir
        title_lower = title.lower()
        for eng, tr in translations.items():
            title_lower = title_lower.replace(eng, tr)
        
        # İlk harfi büyük yap
        return title_lower.capitalize()
    
    def _calculate_relevance_score(self, text: str) -> float:
        """
        Haberin tarımsal ticaret ile ilgililik skorunu hesapla
        """
        score = 0.0
        text_lower = text.lower()
        
        # Tarımsal kelimeler için puan
        for keyword in self.agricultural_keywords:
            if keyword in text_lower:
                score += 1.0
        
        # Jeopolitik kelimeler için puan
        for keyword in self.geopolitical_keywords:
            if keyword in text_lower:
                score += 0.5
        
        return score
    
    def get_trade_indicators(self) -> Dict:
        """
        Ticaret göstergeleri ve risk faktörleri
        """
        # Basit risk göstergeleri (gerçek uygulamada daha sofistike olabilir)
        return {
            "global_trade_risk": "orta",  # düşük, orta, yüksek
            "supply_chain_status": {
                "karadeniz_koridoru": "kısmen_açık",
                "süveyş_kanalı": "normal",
                "nakliye_maliyetleri": "yüksek"
            },
            "major_exporters_status": {
                "rusya": {"buğday": "kısıtlı", "gübre": "sınırlı"},
                "ukrayna": {"tahıl": "sınırlı", "ayçiçeği": "kesintili"},
                "abd": {"buğday": "normal", "mısır": "normal"},
                "brezilya": {"soya": "normal", "mısır": "normal"}
            },
            "trade_agreements": {
                "türkiye_ab": "aktif",
                "türkiye_rusya": "şartlı_aktif",
                "küresel_buğday_anlaşması": "müzakere_aşamasında"
            },
            "last_update": datetime.now().isoformat()
        }
    
    def analyze_geopolitical_impact(self, commodity: str) -> Dict:
        """
        Belirli bir ürün için jeopolitik etki analizi
        """
        # Döviz kurları
        exchange_rates = self.get_exchange_rates("TRY")
        
        # Ticaret göstergeleri
        trade_indicators = self.get_trade_indicators()
        
        # İlgili haberler
        news = self.get_geopolitical_news(5)
        
        # Emtia göstergeleri
        commodity_indicators = self.get_commodity_prices_indicators()
        
        # Basit risk hesaplama
        risk_factors = []
        risk_level = "düşük"
        
        # Döviz riski
        if exchange_rates and isinstance(exchange_rates, dict) and "rates" in exchange_rates and exchange_rates["rates"].get("USD", 0) > 30:
            risk_factors.append("Yüksek dolar kuru ithal girdi maliyetlerini artırıyor")
            risk_level = "orta"
        
        # Ticaret riski
        if trade_indicators["global_trade_risk"] in ["orta", "yüksek"]:
            risk_factors.append("Küresel ticaret gerilimleri ihracat fırsatlarını etkileyebilir")
            risk_level = "orta"
        
        # Enerji fiyatları riski
        if commodity_indicators["enerji_fiyatları"]["petrol_wti"] > 80:
            risk_factors.append("Yüksek enerji fiyatları üretim maliyetlerini artırıyor")
            risk_level = "yüksek" if risk_level == "orta" else "orta"
        
        return {
            "commodity": commodity,
            "analysis_date": datetime.now().isoformat(),
            "risk_level": risk_level,
            "risk_factors": risk_factors,
            "opportunities": self._identify_opportunities(commodity, trade_indicators),
            "exchange_rates": exchange_rates,
            "relevant_news": news[:3],  # En ilgili 3 haber
            "recommendations": self._generate_recommendations(commodity, risk_level, risk_factors)
        }
    
    def _identify_opportunities(self, commodity: str, trade_indicators: Dict) -> List[str]:
        """
        Fırsatları belirle
        """
        opportunities = []
        
        # Örnek fırsat analizi
        if commodity.lower() in ["buğday", "wheat"]:
            if trade_indicators["major_exporters_status"]["rusya"]["buğday"] == "kısıtlı":
                opportunities.append("Rusya'nın ihracat kısıtlamaları Türk buğdayına talep artırabilir")
            if trade_indicators["major_exporters_status"]["ukrayna"]["tahıl"] == "sınırlı":
                opportunities.append("Ukrayna'daki üretim sorunları fiyatları destekleyebilir")
        
        if commodity.lower() in ["mısır", "corn"]:
            if trade_indicators["supply_chain_status"]["nakliye_maliyetleri"] == "yüksek":
                opportunities.append("Yüksek nakliye maliyetleri yerel üretimi avantajlı kılıyor")
        
        return opportunities
    
    def _generate_recommendations(self, commodity: str, risk_level: str, risk_factors: List[str]) -> List[str]:
        """
        Öneriler oluştur
        """
        recommendations = []
        
        if risk_level == "yüksek":
            recommendations.append("Satış fiyatlarını kilitlemek için forward sözleşmeler düşünülebilir")
            recommendations.append("Girdi maliyetlerini kontrol için erken alım yapılabilir")
        elif risk_level == "orta":
            recommendations.append("Piyasa gelişmelerini yakından takip edin")
            recommendations.append("Satışları kademeli olarak gerçekleştirin")
        else:
            recommendations.append("Mevcut piyasa koşulları stabil, normal ticaret devam edebilir")
        
        if any("dolar" in factor.lower() for factor in risk_factors):
            recommendations.append("Döviz riskine karşı tedbirli olun")
        
        return recommendations
    
    def create_geopolitical_report(self) -> str:
        """
        Genel jeopolitik durum raporu oluştur
        """
        exchange_rates = self.get_exchange_rates("TRY")
        trade_indicators = self.get_trade_indicators()
        news = self.get_geopolitical_news(5)
        commodity_indicators = self.get_commodity_prices_indicators()
        
        report = f"""
🌍 JEOPOLİTİK DURUM RAPORU
📅 Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}

💱 DÖVİZ KURLARI:
"""
        if exchange_rates and isinstance(exchange_rates, dict) and "rates" in exchange_rates:
            for currency, rate in exchange_rates["rates"].items():
                report += f"• 1 {currency} = {rate:.2f} TRY\n"
        
        # Türkçe çeviriler
        trade_risk_tr = {
            "düşük": "DÜŞÜK",
            "orta": "ORTA", 
            "yüksek": "YÜKSEK"
        }.get(trade_indicators['global_trade_risk'], trade_indicators['global_trade_risk'].upper())
        
        corridor_status_tr = {
            "kısmen_açık": "Kısmen Açık",
            "açık": "Tam Açık",
            "kapalı": "Kapalı"
        }.get(trade_indicators['supply_chain_status']['karadeniz_koridoru'], trade_indicators['supply_chain_status']['karadeniz_koridoru'])
        
        shipping_cost_tr = {
            "normal": "Normal",
            "yüksek": "Yüksek",
            "çok_yüksek": "Çok Yüksek"
        }.get(trade_indicators['supply_chain_status']['nakliye_maliyetleri'], trade_indicators['supply_chain_status']['nakliye_maliyetleri'])
        
        report += f"""
📊 KÜRESEL TİCARET RİSKİ: {trade_risk_tr}

🚢 TEDARİK ZİNCİRİ DURUMU:
• Karadeniz Koridoru: {corridor_status_tr}
• Nakliye Maliyetleri: {shipping_cost_tr}

📰 ÖNEMLİ HABERLER:
"""
        for i, news_item in enumerate(news[:3], 1):
            report += f"{i}. {news_item['title']}\n"
        
        report += f"""
⚡ ENERJİ FİYATLARI:
• Petrol (WTI): ${commodity_indicators['enerji_fiyatları']['petrol_wti']} / varil
• Doğalgaz: ${commodity_indicators['enerji_fiyatları']['doğalgaz']} / MMBtu

💡 DETAYLI DEĞERLENDİRME:

📈 PİYASA ANALİZİ:
"""
        # Döviz kuru analizi
        if exchange_rates and isinstance(exchange_rates, dict) and "rates" in exchange_rates and exchange_rates["rates"].get("USD", 0) > 35:
            report += "• Yüksek dolar kuru nedeniyle ithal girdi maliyetleri (gübre, mazot, tohum) artış gösteriyor.\n"
            report += "• İhracata yönelik üretim yapan çiftçiler için avantajlı durum söz konusu.\n"
        
        if exchange_rates and isinstance(exchange_rates, dict) and "rates" in exchange_rates and exchange_rates["rates"].get("EUR", 0) > 40:
            report += "• Euro/TL paritesi AB ülkelerine yapılan yaş meyve-sebze ihracatını destekliyor.\n"
        
        # Karadeniz koridoru analizi
        if corridor_status_tr == "Kısmen Açık":
            report += "• Karadeniz tahıl koridorunun kısmi açık olması, buğday ve mısır fiyatlarında dalgalanmalara neden olabilir.\n"
            report += "• Ukrayna ve Rusya'dan gelen arz belirsizliği, Türk üreticiler için fırsat yaratıyor.\n"
        
        # Enerji fiyatları analizi
        if commodity_indicators['enerji_fiyatları']['petrol_wti'] > 70:
            report += "• Yüksek enerji fiyatları, üretim ve nakliye maliyetlerini artırıyor.\n"
            report += "• Gübre fiyatlarında artış beklentisi, erken alım için uygun dönem.\n"
        
        report += f"""
🎯 STRATEJİK ÖNERİLER:
• Döviz dalgalanmalarına karşı forward işlemler değerlendirilebilir.
• Yerel pazarlara odaklanmak nakliye maliyetlerini azaltabilir.
• Enerji tasarruflu üretim yöntemlerine geçiş planlanmalı.
• İhracat fırsatları için AB ve Ortadoğu pazarları takip edilmeli.

⚠️ RİSK FAKTÖRLERİ:
• Jeopolitik gerginlikler tedarik zincirini etkileyebilir.
• İklim değişikliği üretim planlamasını zorlaştırıyor.
• Küresel enflasyon girdi maliyetlerini artırıyor.

📊 SONUÇ:
Mevcut jeopolitik ortamda, üreticilerin risk yönetimi stratejileri geliştirmesi ve piyasa çeşitlendirmesine gitmesi kritik önem taşıyor. Özellikle döviz ve enerji fiyatlarındaki dalgalanmalar yakından takip edilmeli.
"""
        
        return report


# Test the service
if __name__ == "__main__":
    collector = GeopoliticalDataCollector()
    
    # Test exchange rates
    print("Testing exchange rates...")
    rates = collector.get_exchange_rates("TRY")
    if rates and isinstance(rates, dict) and "rates" in rates:
        print(f"USD/TRY: {rates['rates'].get('USD', 'N/A')}")
    
    # Test news
    print("\nTesting news feed...")
    news = collector.get_geopolitical_news(3)
    for item in news:
        print(f"- {item['title']} (Score: {item['relevance_score']})")
    
    # Test analysis
    print("\nTesting wheat analysis...")
    analysis = collector.analyze_geopolitical_impact("buğday")
    print(f"Risk Level: {analysis['risk_level']}")
    print(f"Risk Factors: {analysis['risk_factors']}")