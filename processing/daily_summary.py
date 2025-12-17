import pandas as pd
import numpy as np
from datetime import datetime, timedelta
def create_daily_attendance_summary(df):
    """Create daily attendance summary for comparison with shift schedule"""
    if df is None or df.empty:
        return pd.DataFrame()
    
    df_clean = df.copy()
    
    # Ensure Date is datetime
    if not pd.api.types.is_datetime64_any_dtype(df_clean['Date']):
        df_clean['Date'] = pd.to_datetime(df_clean['Date'], errors='coerce')
    
    df_clean = df_clean.dropna(subset=['Date', 'Punch Time'])
    
    daily_summary = []
    
    # Group by Key, Date AND Department to preserve dept info
    for (emp_key, date, dept), group in df_clean.groupby(['Employee_Key', 'Date', 'Department']):
        name = group['Name'].iloc[0] if 'Name' in group.columns and not group.empty else ''
        user_id = group['User ID'].iloc[0] if 'User ID' in group.columns and not group.empty else ''
        
        # Get all punches to find absolute First IN and Last OUT
        all_punches = sorted(group['Punch Time'].tolist())
        
        first_in = all_punches[0] if all_punches else None
        last_out = all_punches[-1] if all_punches else None
        
        total_hours = 0
        if first_in and last_out and first_in < last_out:
            total_hours = (last_out - first_in).total_seconds() / 3600
        
        in_events = group[group['I/O Type'] == 'IN']['Punch Time'].tolist()
        out_events = group[group['I/O Type'] == 'OUT']['Punch Time'].tolist()
        
        in_times = [t.time().strftime('%H:%M:%S') for t in in_events] if in_events else []
        out_times = [t.time().strftime('%H:%M:%S') for t in out_events] if out_events else []
        
        daily_summary.append({
            'Date': date,
            'Date_Str': date.strftime('%Y-%m-%d'),
            'Employee_Key': emp_key,
            'User ID': user_id,
            'Name': name,
            'Department': dept,
            'First IN': first_in.time() if first_in else None,
            'Last OUT': last_out.time() if last_out else None,
            'Total Hours': round(total_hours, 2),
            'IN Count': len(in_events),
            'OUT Count': len(out_events),
            'IN Times': ', '.join(in_times) if in_times else 'No IN',
            'OUT Times': ', '.join(out_times) if out_events else 'No OUT',
            'Present': len(all_punches) > 0 # Present if any punch exists
        })
    
    return pd.DataFrame(daily_summary)