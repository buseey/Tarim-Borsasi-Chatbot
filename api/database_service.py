#!/usr/bin/env python3
"""
Database service for TÜRİB API
Provides database integration with optional fallback to CSV
"""

import pandas as pd
from typing import Dict, List, Optional, Union
from datetime import datetime, date
from sqlalchemy import create_engine, text
from sqlalchemy.pool import QueuePool
import os
import logging
from pathlib import Path

# Import existing database manager
try:
    from database_manager.database_manager import DatabaseManager
    from database_manager.config import DATABASE_CONFIG
    DB_AVAILABLE = True
except ImportError:
    DB_AVAILABLE = False
    print("⚠️ Database manager not available, will use CSV fallback")

logger = logging.getLogger(__name__)


class TuribDatabaseService:
    """
    Enhanced TÜRİB data service with database support and CSV fallback
    """
    
    def __init__(self, use_database: bool = True, csv_fallback: bool = True):
        self.use_database = use_database and DB_AVAILABLE
        self.csv_fallback = csv_fallback
        self.engine = None
        self.db_manager = None
        self.csv_data = {}
        self.is_connected = False
        
        # Data paths
        self.data_path = Path(__file__).parent.parent / "scrapper-automation" / "data" / "normalized_data"
        
        # Try database connection first
        if self.use_database:
            self._init_database()
        
        # Load CSV as fallback if needed
        if not self.is_connected and self.csv_fallback:
            self._load_csv_data()
    
    def _init_database(self):
        """Initialize database connection"""
        try:
            # Create database engine with connection pooling
            connection_string = (
                f"postgresql://{DATABASE_CONFIG['user']}:{DATABASE_CONFIG['password']}"
                f"@{DATABASE_CONFIG['host']}:{DATABASE_CONFIG['port']}/{DATABASE_CONFIG['database']}"
            )
            
            self.engine = create_engine(
                connection_string,
                poolclass=QueuePool,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True  # Test connections before using
            )
            
            # Test connection
            with self.engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                if result.fetchone():
                    self.is_connected = True
                    logger.info("✅ Database connection established")
                    
            # Initialize database manager for complex operations
            if DB_AVAILABLE:
                self.db_manager = DatabaseManager()
                
        except Exception as e:
            logger.error(f"❌ Database connection failed: {e}")
            self.is_connected = False
    
    def _load_csv_data(self):
        """Load CSV data as fallback"""
        try:
            if not self.data_path.exists():
                logger.error(f"❌ Data path not found: {self.data_path}")
                return
            
            csv_files = list(self.data_path.glob("*.csv"))
            logger.info(f"📁 Loading {len(csv_files)} CSV files as fallback")
            
            for file_path in csv_files:
                try:
                    df = pd.read_csv(file_path, encoding='utf-8')
                    self.csv_data[file_path.name] = df
                except Exception as e:
                    logger.error(f"❌ Error loading {file_path.name}: {e}")
            
            logger.info(f"✅ Loaded {len(self.csv_data)} CSV files")
            
        except Exception as e:
            logger.error(f"❌ CSV loading error: {e}")
    
    def search_commodity(self, commodity_name: str) -> Dict:
        """
        Search for commodity data
        Uses database if available, falls back to CSV
        """
        results = {}
        search_term = commodity_name.upper()
        
        if self.is_connected:
            # Database search
            try:
                # Search in enstrumanlar table
                query = text("""
                    SELECT DISTINCT e.*, iv.tarih, iv.kapanis_fiyati, iv.islem_hacmi
                    FROM enstrumanlar e
                    LEFT JOIN islem_verileri iv ON e.enstruman_id = iv.enstruman_id
                    WHERE UPPER(e.enstruman_sinifi) LIKE :search_term
                    ORDER BY iv.tarih DESC
                    LIMIT 100
                """)
                
                with self.engine.connect() as conn:
                    result = conn.execute(query, {"search_term": f"%{search_term}%"})
                    rows = result.fetchall()
                    
                    if rows:
                        # Convert to DataFrame for consistency
                        df = pd.DataFrame(rows)
                        results["database"] = {
                            "source": "PostgreSQL",
                            "total_matches": len(df),
                            "data": df.to_dict('records')[:10]  # First 10 records
                        }
                        
            except Exception as e:
                logger.error(f"❌ Database search error: {e}")
                # Fall through to CSV search
        
        # CSV fallback or additional search
        if not results and self.csv_data:
            for filename, df in self.csv_data.items():
                possible_columns = ['Enstrüman Sınıfı', 'enstruman_sinifi', 'commodity', 'product']
                
                for col in possible_columns:
                    if col in df.columns:
                        try:
                            matches = df[df[col].astype(str).str.contains(search_term, na=False, case=False)]
                            if not matches.empty:
                                results[filename] = {
                                    "source": "CSV",
                                    "file": filename,
                                    "total_matches": len(matches),
                                    "data": matches.head(10).to_dict('records')
                                }
                            break
                        except Exception as e:
                            logger.error(f"CSV search error in {filename}: {e}")
        
        return results
    
    def get_latest_prices(self, commodity: str, limit: int = 30) -> pd.DataFrame:
        """Get latest price data for a commodity"""
        if self.is_connected:
            try:
                query = text("""
                    SELECT e.enstruman_sinifi, e.islem_kodu, iv.*
                    FROM enstrumanlar e
                    JOIN islem_verileri iv ON e.enstruman_id = iv.enstruman_id
                    WHERE UPPER(e.enstruman_sinifi) LIKE :commodity
                    ORDER BY iv.tarih DESC
                    LIMIT :limit
                """)
                
                with self.engine.connect() as conn:
                    result = pd.read_sql(query, conn, params={
                        "commodity": f"%{commodity.upper()}%",
                        "limit": limit
                    })
                    return result
                    
            except Exception as e:
                logger.error(f"❌ Database price query error: {e}")
        
        # CSV fallback
        return self._get_prices_from_csv(commodity, limit)
    
    def _get_prices_from_csv(self, commodity: str, limit: int) -> pd.DataFrame:
        """Get prices from CSV data"""
        all_prices = []
        
        for filename, df in self.csv_data.items():
            if 'islem_verileri' in filename:
                # Filter by commodity if column exists
                if 'İşlem Kodu' in df.columns:
                    filtered = df[df['İşlem Kodu'].str.contains(commodity.upper(), na=False)]
                    if not filtered.empty:
                        all_prices.append(filtered)
        
        if all_prices:
            combined = pd.concat(all_prices, ignore_index=True)
            # Sort by date if available
            if 'Tarih' in combined.columns:
                combined['Tarih'] = pd.to_datetime(combined['Tarih'], errors='coerce')
                combined = combined.sort_values('Tarih', ascending=False)
            
            return combined.head(limit)
        
        return pd.DataFrame()
    
    def get_price_statistics(self, commodity: str, days: int = 30) -> Dict:
        """Get price statistics for a commodity"""
        prices = self.get_latest_prices(commodity, limit=days)
        
        if prices.empty:
            return {"error": "No data found"}
        
        # Determine price column
        price_col = None
        for col in ['kapanis_fiyati', 'Ağırlıklı Ortalama Fiyat', 'closing_price']:
            if col in prices.columns:
                price_col = col
                break
        
        if not price_col:
            return {"error": "Price column not found"}
        
        # Calculate statistics
        stats = {
            "commodity": commodity,
            "period_days": days,
            "record_count": len(prices),
            "avg_price": float(prices[price_col].mean()),
            "min_price": float(prices[price_col].min()),
            "max_price": float(prices[price_col].max()),
            "std_dev": float(prices[price_col].std()),
            "last_price": float(prices[price_col].iloc[0]) if not prices.empty else None,
            "price_change": None
        }
        
        # Calculate price change
        if len(prices) > 1:
            first_price = float(prices[price_col].iloc[-1])
            last_price = float(prices[price_col].iloc[0])
            stats["price_change"] = ((last_price - first_price) / first_price) * 100
        
        return stats
    
    def get_commodities_list(self) -> List[str]:
        """Get list of available commodities"""
        commodities = set()
        
        if self.is_connected:
            try:
                query = text("SELECT DISTINCT enstruman_sinifi FROM enstrumanlar ORDER BY enstruman_sinifi")
                with self.engine.connect() as conn:
                    result = conn.execute(query)
                    commodities.update([row[0] for row in result if row[0]])
            except Exception as e:
                logger.error(f"❌ Database commodity list error: {e}")
        
        # Add from CSV if needed
        if not commodities and self.csv_data:
            for df in self.csv_data.values():
                for col in ['Enstrüman Sınıfı', 'enstruman_sinifi']:
                    if col in df.columns:
                        commodities.update(df[col].dropna().unique())
        
        return sorted(list(commodities))
    
    def get_summary_stats(self) -> Dict:
        """Get database/data summary statistics"""
        stats = {
            "data_source": "Database" if self.is_connected else "CSV",
            "is_connected": self.is_connected,
            "commodities_count": 0,
            "total_records": 0,
            "latest_date": None,
            "database_info": {}
        }
        
        if self.is_connected:
            try:
                with self.engine.connect() as conn:
                    # Count commodities
                    result = conn.execute(text("SELECT COUNT(DISTINCT enstruman_sinifi) FROM enstrumanlar"))
                    stats["commodities_count"] = result.scalar()
                    
                    # Count records
                    result = conn.execute(text("SELECT COUNT(*) FROM islem_verileri"))
                    stats["total_records"] = result.scalar()
                    
                    # Latest date
                    result = conn.execute(text("SELECT MAX(tarih) FROM islem_verileri"))
                    latest = result.scalar()
                    if latest:
                        stats["latest_date"] = latest.strftime("%Y-%m-%d")
                    
                    # Database info
                    stats["database_info"] = {
                        "host": DATABASE_CONFIG['host'],
                        "database": DATABASE_CONFIG['database'],
                        "pool_size": self.engine.pool.size() if hasattr(self.engine, 'pool') else "N/A"
                    }
                    
            except Exception as e:
                logger.error(f"❌ Database stats error: {e}")
                stats["error"] = str(e)
        
        else:
            # CSV stats
            stats["csv_files_loaded"] = len(self.csv_data)
            stats["total_records"] = sum(len(df) for df in self.csv_data.values())
            stats["commodities_count"] = len(self.get_commodities_list())
        
        return stats
    
    def health_check(self) -> Dict:
        """Check database health"""
        health = {
            "status": "unknown",
            "database_available": self.is_connected,
            "csv_fallback_ready": bool(self.csv_data),
            "response_time_ms": None
        }
        
        if self.is_connected:
            try:
                start = datetime.now()
                with self.engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                elapsed = (datetime.now() - start).total_seconds() * 1000
                
                health["status"] = "healthy"
                health["response_time_ms"] = round(elapsed, 2)
                
            except Exception as e:
                health["status"] = "unhealthy"
                health["error"] = str(e)
        
        elif self.csv_data:
            health["status"] = "degraded"
            health["message"] = "Using CSV fallback"
        
        else:
            health["status"] = "error"
            health["message"] = "No data source available"
        
        return health
    
    def close(self):
        """Close database connections"""
        if self.engine:
            self.engine.dispose()
        if self.db_manager:
            self.db_manager.close_connection()
        logger.info("🔒 Database connections closed")


# Singleton instance
_db_service = None

def get_db_service() -> TuribDatabaseService:
    """Get singleton database service instance"""
    global _db_service
    if _db_service is None:
        _db_service = TuribDatabaseService()
    return _db_service