import pandas as pd
import psycopg2
from sqlalchemy import create_engine, text
from datetime import datetime
import os
from .config import DATABASE_CONFIG


class DatabaseManager:


    def __init__(self):
        self.engine = None
        self.connection_string = self._build_connection_string()
        self._connect()

    def _build_connection_string(self):

        config = DATABASE_CONFIG
        return f"postgresql://{config['user']}:{config['password']}@{config['host']}:{config['port']}/{config['database']}"

    def _connect(self):
        try:
            self.engine = create_engine(self.connection_string)
            print("PostgreSQL veritabanına başarıyla bağlanıldı.")
        except Exception as e:
            print(f"Veritabanı bağlantı hatası: {e}")
            raise

    def create_tables(self):
        create_tables_sql = """
        -- Enstrümanlar tablosu
        CREATE TABLE IF NOT EXISTS enstrumanlar (
            enstruman_id SERIAL PRIMARY KEY,
            enstruman_sinifi VARCHAR(100),
            isin_kodu VARCHAR(50),
            islem_kodu VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(enstruman_sinifi, isin_kodu, islem_kodu)
        );

        -- İşlem verileri tablosu - CSV sütunlarınıza göre düzeltildi
        CREATE TABLE IF NOT EXISTS islem_verileri (
            id SERIAL PRIMARY KEY,
            enstruman_id INTEGER REFERENCES enstrumanlar(enstruman_id),
            islem_kodu VARCHAR(100),
            tarih DATE,
            dusuk_fiyat DECIMAL(15,4),          -- En Düşük Fiyat
            yuksek_fiyat DECIMAL(15,4),         -- En Yüksek Fiyat  
            kapanis_fiyati DECIMAL(15,4),       -- Ağırlıklı Ortalama Fiyat
            islem_adedi INTEGER DEFAULT 0,      -- İşlem Adedi
            islem_miktari DECIMAL(20,4) DEFAULT 0,  -- İşlem Miktarı [KG]
            islem_hacmi DECIMAL(20,4) DEFAULT 0,    -- İşlem Hacmi [TL]
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        -- Veri işleme logları tablosu
        CREATE TABLE IF NOT EXISTS data_logs (
            id SERIAL PRIMARY KEY,
            file_name VARCHAR(255),
            file_path VARCHAR(500),
            processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status VARCHAR(50),
            record_count INTEGER,
            error_message TEXT
        );

        -- İndeksler
        CREATE INDEX IF NOT EXISTS idx_islem_verileri_tarih ON islem_verileri(tarih);
        CREATE INDEX IF NOT EXISTS idx_islem_verileri_enstruman ON islem_verileri(enstruman_id);
        CREATE INDEX IF NOT EXISTS idx_enstrumanlar_isin ON enstrumanlar(isin_kodu);
        """

        try:
            with self.engine.connect() as conn:
                conn.execute(text(create_tables_sql))
                conn.commit()
            print("Veritabanı tabloları başarıyla oluşturuldu.")
        except Exception as e:
            print(f"Tablo oluşturma hatası: {e}")
            raise

    def insert_enstrumanlar(self, df_enstrumanlar, file_name):

        inserted_count = 0


        df_enstrumanlar.rename(columns={
            'Enstrüman Sınıfı': 'enstruman_sinifi',
            'ISIN Kodu': 'isin_kodu',
            'İşlem Kodu': 'islem_kodu'
        }, inplace=True)


        df_clean = df_enstrumanlar[['enstruman_sinifi', 'isin_kodu', 'islem_kodu']].drop_duplicates()


        sql_query = text("""
               INSERT INTO enstrumanlar (enstruman_sinifi, isin_kodu, islem_kodu)
               VALUES (:enstruman_sinifi, :isin_kodu, :islem_kodu)
               ON CONFLICT (enstruman_sinifi, isin_kodu, islem_kodu) DO NOTHING;
           """)

        try:
            with self.engine.connect() as conn:
                for index, row in df_clean.iterrows():
                    result = conn.execute(sql_query, row.to_dict())
                    if result.rowcount > 0:
                        inserted_count += 1
                conn.commit()

            print(f"{inserted_count} yeni enstrüman kaydı veritabanına eklendi.")
            self._log_operation(file_name, 'enstrumanlar', inserted_count, 'SUCCESS')

            return inserted_count

        except Exception as e:
            print(f"Enstrüman ekleme hatası: {e}")
            self._log_operation(file_name, 'enstrumanlar', 0, 'ERROR', str(e))
            raise

    def insert_islem_verileri(self, df_islem_verileri, file_name):
        try:
            enstruman_mapping = self._get_enstruman_mapping()
            print(f"📊 Enstrüman mapping sayısı: {len(enstruman_mapping)}")

            df_clean = df_islem_verileri.copy()


            required_columns = {
                'Tarih': 'tarih',
                'En Yüksek Fiyat': 'yuksek_fiyat',
                'En Düşük Fiyat': 'dusuk_fiyat',
                'Ağırlıklı Ortalama Fiyat': 'kapanis_fiyati',
                'İşlem Adedi': 'islem_adedi',
                'İşlem Miktarı [KG]': 'islem_miktari',
                'İşlem Hacmi [TL]': 'islem_hacmi',
                'İşlem Kodu': 'islem_kodu'  # Bu da dahil edildi
            }


            available_columns = {}
            for old_name, new_name in required_columns.items():
                if old_name in df_clean.columns:
                    available_columns[old_name] = new_name
                else:
                    print(f"⚠️ Sütun bulunamadı: '{old_name}'")

            print(f"✅ Bulunan sütunlar: {list(available_columns.keys())}")


            df_clean = df_clean[list(available_columns.keys())].rename(columns=available_columns)


            if 'islem_kodu' in df_clean.columns:
                df_clean['enstruman_id'] = df_clean['islem_kodu'].map(enstruman_mapping)


                null_count = df_clean['enstruman_id'].isnull().sum()
                total_count = len(df_clean)

                print(f"📊 Toplam kayıt: {total_count}")
                print(f"❌ Eşleşmeyen: {null_count}")
                print(f"✅ Eşleşen: {total_count - null_count}")

                if null_count > 0:
                    print(f"⚠️ Eşleşmeyen işlem kodları (ilk 5):")
                    unmatched = df_clean[df_clean['enstruman_id'].isnull()]['islem_kodu'].unique()[:5]
                    for code in unmatched:
                        print(f"   - {code}")


            if 'tarih' in df_clean.columns:
                df_clean['tarih'] = pd.to_datetime(df_clean['tarih'], errors='coerce').dt.date


            numeric_columns = ['yuksek_fiyat', 'dusuk_fiyat', 'kapanis_fiyati',
                               'islem_adedi', 'islem_miktari', 'islem_hacmi']

            for col in numeric_columns:
                if col in df_clean.columns:
                    if df_clean[col].dtype == 'object':
                        df_clean[col] = df_clean[col].astype(str).str.replace(',', '.').str.replace(' ',
                                                                                                    '').str.replace('.',
                                                                                                                    '',
                                                                                                                    regex=False)
                    df_clean[col] = pd.to_numeric(df_clean[col], errors='coerce')


            df_clean = df_clean.dropna(subset=['tarih', 'islem_kodu'])

            print(f"📊 İşlenecek kayıt sayısı: {len(df_clean)}")
            print(f"📋 Sütunlar: {list(df_clean.columns)}")

            # Veritabanına ekle
            df_clean.to_sql('islem_verileri', self.engine, if_exists='append',
                            index=False, method='multi')

            inserted_count = len(df_clean)
            print(f"✅ {inserted_count} işlem verisi kaydı veritabanına eklendi.")

            self._log_operation(file_name, 'islem_verileri', inserted_count, 'SUCCESS')
            return inserted_count

        except Exception as e:
            print(f"❌ İşlem verisi ekleme hatası: {e}")
            self._log_operation(file_name, 'islem_verileri', 0, 'ERROR', str(e))
            raise
    def _get_enstruman_mapping(self):
        try:
            query = "SELECT enstruman_id, islem_kodu FROM enstrumanlar"
            df = pd.read_sql(query, self.engine)
            return dict(zip(df['islem_kodu'], df['enstruman_id']))
        except Exception as e:
            print(f"Enstrüman mapping hatası: {e}")
            return {}

    def _log_operation(self, file_name, table_name, record_count, status, error_message=None):
        try:
            log_data = {
                'file_name': file_name,
                'file_path': f"processed/{file_name}",
                'status': status,
                'record_count': record_count,
                'error_message': error_message
            }

            df_log = pd.DataFrame([log_data])
            df_log.to_sql('data_logs', self.engine, if_exists='append', index=False)

        except Exception as e:
            print(f"Log kaydetme hatası: {e}")

    def get_processing_stats(self):
        try:
            queries = {
                'toplam_enstruman': "SELECT COUNT(*) as count FROM enstrumanlar",
                'toplam_islem': "SELECT COUNT(*) as count FROM islem_verileri",
                'son_islem_tarihi': "SELECT MAX(created_at) as last_date FROM islem_verileri",
                'basarili_dosya': "SELECT COUNT(*) as count FROM data_logs WHERE status = 'SUCCESS'",
                'hatali_dosya': "SELECT COUNT(*) as count FROM data_logs WHERE status = 'ERROR'"
            }

            stats = {}
            for key, query in queries.items():
                df = pd.read_sql(query, self.engine)
                stats[key] = df.iloc[0, 0]

            return stats

        except Exception as e:
            print(f"İstatistik alma hatası: {e}")
            return {}

    def close_connection(self):
        if self.engine:
            self.engine.dispose()
            print("Veritabanı bağlantısı kapatıldı.")