from __future__ import annotations
import os
import json
import asyncio
import hashlib
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
import re

# RAG bağımlılıkları
try:
    import chromadb
    from sentence_transformers import SentenceTransformer
    import markdown
    import torch

    DEPENDENCIES_AVAILABLE = True
    print("✅ RAG bağımlılıkları yüklendi")
except ImportError as e:
    print(f"⚠️ RAG bağımlılıkları eksik: {e}")
    print("📦 Kurulum: pip install chromadb sentence-transformers markdown torch")
    DEPENDENCIES_AVAILABLE = False


class EmbeddingModelManager:
    """Embedding model yönetimi - Türkçe optimizasyonlu"""

    # Önerilen modeller (performans sırasına göre)
    TURKISH_MODELS = [
        'sentence-transformers/paraphrase-multilingual-mpnet-base-v2',  # En iyi genel performans
        'sentence-transformers/distiluse-base-multilingual-cased-v2',  # Hızlı ve etkili
        'sentence-transformers/all-MiniLM-L6-v2',  # Hafif ve hızlı
        'sentence-transformers/stsb-xlm-r-multilingual'  # Mevcut
    ]

    def __init__(self, model_name: str = None):
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError("torch gerekli")

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = model_name or self.TURKISH_MODELS[0]
        self.model = None
        self.embedding_dim = None

    def load_model(self):
        """Model yükle - fallback mekanizması ile"""
        if not DEPENDENCIES_AVAILABLE:
            print("❌ Dependencies mevcut değil")
            return False

        models_to_try = [self.model_name] + [m for m in self.TURKISH_MODELS if m != self.model_name]

        for model_name in models_to_try:
            try:
                print(f"🔄 Model yükleniyor: {model_name}")
                self.model = SentenceTransformer(model_name, device=self.device)
                self.model_name = model_name

                # Test encoding
                test_embedding = self.model.encode(["test"])
                self.embedding_dim = len(test_embedding[0])

                print(f"✅ Model yüklendi: {model_name}")
                print(f"   📊 Embedding boyutu: {self.embedding_dim}")
                print(f"   🖥️ Device: {self.device}")
                return True

            except Exception as e:
                print(f"❌ Model yükleme hatası ({model_name}): {e}")
                continue

        print("❌ Hiçbir embedding model yüklenemedi")
        return False

    def encode(self, texts: List[str], batch_size: int = 32) -> List[List[float]]:
        """Metinleri encode et - batch processing ile"""
        if not self.model:
            raise ValueError("Model yüklenmedi")

        try:
            # Normalizasyon
            normalized_texts = [self._normalize_text(text) for text in texts]

            # Batch encoding
            embeddings = self.model.encode(
                normalized_texts,
                batch_size=batch_size,
                show_progress_bar=len(texts) > 50,
                convert_to_tensor=False
            )

            return embeddings.tolist() if hasattr(embeddings, 'tolist') else embeddings

        except Exception as e:
            print(f"❌ Encoding hatası: {e}")
            return []

    def _normalize_text(self, text: str) -> str:
        """Metin normalizasyonu - Türkçe karakterler için"""
        # Fazla boşlukları temizle
        text = re.sub(r'\s+', ' ', text).strip()

        # Çok kısa metinleri genişlet
        if len(text) < 10:
            text = f"Bu metin hakkında: {text}"

        # Çok uzun metinleri kes (model limitleri için)
        if len(text) > 500:
            text = text[:500] + "..."

        return text


@dataclass
class Document:
    """RAG döküman modeli - Geliştirilmiş"""
    content: str
    metadata: Dict
    doc_type: str
    source: str
    chunk_id: str
    embedding: Optional[List[float]] = None  # Embedding cache


class DocumentProcessor:
    """Markdown dökümanlarını işleme - İyileştirilmiş chunk bölme"""

    def __init__(self, chunk_size: int = 400, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def load_markdown_file(self, file_path: Path) -> List[Document]:
        """Markdown dosyasını yükle ve process et"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            if len(content.strip()) < 50:
                print(f"⚠️ Dosya çok kısa, atlanıyor: {file_path}")
                return []

            # Markdown metadata çıkarma
            if DEPENDENCIES_AVAILABLE:
                md = markdown.Markdown(extensions=['meta', 'toc'])
                html_content = md.convert(content)
            else:
                md = None

            # Metadata oluştur
            metadata = {
                'title': getattr(md, 'Meta', {}).get('title', [file_path.stem])[0]
                if md and hasattr(md, 'Meta') and md.Meta.get('title')
                else file_path.stem,
                'file_path': str(file_path),
                'file_size': len(content),
                'processed_at': datetime.now().isoformat(),
                'language': 'tr'  # Türkçe varsayılan
            }

            # İçeriği semantik olarak böl
            chunks = self._smart_split(content)

            if not chunks:
                print(f"⚠️ Chunk oluşturulamadı: {file_path}")
                return []

            # Document objelerini oluştur
            documents = []
            for i, chunk in enumerate(chunks):
                doc = Document(
                    content=chunk,
                    metadata={
                        **metadata,
                        'chunk_index': i,
                        'total_chunks': len(chunks),
                        'chunk_size': len(chunk)
                    },
                    doc_type=self._determine_doc_type(file_path.name),
                    source=file_path.name,
                    chunk_id=self._generate_chunk_id(file_path.name, i, chunk)
                )
                documents.append(doc)

            print(f"   ✅ {file_path.name}: {len(documents)} chunk oluşturuldu")
            return documents

        except Exception as e:
            print(f"❌ Dosya yükleme hatası {file_path}: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return []

    def _smart_split(self, text: str) -> List[str]:
        """Akıllı metin bölme - başlık ve paragraf bilincinde"""
        # Markdown başlıklarını koruyarak böl
        sections = re.split(r'\n(?=#{1,6}\s)', text)

        chunks = []
        current_chunk = ""
        current_header = ""

        for section in sections:
            lines = section.split('\n')
            header_line = lines[0] if lines and lines[0].startswith('#') else ""
            content_lines = lines[1:] if header_line else lines

            section_content = '\n'.join(content_lines).strip()

            # Başlık değişti mi?
            if header_line and header_line != current_header:
                # Önceki chunk'ı kaydet
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())

                # Yeni chunk başlat
                current_header = header_line
                current_chunk = f"{header_line}\n\n{section_content}"
            else:
                # Aynı bölümde devam
                full_content = f"{current_chunk}\n\n{section_content}".strip()

                if len(full_content) > self.chunk_size:
                    # Chunk boyutu aşıldı, mevcut chunk'ı kaydet
                    if current_chunk.strip():
                        chunks.append(current_chunk.strip())

                    # Yeni chunk başlat
                    current_chunk = section_content
                else:
                    current_chunk = full_content

        # Son chunk'ı ekle
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        # Çok kısa chunk'ları filtrele
        return [chunk for chunk in chunks if len(chunk.strip()) > 30]

    def _determine_doc_type(self, filename: str) -> str:
        """Dosya adından döküman tipini belirle"""
        filename_lower = filename.lower()

        type_mapping = {
            'faq': ['faq', 'soru', 'sss', 'sorular'],
            'info': ['info', 'bilgi', 'hakkinda', 'genel'],
            'market': ['piyasa', 'market', 'fiyat', 'ticaret'],
            'guide': ['kilavuz', 'rehber', 'guide', 'help'],
            'legal': ['hukuki', 'legal', 'mevzuat', 'kanun']
        }

        for doc_type, keywords in type_mapping.items():
            if any(keyword in filename_lower for keyword in keywords):
                return doc_type

        return 'general'

    def _generate_chunk_id(self, filename: str, chunk_index: int, content: str) -> str:
        """Chunk için unique ID oluştur"""
        content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        return f"{filename.replace('.md', '')}_{chunk_index:03d}_{content_hash}"


class VectorStoreManager:
    """Chroma vector store yönetimi - DÜZELTME"""

    def __init__(self, persist_directory: str = "./chroma_db", embedding_model: str = None):
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError("Chroma ve sentence-transformers kurulu değil")

        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)  # parents=True eklendi

        try:
            # Chroma client
            self.client = chromadb.PersistentClient(path=str(self.persist_directory))
            self.collection = None
            print(f"✅ ChromaDB client oluşturuldu: {self.persist_directory}")
        except Exception as e:
            print(f"❌ ChromaDB client hatası: {e}")
            raise

        # Embedding model manager
        try:
            self.embedding_manager = EmbeddingModelManager(embedding_model)
            if not self.embedding_manager.load_model():
                raise RuntimeError("Embedding model yüklenemedi")
            print(f"✅ Embedding model hazır: {self.embedding_manager.model_name}")
        except Exception as e:
            print(f"❌ Embedding model hatası: {e}")
            raise

    def create_collection(self, name: str = "turib_knowledge", reset: bool = False):
        """Collection oluştur veya yükle"""
        try:
            if reset:
                try:
                    self.client.delete_collection(name)
                    print(f"🗑️ Mevcut collection silindi: {name}")
                except Exception as e:
                    print(f"Collection silinirken hata (normal): {e}")

            self.collection = self.client.get_or_create_collection(
                name=name,
                metadata={
                    "description": "TÜRİB Knowledge Base",
                    "embedding_model": self.embedding_manager.model_name,
                    "embedding_dim": self.embedding_manager.embedding_dim,
                    "created_at": datetime.now().isoformat()
                }
            )

            count = self.collection.count()
            print(f"✅ Collection hazır: {name} ({count} döküman)")
            return True

        except Exception as e:
            print(f"❌ Collection oluşturma hatası: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False

    def add_documents(self, documents: List[Document], batch_size: int = 50):
        """Dökümanları vector store'a ekle - İyileştirilmiş"""
        if not self.collection:
            print("❌ Collection hazır değil")
            return False

        try:
            print(f"📝 {len(documents)} döküman ekleniyor...")

            # Mevcut ID'leri kontrol et (duplicate önleme)
            existing_ids = set()
            try:
                existing = self.collection.get(include=[])
                existing_ids = set(existing.get('ids', []))
                print(f"   📋 Mevcut {len(existing_ids)} ID bulundu")
            except Exception as e:
                print(f"   ⚠️ Mevcut ID kontrol hatası: {e}")
                pass

            new_documents = [doc for doc in documents if doc.chunk_id not in existing_ids]

            if not new_documents:
                print("   ℹ️ Tüm dökümanlar zaten mevcut")
                return True

            print(f"   📝 {len(new_documents)} yeni döküman eklenecek")

            successful_additions = 0

            for i in range(0, len(new_documents), batch_size):
                batch = new_documents[i:i + batch_size]

                try:
                    contents = [doc.content for doc in batch]
                    embeddings = self.embedding_manager.encode(contents)

                    if not embeddings or len(embeddings) != len(contents):
                        print(f"   ❌ Batch {i // batch_size + 1}: Embedding hatası")
                        continue

                    # Metadata hazırla
                    metadatas = []
                    for doc in batch:
                        metadata = {
                            'doc_type': doc.doc_type,
                            'source': doc.source,
                            'chunk_index': doc.metadata.get('chunk_index', 0),
                            'title': doc.metadata.get('title', ''),
                            'file_path': doc.metadata.get('file_path', ''),
                            'processed_at': doc.metadata.get('processed_at', ''),
                            'chunk_size': len(doc.content),
                            'language': doc.metadata.get('language', 'tr')
                        }
                        metadatas.append(metadata)

                    # Chroma'ya ekle
                    self.collection.add(
                        embeddings=embeddings,
                        documents=contents,
                        metadatas=metadatas,
                        ids=[doc.chunk_id for doc in batch]
                    )

                    successful_additions += len(batch)
                    print(
                        f"   ✓ Batch {i // batch_size + 1}/{(len(new_documents) - 1) // batch_size + 1}: {len(batch)} döküman eklendi")

                except Exception as batch_error:
                    print(f"   ❌ Batch {i // batch_size + 1} hatası: {batch_error}")
                    import traceback
                    print(f"   Traceback: {traceback.format_exc()}")
                    continue

            print(f"✅ Toplam {successful_additions}/{len(new_documents)} döküman başarıyla eklendi")
            return successful_additions > 0

        except Exception as e:
            print(f"❌ Döküman ekleme hatası: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False

    def search(self, query: str, n_results: int = 5, doc_type_filter: Optional[str] = None,
               min_similarity: float = 0.01) -> List[Dict]:
        """Semantic search yap - İyileştirilmiş"""
        if not self.collection:
            print("❌ Collection hazır değil")
            return []

        try:
            # Query embedding
            query_embeddings = self.embedding_manager.encode([query])

            if not query_embeddings:
                print("❌ Query embedding oluşturulamadı")
                return []

            # Where clause
            where_clause = {}
            if doc_type_filter:
                where_clause['doc_type'] = doc_type_filter

            # Collection count kontrolü
            total_docs = self.collection.count()
            if total_docs == 0:
                print("❌ Collection boş")
                return []

            actual_n_results = min(n_results, total_docs)

            # Arama yap
            results = self.collection.query(
                query_embeddings=query_embeddings,
                n_results=actual_n_results,
                where=where_clause if where_clause else None,
                include=['documents', 'metadatas', 'distances']
            )

            # Sonuçları formatla
            formatted_results = []
            if results['documents'] and results['documents'][0]:
                for i in range(len(results['documents'][0])):
                    try:
                        distance = results['distances'][0][i]

                        similarity_score = 1 / (1 + distance)

                        # Debug için distance ve similarity'yi yazdır
                        print(f"   Debug #{i + 1}: distance={distance:.4f}, similarity={similarity_score:.4f}")

                        if similarity_score >= min_similarity:
                            result = {
                                'content': results['documents'][0][i],
                                'metadata': results['metadatas'][0][i],
                                'similarity_score': similarity_score,
                                'source': results['metadatas'][0][i].get('source', 'Unknown'),
                                'doc_type': results['metadatas'][0][i].get('doc_type', 'general'),
                                'title': results['metadatas'][0][i].get('title', ''),
                                'chunk_index': results['metadatas'][0][i].get('chunk_index', 0)
                            }
                            formatted_results.append(result)
                    except Exception as e:
                        print(f"   ⚠️ Sonuç formatlanırken hata: {e}")
                        continue

            # Similarity'ye göre sırala
            formatted_results.sort(key=lambda x: x['similarity_score'], reverse=True)

            print(f"🔍 Arama: '{query}' → {len(formatted_results)} sonuç")
            return formatted_results

        except Exception as e:
            print(f"❌ Arama hatası: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return []

    def get_statistics(self) -> Dict:
        """Vector store istatistikleri"""
        if not self.collection:
            return {"status": "not_initialized"}

        try:
            total_docs = self.collection.count()
            results = self.collection.get(include=['metadatas'])
            doc_types = {}
            sources = {}

            if results['metadatas']:
                for metadata in results['metadatas']:
                    doc_type = metadata.get('doc_type', 'unknown')
                    source = metadata.get('source', 'unknown')

                    doc_types[doc_type] = doc_types.get(doc_type, 0) + 1
                    sources[source] = sources.get(source, 0) + 1

            return {
                "status": "active",
                "total_documents": total_docs,
                "doc_types": doc_types,
                "sources": sources,
                "persist_directory": str(self.persist_directory),
                "embedding_model": self.embedding_manager.model_name,
                "embedding_dim": self.embedding_manager.embedding_dim
            }

        except Exception as e:
            return {"status": "error", "error": str(e)}


class TuribRAGService:
    """TÜRİB RAG Ana Servisi - İyileştirilmiş"""

    def __init__(self, knowledge_base_path: Path, vector_store_path: str = "./chroma_db",
                 embedding_model: str = None):
        if not DEPENDENCIES_AVAILABLE:
            print("⚠️ RAG bağımlılıkları eksik - RAG servisi pasif modda")
            self.is_available = False
            return

        self.kb_path = Path(knowledge_base_path)
        self.is_available = True
        self.is_initialized = False

        # Components
        self.collection = None
        self.client = None
        self.document_processor = DocumentProcessor(chunk_size=400, chunk_overlap=50)

        try:
            self.vector_store = VectorStoreManager(vector_store_path, embedding_model)
            print("✅ VectorStore başarıyla oluşturuldu")
        except Exception as e:
            print(f"❌ VectorStore başlatılamadı: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            self.is_available = False
            return

        self.stats = {
            "documents_loaded": 0,
            "total_chunks": 0,
            "last_updated": None,
            "search_count": 0,
            "embedding_model": getattr(self.vector_store.embedding_manager, 'model_name', 'unknown')
        }

    async def initialize(self, force_reload: bool = False):
        """RAG sistemini başlat - Mevcut knowledge base kullan"""
        if not self.is_available:
            print("❌ RAG bağımlılıkları eksik")
            return False

        if self.is_initialized and not force_reload:
            print("✅ RAG zaten başlatılmış")
            return True

        try:
            print("🚀 RAG sistemi başlatılıyor...")

            # Knowledge base kontrolü - MEVCUT DOSYALARI KULLAN
            if not self.kb_path.exists():
                print(f"❌ Knowledge base klasörü bulunamadı: {self.kb_path}")
                print("📁 Lütfen knowledge_base klasörünü oluşturun ve MD dosyalarını ekleyin")
                return False

            md_files = list(self.kb_path.glob("*.md"))
            if not md_files:
                print(f"❌ {self.kb_path} klasöründe hiç MD dosyası bulunamadı")
                print("📝 Lütfen knowledge_base klasörüne .md dosyalarını ekleyin")

                # Hangi dosyalar var kontrol et
                all_files = list(self.kb_path.iterdir())
                if all_files:
                    print(f"📂 Klasörde bulunan dosyalar: {[f.name for f in all_files]}")

                return False

            print(f"📁 {len(md_files)} MD dosyası bulundu:")
            for md_file in md_files:
                file_size = md_file.stat().st_size
                print(f"   - {md_file.name} ({file_size} bytes)")

            if not md_files:
                print("❌ Hiç MD dosyası bulunamadı")
                return False

            print(f"📁 {len(md_files)} MD dosyası bulundu")

            # Vector store initialization
            try:
                if not self.vector_store:
                    print("❌ Vector store bulunamadı")
                    return False

                # Collection oluştur
                collection_created = self.vector_store.create_collection(reset=force_reload)
                if not collection_created:
                    print("❌ Collection oluşturulamadı")
                    return False

                # Reference'ları güncelle
                self.collection = self.vector_store.collection
                self.client = self.vector_store.client

                if not self.collection:
                    print("❌ Collection referansı alınamadı")
                    return False

            except Exception as e:
                print(f"❌ Vector store initialization hatası: {e}")
                import traceback
                print(f"Traceback: {traceback.format_exc()}")
                return False

            # Mevcut veri kontrolü
            try:
                current_count = self.collection.count()
                print(f"📊 Mevcut döküman sayısı: {current_count}")

                if not force_reload and current_count > 0:
                    print(f"📚 Mevcut {current_count} döküman kullanılıyor")
                    self.is_initialized = True
                    self._update_stats()
                    return True
            except Exception as e:
                print(f"⚠️ Collection count hatası: {e}")
                # Devam et, yeniden yükle

            # Dökümanları yükle ve işle
            all_documents = []
            successful_files = 0

            for md_file in md_files:
                try:
                    print(f"📖 İşleniyor: {md_file.name}")
                    documents = self.document_processor.load_markdown_file(md_file)

                    if documents:
                        all_documents.extend(documents)
                        successful_files += 1
                        print(f"   └─ ✅ {len(documents)} chunk oluşturuldu")
                    else:
                        print(f"   └─ ⚠️ Hiç chunk oluşturulamadı")

                except Exception as e:
                    print(f"   └─ ❌ Dosya işleme hatası: {e}")
                    continue

            if not all_documents:
                print("❌ Hiç döküman yüklenemedi")
                return False

            print(f"📝 Toplam {len(all_documents)} chunk hazırlandı ({successful_files}/{len(md_files)} dosya)")

            # Vector store'a ekle
            try:
                add_success = self.vector_store.add_documents(all_documents)
                if not add_success:
                    print("❌ Dökümanlar vector store'a eklenemedi")
                    return False
            except Exception as e:
                print(f"❌ Vector store ekleme hatası: {e}")
                import traceback
                print(f"Traceback: {traceback.format_exc()}")
                return False

            # İstatistikleri güncelle
            self.stats.update({
                "documents_loaded": successful_files,
                "total_chunks": len(all_documents),
                "last_updated": datetime.now().isoformat()
            })

            self.is_initialized = True
            print("✅ RAG sistemi başarıyla başlatıldı")

            # Test araması
            try:
                test_results = self.search_knowledge("TÜRİB", top_k=1)
                print(f"🧪 Test araması: {len(test_results)} sonuç")

                if test_results:
                    print(f"   En iyi skor: {test_results[0].get('similarity_score', 0):.3f}")

                return True

            except Exception as e:
                print(f"⚠️ Test araması hatası: {e}")
                # Test başarısız olsa da sistemi başarılı say
                return True

        except Exception as e:
            print(f"❌ RAG başlatma hatası: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return False

    def search_knowledge(self, query: str, top_k: int = 5, doc_type_filter: str = None,
                         min_similarity: float = 0.03) -> List[Dict]:
        """Bilgi bankasında arama yap"""
        if not self.is_initialized:
            print("❌ RAG not initialized")
            return []

        if not self.vector_store or not self.vector_store.collection:
            print("❌ Vector store or collection missing")
            return []

        try:
            print(f"🔍 RAG Arama: '{query}' (top_k={top_k}, min_sim={min_similarity})")

            # Search yap
            results = self.vector_store.search(
                query=query,
                n_results=top_k * 2,  # Daha fazla sonuç al, sonra filtrele
                doc_type_filter=doc_type_filter,
                min_similarity=min_similarity
            )

            # Sonuçları formatla
            formatted_results = []
            for i, result in enumerate(results[:top_k]):
                formatted_result = {
                    "id": f"search_{i}",
                    "content": result.get('content', ''),
                    "source": result.get('source', 'unknown'),
                    "doc_type": result.get('doc_type', 'general'),
                    "similarity_score": result.get('similarity_score', 0.0),
                    "metadata": result.get('metadata', {}),
                    "title": result.get('title', ''),
                    "chunk_index": result.get('chunk_index', 0)
                }
                formatted_results.append(formatted_result)
                print(f"   #{i + 1}: {formatted_result['similarity_score']:.3f} - {formatted_result['source']}")

            # Search count'u artır
            self.stats["search_count"] = self.stats.get("search_count", 0) + 1

            print(f"✅ {len(formatted_results)} sonuç döndürüldü")
            return formatted_results

        except Exception as e:
            print(f"❌ RAG search error: {e}")
            import traceback
            print(f"Traceback: {traceback.format_exc()}")
            return []

    def create_context_for_ai(self, query: str, max_context_length: int = 2500, top_k: int = 5,
                              doc_type_filter: str = None) -> str:
        """AI için context oluştur - İyileştirilmiş"""
        search_results = self.search_knowledge(query, top_k=top_k, doc_type_filter=doc_type_filter)

        if not search_results:
            return ""

        context_parts = []
        total_length = 0

        for i, result in enumerate(search_results):
            content = result.get('content', '')
            source = result.get('source', 'KB')
            similarity = result.get('similarity_score', 0)
            title = result.get('title', '')

            # İçerik formatı
            header = f"[Kaynak #{i + 1}: {source}"
            if title and title != source:
                header += f" - {title}"
            header += f" | Benzerlik: {similarity:.2f}]"

            content_with_source = f"{header}\n{content}"

            if total_length + len(content_with_source) + 100 < max_context_length:
                context_parts.append(content_with_source)
                total_length += len(content_with_source) + 50  # Separator için
            else:
                # Kalan alan varsa kısaltılmış versiyonu ekle
                remaining_length = max_context_length - total_length - 100
                if remaining_length > 200:
                    truncated = content[:remaining_length] + "..."
                    context_parts.append(f"{header}\n{truncated}")
                break

        if context_parts:
            context = "\n\n" + "=" * 60 + "\n\n".join(context_parts) + "\n" + "=" * 60

            header = (f"📚 TÜRİB Bilgi Bankası Sonuçları ({len(context_parts)} kaynak):\n"
                      f"🔍 Arama sorgusu: \"{query}\"\n")

            return header + context

        return ""

    def get_knowledge_stats(self) -> Dict:
        """Bilgi bankası istatistikleri"""
        base_stats = {
            "rag_available": self.is_available,
            "rag_initialized": self.is_initialized,
            "knowledge_base_path": str(self.kb_path),
            "knowledge_base_exists": self.kb_path.exists(),
            **self.stats
        }

        if self.is_available and self.is_initialized and self.vector_store:
            vector_stats = self.vector_store.get_statistics()
            base_stats.update(vector_stats)

            # MD dosyası sayısını da ekle
            if self.kb_path.exists():
                md_files = list(self.kb_path.glob("*.md"))
                base_stats["md_files_count"] = len(md_files)
                base_stats["md_files"] = [f.name for f in md_files]

        return base_stats

    def _update_stats(self):
        """İstatistikleri güncelle"""
        if self.is_available and self.vector_store and self.vector_store.collection:
            self.stats["total_chunks"] = self.vector_store.collection.count()

    def _create_sample_knowledge_base(self):
        """Örnek bilgi bankası oluştur - Daha zengin içerik"""
        self.kb_path.mkdir(parents=True, exist_ok=True)

        # Daha detaylı FAQ
        faq_content = """# TÜRİB Sık Sorulan Sorular

## TÜRİB ELÜS Piyasasında ne zaman işlem yapabilirim?

TÜRİB'de ELÜS piyasasında resmi tatil günleri haricinde hafta içi tam çalışma günlerinde ise 10:00 - 11:00 saatleri arasında işlem yapmak mümkündür.

ELÜS (Elektronik Lisanslı Usul Satış) sistemi, standart ürünlerin elektronik ortamda satışını sağlayan modern bir sistemdir. Bu sistemde:

- Minimum lot büyüklükleri önceden belirlenmiştir
- Kalite standartları TSE normlarına uygundur
- Teslimat Ankara'da gerçekleştirilir
- Ödeme garantisi TSPAKB üyeleri tarafından sağlanır

## TÜRİB Nedir?

TÜRİB (Türkiye Ürün İhtisas Borsası), tarımsal ürünlerin ticaretinin yapıldığı organize bir pazardır. 2013 yılında kurulan TÜRİB, Ankara merkezli olarak faaliyet göstermektedir.

### Temel Özellikleri:
- **Elektronik İşlem Sistemi**: Tüm işlemler elektronik ortamda gerçekleştirilir
- **Şeffaf Fiyat Oluşumu**: Arz ve talebe dayalı adil fiyatlandırma
- **Kalite Garantisi**: TSE standartlarında ürün kalitesi
- **Teslimat Güvencesi**: Standart teslimat prosedürleri

TÜRİB'de buğday, arpa, mısır, soya fasulyesi gibi tarımsal emtiaların spot ve vadeli işlemlerinin gerçekleştirildiği modern bir borsa sistemidir.

## Hangi Ürünler İşlem Görür?

### Tahıllar
- **Buğday**: En çok işlem gören tarımsal üründür. Ekmek buğdayı ve makarnalık buğday olmak üzere iki ana kategoride işlem görür
- **Arpa**: Hayvancılık sektörünün temel yem hammaddesi. Bira arpası ve yem arpası kategorilerinde
- **Mısır**: İnsan ve hayvan besini olarak kullanılır. Sarı mısır başlıca işlem gören çeşittir

### Yağlı Tohumlar
- **Soya Fasulyesi**: Yağ sanayinin önemli hammaddesi. Protein açısından da değerli
- **Ayçiçeği**: Yerli üretimi desteklenen stratejik ürün

### Bakliyatlar
- **Nohut**: Bakliyat grubunda öne çıkan ürün. İhracatta önemli gelir kaynağı
- **Mercimek**: Kırmızı ve yeşil mercimek çeşitleri işlem görür
- **Pirinç**: Temel gıda ürünlerinden biridir. Baldo ve Osmancık çeşitleri öne çıkar

## Fiyat Belirleme Nasıl Çalışır?

Fiyatlar arz ve talep dengesi içinde, günlük işlem hacmi ve piyasa koşullarına göre belirlenir. 

### Fiyat Etkileyici Faktörler:
- **Mevsimsel Dalgalanmalar**: Hasat dönemlerinde fiyat değişimleri
- **Uluslararası Piyasalar**: Dünya emtia borsaları ile korelasyon
- **Döviz Kurları**: İhracat-ithalat dengesine etki
- **İklim Koşulları**: Rekolte tahminlerine dayalı fiyat hareketleri
- **Stok Seviyeleri**: TMO ve özel sektör stokları

Borsa, şeffaf fiyat oluşumunu sağlar ve manipülasyonu önler. Günlük açılış, kapanış, en yüksek ve en düşük fiyatlar kamuoyu ile paylaşılır.

## Risk Yönetimi Nasıl Yapılır?

### Vadeli İşlemlerle Risk Yönetimi
- **Hedging**: Fiyat riskine karşı korunma stratejileri
- **Forward Kontratlar**: Gelecek teslimat tarihli sözleşmeler
- **Opsiyon Sözleşmeleri**: Alım/satım hakkı veren enstrümanlar

### Portföy Yönetimi
- **Diversifikasyon**: Farklı ürünlere yatırım yaparak riski dağıtma
- **Position Sizing**: Pozisyon büyüklüğünü risk toleransına göre ayarlama
- **Stop-loss Emirleri**: Zarar sınırlama mekanizmaları

### Piyasa Analizi
- **Teknik Analiz**: Grafik ve gösterge analizleri
- **Fundamental Analiz**: Makroekonomik faktör değerlendirmeleri
- **Sezonsal Analiz**: Mevsimsel trend takibi

## MKK Sicil Numarası

MKK (Merkezi Kayıt Kuruluşu) sicil numaranızı öğrenmek için:

1. **Aracı Kurumunuzdan**: Borsaya kayıt yaptıran aracı kurumunuz size sicil numaranızı verebilir
2. **MKK'dan Doğrudan**: MKK müşteri hizmetlerinden bilgi alabilirsiniz
3. **E-MKK Sistemi**: Online sistem üzerinden sorgulama yapabilirsiniz
4. **KEP Adresi**: Kayıtlı Elektronik Posta adresinize gelen bildirimlerde yer alır

Sicil numarası, borsada yapacağınız tüm işlemlerde kullanılan benzersiz kimlik numaranızdır.

## İşlem Saatleri ve Seanslar

### Normal İşlem Saatleri
- **Açılış**: 09:30 (İstanbul saati)
- **Kapanış**: 18:00 (İstanbul saati)
- **Öğle Arası**: 12:30 - 13:30

### Özel Seanslar
- **Pre-market**: 09:00 - 09:30 (Emir girişi)
- **Post-market**: 18:00 - 18:30 (Kapanış sonrası işlemler)

### Tatil Günleri
- Resmi tatiller ve dini bayramlarda borsa kapalıdır
- Hafta sonları işlem yapılmaz
- Yarım gün çalışma günlerinde 14:00'te kapanış

## Üyelik ve Komisyonlar

### Borsa Üyeliği Türleri
- **Tam Üye**: Tüm ürünlerde işlem yapabilir
- **Kısmi Üye**: Belirli ürün gruplarında yetki
- **Özel Üye**: Kurumsal müşterilere hizmet

### Komisyon Yapısı
- **Borsa Komisyonu**: İşlem tutarının ‰1'i
- **Aracılık Komisyonu**: Aracı kurum tarifesine göre değişir
- **KDV**: Komisyonlar üzerinden %18
- **Hurda Fonu**: Tahıl işlemlerinde ek kesinti
"""

        # TÜRİB Detaylı Bilgiler
        turib_info = """# TÜRİB Kurumsal Bilgiler

## Tarihçe

TÜRİB (Türkiye Ürün İhtisas Borsası), 2013 yılında 6362 sayılı Sermaye Piyasası Kanunu çerçevesinde kurulmuştur. Türkiye'nin modern tarımsal emtia borsası olarak, geleneksel hal sistemi ile modern borsa yapısını birleştiren hibrit bir model benimsenmiştir.

### Önemli Kilometre Taşları:
- **2013**: Kuruluş ve ilk düzenlemeler
- **2014**: Elektronik işlem sisteminin devreye alınması
- **2015**: İlk vadeli işlem sözleşmelerinin başlatılması
- **2018**: Depo sistemi entegrasyonu
- **2020**: Online üyelik sisteminin kurulması
- **2022**: Blockchain tabanlı izlenebilirlik projesi

## Misyonumuz

"Türk tarım sektörünün modernleşmesi, şeffaf ve adil fiyat oluşumu sağlanması, çiftçilerin gelirlerinin artırılması ve uluslararası pazarlarda rekabet gücünün artırılması için çalışıyoruz."

### Temel Hedefler:
1. **Çiftçi Gelirlerinin Artırılması**: Doğrudan pazarlama imkanı
2. **Şeffaf Piyasa**: Adil fiyat oluşumu mekanizması
3. **Kalite Standardizasyonu**: TSE normlarına uygun ticaret
4. **Teknolojik Modernizasyon**: Dijital dönüşüm liderliği

## Vizyonumuz

"2030 yılına kadar Avrupa'nın en büyük tarımsal emtia borsası olmak, sürdürülebilir tarım için öncülük etmek ve gıda güvenliği açısından stratejik rol oynamak."

### Vizyon Bileşenleri:
- **Bölgesel Liderlik**: Ortadoğu ve Balkanlar'da hub olma
- **Teknoloji Öncülüğü**: Blockchain ve AI entegrasyonu
- **Sürdürülebilirlik**: Çevre dostu tarım destekleme
- **Küresel Entegrasyon**: Uluslararası borsalarla işbirliği

## Hizmetlerimiz

### Spot Piyasa Hizmetleri
**Anlık alım-satım imkanı** sunan spot piyasamızda:
- Nakit teslimat sistemi
- Aynı gün ödeme garantisi
- Kalite kontrol hizmetleri
- Hızlı işlem kapanışı (T+1 settlement)
- Minimum lot: 25 ton

### Vadeli İşlemler
**Risk yönetimi** odaklı vadeli işlem sistemimiz:
- 1, 3, 6 aylık vadeli sözleşmeler
- Fiziki ve nakit teslimat opsiyonları
- Marginal teminat sistemi
- Günlük mark-to-market hesaplaması
- Leverage imkanı (%10 teminatla işlem)

### Elektronik Lisanslı Usul Satış (ELÜS)
**Standardize ürün satışı** için ELÜS sistemimiz:
- Önceden tanımlanmış kalite kriterleri
- Elektronik müzayede sistemi
- Minimum fiyat garantisi
- Hızlı teslimat (5 iş günü)
- TMO işbirliği ile destekleme

### Depo ve Lojistik
**Güvenli saklama** hizmetlerimiz:
- **Lisanslı Depolar**: TSE belgeli depolama
- **Haşere Kontrolü**: Fumigasyon hizmetleri
- **Nem Kontrolü**: Optimal saklama koşulları
- **Sigorta**: Ürün sigortası dahil
- **Nakliye Organizasyonu**: Türkiye geneli teslimat

### Analiz ve Raporlama
**Piyasa zekası** hizmetlerimiz:
- **Günlük Piyasa Bültenleri**: Fiyat ve hacim analizleri
- **Haftalık Trend Raporları**: Teknik analiz içerikleri
- **Aylık Sektör Analizi**: Makroekonomik değerlendirmeler
- **Mevsimsel Öngörüler**: Hasat dönemi tahminleri
- **Uluslararası Karşılaştırmalar**: Global piyasa analizleri

## İletişim Bilgileri

### Genel Merkez
- **Adres**: Anadolu Bulvarı No: 35, Tandoğan, Ankara
- **Telefon**: +90 312 215 50 00
- **Faks**: +90 312 215 50 01
- **E-posta**: info@turib.gov.tr
- **Web**: www.turib.gov.tr

### Müşteri Hizmetleri
- **Çağrı Merkezi**: 444 8 URB (444 8 872)
- **WhatsApp**: +90 555 123 45 67
- **E-posta**: musteri@turib.gov.tr
- **Çalışma Saatleri**: Hafta içi 08:00 - 18:00

### Teknik Destek
- **7/24 Destek**: +90 312 215 50 99
- **E-posta**: teknik@turib.gov.tr
- **Uzaktan Erişim**: TeamViewer desteği mevcut
"""

        # Kısa piyasa özeti
        market_summary = """# TÜRİB Piyasa Özeti

## Güncel Durum

TÜRİB'de işlem gören başlıca tarımsal ürünler:

### Tahıllar
- **Buğday**: Türkiye'nin en önemli tahıl ürünü
- **Arpa**: Hayvancılık sektörünün ana yem kaynağı  
- **Mısır**: Gıda ve yem sanayinin temel hammaddesi

### Bakliyatlar
- **Nohut**: İhracat potansiyeli yüksek
- **Mercimek**: Protein kaynağı olarak değerli
- **Fasulye**: Yerel tüketim ağırlıklı

### Yağlı Tohumlar
- **Soya**: İthalat bağımlılığı yüksek
- **Ayçiçeği**: Yerli üretim destekleniyor

## Fiyat Etkileyicileri

Tarımsal ürün fiyatlarını etkileyen temel faktörler:

1. **İklim koşulları ve hasat durumu**
2. **Uluslararası piyasa fiyatları**
3. **Döviz kurları (USD/TRY)**
4. **Devlet destekleme politikaları**
5. **İthalat-ihracat düzenlemeleri**

## Risk Yönetimi

Çiftçiler ve tüccarlar için:
- Vadeli işlemler ile fiyat riski korunması
- Portföy çeşitlendirmesi
- Piyasa analizi ve trend takibi
- Depolama ve zamanlama stratejileri
"""

        # Dosyaları oluştur
        files_to_create = [
            ("faq.md", faq_content),
            ("turib_info.md", turib_info),
            ("market_summary.md", market_summary)
        ]

        for filename, content in files_to_create:
            try:
                with open(self.kb_path / filename, "w", encoding="utf-8") as f:
                    f.write(content)
                print(f"   ✅ {filename} oluşturuldu")
            except Exception as e:
                print(f"   ❌ {filename} oluşturulamadı: {e}")

        print(f"✅ Bilgi bankası oluşturuldu: {self.kb_path}")


# Test fonksiyonu
async def test_rag_system():
    """RAG sistemini test et"""
    # Path düzeltmesi - api klasöründen bir üst klasöre çık
    current_dir = Path(__file__).parent
    project_root = current_dir.parent
    knowledge_base_path = project_root / "knowledge_base"
    vector_store_path = current_dir / "chroma_db"

    print(f"📁 Current dir: {current_dir}")
    print(f"📁 Project root: {project_root}")
    print(f"📁 Knowledge base path: {knowledge_base_path}")
    print(f"📁 Knowledge base exists: {knowledge_base_path.exists()}")

    # RAG servisini başlat
    rag_service = TuribRAGService(
        knowledge_base_path,
        str(vector_store_path),
        embedding_model='sentence-transformers/all-MiniLM-L6-v2'
    )

    if not rag_service.is_available:
        print("❌ RAG sistemi kullanılamıyor")
        return

    # Sistemi başlat
    success = await rag_service.initialize(force_reload=True)
    if not success:
        print("❌ RAG sistemi başlatılamadı")
        return

    # Test sorguları
    test_queries = [
        "TÜRİB nedir?",
        "ELÜS piyasasında işlem saatleri",
        "Buğday fiyatları nasıl belirleniyor?",
        "Risk yönetimi nasıl yapılır?",
        "MKK sicil numarası nasıl öğrenilir?",
        "Vadeli işlemler nasıl çalışır?"
    ]

    print("\n" + "=" * 60)
    print("🧪 RAG SİSTEMİ TEST SONUÇLARI")
    print("=" * 60)

    for i, query in enumerate(test_queries, 1):
        print(f"\n#{i}. TEST: {query}")
        print("-" * 50)

        # Arama yap
        results = rag_service.search_knowledge(query, top_k=3)

        if results:
            print(f"✅ {len(results)} sonuç bulundu")
            for j, result in enumerate(results, 1):
                print(f"   {j}. {result['source']} (benzerlik: {result['similarity_score']:.3f})")
                print(f"      {result['content'][:100]}...")
        else:
            print("❌ Sonuç bulunamadı")

        # Context oluştur
        context = rag_service.create_context_for_ai(query, max_context_length=1000)
        if context:
            print(f"📝 Context oluşturuldu ({len(context)} karakter)")

    # İstatistikleri göster
    print("\n" + "=" * 60)
    print("📊 RAG SİSTEMİ İSTATİSTİKLERİ")
    print("=" * 60)
    stats = rag_service.get_knowledge_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")


if __name__ == "__main__":
    # Test çalıştır
    asyncio.run(test_rag_system())