import pandas as pd
import os
import shutil
import time
import schedule
import threading
from datetime import datetime
from database_manager import DatabaseManager
from config import SCRAPER_CONFIG


class CompleteAutomation:

    def __init__(self):
        self.db_manager = DatabaseManager()

        # Klasör yolları
        self.normalized_folder = os.path.join('..', 'data', 'normalized_data')  # normalized_data
        self.processed_csv_folder = os.path.join(self.normalized_folder, "processed_csv")

        self._setup_folders()
        self.log_file = f"complete_automation_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        self.is_running = False

        self.log("🚀 Complete Automation sistemi başlatıldı")

    def _setup_folders(self):

        if not os.path.exists(self.processed_csv_folder):
            os.makedirs(self.processed_csv_folder)
            self.log(f"📁 '{self.processed_csv_folder}' klasörü oluşturuldu")

    def log(self, message):

        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_message = f"[{timestamp}] {message}"
        print(log_message)

        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(log_message + '\n')
        except:
            pass

    def find_new_csv_files(self):
        """
        Henüz işlenmemiş CSV dosya çiftlerini bul

        Returns:
            list: [(enstrumanlar_file, islem_verileri_file, base_name), ...]
        """
        if not os.path.exists(self.normalized_folder):
            self.log(f"❌ '{self.normalized_folder}' klasörü bulunamadı")
            return []


        all_files = os.listdir(self.normalized_folder)
        csv_files = [f for f in all_files if f.endswith('.csv')]


        enstruman_files = [f for f in csv_files if f.endswith('_enstrumanlar.csv')]

        pairs = []
        for enstruman_file in enstruman_files:

            base_name = enstruman_file.replace('_enstrumanlar.csv', '')
            islem_file = f"{base_name}_islem_verileri.csv"


            if islem_file in csv_files:
                pairs.append((enstruman_file, islem_file, base_name))
            else:
                self.log(f"⚠️ Eşleşmeyen dosya: {enstruman_file}")

        return pairs

    def process_csv_pair(self, enstrumanlar_file, islem_verileri_file, base_name):

        try:
            enstrumanlar_path = os.path.join(self.normalized_folder, enstrumanlar_file)
            islem_verileri_path = os.path.join(self.normalized_folder, islem_verileri_file)

            # Dosyaların varlığını kontrol et
            if not os.path.exists(enstrumanlar_path) or not os.path.exists(islem_verileri_path):
                self.log(f"❌ Dosyalar bulunamadı: {base_name}")
                return False

            # CSV dosyalarını oku
            df_enstrumanlar = pd.read_csv(enstrumanlar_path, encoding='utf-8')
            df_islem_verileri = pd.read_csv(islem_verileri_path, encoding='utf-8')

            self.log(f"📄 Okundu: {base_name} - {len(df_enstrumanlar)} enstrüman, {len(df_islem_verileri)} işlem")

            # Veritabanına ekle
            enstruman_count = self.db_manager.insert_enstrumanlar(df_enstrumanlar, base_name)
            islem_count = self.db_manager.insert_islem_verileri(df_islem_verileri, base_name)

            self.log(f"✅ DB'ye eklendi: {enstruman_count} enstrüman, {islem_count} işlem")

            # İşlenmiş dosyaları taşı
            shutil.move(enstrumanlar_path, os.path.join(self.processed_csv_folder, enstrumanlar_file))
            shutil.move(islem_verileri_path, os.path.join(self.processed_csv_folder, islem_verileri_file))

            self.log(f"📦 CSV dosyaları processed klasörüne taşındı")

            return True

        except Exception as e:
            self.log(f"❌ İşlem hatası: {e}")
            return False

    def run_single_check(self):


        self.log("🔍 Yeni CSV dosyaları aranıyor...")


        csv_pairs = self.find_new_csv_files()

        if not csv_pairs:
            self.log("📄 İşlenecek yeni CSV dosyası bulunamadı")
            return

        self.log(f"📊 {len(csv_pairs)} yeni dosya çifti bulundu")

        # İstatistikler
        successful_pairs = 0
        failed_pairs = 0


        for enstrumanlar_file, islem_verileri_file, base_name in csv_pairs:
            self.log(f"\n🔄 İşleniyor: {base_name}")

            success = self.process_csv_pair(enstrumanlar_file, islem_verileri_file, base_name)

            if success:
                successful_pairs += 1
            else:
                failed_pairs += 1


        self.log(f"\n📊 İşlem Sonucu:")
        self.log(f"✅ Başarılı: {successful_pairs} dosya çifti")
        self.log(f"❌ Başarısız: {failed_pairs} dosya çifti")


        try:
            stats = self.db_manager.get_processing_stats()
            self.log(f"\n📈 Güncel Database Durumu:")
            self.log(f"🔸 Toplam Enstrüman: {stats.get('toplam_enstruman', 0)}")
            self.log(f"🔸 Toplam İşlem: {stats.get('toplam_islem', 0)}")
            self.log(f"🔸 Başarılı Dosya: {stats.get('basarili_dosya', 0)}")
        except Exception as e:
            self.log(f"⚠️ İstatistik alma hatası: {e}")

    # ==================== ZAMANLAYICI FONKSİYONLARI ====================

    def schedule_monthly_automation(self):
        """Aylık otomatik çalıştırma"""

        # Her 30 günde bir saat 09:00'da çalıştır (aylık benzeri)
        schedule.every(30).days.at("09:00").do(self.run_single_check)

        # Güvenlik için her 15 günde bir de çalıştır
        schedule.every(15).days.at("09:00").do(self.run_single_check)

        self.log("📅 Aylık zamanlayıcı kuruldu: Her 30 günde bir ve 15 günde bir saat 09:00")

        self._run_scheduler()

    def schedule_daily_check(self):
        """Günlük dosya kontrolü"""

        # Her gün saat 10:00 ve 15:00'da kontrol et
        schedule.every().day.at("10:00").do(self.run_single_check)
        schedule.every().day.at("15:00").do(self.run_single_check)

        self.log("📅 Günlük kontrol kuruldu: 10:00 ve 15:00")

        self._run_scheduler()

    def schedule_frequent_monitoring(self):
        """Sık aralıklarla izleme"""

        # Her 2 saatte bir kontrol et
        schedule.every(2).hours.do(self.run_single_check)

        self.log("📅 2 saatlik izleme kuruldu")

        self._run_scheduler()

    def schedule_custom_timing(self):
        """Özel zamanlama - Aylık + Günlük"""

        # Aylık tam otomasyon
        schedule.every().month.at("09:00").do(self.run_single_check)

        # Günlük kontroller
        schedule.every().day.at("08:00").do(self.run_single_check)
        schedule.every().day.at("12:00").do(self.run_single_check)
        schedule.every().day.at("17:00").do(self.run_single_check)

        self.log("📅 Özel zamanlama kuruldu: Aylık + Günlük kontroller")

        self._run_scheduler()

    def _run_scheduler(self):
        """Zamanlayıcıyı çalıştır"""
        self.is_running = True
        self.log("⏰ Zamanlayıcı başlatıldı - Ctrl+C ile durdurun")

        try:
            while self.is_running:
                schedule.run_pending()
                time.sleep(60)  # Her dakika kontrol et

        except KeyboardInterrupt:
            self.log("⏹️ Zamanlayıcı kullanıcı tarafından durduruldu")
            self.is_running = False

        except Exception as e:
            self.log(f"❌ Zamanlayıcı hatası: {e}")

        finally:
            self.close()

    def run_background_service(self):
        """Arka plan servisi olarak çalıştır"""

        def background_task():
            # Hem aylık hem günlük kontrol
            schedule.every().month.at("09:00").do(self.run_single_check)
            schedule.every().day.at("10:00").do(self.run_single_check)
            schedule.every().day.at("15:00").do(self.run_single_check)

            self.log("🔄 Arka plan servisi başlatıldı")

            while True:
                schedule.run_pending()
                time.sleep(60)

        # Background thread olarak çalıştır
        thread = threading.Thread(target=background_task, daemon=True)
        thread.start()

        self.log("✅ Arka plan servisi aktif")
        return thread

    def close(self):
        """Sistem kapatma"""
        try:
            self.db_manager.close_connection()
            self.log("🔒 Database bağlantısı kapatıldı")
            self.log(f"📄 Log dosyası: {self.log_file}")
        except:
            pass


# ==================== ANA KULLANIM FONKSİYONLARI ====================

def run_once():
    """Tek seferlik manuel çalıştırma"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        automation.run_single_check()
    finally:
        automation.close()


def run_monthly():
    """Aylık otomatik mod"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        automation.schedule_monthly_automation()
    finally:
        automation.close()


def run_daily():
    """Günlük kontrol modu"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        automation.schedule_daily_check()
    finally:
        automation.close()


def run_frequent():
    """Sık izleme modu"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        automation.schedule_frequent_monitoring()
    finally:
        automation.close()


def run_custom():
    """Özel zamanlama modu"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        automation.schedule_custom_timing()
    finally:
        automation.close()


def run_background():
    """Arka plan servisi modu"""
    automation = CompleteAutomation()
    try:
        automation.db_manager.create_tables()
        thread = automation.run_background_service()

        # Ana program burada başka işler yapabilir
        while True:
            time.sleep(10)

    except KeyboardInterrupt:
        automation.log(" Program sonlandırıldı")
    finally:
        automation.close()


# ==================== ANA PROGRAM ====================

if __name__ == "__main__":
    import sys

    print(" Complete Database Automation System")
    print("=" * 50)
    print("1.  Tek seferlik çalıştır (Manuel)")
    print("2.  Aylık otomasyon")
    print("3.  Günlük kontrol")
    print("4.  2 saatlik izleme")
    print("5.  Özel zamanlama (Aylık + Günlük)")
    print("6.  Arka plan servisi")
    print("=" * 50)

    if len(sys.argv) > 1:
        mode = sys.argv[1]
    else:
        mode = input("Mod seçin (1-6): ")

    if mode == "1":
        print("🔧 Manuel mod başlatılıyor...")
        run_once()

    elif mode == "2":
        print(" Aylık otomasyon modu başlatılıyor...")
        run_monthly()

    elif mode == "3":
        print(" Günlük kontrol modu başlatılıyor...")
        run_daily()

    elif mode == "4":
        print(" 2 saatlik izleme modu başlatılıyor...")
        run_frequent()

    elif mode == "5":
        print(" Özel zamanlama modu başlatılıyor...")
        run_custom()

    elif mode == "6":
        print(" Arka plan servisi başlatılıyor...")
        run_background()

    else:
        print(" Geçersiz seçim! (1-6 arası bir sayı girin)")