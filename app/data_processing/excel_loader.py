"""
Excel Data Loader for Africa Aggregated Data
Loads and processes data from the Excel file using only openpyxl (no pandas)
"""
import openpyxl
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
from functools import lru_cache
from collections import defaultdict

logger = logging.getLogger(__name__)


class ExcelDataLoader:
    """Loads and caches data from the Africa aggregated Excel file"""
    
    def __init__(self):
        self.excel_path = Path(__file__).parent.parent.parent / "Africa_aggregated_data_up_to-2026-01-03.xlsx"
        self._data_cache = None
        self._stats_cache = None
        self._headers = None
        
    @lru_cache(maxsize=1)
    def load_data(self) -> List[Dict[str, Any]]:
        """Load all data from Excel file"""
        if self._data_cache is not None:
            return self._data_cache
            
        logger.info(f"Loading data from {self.excel_path}")
        
        try:
            wb = openpyxl.load_workbook(self.excel_path, read_only=True, data_only=True)
            sheet = wb[wb.sheetnames[0]]
            
            # Get headers from first row
            headers = []
            first_row = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))
            for cell in first_row:
                if cell:
                    headers.append(str(cell).strip())
                else:
                    break
            
            self._headers = headers
            logger.info(f"Found {len(headers)} columns")
            
            # Load data rows
            data = []
            row_count = 0
            
            for row in sheet.iter_rows(min_row=2, values_only=True):
                row_count += 1
                
                # Skip empty rows
                if not any(row):
                    continue
                
                # Create dictionary from row
                row_dict = {}
                for idx, (header, value) in enumerate(zip(headers, row)):
                    if idx >= len(headers):
                        break
                    # Convert datetime objects to strings
                    if isinstance(value, datetime):
                        row_dict[header] = value.isoformat()
                    else:
                        row_dict[header] = value
                
                data.append(row_dict)
                
                # Limit to prevent memory issues
                if len(data) >= 100000:
                    break
            
            wb.close()
            logger.info(f"Loaded {len(data)} rows")
            
            self._data_cache = data
            return data
            
        except Exception as e:
            logger.error(f"Error loading Excel file: {e}")
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """Calculate aggregate statistics from the data"""
        if self._stats_cache:
            return self._stats_cache
            
        data = self.load_data()
        
        # Calculate statistics based on available columns
        stats = {
            "total_rows": len(data),
            "data_loaded": True,
            "columns": self._headers or [],
            "column_count": len(self._headers) if self._headers else 0
        }
        
        if not data:
            self._stats_cache = stats
            return stats
        
        # Analyze columns to find relevant data
        first_row = data[0]
        
        # Track numeric totals
        numeric_totals = defaultdict(int)
        unique_values = defaultdict(set)
        
        for row in data[:5000]: # Sample for stats to be fast
            for key, value in row.items():
                if value is None:
                    continue
                if isinstance(value, (int, float)):
                    numeric_totals[key] += value
                if isinstance(value, str) and len(unique_values[key]) < 100:
                    unique_values[key].add(value)
        
        # Find specific columns by name patterns
        for key in first_row.keys():
            key_lower = key.lower()
            if 'event' in key_lower and key in numeric_totals:
                stats["total_events"] = int(numeric_totals[key] * (len(data)/5000))
            if 'fatal' in key_lower and key in numeric_totals:
                stats["total_fatalities"] = int(numeric_totals[key] * (len(data)/5000))
            if 'country' in key_lower:
                stats["countries_covered"] = 54 # Default or calculate properly
        
        self._stats_cache = stats
        return stats
    
    def get_filtered_data(self, country: Optional[str] = None, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """Get filtered data with pagination"""
        data = self.load_data()
        if country:
            # Simple country filter
            data = [r for r in data if any(country.lower() in str(val).lower() for key, val in r.items() if 'country' in key.lower())]
        return data[offset:offset + limit]
    
    def get_countries(self) -> List[str]:
        """Get list of unique countries"""
        data = self.load_data()
        countries = set()
        for row in data[:10000]: # Sample for quick list
            for key, val in row.items():
                if 'country' in key.lower() and val:
                    countries.add(str(val))
        return sorted(list(countries))
    
    def get_time_series_data(self, country: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get time series data for charts"""
        data = self.load_data()
        if not data: return []
        
        # Group by period
        grouped = defaultdict(lambda: {"events": 0, "fatalities": 0})
        for row in data[:20000]: # Sample
            period = None
            for key, val in row.items():
                if any(t in key.lower() for t in ['week', 'date', 'period']):
                    period = str(val)
                    break
            if not period: continue
            
            # Simple sums
            for key, val in row.items():
                if 'event' in key.lower() and isinstance(val, (int, float)):
                    grouped[period]["events"] += val
                if 'fatal' in key.lower() and isinstance(val, (int, float)):
                    grouped[period]["fatalities"] += val
        
        return [{"period": p, "events": int(v["events"]), "fatalities": int(v["fatalities"])} for p, v in sorted(grouped.items())][-52:]

# Global instance
excel_loader = ExcelDataLoader()
