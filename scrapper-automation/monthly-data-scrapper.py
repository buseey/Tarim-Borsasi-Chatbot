import time
from pathlib import Path
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

def turib_scraper(download_path=None):
    if download_path is None:
        current_dir = Path(__file__).parent
        download_path = current_dir / "data" / "monthly-data"
    else:
        download_path = Path(download_path)
    
    download_path.mkdir(parents=True, exist_ok=True)
    print(f"İndirme klasörü: {download_path.absolute()}")
    
    options = Options()
    prefs = {
        "download.default_directory": str(download_path.absolute()),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True
    }
    options.add_experimental_option("prefs", prefs)
    
    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 20)
    
    all_months = {
        1: "ocak",
        2: "şubat", 
        3: "mart", 
        4: "nisan", 
        5: "mayıs", 
        6: "haziran", 
        7: "temmuz",
        8: "ağustos",
        9: "eylül",
        10: "ekim",
        11: "kasım",
        12: "aralık"
    }
    
    from datetime import datetime
    current_date = datetime.now()
    current_year = current_date.year
    current_month = current_date.month
    
    if current_year == 2025:
        months_to_scrape = {k: v for k, v in all_months.items() if k < current_month}
    else:
        months_to_scrape = all_months.copy()
    
    if not months_to_scrape:
        print("Henüz çekilecek veri bulunmamaktadır (Ocak 2025).")
        driver.quit()
        return
    
    months = months_to_scrape
    
    successful_downloads = []
    failed_downloads = []
    
    try:
        for month_num, month_name in months.items():
            try:
                print(f"\n{month_name.capitalize()} 2025 verisi işleniyor...")
                
                driver.get("https://www.turib.com.tr/aylik-bulten/")
                time.sleep(3)
                
                month_select = wait.until(EC.element_to_be_clickable((By.ID, "getbulletinmonthly_month")))
                Select(month_select).select_by_value(str(month_num))
                time.sleep(1)
                
                year_select = wait.until(EC.element_to_be_clickable((By.ID, "getbulletinmonthly_year")))
                Select(year_select).select_by_value("2025")
                time.sleep(1)
                
                submit_button = wait.until(EC.element_to_be_clickable((By.XPATH, "//input[@value='Listele']")))
                submit_button.click()
                time.sleep(3)
                
                export_button = wait.until(EC.element_to_be_clickable((By.CLASS_NAME, "export")))
                export_button.click()
                
                print(f"   İndiriliyor... (3 saniye bekleniyor)")
                time.sleep(3)
                
                successful_downloads.append(month_name)
                print(f"   ✓ {month_name.capitalize()} başarıyla indirildi")
                
            except Exception as e:
                failed_downloads.append(month_name)
                print(f"   ✗ {month_name.capitalize()} indirilemedi: {str(e)}")
                continue
    
    except Exception as e:
        print(f"\nKritik hata: {e}")
    
    finally:
        driver.quit()
        
        print("\n" + "="*50)
        print("İNDİRME RAPORU")
        print("="*50)
        print(f"Yıl: 2025")
        print(f"Veri çekilen aylar: Ocak - {list(months.values())[-1].capitalize() if months else 'Yok'}")
        print(f"Toplam ay sayısı: {len(months)}")
        print(f"Başarılı: {len(successful_downloads)} - {', '.join(successful_downloads) if successful_downloads else 'Yok'}")
        print(f"Başarısız: {len(failed_downloads)} - {', '.join(failed_downloads) if failed_downloads else 'Yok'}")
        print(f"\nDosyalar şu klasöre kaydedildi:\n{download_path.absolute()}")
        print("="*50)

def main():
    print("TÜRİB Aylık Bülten İndirici")
    print("="*30)
    
    turib_scraper()

if __name__ == "__main__":
    main()