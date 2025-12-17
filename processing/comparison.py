from config.settings import SHIFT_TIMINGS

import pandas as pd
from datetime import datetime, timedelta, time
from typing import Dict, Any
import numpy as np
def compare_attendance_with_schedule(attendance_daily, shift_schedule, employee_mapping, deviation_config):
    """Compare attendance data with shift schedule using employee mapping and deviation configuration"""
    
    if attendance_daily.empty or not shift_schedule:
        return pd.DataFrame()
    
    # Load dynamic config
    major_dev_hours = deviation_config.get('MAJOR_DEVIATION_THRESHOLD_HOURS', 4)
    major_dev_minutes = major_dev_hours * 60
    
    comparison_results = []
    
    # Get all unique dates
    all_dates = set()
    
    # Add dates from attendance
    if not attendance_daily.empty:
        all_dates.update(attendance_daily['Date_Str'].unique())
    
    # Add dates from shift schedule
    if shift_schedule:
        all_dates.update(shift_schedule.keys())
    
    # Sort dates properly
    all_dates = sorted(list(all_dates))
    
    for date_str in all_dates:
        try:
            date_obj = pd.to_datetime(date_str)
            day_of_week = date_obj.strftime('%A')
            
            scheduled_employees = shift_schedule.get(date_str, {})
            date_attendance = attendance_daily[attendance_daily['Date_Str'] == date_str]
            
            # Process all employees from attendance
            for _, att_row in date_attendance.iterrows():
                att_emp_key = att_row['Employee_Key']
                att_name = att_row['Name']
                att_user_id = att_row['User ID']
                
                # Get mapping info
                mapping_info = employee_mapping.get(att_emp_key, {})
                schedule_key = mapping_info.get('schedule_key')
                
                # USE MAPPED DEPT (Overrides raw attendance dept for consistency)
                mapped_dept = mapping_info.get('department', att_row['Department'])
                
                match_type = mapping_info.get('match_type', 'no_match')
                
                # Get schedule info if matched
                if schedule_key and schedule_key in scheduled_employees:
                    schedule_info = scheduled_employees[schedule_key]
                    work_type = schedule_info.get('work_type', '')
                    shift_type = schedule_info.get('shift_type', '')
                    sched_name = schedule_info.get('name', '')
                    sched_user_id = schedule_info.get('user_id', '')
                else:
                    # No schedule for this employee on this date
                    work_type = 'NO_SCHEDULE'
                    shift_type = ''
                    sched_name = ''
                    sched_user_id = ''
                
                # Get attendance info
                present = att_row['Present']
                first_in = att_row['First IN']
                last_out = att_row['Last OUT']
                in_times = att_row['IN Times']
                out_times = att_row['OUT Times']
                total_hours = att_row['Total Hours']
                
                # Initialize status variables
                status = 'UNKNOWN'
                late_minutes = 0
                shift_compliance = ''
                compliance = 'N/A'
                match_note = mapping_info.get('note', '')
                
                if work_type == 'WFO':
                    if present:
                        if shift_type and first_in:
                            shift_timing = SHIFT_TIMINGS.get(shift_type, {})
                            
                            if shift_timing:
                                
                                shift_start = shift_timing['start_time']
                                grace_period = shift_timing.get('grace_period', 15)
                                
                                first_in_dt = datetime.combine(date_obj.date(), first_in)
                                shift_dt = datetime.combine(date_obj.date(), shift_start)
                                
                                # --- 1. Determine Scheduled Shift Datetime Boundaries ---
                                
                                # Adjust shift start datetime for overnight shifts
                                is_overnight = shift_timing.get('overnight', False)
                                if is_overnight and first_in < time(12, 0):
                                    # If Night shift is scheduled, and punch is morning, shift started yesterday
                                    shift_dt = datetime.combine(date_obj.date() - timedelta(days=1), shift_start)

                                # Define the boundary windows for the shift based on dynamic config
                                major_early_dt = shift_dt - timedelta(minutes=major_dev_minutes)
                                major_late_dt = shift_dt + timedelta(minutes=major_dev_minutes)

                                # --- 2. Check for SHIFT MISMATCH (Major Deviation) ---
                                
                                # SHIFT_MISMATCH occurs if the punch time is outside the MAJOR_DEVIATION window
                                is_major_mismatch = (first_in_dt < major_early_dt) or (first_in_dt > major_late_dt)
                                
                                if is_major_mismatch:
                                    status = f'SHIFT_MISMATCH - {shift_type}'
                                    shift_compliance = (
                                        f"Major Deviation (> {major_dev_hours} hrs). Scheduled {shift_type} at {shift_start.strftime('%H:%M')}, "
                                        f"but Punched IN at {first_in.strftime('%H:%M')}."
                                    )
                                    # Calculate actual minutes deviation for display in SHIFT MISMATCH card
                                    late_minutes = (first_in_dt - shift_dt).total_seconds() / 60 
                                    compliance = 'NON-COMPLIANT'
                                
                                else:
                                    # --- 3. Standard LATE/ON TIME Check (Minor Deviation) ---
                                    
                                    # Calculate difference relative to shift start (adjusted shift_dt)
                                    late_minutes_calc = (first_in_dt - shift_dt).total_seconds() / 60
                                    
                                    if late_minutes_calc <= grace_period:
                                        status = 'PRESENT - ON TIME'
                                        shift_compliance = f'On time for {shift_type} shift'
                                        compliance = 'COMPLIANT'
                                    else:
                                        status = f'PRESENT - LATE ({int(late_minutes_calc)} min)'
                                        shift_compliance = f'{int(late_minutes_calc)} min late for {shift_type} shift'
                                        compliance = 'NON-COMPLIANT'
                                    
                                    late_minutes = late_minutes_calc if late_minutes_calc > 0 else 0
                                    
                            else:
                                status = 'PRESENT - SHIFT UNKNOWN'
                                shift_compliance = 'Shift timing not defined'
                                compliance = 'N/A'
                        else:
                            status = 'PRESENT - NO SHIFT INFO'
                            shift_compliance = 'No shift information'
                            compliance = 'N/A'
                    else:
                        status = 'ABSENT'
                        shift_compliance = f'Not present for {shift_type if shift_type else "WFO"} shift'
                        compliance = 'NON-COMPLIANT'
                elif work_type in ['LEAVE', 'WEEKOFF']:
                    status = work_type
                    shift_compliance = f'On {work_type.lower()}'
                    compliance = 'N/A'
                elif work_type == 'WFH':
                    if present:
                        status = 'WFH - LOGGED'
                        shift_compliance = 'Working from home - logged attendance'
                        compliance = 'COMPLIANT' # Assumed compliant if logged
                    else:
                        status = 'WFH - NO LOGIN'
                        shift_compliance = 'Working from home - no login'
                        compliance = 'N/A'
                elif work_type == 'NO_SCHEDULE':
                    if present:
                        status = 'PRESENT - NO SCHEDULE'
                        shift_compliance = 'No schedule for this date'
                        compliance = 'N/A'
                    else:
                        status = 'NO SCHEDULE DATA'
                        shift_compliance = 'No schedule or attendance data'
                        compliance = 'N/A'
                else:
                    if present:
                        status = 'PRESENT - UNKNOWN TYPE'
                        shift_compliance = 'Unknown work type'
                        compliance = 'N/A'
                    else:
                        status = 'NO DATA'
                        shift_compliance = 'No data available'
                        compliance = 'N/A'
                
                comparison_results.append({
                    'Date': date_obj,
                    'Date_Str': date_str,
                    'Day': day_of_week,
                    'Attendance_Key': att_emp_key,
                    'Schedule_Key': schedule_key if schedule_key else '',
                    'Department': mapped_dept, # Using the merged dept
                    'Match_Type': match_type,
                    'Match_Note': match_note,
                    'Attendance_Name': att_name,
                    'Attendance_ID': att_user_id,
                    'Schedule_Name': sched_name,
                    'Schedule_ID': sched_user_id,
                    'Scheduled_Type': work_type,
                    'Scheduled_Shift': shift_type,
                    'Shift_Start': SHIFT_TIMINGS.get(shift_type, {}).get('start_time', None),
                    'Present': present,
                    'First_IN': first_in,
                    'Last_OUT': last_out,
                    'IN_Times': in_times,
                    'OUT_Times': out_times,
                    'Total_Hours': total_hours,
                    'Status': status,
                    'Shift_Compliance': shift_compliance,
                    'Late_Minutes': late_minutes,
                    'Compliance': compliance
                })
            
            # Add schedule employees not in attendance
            for sched_key, schedule_info in scheduled_employees.items():
                # Check if this schedule employee was processed in attendance
                processed = False
                for result in comparison_results:
                    if result['Schedule_Key'] == sched_key and result['Date_Str'] == date_str:
                        processed = True
                        break
                
                if not processed:
                    # This employee is in schedule but not in attendance
                    work_type = schedule_info.get('work_type', '')
                    shift_type = schedule_info.get('shift_type', '')
                    sched_name = schedule_info.get('name', '')
                    sched_user_id = schedule_info.get('user_id', '')
                    
                    # Find mapping for this schedule employee
                    att_emp_key = None
                    dept = 'Unassigned'
                    match_type = 'schedule_only'
                    for att_key, mapping in employee_mapping.items():
                        if mapping.get('schedule_key') == sched_key:
                            att_emp_key = att_key
                            dept = mapping.get('department', 'Unassigned')
                            match_type = mapping.get('match_type', 'schedule_only')
                            break
                    
                    if work_type == 'WFO':
                        status = 'ABSENT'
                        shift_compliance = f'Not present for {shift_type if shift_type else "WFO"} shift'
                        compliance = 'NON-COMPLIANT'
                    elif work_type in ['LEAVE', 'WEEKOFF', 'WFH']:
                        status = work_type
                        shift_compliance = f'On {work_type.lower()}'
                        compliance = 'N/A'
                    else:
                        status = 'NO ATTENDANCE'
                        shift_compliance = 'In schedule but no attendance'
                        compliance = 'N/A'
                    
                    comparison_results.append({
                        'Date': date_obj,
                        'Date_Str': date_str,
                        'Day': day_of_week,
                        'Attendance_Key': att_emp_key if att_emp_key else '',
                        'Schedule_Key': sched_key,
                        'Department': dept,
                        'Match_Type': match_type,
                        'Match_Note': 'Only in schedule, not in attendance',
                        'Attendance_Name': '',
                        'Attendance_ID': '',
                        'Schedule_Name': sched_name,
                        'Schedule_ID': sched_user_id,
                        'Scheduled_Type': work_type,
                        'Scheduled_Shift': shift_type,
                        'Shift_Start': SHIFT_TIMINGS.get(shift_type, {}).get('start_time', None),
                        'Present': False,
                        'First_IN': None,
                        'Last_OUT': None,
                        'IN_Times': 'No IN',
                        'OUT_Times': 'No OUT',
                        'Total_Hours': 0,
                        'Status': status,
                        'Shift_Compliance': shift_compliance,
                        'Late_Minutes': 0,
                        'Compliance': compliance
                    })
        
        except Exception as e:
            continue
    
    return pd.DataFrame(comparison_results)