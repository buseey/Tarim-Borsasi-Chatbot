#!/usr/bin/env python3
"""
Price Trajectory Analysis Service
Analyzes historical price data to predict future price movements
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path
import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class TrendDirection(Enum):
    """Price trend directions"""
    STRONG_UP = "strong_up"
    UP = "up"
    SIDEWAYS = "sideways"
    DOWN = "down"
    STRONG_DOWN = "strong_down"


class PriceSignal(Enum):
    """Trading signals based on analysis"""
    STRONG_BUY = "strong_buy"
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


@dataclass
class PriceTrajectory:
    """Price trajectory analysis results"""
    commodity: str
    current_price: float
    predicted_price_7d: float
    predicted_price_30d: float
    trend_direction: TrendDirection
    trend_strength: float  # 0-100
    signal: PriceSignal
    confidence: float  # 0-100
    support_level: float
    resistance_level: float
    volatility: float
    analysis_date: datetime
    
    def price_change_pct_7d(self) -> float:
        """Expected 7-day price change percentage"""
        return ((self.predicted_price_7d - self.current_price) / self.current_price) * 100
    
    def price_change_pct_30d(self) -> float:
        """Expected 30-day price change percentage"""
        return ((self.predicted_price_30d - self.current_price) / self.current_price) * 100


class PriceTrajectoryAnalyzer:
    """Analyzes price trajectories and provides predictions"""
    
    def __init__(self, data_path: Optional[Path] = None):
        self.data_path = data_path or Path(__file__).parent.parent / "scrapper-automation" / "data" / "normalized_data"
        self.price_data = {}
        self.commodity_data = {}
        self._load_all_data()
    
    def _load_all_data(self):
        """Load all price and commodity data"""
        try:
            # Load instrument files
            for file_path in self.data_path.glob("*enstrumanlar.csv"):
                df = pd.read_csv(file_path)
                month = self._extract_month_from_filename(file_path.name)
                self.commodity_data[month] = df
            
            # Load price files
            for file_path in self.data_path.glob("*islem_verileri.csv"):
                df = pd.read_csv(file_path)
                # Clean and convert price columns
                for col in ['En Düşük Fiyat', 'En Yüksek Fiyat', 'Ağırlıklı Ortalama Fiyat']:
                    if col in df.columns:
                        df[col] = df[col].str.replace(',', '.').astype(float)
                
                month = self._extract_month_from_filename(file_path.name)
                self.price_data[month] = df
            
            logger.info(f"Loaded {len(self.price_data)} months of price data")
            
        except Exception as e:
            logger.error(f"Error loading data: {e}")
    
    def _extract_month_from_filename(self, filename: str) -> int:
        """Extract month number from filename"""
        try:
            # Example: AYLIK_BULTEN_NORMAL SEANS_2025-1_islem_verileri.csv
            parts = filename.split('_')
            for part in parts:
                if '2025-' in part:
                    return int(part.split('-')[1])
            return 0
        except:
            return 0
    
    def get_commodity_price_history(self, commodity: str) -> pd.DataFrame:
        """Get price history for a specific commodity"""
        all_prices = []
        
        for month, price_df in sorted(self.price_data.items()):
            if month == 0:
                continue
                
            # Get commodity data for this month
            if month in self.commodity_data:
                commodity_df = self.commodity_data[month]
                
                # Find matching commodities
                commodity_matches = commodity_df[
                    commodity_df['Enstrüman Sınıfı'].str.contains(commodity.upper(), na=False)
                ]
                
                if not commodity_matches.empty:
                    # Merge with price data
                    merged = pd.merge(
                        commodity_matches,
                        price_df,
                        left_on='İşlem Kodu',
                        right_on='İşlem Kodu',
                        how='inner'
                    )
                    
                    if not merged.empty:
                        # Add month information
                        merged['month'] = month
                        merged['date'] = pd.to_datetime(f"2025-{month:02d}-15")  # Use middle of month
                        all_prices.append(merged)
        
        if all_prices:
            return pd.concat(all_prices, ignore_index=True)
        return pd.DataFrame()
    
    def calculate_moving_averages(self, prices: pd.Series, periods: List[int] = [3, 5]) -> Dict[str, pd.Series]:
        """Calculate moving averages"""
        ma_dict = {}
        for period in periods:
            if len(prices) >= period:
                ma_dict[f'ma_{period}'] = prices.rolling(window=period).mean()
            else:
                ma_dict[f'ma_{period}'] = pd.Series([prices.mean()] * len(prices))
        return ma_dict
    
    def calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index"""
        if len(prices) < 2:
            return pd.Series([50] * len(prices))
        
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        rsi.fillna(50, inplace=True)
        
        return rsi
    
    def calculate_bollinger_bands(self, prices: pd.Series, period: int = 20, std_dev: int = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
        """Calculate Bollinger Bands"""
        if len(prices) < period:
            mean = prices.mean()
            std = prices.std() if len(prices) > 1 else mean * 0.1
            return (
                pd.Series([mean - std_dev * std] * len(prices)),
                pd.Series([mean] * len(prices)),
                pd.Series([mean + std_dev * std] * len(prices))
            )
        
        middle_band = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        upper_band = middle_band + (std * std_dev)
        lower_band = middle_band - (std * std_dev)
        
        return lower_band, middle_band, upper_band
    
    def detect_trend(self, prices: pd.Series) -> Tuple[TrendDirection, float]:
        """Detect price trend and its strength"""
        if len(prices) < 2:
            return TrendDirection.SIDEWAYS, 0.0
        
        # Calculate trend using linear regression
        x = np.arange(len(prices))
        y = prices.values
        
        # Remove NaN values
        mask = ~np.isnan(y)
        if mask.sum() < 2:
            return TrendDirection.SIDEWAYS, 0.0
        
        x = x[mask]
        y = y[mask]
        
        # Linear regression
        slope, _ = np.polyfit(x, y, 1)
        
        # Calculate R-squared for trend strength
        y_mean = np.mean(y)
        y_pred = slope * x + _
        ss_tot = np.sum((y - y_mean) ** 2)
        ss_res = np.sum((y - y_pred) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0
        
        # Normalize slope by average price
        normalized_slope = (slope / np.mean(y)) * 100
        
        # Determine trend direction
        if normalized_slope > 2:
            direction = TrendDirection.STRONG_UP
        elif normalized_slope > 0.5:
            direction = TrendDirection.UP
        elif normalized_slope < -2:
            direction = TrendDirection.STRONG_DOWN
        elif normalized_slope < -0.5:
            direction = TrendDirection.DOWN
        else:
            direction = TrendDirection.SIDEWAYS
        
        # Trend strength (0-100)
        strength = min(abs(r_squared) * 100, 100)
        
        return direction, strength
    
    def predict_future_price(self, prices: pd.Series, days: int) -> float:
        """Predict future price using multiple methods"""
        if len(prices) < 2:
            return prices.iloc[-1] if not prices.empty else 0.0
        
        # Method 1: Linear regression
        x = np.arange(len(prices))
        y = prices.values
        
        # Remove NaN values
        mask = ~np.isnan(y)
        if mask.sum() < 2:
            return prices.iloc[-1]
        
        x = x[mask]
        y = y[mask]
        
        # Fit polynomial (degree 2 for capturing curves)
        if len(x) >= 3:
            coeffs = np.polyfit(x, y, 2)
            future_x = len(prices) + days / 30  # Approximate monthly steps
            linear_pred = np.polyval(coeffs, future_x)
        else:
            coeffs = np.polyfit(x, y, 1)
            future_x = len(prices) + days / 30
            linear_pred = coeffs[0] * future_x + coeffs[1]
        
        # Method 2: Moving average momentum
        if len(prices) >= 3:
            ma_short = prices.rolling(window=min(3, len(prices))).mean().iloc[-1]
            ma_long = prices.rolling(window=min(5, len(prices))).mean().iloc[-1]
            momentum = ma_short - ma_long
            momentum_pred = prices.iloc[-1] + (momentum * days / 30)
        else:
            momentum_pred = prices.iloc[-1]
        
        # Method 3: Exponential smoothing
        if len(prices) >= 2:
            alpha = 0.3
            exp_smooth = prices.ewm(alpha=alpha, adjust=False).mean().iloc[-1]
            trend = prices.iloc[-1] - prices.iloc[-2]
            exp_pred = exp_smooth + (trend * days / 30)
        else:
            exp_pred = prices.iloc[-1]
        
        # Weighted average of predictions
        weights = [0.4, 0.3, 0.3]  # Linear, momentum, exponential
        predictions = [linear_pred, momentum_pred, exp_pred]
        
        # Remove invalid predictions
        valid_preds = [(p, w) for p, w in zip(predictions, weights) if not np.isnan(p) and p > 0]
        
        if valid_preds:
            total_weight = sum(w for _, w in valid_preds)
            weighted_pred = sum(p * w for p, w in valid_preds) / total_weight
            
            # Apply reasonable bounds (max 50% change)
            current_price = prices.iloc[-1]
            max_change = current_price * 0.5
            weighted_pred = np.clip(weighted_pred, current_price - max_change, current_price + max_change)
            
            return weighted_pred
        
        return prices.iloc[-1]
    
    def generate_trading_signal(self, trajectory: PriceTrajectory, rsi: float) -> PriceSignal:
        """Generate trading signal based on analysis"""
        # Combine multiple factors
        score = 0
        
        # Trend direction (40% weight)
        if trajectory.trend_direction == TrendDirection.STRONG_UP:
            score += 40
        elif trajectory.trend_direction == TrendDirection.UP:
            score += 20
        elif trajectory.trend_direction == TrendDirection.DOWN:
            score -= 20
        elif trajectory.trend_direction == TrendDirection.STRONG_DOWN:
            score -= 40
        
        # Price change prediction (30% weight)
        change_7d = trajectory.price_change_pct_7d()
        if change_7d > 5:
            score += 30
        elif change_7d > 2:
            score += 15
        elif change_7d < -5:
            score -= 30
        elif change_7d < -2:
            score -= 15
        
        # RSI (20% weight)
        if rsi < 30:  # Oversold
            score += 20
        elif rsi < 40:
            score += 10
        elif rsi > 70:  # Overbought
            score -= 20
        elif rsi > 60:
            score -= 10
        
        # Support/Resistance (10% weight)
        price_to_resistance = (trajectory.resistance_level - trajectory.current_price) / trajectory.current_price
        price_to_support = (trajectory.current_price - trajectory.support_level) / trajectory.current_price
        
        if price_to_support < 0.05:  # Near support
            score += 10
        elif price_to_resistance < 0.05:  # Near resistance
            score -= 10
        
        # Convert score to signal
        if score >= 40:
            return PriceSignal.STRONG_BUY
        elif score >= 20:
            return PriceSignal.BUY
        elif score <= -40:
            return PriceSignal.STRONG_SELL
        elif score <= -20:
            return PriceSignal.SELL
        else:
            return PriceSignal.HOLD
    
    def analyze_commodity_trajectory(self, commodity: str) -> Optional[PriceTrajectory]:
        """Perform complete trajectory analysis for a commodity"""
        try:
            # Get price history
            history = self.get_commodity_price_history(commodity)
            
            if history.empty:
                logger.warning(f"No price history found for {commodity}")
                return None
            
            # Group by month and calculate average prices
            monthly_prices = history.groupby('month')['Ağırlıklı Ortalama Fiyat'].mean().sort_index()
            
            if len(monthly_prices) < 2:
                logger.warning(f"Insufficient price data for {commodity}")
                return None
            
            # Current price (latest available)
            current_price = monthly_prices.iloc[-1]
            
            # Calculate indicators
            rsi = self.calculate_rsi(monthly_prices).iloc[-1]
            lower_band, middle_band, upper_band = self.calculate_bollinger_bands(monthly_prices, period=min(20, len(monthly_prices)))
            
            # Detect trend
            trend_direction, trend_strength = self.detect_trend(monthly_prices)
            
            # Predict future prices
            pred_7d = self.predict_future_price(monthly_prices, 7)
            pred_30d = self.predict_future_price(monthly_prices, 30)
            
            # Support and resistance levels
            recent_prices = monthly_prices.tail(6)  # Last 6 months
            support_level = recent_prices.min()
            resistance_level = recent_prices.max()
            
            # Calculate volatility
            volatility = (monthly_prices.pct_change().std() * 100) if len(monthly_prices) > 1 else 0
            
            # Confidence based on data quality and trend strength
            data_points = len(monthly_prices)
            confidence = min(
                (data_points / 12) * 50 +  # More data = higher confidence
                (trend_strength / 2),  # Strong trend = higher confidence
                95  # Max 95% confidence
            )
            
            # Create trajectory object
            trajectory = PriceTrajectory(
                commodity=commodity,
                current_price=current_price,
                predicted_price_7d=pred_7d,
                predicted_price_30d=pred_30d,
                trend_direction=trend_direction,
                trend_strength=trend_strength,
                signal=PriceSignal.HOLD,  # Will be set below
                confidence=confidence,
                support_level=support_level,
                resistance_level=resistance_level,
                volatility=volatility,
                analysis_date=datetime.now()
            )
            
            # Generate trading signal
            trajectory.signal = self.generate_trading_signal(trajectory, rsi)
            
            return trajectory
            
        except Exception as e:
            logger.error(f"Error analyzing trajectory for {commodity}: {e}")
            return None
    
    def get_all_commodities(self) -> List[str]:
        """Get list of all available commodities"""
        commodities = set()
        
        for commodity_df in self.commodity_data.values():
            if 'Enstrüman Sınıfı' in commodity_df.columns:
                # Extract base commodity names
                for item in commodity_df['Enstrüman Sınıfı'].unique():
                    if pd.notna(item):
                        # Extract main commodity (e.g., "BUĞDAY" from "BUĞDAY 1.SINIF")
                        base_name = item.split()[0]
                        commodities.add(base_name)
        
        return sorted(list(commodities))
    
    def format_trajectory_report(self, trajectory: PriceTrajectory) -> str:
        """Format trajectory analysis as a readable report"""
        trend_emoji = {
            TrendDirection.STRONG_UP: "🚀",
            TrendDirection.UP: "📈",
            TrendDirection.SIDEWAYS: "➡️",
            TrendDirection.DOWN: "📉",
            TrendDirection.STRONG_DOWN: "💥"
        }
        
        signal_emoji = {
            PriceSignal.STRONG_BUY: "💚💚",
            PriceSignal.BUY: "💚",
            PriceSignal.HOLD: "⏸️",
            PriceSignal.SELL: "❤️",
            PriceSignal.STRONG_SELL: "❤️❤️"
        }
        
        report = f"""
📊 {trajectory.commodity} FİYAT YÖRÜNGE ANALİZİ
{'=' * 40}

📅 Analiz Tarihi: {trajectory.analysis_date.strftime('%d.%m.%Y')}
💰 Mevcut Fiyat: {trajectory.current_price:.2f} TL

🎯 FİYAT TAHMİNLERİ:
• 7 günlük: {trajectory.predicted_price_7d:.2f} TL ({trajectory.price_change_pct_7d():+.1f}%)
• 30 günlük: {trajectory.predicted_price_30d:.2f} TL ({trajectory.price_change_pct_30d():+.1f}%)

📊 TEKNİK ANALİZ:
• Trend: {trend_emoji[trajectory.trend_direction]} {trajectory.trend_direction.value.replace('_', ' ').title()}
• Trend Gücü: {trajectory.trend_strength:.0f}/100
• Destek Seviyesi: {trajectory.support_level:.2f} TL
• Direnç Seviyesi: {trajectory.resistance_level:.2f} TL
• Volatilite: {trajectory.volatility:.1f}%

🎲 SİNYAL: {signal_emoji[trajectory.signal]} {trajectory.signal.value.replace('_', ' ').upper()}
🔍 Güven Seviyesi: {trajectory.confidence:.0f}%
"""
        return report


# Example usage and testing
if __name__ == "__main__":
    analyzer = PriceTrajectoryAnalyzer()
    
    print("Available commodities:", analyzer.get_all_commodities())
    
    # Test with a commodity
    for commodity in ["BUĞDAY", "ARPA", "MISIR", "SOYA"]:
        trajectory = analyzer.analyze_commodity_trajectory(commodity)
        if trajectory:
            print(analyzer.format_trajectory_report(trajectory))
        else:
            print(f"No data available for {commodity}")