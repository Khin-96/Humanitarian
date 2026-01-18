import traceback
import sys
from pathlib import Path

# Add current directory to path
sys.path.append(str(Path.cwd()))

try:
    print("Attempting to import excel_loader...")
    from app.data_processing.excel_loader import excel_loader
    print("excel_loader imported successfully")
    
    print("Attempting to import excel_data router...")
    from app.routes.excel_data import router
    print("excel_data router imported successfully")
except Exception:
    traceback.print_exc()
