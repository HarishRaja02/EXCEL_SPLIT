import pandas as pd
import streamlit as st
import numpy as np
from datetime import datetime
def process_attendance_data(df, employee_mapping):
    """
    Process the parsed data to extract IN/OUT times per employee per day.
    Includes logic to flag sequential punches (potential tailgating/missing punch).
    
    UPGRADE: Added 'employee_mapping' parameter to normalize department names 
    based on the schedule match (fixing duplicate department names).
    """
    
    if df is None or df.empty:
        st.error("No data available for processing")
        return None, None
    
    df_clean = df.copy()
    
    # Ensure Date is datetime
    if not pd.api.types.is_datetime64_any_dtype(df_clean['Date']):
        df_clean['Date'] = pd.to_datetime(df_clean['Date'], errors='coerce')
    
    # Sort by User ID, Date, and Punch Time
    df_clean = df_clean.sort_values(['User ID', 'Date', 'Punch Time']).reset_index(drop=True)
    
    # Process each employee's daily attendance
    processed_records = []
    employee_daily_summary = []
    
    # Get all unique employees using the Employee_Key
    unique_employees = df_clean[['Employee_Key', 'User ID', 'Name', 'Department']].drop_duplicates()
    
    for _, emp_info in unique_employees.iterrows():
        emp_key = emp_info['Employee_Key']
        user_id = emp_info['User ID']
        user_name = emp_info['Name']
        
        # --- CRITICAL FIX: Department Normalization ---
        # Use the mapped department if available (aliasing), otherwise fallback to raw dept.
        # This ensures 'SDS - Deveops' becomes 'Devops' if mapped to that schedule.
        if emp_key in employee_mapping:
            dept = employee_mapping[emp_key].get('department', emp_info['Department'])
        else:
            dept = emp_info['Department']
        
        # Get data for this employee
        user_data = df_clean[df_clean['Employee_Key'] == emp_key]
        
        for date in user_data['Date'].unique():
            date_data = user_data[user_data['Date'] == date]
            date_data = date_data.sort_values('Punch Time').reset_index(drop=True)
            
            # -------------------------------------------------------------
            # LOGIC: Flag Sequential Punches (Tailgating/Missing Punch)
            # -------------------------------------------------------------
            tailgate_flags = []
            punches_list = date_data[['I/O Type', 'Punch Time']].to_dict('records')
            
            for i in range(1, len(punches_list)):
                current_punch = punches_list[i]
                prev_punch = punches_list[i-1]
                
                # Check for sequential punches of the same type
                if current_punch['I/O Type'] == prev_punch['I/O Type']:
                    
                    punch_time_diff = (current_punch['Punch Time'] - prev_punch['Punch Time']).total_seconds() / 60
                    
                    # If IN followed by IN -> missing OUT
                    if current_punch['I/O Type'] == 'IN':
                        tailgate_flags.append({
                            'Date': date,
                            'Employee_Key': emp_key,
                            'User ID': user_id,
                            'Name': user_name,
                            'Department': dept, # Normalized Dept
                            'Type': 'Tailgating/Missing OUT',
                            'Info': f"Sequential INs (Missing OUT). Difference: {int(punch_time_diff)} min",
                            'Time': f"IN at {prev_punch['Punch Time'].strftime('%H:%M')} -> IN at {current_punch['Punch Time'].strftime('%H:%M')}",
                            'Duration (hours)': None,
                            'Raw_IN': prev_punch['Punch Time'],
                            'Raw_OUT': None 
                        })
                    # If OUT followed by OUT -> missing IN
                    elif current_punch['I/O Type'] == 'OUT':
                        tailgate_flags.append({
                            'Date': date,
                            'Employee_Key': emp_key,
                            'User ID': user_id,
                            'Name': user_name,
                            'Department': dept, # Normalized Dept
                            'Type': 'Tailgating/Missing IN',
                            'Info': f"Sequential OUTs (Missing IN). Difference: {int(punch_time_diff)} min",
                            'Time': f"OUT at {prev_punch['Punch Time'].strftime('%H:%M')} -> OUT at {current_punch['Punch Time'].strftime('%H:%M')}",
                            'Duration (hours)': None,
                            'Raw_IN': None,
                            'Raw_OUT': current_punch['Punch Time']
                        })
                        
            processed_records.extend(tailgate_flags)
            
            # -------------------------------------------------------------
            # LOGIC: Calculate Absolute First IN and Last OUT for the Day
            # -------------------------------------------------------------
            
            # Get all valid punch times for the day
            all_punches = date_data['Punch Time'].tolist()
            
            if not all_punches:
                continue
                
            first_in_absolute = min(all_punches)
            last_out_absolute = max(all_punches)
            
            # Calculate Gross Duration (Last - First)
            if last_out_absolute > first_in_absolute:
                gross_total_hours = (last_out_absolute - first_in_absolute).total_seconds() / 3600
            else:
                gross_total_hours = 0
            
            # Initialize lists for IN and OUT events for pairing
            in_events = []
            out_events = []
            
            for idx, row in date_data.iterrows():
                io_type = row.get('I/O Type', '')
                punch_time = row['Punch Time']
                
                if io_type == 'IN':
                    in_events.append({'index': idx, 'time': punch_time})
                elif io_type == 'OUT':
                    out_events.append({'index': idx, 'time': punch_time})
            
            # Pair IN and OUT events (Session Logic)
            # We will now track which INs and OUTs are used in valid pairs
            pairs = []
            used_in_indices = set()
            used_out_indices = set()
            
            in_idx = 0
            out_idx = 0
            
            while in_idx < len(in_events) and out_idx < len(out_events):
                current_in = in_events[in_idx]
                matching_out_idx = None
                
                # Find the first OUT that is after the current IN
                for j in range(out_idx, len(out_events)):
                    if out_events[j]['time'] > current_in['time']:
                        matching_out_idx = j
                        break
                
                if matching_out_idx is not None:
                    matching_out = out_events[matching_out_idx]
                    duration = (matching_out['time'] - current_in['time']).total_seconds() / 3600
                    pairs.append({
                        'in_time': current_in['time'],
                        'out_time': matching_out['time'],
                        'duration': duration
                    })
                    # Mark these indices as used
                    used_in_indices.add(in_idx)
                    used_out_indices.add(matching_out_idx)
                    
                    in_idx += 1
                    out_idx = matching_out_idx + 1
                else:
                    in_idx += 1
            
            # Add session records (Paired)
            for pair_idx, pair in enumerate(pairs, 1):
                processed_records.append({
                    'Date': date,
                    'Employee_Key': emp_key,
                    'User ID': user_id,
                    'Name': user_name,
                    'Department': dept, # Normalized Dept
                    'Type': 'Session',
                    'Info': f"Session {pair_idx}",
                    'Time': f"{pair['in_time'].strftime('%H:%M')} - {pair['out_time'].strftime('%H:%M')}",
                    'Duration (hours)': round(pair['duration'], 2),
                    'Raw_IN': pair['in_time'],
                    'Raw_OUT': pair['out_time']
                })

            # Add missing/unpaired IN records
            for i in range(len(in_events)):
                if i not in used_in_indices:
                    unpaired_in_time = in_events[i]['time']
                    processed_records.append({
                        'Date': date,
                        'Employee_Key': emp_key,
                        'User ID': user_id,
                        'Name': user_name,
                        'Department': dept, # Normalized Dept
                        'Type': 'Missing OUT',
                        'Info': 'Unpaired IN',
                        'Time': f"IN at {unpaired_in_time.strftime('%H:%M')} (Missing OUT)",
                        'Duration (hours)': None, 
                        'Raw_IN': unpaired_in_time,
                        'Raw_OUT': None # No matching OUT
                    })

            # Add missing/unpaired OUT records
            for j in range(len(out_events)):
                if j not in used_out_indices:
                    unpaired_out_time = out_events[j]['time']
                    processed_records.append({
                        'Date': date,
                        'Employee_Key': emp_key,
                        'User ID': user_id,
                        'Name': user_name,
                        'Department': dept, # Normalized Dept
                        'Type': 'Missing IN',
                        'Info': 'Unpaired OUT',
                        'Time': f"OUT at {unpaired_out_time.strftime('%H:%M')} (Missing IN)",
                        'Duration (hours)': None,
                        'Raw_IN': None, # No matching IN
                        'Raw_OUT': unpaired_out_time
                    })
            
            # Add a SUMMARY ROW for the day in the detailed view
            processed_records.append({
                'Date': date,
                'Employee_Key': emp_key,
                'User ID': user_id,
                'Name': user_name,
                'Department': dept, # Normalized Dept
                'Type': 'Daily Total',
                'Info': 'Full Day (First IN - Last OUT)',
                'Time': f"{first_in_absolute.strftime('%H:%M')} - {last_out_absolute.strftime('%H:%M')}",
                'Duration (hours)': round(gross_total_hours, 2),
                'Raw_IN': first_in_absolute,
                'Raw_OUT': last_out_absolute
            })
            
            # Calculate metrics for Summary
            total_session_hours = sum(p['duration'] for p in pairs)
            unpaired_cnt = (len(in_events) - len(pairs)) + (len(out_events) - len(pairs))
            
            # Determine if any issue is present (unpaired sessions or sequential punches)
            has_unpaired_sessions = unpaired_cnt > 0
            has_sequential_punches = len(tailgate_flags) > 0
            has_any_issue = has_unpaired_sessions or has_sequential_punches

            # Decision for Total Hours in Summary (Based on Request: First IN - Last OUT if issue is present)
            if has_any_issue:
                # If any issue, report Gross Hours (First IN - Last OUT)
                summary_hours = gross_total_hours
            else:
                # If clean, report Total Session Hours
                summary_hours = total_session_hours
            
            # Update Employee Summary
            employee_daily_summary.append({
                'Date': date,
                'Employee_Key': emp_key,
                'User ID': user_id,
                'Name': user_name,
                'Department': dept, # Normalized Dept
                'Total Sessions': len(pairs),
                'First IN': first_in_absolute.time(),
                'Last OUT': last_out_absolute.time(),
                'Total Hours': round(summary_hours, 2), 
                'IN Events': len(in_events),
                'OUT Events': len(out_events),
                'Unpaired IN': max(0, len(in_events) - len(pairs)),
                'Unpaired OUT': max(0, len(out_events) - len(pairs)),
                'Has Issue': has_any_issue 
            })
    
    # Create DataFrames
    detailed_df = pd.DataFrame(processed_records) if processed_records else pd.DataFrame()
    
    # Sort detailed DF so that sessions and missing punches appear chronologically
    if not detailed_df.empty:
        # Create a temporary sorting column that coalesces Raw_IN and Raw_OUT
        detailed_df['Sort_Time'] = detailed_df['Raw_IN'].combine_first(detailed_df['Raw_OUT'])
        detailed_df = detailed_df.sort_values(['Date', 'Sort_Time']).drop(columns=['Sort_Time'])

    summary_df = pd.DataFrame(employee_daily_summary) if employee_daily_summary else pd.DataFrame()
    
    return detailed_df, summary_df