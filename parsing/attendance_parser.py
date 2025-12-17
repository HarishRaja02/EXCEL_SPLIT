from core.utils import *
import pandas as pd
import streamlit as st
import re
from datetime import datetime

def parse_attendance_file(uploaded_file, department_name="Unknown"):
    """Parse the uploaded attendance Excel file - UPGRADED for Dept Tagging"""
    try:
        # Reset parsing info
        st.session_state.parsing_info = {}
        
        # Read the Excel file
        df = pd.read_excel(uploaded_file, header=None, engine='xlrd')
        
        # Store the raw DataFrame for debugging
        st.session_state.raw_data = df.copy()
        
        # Find the header row (where we have 'User ID')
        header_row_idx = None
        data_start_row = None
        date_rows = {}
        
        # First, find all date rows and their positions
        for idx, row in df.iterrows():
            for cell in row:
                if isinstance(cell, str):
                    # Check for date pattern DD/MM/YYYY or MM/DD/YYYY
                    date_match = re.match(r'(\d{1,2}/\d{1,2}/\d{4})', cell.strip())
                    if date_match:
                        date_str = date_match.group(1)
                        try:
                            # Try to parse the date
                            for fmt in ['%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y', '%m-%d-%Y']:
                                try:
                                    date_obj = datetime.strptime(date_str, fmt)
                                    date_rows[idx] = date_obj.strftime('%Y-%m-%d')
                                    break
                                except:
                                    continue
                        except:
                            date_rows[idx] = date_str
                        break
        
        st.session_state.parsing_info['date_rows'] = date_rows
        st.session_state.parsing_info['total_rows'] = len(df)
        
        # Now find the header row (it should be above the first date row)
        first_date_row = min(date_rows.keys()) if date_rows else None
        
        if first_date_row is None:
            # If no date rows found, look for 'User ID' directly
            for idx, row in df.iterrows():
                for cell in row:
                    if isinstance(cell, str) and ('User ID' in cell or 'Employee ID' in cell or 'Emp ID' in cell):
                        header_row_idx = idx
                        data_start_row = idx + 1
                        break
                if header_row_idx is not None:
                    break
        else:
            # Look for header row before the first date
            for idx in range(first_date_row - 1, max(0, first_date_row - 10), -1):
                row = df.iloc[idx]
                for cell in row:
                    if isinstance(cell, str) and ('User ID' in cell or 'Employee ID' in cell or 'Emp ID' in cell):
                        header_row_idx = idx
                        data_start_row = first_date_row + 1
                        break
                if header_row_idx is not None:
                    break
        
        if header_row_idx is None:
            # Try to find header by common column names
            for idx, row in df.iterrows():
                row_str = ' '.join([str(cell) for cell in row if pd.notna(cell)])
                if any(keyword in row_str for keyword in ['User ID', 'Employee ID', 'Emp ID', 'Name', 'Punch Time', 'I/O']):
                    header_row_idx = idx
                    data_start_row = idx + 1
                    break
        
        if header_row_idx is None:
            st.error(f"Could not find header row in {uploaded_file.name}.")
            return None
        
        st.session_state.parsing_info['header_row'] = header_row_idx
        st.session_state.parsing_info['data_start_row'] = data_start_row
        
        # Get header names
        header_names = df.iloc[header_row_idx].tolist()
        
        # Find the actual column indices for key fields
        col_indices = {}
        for idx, name in enumerate(header_names):
            if pd.isna(name):
                continue
            name_str = str(name).strip()
            if 'User ID' in name_str or 'Employee ID' in name_str or 'Emp ID' in name_str:
                col_indices['user_id'] = idx
            elif 'Name' in name_str:
                col_indices['name'] = idx
            elif 'Punch' in name_str and 'Time' in name_str:
                col_indices['punch_time'] = idx
            elif 'I/O' in name_str or 'Type' in name_str:
                col_indices['io_type'] = idx
            elif 'Device' in name_str or 'Source' in name_str:
                col_indices['device'] = idx
        
        # Extract all data rows
        all_records = []
        current_date = None
        
        for idx in range(data_start_row, len(df)):
            row = df.iloc[idx]
            
            # Check if this is a date row
            row_has_date = False
            for cell in row:
                if isinstance(cell, str):
                    date_match = re.match(r'(\d{1,2}/\d{1,2}/\d{4})', cell.strip())
                    if date_match:
                        date_str = date_match.group(1)
                        try:
                            # Parse the date
                            for fmt in ['%d/%m/%Y', '%m/%d/%Y', '%d-%m-%Y', '%m-%d-%Y']:
                                try:
                                    date_obj = datetime.strptime(date_str, fmt)
                                    current_date = date_obj.strftime('%Y-%m-%d')
                                    break
                                except:
                                    continue
                        except:
                            current_date = date_str
                        row_has_date = True
                        break
            
            if row_has_date:
                continue
            
            # Extract user ID
            user_id = ""
            if 'user_id' in col_indices:
                user_id_cell = row[col_indices['user_id']]
                if pd.notna(user_id_cell):
                    user_id = str(user_id_cell).strip()
                    # Extract ID if it's in a longer string
                    extracted_id = extract_employee_id(user_id)
                    if extracted_id:
                        user_id = extracted_id
            
            # Extract name
            name = ""
            if 'name' in col_indices:
                name_cell = row[col_indices['name']]
                if pd.notna(name_cell):
                    name = clean_employee_name(name_cell)
            
            # Skip if no user ID or name
            if not user_id and not name:
                continue
            
            # Extract data for this record
            record = {
                'Date': current_date,
                'User ID': user_id,
                'Name': name,
                'Department': department_name # UPGRADE: Add Department
            }
            
            if 'punch_time' in col_indices:
                punch_cell = row[col_indices['punch_time']]
                if pd.notna(punch_cell):
                    try:
                        if isinstance(punch_cell, datetime):
                            record['Punch Time'] = punch_cell
                        elif isinstance(punch_cell, str):
                            # Try different date formats
                            for fmt in ['%Y-%m-%d %H:%M:%S', '%d/%m/%Y %H:%M:%S', 
                                      '%Y/%m/%d %H:%M:%S', '%d-%m-%Y %H:%M:%S',
                                      '%H:%M:%S', '%I:%M:%S %p', '%H:%M']:
                                try:
                                    # Try to parse as full datetime
                                    record['Punch Time'] = datetime.strptime(punch_cell.strip(), fmt)
                                    break
                                except:
                                    continue
                            # If still not parsed, try parsing as time only
                            if 'Punch Time' not in record:
                                try:
                                    time_only = datetime.strptime(punch_cell.strip(), '%H:%M:%S').time()
                                    # Combine with current date
                                    if current_date:
                                        date_obj = pd.to_datetime(current_date)
                                        record['Punch Time'] = datetime.combine(date_obj, time_only)
                                except:
                                    record['Punch Time'] = None
                    except Exception as e:
                        record['Punch Time'] = None
            
            if 'io_type' in col_indices:
                io_cell = row[col_indices['io_type']]
                if pd.notna(io_cell):
                    io_str = str(io_cell).strip().upper()
                    if 'IN' in io_str or 'CHECK IN' in io_str:
                        record['I/O Type'] = 'IN'
                    elif 'OUT' in io_str or 'CHECK OUT' in io_str:
                        record['I/O Type'] = 'OUT'
                    else:
                        record['I/O Type'] = io_str
            
            if 'device' in col_indices:
                device_cell = row[col_indices['device']]
                record['Device'] = str(device_cell).strip() if pd.notna(device_cell) else ''
            
            # Only add record if we have essential data
            if 'Punch Time' in record and record['Punch Time'] is not None and 'I/O Type' in record:
                all_records.append(record)
        
        if not all_records:
            st.error(f"No valid attendance records found in {uploaded_file.name}.")
            return None
        
        # Create DataFrame from records
        result_df = pd.DataFrame(all_records)
        
        # Convert Date to datetime
        result_df['Date'] = pd.to_datetime(result_df['Date'], errors='coerce')
        
        # Clean up data
        result_df = result_df.dropna(subset=['Date', 'Punch Time', 'I/O Type'])
        
        # Create a combined key for matching
        result_df['Employee_Key'] = result_df.apply(
            lambda x: f"{x['User ID']}_{x['Name']}" if x['User ID'] else x['Name'], 
            axis=1
        )
        
        st.session_state.parsing_info['records_found'] = len(result_df)
        st.session_state.parsing_info['unique_employees'] = result_df['Employee_Key'].nunique()
        st.session_state.parsing_info['date_range'] = {
            'min': result_df['Date'].min(),
            'max': result_df['Date'].max()
        }
        
        return result_df
    
    except Exception as e:
        st.error(f"Error parsing attendance file {uploaded_file.name}: {str(e)}")
        import traceback
        st.session_state.parsing_info['error'] = str(e)
        st.session_state.parsing_info['traceback'] = traceback.format_exc()
        return None