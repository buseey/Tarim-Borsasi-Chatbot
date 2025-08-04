import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from root/.env
env_path = Path(__file__).parent.parent.parent / "root" / ".env"
if env_path.exists():
    load_dotenv(env_path)

DATABASE_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'database': os.getenv('DB_NAME', 'dbchatbot'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', 'database-password')
}


SCRAPER_CONFIG = {
    'data_folder': 'monthly-data',
    'output_folder': 'normalized_data',
    'processed_folder': 'processed'
}


SETTINGS = {
    'batch_size': 1000,
    'log_level': 'INFO',
    'backup_enabled': True
}