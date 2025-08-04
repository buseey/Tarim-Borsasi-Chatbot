#!/usr/bin/env python3
"""
Environment checker for Tarim Borsasi Chatbot API
"""

import sys
import os
from pathlib import Path

def check_python_version():
    """Check if Python version is compatible"""
    version = sys.version_info
    print(f"Python Version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print("❌ Python 3.10 veya üzeri gerekli!")
        return False
    
    print("✅ Python versiyonu uygun")
    return True

def check_virtual_env():
    """Check if running in virtual environment"""
    if hasattr(sys, 'real_prefix') or (hasattr(sys, 'base_prefix') and sys.base_prefix != sys.prefix):
        print("✅ Virtual environment aktif")
        return True
    else:
        print("⚠️  Virtual environment aktif değil!")
        print("   Aktifleştirmek için: source venv/bin/activate")
        return False

def check_dependencies():
    """Check if required packages are installed"""
    required_packages = [
        'fastapi',
        'uvicorn',
        'requests',
        'pandas',
        'feedparser',
        'python-dotenv'
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package} yüklü")
        except ImportError:
            print(f"❌ {package} eksik")
            missing.append(package)
    
    if missing:
        print(f"\n❌ Eksik paketler: {', '.join(missing)}")
        print("   Yüklemek için: pip install -r requirements.txt")
        return False
    
    return True

def check_env_file():
    """Check if .env file exists and has required keys"""
    env_path = Path(__file__).parent.parent / "root" / ".env"
    
    if not env_path.exists():
        print(f"❌ .env dosyası bulunamadı: {env_path}")
        return False
    
    print(f"✅ .env dosyası mevcut: {env_path}")
    
    # Check for required keys
    from dotenv import dotenv_values
    env_vars = dotenv_values(env_path)
    
    required_keys = ['OPENROUTER_API_KEY', 'OPENWEATHER_API_KEY', 'BRAVE_API_KEY']
    missing_keys = []
    
    for key in required_keys:
        if key in env_vars and env_vars[key]:
            print(f"✅ {key} tanımlı")
        else:
            print(f"❌ {key} eksik")
            missing_keys.append(key)
    
    return len(missing_keys) == 0

def check_data_directory():
    """Check if data directory exists"""
    data_path = Path(__file__).parent.parent / "scrapper-automation" / "data" / "normalized_data"
    
    if data_path.exists():
        csv_files = list(data_path.glob("*.csv"))
        print(f"✅ Veri klasörü mevcut: {len(csv_files)} CSV dosyası")
        return True
    else:
        print(f"❌ Veri klasörü bulunamadı: {data_path}")
        return False

def main():
    print("🌾 TÜRİB Tarımsal Borsa Danışmanı - Ortam Kontrolü")
    print("=" * 50)
    
    checks = [
        ("Python Versiyonu", check_python_version),
        ("Virtual Environment", check_virtual_env),
        ("Bağımlılıklar", check_dependencies),
        ("Environment Variables", check_env_file),
        ("Veri Klasörü", check_data_directory)
    ]
    
    all_passed = True
    
    for name, check_func in checks:
        print(f"\n📋 {name} Kontrolü:")
        try:
            if not check_func():
                all_passed = False
        except Exception as e:
            print(f"❌ Hata: {e}")
            all_passed = False
    
    print("\n" + "=" * 50)
    if all_passed:
        print("✅ Tüm kontroller başarılı! API'yi başlatabilirsiniz.")
        print("   Başlatmak için: python main.py")
    else:
        print("❌ Bazı kontroller başarısız. Yukarıdaki hataları düzeltin.")
        print("   Kurulum için: ./setup.sh")

if __name__ == "__main__":
    main()