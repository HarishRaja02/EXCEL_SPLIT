import streamlit as st
import pandas as pd
from openpyxl import load_workbook
from datetime import datetime
from core.utils import *
def parse_shift_schedule_file(uploaded_file):
    """Parse the shift schedule Excel file - ROBUST VERSION"""
    try:
        # Read the Excel file
        wb = load_workbook(uploaded_file, data_only=True)
        ws = wb.active
        
        # Convert to DataFrame
        data = ws.values
        cols = next(data)
        df = pd.DataFrame(data, columns=cols)
        
        shift_schedule = {}
        employee_info = {}
        
        # The first column should be Date
        date_col = df.columns[0]
        
        for idx, row in df.iterrows():
            date_val = row[date_col]
            
            if pd.isna(date_val):
                continue
            
            # Convert date to datetime
            try:
                if isinstance(date_val, datetime):
                    date_obj = date_val
                else:
                    date_obj = pd.to_datetime(date_val)
                
                date_str = date_obj.strftime('%Y-%m-%d')
                shift_schedule[date_str] = {}
                
                # Process each employee column (starting from column 2)
                for col_idx in range(2, len(row)):
                    col_name = df.columns[col_idx]
                    cell_value = row[col_idx]
                    
                    if not col_name: continue # Skip empty columns

                    # Handle NaN values
                    if pd.isna(cell_value):
                        shift_value = ''
                    else:
                        shift_value = str(cell_value).strip()
                    
                    # --- FIXED NAME EXTRACTION LOGIC ---
                    col_str = str(col_name).strip()
                    
                    if '-' in col_str:
                        # Format: "Name - ID"
                        parts = col_str.split('-')
                        if len(parts) >= 2:
                            name = clean_employee_name(parts[0].strip())
                            user_id = parts[1].strip()
                            cleaned_id = extract_employee_id(user_id)
                            if cleaned_id: user_id = cleaned_id
                    else:
                        # Format: "Name Only" (Fallback)
                        name = clean_employee_name(col_str)
                        user_id = "" # No ID available in header
                    
                    if not name: continue 

                    # Store employee info
                    key = f"{user_id}_{name}" if user_id else name
                    if key not in employee_info:
                        employee_info[key] = {
                            'name': name,
                            'user_id': user_id,
                            'original_name': str(col_name)
                        }
                    
                    # Determine work type
                    shift_upper = shift_value.upper()
                    if shift_upper == 'LEAVE':
                        work_type = 'LEAVE'
                        shift_type = ''
                    elif shift_upper == 'WEEKOFF':
                        work_type = 'WEEKOFF'
                        shift_type = ''
                    elif shift_upper == 'WFH':
                        work_type = 'WFH'
                        shift_type = ''
                    elif shift_upper == 'WFO':
                        work_type = 'WFO'
                        shift_type = ''
                    elif shift_value in ['Morning', 'Afternoon', 'Night']:
                        work_type = 'WFO'
                        shift_type = shift_value
                    elif shift_value == '':
                        work_type = 'UNKNOWN'
                        shift_type = ''
                    else:
                        work_type = 'WFO'
                        shift_type = shift_value
                    
                    # Store in schedule
                    shift_schedule[date_str][key] = {
                        'name': name,
                        'user_id': user_id,
                        'work_type': work_type,
                        'shift_type': shift_type,
                        'day_of_week': date_obj.strftime('%A'),
                        'raw_value': shift_value,
                        'match_key': key
                    }
            except Exception as e:
                continue
        
        st.session_state.employee_info = employee_info
        
        return shift_schedule
    
    except Exception as e:
        st.error(f"Error parsing shift schedule: {str(e)}")
        return None
    
    
def build_shift_session_state(dataframe):
    """
    Creates a dictionary in session_state to allow Smart Lookup of raw roster values.
    """
    schedule_lookup = {}
    
    # Identify Date Columns (columns that look like dates)
    date_cols = []
    for c in dataframe.columns:
        try:
            # Check if column header is a date or can be converted to one
            if isinstance(c, (pd.Timestamp, datetime.date)) or str(c).startswith('20') or str(c).startswith('19'):
                date_cols.append(c)
        except:
            continue
    
    if not date_cols:
        return # Exit if no dates found
        
    # Identify Name Column (Usually the first column)
    name_col = dataframe.columns[0]
    
    for idx, row in dataframe.iterrows():
        # Get the employee name from the first column
        emp_name = str(row[name_col]).strip()
        
        for date_obj in date_cols:
            try:
                # Standardize date format to YYYY-MM-DD
                date_str = pd.to_datetime(date_obj).strftime('%Y-%m-%d')
                
                if date_str not in schedule_lookup:
                    schedule_lookup[date_str] = {}
                
                # Get the raw value from the cell (e.g., "M", "Morning", "WO")
                raw_val = str(row[date_obj]).strip()
                
                # Simple Parser for Reference (Optional)
                shift_type = ""
                val_lower = raw_val.lower()
                if 'wo' in val_lower or 'week' in val_lower: shift_type = 'WEEKOFF'
                elif 'ph' in val_lower or 'hol' in val_lower: shift_type = 'Holiday'
                elif 'leave' in val_lower: shift_type = 'Leave'
                elif 'm' in val_lower or '06' in val_lower: shift_type = 'Morning'
                elif 'a' in val_lower or '14' in val_lower: shift_type = 'Afternoon'
                elif 'g' in val_lower: shift_type = 'General'
                elif 'n' in val_lower: shift_type = 'Night'
                
                # Store in lookup dictionary
                schedule_lookup[date_str][emp_name] = {
                    'raw_value': raw_val,
                    'shift_type': shift_type
                }
            except:
                continue
            
    # Save to Session State
    st.session_state.shift_schedule = schedule_lookup

