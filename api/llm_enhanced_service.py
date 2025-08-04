#!/usr/bin/env python3

import os
import requests
from typing import Dict, List, Optional
from datetime import datetime
import json

class BraveSearchService:
    """
    Brave Search API servisi
    """
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.search.brave.com/res/v1/web/search"
        
    def search(self, query: str, count: int = 10, country: str = "TR", lang: str = "tr") -> Dict:
        """
        Brave Search API ile arama yap
        """
        headers = {
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "X-Subscription-Token": self.api_key
        }
        
        params = {
            "q": query,
            "count": count,
            "country": country,
            "lang": lang,
            "freshness": "pw",  # Past week for recent news
            "text_decorations": False,
            "spellcheck": True
        }
        
        try:
            response = requests.get(self.base_url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Brave Search API hatası: {e}")
            return {"web": {"results": []}}
    
    def search_agricultural_news(self, commodity: str, additional_terms: List[str] = None) -> List[Dict]:
        """
        Tarımsal haberler için özelleştirilmiş arama
        """
        # Arama terimleri oluştur
        search_terms = [commodity]
        
        # Tarımsal terimler ekle
        agricultural_terms = ["fiyat", "piyasa", "üretim", "hasat", "ihracat", "borsa"]
        search_terms.extend(agricultural_terms[:2])  # İlk 2 terimi ekle
        
        if additional_terms:
            search_terms.extend(additional_terms)
        
        # Arama sorgusunu oluştur
        query = " ".join(search_terms) + " Türkiye"
        
        # Arama yap
        results = self.search(query, count=15)
        
        # Sonuçları işle ve filtrele
        processed_results = []
        for result in results.get("web", {}).get("results", []):
            processed_item = {
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "description": result.get("description", ""),
                "age": result.get("age", ""),
                "source": self._extract_domain(result.get("url", "")),
                "relevance_score": self._calculate_relevance(result, commodity)
            }
            processed_results.append(processed_item)
        
        # Relevance score'a göre sırala
        processed_results.sort(key=lambda x: x["relevance_score"], reverse=True)
        
        return processed_results[:10]  # En ilgili 10 sonuç
    
    def _extract_domain(self, url: str) -> str:
        """URL'den domain adını çıkar"""
        try:
            from urllib.parse import urlparse
            return urlparse(url).netloc.replace("www.", "")
        except:
            return "bilinmeyen"
    
    def _calculate_relevance(self, result: Dict, commodity: str) -> float:
        """Sonucun ilgililik skorunu hesapla"""
        score = 0.0
        text = (result.get("title", "") + " " + result.get("description", "")).lower()
        
        # Commodity geçiyorsa puan ekle
        if commodity.lower() in text:
            score += 2.0
        
        # Tarımsal terimler için puan
        agricultural_keywords = ["fiyat", "üretim", "hasat", "borsa", "piyasa", "çiftçi", "tarım"]
        for keyword in agricultural_keywords:
            if keyword in text:
                score += 0.5
        
        # Güncellik bonusu
        age = result.get("age", "")
        if "hour" in age or "saat" in age:
            score += 1.0
        elif "day" in age or "gün" in age:
            days = int(''.join(filter(str.isdigit, age)) or 7)
            if days <= 3:
                score += 0.5
        
        return score


class LLMEnhancedGeopoliticalService:
    """
    LLM-destekli gelişmiş jeopolitik analiz servisi
    """
    
    def __init__(self, api_key: str, brave_api_key: str = None):
        self.api_key = api_key
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.model = "meta-llama/llama-3.1-70b-instruct"
        self.brave_search = BraveSearchService(brave_api_key) if brave_api_key else None
        
    def _make_llm_call(self, system_prompt: str, user_prompt: str) -> str:
        """
        OpenRouter API üzerinden LLM çağrısı yap
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/furkanboztepe/Tarim-Borsasi-Chatbot",
            "X-Title": "Tarim Borsasi Chatbot"
        }
        
        data = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "max_tokens": 1000,
            "temperature": 0.3,  # Daha tutarlı sonuçlar için düşük
            "stream": False
        }
        
        try:
            response = requests.post(self.base_url, headers=headers, json=data)
            response.raise_for_status()
            result = response.json()
            return result['choices'][0]['message']['content']
        except Exception as e:
            print(f"LLM çağrı hatası: {e}")
            return None
    
    def search_and_analyze_with_brave(self, commodity: str, search_context: str = None) -> Dict:
        """
        Brave Search ile güncel bilgi ara ve LLM ile analiz et
        """
        if not self.brave_search:
            return {"error": "Brave Search API yapılandırılmamış"}
        
        # Arama terimlerini belirle
        additional_terms = []
        if search_context:
            if "fiyat" in search_context.lower():
                additional_terms = ["güncel fiyat", "borsa"]
            elif "haber" in search_context.lower():
                additional_terms = ["son dakika", "güncel"]
            elif "analiz" in search_context.lower():
                additional_terms = ["piyasa analizi", "uzman görüşü"]
        
        # Brave Search ile ara
        search_results = self.brave_search.search_agricultural_news(commodity, additional_terms)
        
        if not search_results:
            return {"error": "Arama sonucu bulunamadı"}
        
        # LLM ile sonuçları analiz et
        system_prompt = """Sen tarımsal piyasa haberleri analisti olarak görev yapıyorsun.
        Verilen arama sonuçlarını analiz edip özetleyeceksin.
        
        Görevlerin:
        1. En önemli 3-5 haberi belirle ve özetle
        2. Haberlerin ortak temasını bul
        3. Piyasaya etkisini değerlendir
        4. Çiftçiler için anlamını açıkla
        
        Yanıt formatı:
        {
            "onemli_haberler": [
                {"baslik": "...", "ozet": "...", "etki": "..."}
            ],
            "genel_tema": "...",
            "piyasa_etkisi": "...",
            "ciftci_icin_anlami": "...",
            "tavsiye": "..."
        }
        """
        
        # Arama sonuçlarını formatla
        results_text = ""
        for i, result in enumerate(search_results[:5], 1):
            results_text += f"""
            {i}. Haber:
            Başlık: {result['title']}
            Açıklama: {result['description']}
            Kaynak: {result['source']}
            Yaş: {result['age']}
            ---
            """
        
        user_prompt = f"""
        Ürün: {commodity}
        Arama Bağlamı: {search_context or 'Genel'}
        
        Arama Sonuçları:
        {results_text}
        
        Bu sonuçları analiz et ve Türk çiftçileri için anlamını açıkla.
        """
        
        llm_response = self._make_llm_call(system_prompt, user_prompt)
        
        try:
            analysis = json.loads(llm_response) if llm_response else {}
        except:
            analysis = {"genel_ozet": llm_response} if llm_response else {}
        
        return {
            "search_results": search_results[:5],
            "llm_analysis": analysis,
            "search_query": f"{commodity} {' '.join(additional_terms)}",
            "timestamp": datetime.now().isoformat()
        }
    
    def translate_and_analyze_news(self, news_items: List[Dict]) -> List[Dict]:
        """
        Haberleri LLM ile çevir ve tarımsal etki analizi yap
        """
        if not news_items:
            return []
        
        system_prompt = """Sen uzman bir tarımsal piyasa analistisin. İngilizce haberleri Türkçe'ye çevirecek ve tarımsal piyasalara etkisini analiz edeceksin.
        
        Görevlerin:
        1. Haber başlığını doğal Türkçe'ye çevir
        2. Haberin Türk tarım piyasasına potansiyel etkisini kısaca açıkla
        3. Etkilenecek ürünleri belirt
        
        Yanıt formatı JSON olmalı:
        {
            "translated_title": "Çevrilmiş başlık",
            "impact": "Piyasa etkisi açıklaması",
            "affected_products": ["ürün1", "ürün2"],
            "importance": "yüksek/orta/düşük"
        }
        """
        
        enhanced_news = []
        
        # Her haberi LLM ile analiz et (ilk 5 haber için)
        for item in news_items[:5]:
            user_prompt = f"""
            Haber Başlığı: {item['title']}
            Özet: {item.get('summary', 'Özet yok')[:200]}
            
            Bu haberi Türkçe'ye çevir ve Türk tarım piyasasına etkisini analiz et.
            """
            
            llm_response = self._make_llm_call(system_prompt, user_prompt)
            
            if llm_response:
                try:
                    # JSON parse etmeye çalış
                    analysis = json.loads(llm_response)
                    enhanced_item = {
                        **item,
                        "translated_title": analysis.get("translated_title", item['title']),
                        "impact_analysis": analysis.get("impact", ""),
                        "affected_products": analysis.get("affected_products", []),
                        "importance": analysis.get("importance", "orta")
                    }
                except:
                    # JSON parse edilemezse düz metin olarak kullan
                    enhanced_item = {
                        **item,
                        "translated_title": llm_response.split('\n')[0] if llm_response else item['title'],
                        "impact_analysis": "Analiz yapılamadı",
                        "affected_products": [],
                        "importance": "orta"
                    }
            else:
                enhanced_item = item
                
            enhanced_news.append(enhanced_item)
        
        return enhanced_news
    
    def analyze_market_sentiment(self, exchange_rates: Dict, news: List[Dict], commodity: str) -> Dict:
        """
        LLM ile piyasa duyarlılığı analizi
        """
        system_prompt = """Sen deneyimli bir tarımsal piyasa analistisin. Verilen döviz kurları, haberler ve emtia bilgilerine göre piyasa duyarlılığı analizi yapacaksın.
        
        Analiz kriterleri:
        1. Döviz kurlarının üretici ve tüketici üzerindeki etkisi
        2. Haberlerin piyasa beklentilerine etkisi
        3. Kısa vadeli (1 hafta) ve orta vadeli (1 ay) görünüm
        4. Risk ve fırsatlar
        
        Yanıtını şu formatta ver:
        DUYARLILIK: [Pozitif/Nötr/Negatif]
        KISA_VADE: [Açıklama]
        ORTA_VADE: [Açıklama]
        ANA_RISKLER: [Risk listesi]
        FIRSATLAR: [Fırsat listesi]
        """
        
        # Haberleri özetle
        news_summary = "\n".join([f"- {n.get('translated_title', n['title'])}" for n in news[:5]])
        
        user_prompt = f"""
        Ürün: {commodity}
        
        Döviz Kurları:
        - USD/TRY: {exchange_rates.get('rates', {}).get('USD', 'N/A')}
        - EUR/TRY: {exchange_rates.get('rates', {}).get('EUR', 'N/A')}
        
        Son Haberler:
        {news_summary}
        
        Bu verilere göre {commodity} piyasası için duyarlılık analizi yap.
        """
        
        llm_response = self._make_llm_call(system_prompt, user_prompt)
        
        if llm_response:
            # Yanıtı parse et
            lines = llm_response.split('\n')
            analysis = {}
            
            for line in lines:
                if ':' in line:
                    key, value = line.split(':', 1)
                    analysis[key.strip()] = value.strip()
            
            return {
                "sentiment": analysis.get("DUYARLILIK", "Nötr"),
                "short_term": analysis.get("KISA_VADE", ""),
                "medium_term": analysis.get("ORTA_VADE", ""),
                "risks": analysis.get("ANA_RISKLER", "").split(','),
                "opportunities": analysis.get("FIRSATLAR", "").split(','),
                "analysis_date": datetime.now().isoformat()
            }
        
        return {
            "sentiment": "Bilinmiyor",
            "analysis_date": datetime.now().isoformat()
        }
    
    def generate_personalized_advice(self, user_context: Dict, market_data: Dict) -> str:
        """
        Kullanıcı bağlamına göre kişiselleştirilmiş tavsiye üret
        """
        system_prompt = """Sen Türk çiftçilerine yardımcı olan uzman bir tarım danışmanısın. 
        Kullanıcının durumuna ve piyasa verilerine göre KİŞİSELLEŞTİRİLMİŞ, UYGULANABILIR tavsiyeler vereceksin.
        
        Tavsiyeler:
        - Kısa ve net olmalı
        - Hemen uygulanabilir olmalı
        - Risk yönetimi içermeli
        - Zamanlama önerisi içermeli
        
        KURALLARIN:
        - Maksimum 150 kelime
        - Madde işaretli liste formatında
        - Teknik terimlerden kaçın
        - Somut öneriler ver
        """
        
        user_prompt = f"""
        Kullanıcı Sorusu: {user_context.get('question', '')}
        Ürün: {user_context.get('commodity', 'buğday')}
        Bölge: {user_context.get('location', 'Türkiye')}
        
        Piyasa Durumu:
        - Döviz: USD/TRY = {market_data.get('usd_try', 'N/A')}
        - Risk Seviyesi: {market_data.get('risk_level', 'orta')}
        - Piyasa Duyarlılığı: {market_data.get('sentiment', 'nötr')}
        
        Bu verilere göre kullanıcıya özel tavsiyeler ver.
        """
        
        return self._make_llm_call(system_prompt, user_prompt) or "Tavsiye üretilemedi"
    
    def extract_commodity_from_question(self, question: str) -> Dict:
        """
        LLM ile sorudan ürün ve niyet çıkar
        """
        system_prompt = """Kullanıcı sorularından tarımsal ürün ve kullanıcı niyetini çıkaracaksın.
        
        Ürün listesi: buğday, arpa, mısır, soya, nohut, pamuk, domates, soğan, pirinç, ayçiçeği
        Niyet türleri: fiyat_sorgulama, alım_tavsiyesi, satım_tavsiyesi, risk_analizi, haber_talebi, genel_bilgi
        
        JSON formatında yanıt ver:
        {
            "commodity": "ürün_adı",
            "intent": "niyet_türü",
            "time_frame": "kısa_vade/orta_vade/uzun_vade",
            "specific_aspects": ["ilgili_konular"]
        }
        """
        
        user_prompt = f"Kullanıcı sorusu: {question}"
        
        llm_response = self._make_llm_call(system_prompt, user_prompt)
        
        if llm_response:
            try:
                return json.loads(llm_response)
            except:
                # Fallback
                return {
                    "commodity": "buğday",
                    "intent": "genel_bilgi",
                    "time_frame": "kısa_vade",
                    "specific_aspects": []
                }
        
        return {
            "commodity": "buğday",
            "intent": "genel_bilgi",
            "time_frame": "kısa_vade",
            "specific_aspects": []
        }
    
    def create_smart_summary(self, all_data: Dict) -> str:
        """
        Tüm verileri kullanarak akıllı özet oluştur
        """
        system_prompt = """Sen tarımsal piyasa verilerini özetleyen uzman bir analistsin.
        Verilen tüm bilgileri kullanarak KISA, ÖZ ve ANLAMLI bir özet oluşturacaksın.
        
        Özet formatı:
        🎯 ANA DURUM: [1 cümle ile mevcut durum]
        📊 ÖNEMLİ VERİLER:
        • [En önemli 3 veri noktası]
        💡 KRİTİK ÇIKARIM: [En önemli sonuç]
        ⏰ EYLEM ÖNERİSİ: [Ne zaman ne yapılmalı]
        
        Maksimum 100 kelime kullan.
        """
        
        user_prompt = f"""
        Ürün: {all_data.get('commodity', 'buğday')}
        Döviz: USD={all_data.get('usd_try', 'N/A')} TRY
        Risk: {all_data.get('risk_level', 'orta')}
        Son Haberler: {all_data.get('news_count', 0)} adet
        Piyasa Duyarlılığı: {all_data.get('sentiment', 'nötr')}
        Ana Riskler: {', '.join(all_data.get('risks', [])[:3])}
        Fırsatlar: {', '.join(all_data.get('opportunities', [])[:3])}
        
        Bu verileri özetle.
        """
        
        return self._make_llm_call(system_prompt, user_prompt) or "Özet oluşturulamadı"


# Gelişmiş jeopolitik servis entegrasyonu
class EnhancedGeopoliticalCollector:
    """
    LLM destekli gelişmiş jeopolitik veri toplayıcı
    """
    
    def __init__(self, openrouter_api_key: str, brave_api_key: str = None):
        # Mevcut geopolitical collector'ı import et
        from geopolitical_service import GeopoliticalDataCollector
        
        self.basic_collector = GeopoliticalDataCollector()
        self.llm_service = LLMEnhancedGeopoliticalService(openrouter_api_key, brave_api_key)
        self.brave_api_key = brave_api_key
    
    def get_smart_analysis(self, commodity: str, user_question: str) -> Dict:
        """
        Akıllı, bağlam duyarlı analiz
        """
        try:
            # 1. Sorudan niyet çıkar
            intent_data = self.llm_service.extract_commodity_from_question(user_question)
            
            # 2. Temel verileri topla
            exchange_rates = self.basic_collector.get_exchange_rates("TRY")
            if not exchange_rates:
                exchange_rates = {"rates": {}}
                
            raw_news = self.basic_collector.get_geopolitical_news(10)
            trade_indicators = self.basic_collector.get_trade_indicators()
            
            # 3. Brave Search ile güncel bilgi ara (eğer haber veya güncel bilgi isteniyorsa)
            brave_search_results = None
            if self.brave_api_key and ("haber" in user_question.lower() or "güncel" in user_question.lower() or "son" in user_question.lower() or "news" in user_question.lower()):
                try:
                    brave_search_results = self.llm_service.search_and_analyze_with_brave(commodity, user_question)
                except Exception as e:
                    print(f"Brave search error: {e}")
                    brave_search_results = None
            
            # 3.5 Haberleri LLM ile geliştir
            enhanced_news = []
            try:
                enhanced_news = self.llm_service.translate_and_analyze_news(raw_news)
            except Exception as e:
                print(f"News enhancement error: {e}")
                enhanced_news = raw_news  # Fallback to raw news
            
            # 4. Piyasa duyarlılığı analizi
            market_sentiment = {}
            try:
                market_sentiment = self.llm_service.analyze_market_sentiment(
                    exchange_rates,
                    enhanced_news,
                    commodity
                )
            except Exception as e:
                print(f"Market sentiment error: {e}")
                market_sentiment = {"sentiment": "nötr", "risks": [], "opportunities": []}
            
            # 5. Kişiselleştirilmiş tavsiye
            user_context = {
                "question": user_question,
                "commodity": commodity,
                "intent": intent_data.get("intent") if isinstance(intent_data, dict) else "genel_bilgi"
            }
            
            market_data = {
                "usd_try": exchange_rates.get("rates", {}).get("USD", 0) if exchange_rates else 0,
                "risk_level": trade_indicators.get("global_trade_risk", "orta"),
                "sentiment": market_sentiment.get("sentiment", "nötr") if isinstance(market_sentiment, dict) else "nötr"
            }
            
            personalized_advice = ""
            try:
                personalized_advice = self.llm_service.generate_personalized_advice(
                    user_context,
                    market_data
                )
            except Exception as e:
                print(f"Personalized advice error: {e}")
                personalized_advice = "Şu anda kişiselleştirilmiş tavsiye üretilemiyor."
            
            # 6. Akıllı özet
            summary_data = {
                "commodity": commodity,
                "usd_try": exchange_rates.get("rates", {}).get("USD", 0) if exchange_rates else 0,
                "risk_level": trade_indicators.get("global_trade_risk", "orta"),
                "news_count": len(enhanced_news),
                "sentiment": market_sentiment.get("sentiment", "nötr") if isinstance(market_sentiment, dict) else "nötr",
                "risks": market_sentiment.get("risks", []) if isinstance(market_sentiment, dict) else [],
                "opportunities": market_sentiment.get("opportunities", []) if isinstance(market_sentiment, dict) else []
            }
            
            smart_summary = ""
            try:
                smart_summary = self.llm_service.create_smart_summary(summary_data)
            except Exception as e:
                print(f"Smart summary error: {e}")
                smart_summary = "Özet oluşturulamadı."
            
            return {
                "intent": intent_data,
                "commodity": commodity,
                "exchange_rates": exchange_rates,
                "news": enhanced_news,
                "brave_search": brave_search_results,
                "market_sentiment": market_sentiment,
                "personalized_advice": personalized_advice,
                "smart_summary": smart_summary,
                "trade_indicators": trade_indicators,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"Enhanced geopolitical analysis error: {e}")
            # Return a minimal valid response
            return {
                "intent": {"intent": "genel_bilgi"},
                "commodity": commodity,
                "exchange_rates": {"rates": {}},
                "news": [],
                "brave_search": None,
                "market_sentiment": {"sentiment": "nötr", "risks": [], "opportunities": []},
                "personalized_advice": "Analiz yapılamadı.",
                "smart_summary": "Özet oluşturulamadı.",
                "trade_indicators": {"global_trade_risk": "orta"},
                "timestamp": datetime.now().isoformat(),
                "error": str(e)
            }