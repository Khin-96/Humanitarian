"""
Script to read and analyze the Africa aggregated data Excel file
"""
import openpyxl
import json
from pathlib import Path

# Load the Excel file
excel_path = Path(__file__).parent.parent / "Africa_aggregated_data_up_to-2026-01-03.xlsx"
wb = openpyxl.load_workbook(excel_path, read_only=False, data_only=True)

print("Available sheets:", wb.sheetnames)
print()

# Read the first sheet
sheet = wb[wb.sheetnames[0]]

# Get headers - read the entire first row
headers = []
first_row = list(sheet.iter_rows(min_row=1, max_row=1, values_only=True))[0]
headers = [h for h in first_row if h is not None]

print("Columns:", headers)
print(f"Total columns: {len(headers)}")
print()

# Get actual dimensions
print(f"Sheet dimensions: {sheet.dimensions}")
print(f"Max row: {sheet.max_row}, Max column: {sheet.max_column}")
print()

# Read first 5 data rows
print("First 5 data rows:")
for i, row in enumerate(sheet.iter_rows(min_row=2, max_row=6, values_only=True), start=2):
    row_data = [cell for cell in row if cell is not None]
    if row_data:
        print(f"Row {i}: {row_data[:15]}")  # Print first 15 columns
    
wb.close()
