import streamlit as st
def create_employee_mapping(attendance_df, shift_schedule):
    """
    Create mapping with SMART DEPARTMENT ALIASING and ROBUST FUZZY NAME MATCHING.
    Includes ID CONFLICT GUARD to prevent matching different people with similar names
    (e.g., Pramod-10550 vs Pramod Ramamurthy-10388).
    """
    employee_mapping = {}
    
    # 1. Init Employees
    attendance_employees = {}
    if not attendance_df.empty:
        for _, row in attendance_df.iterrows():
            user_id = row['User ID']
            name = row['Name']
            key = f"{user_id}_{name}" if user_id else name
            if key not in attendance_employees:
                attendance_employees[key] = {
                    'name': name, 'user_id': user_id, 
                    'department': row['Department'], 'source': 'attendance'
                }
    
    schedule_employees = {}
    if shift_schedule:
        for date_schedule in shift_schedule.values():
            for emp_key, emp_info in date_schedule.items():
                if emp_key not in schedule_employees:
                    schedule_employees[emp_key] = {
                        'name': emp_info['name'], 'user_id': emp_info['user_id'],
                        'department': emp_info.get('department', 'Unassigned'), 'source': 'schedule'
                    }

    # --- MATCHING LOGIC ---
    
    dept_alias_map = {}

    def create_entry(att_k, sched_k, m_type, note=''):
        att_emp = attendance_employees[att_k]
        sched_emp = schedule_employees[sched_k]
        
        # LEARN MAPPING: Attendance File Dept -> Schedule Dept
        source_dept = att_emp['department']
        target_dept = sched_emp['department']
        if source_dept != target_dept:
            dept_alias_map[source_dept] = target_dept
            
        return {
            'schedule_key': sched_k, 'match_type': m_type,
            'attendance_name': att_emp['name'], 'attendance_id': att_emp['user_id'],
            'department': target_dept,  # Always use Schedule Dept Name
            'schedule_name': sched_emp['name'], 'schedule_id': sched_emp['user_id'],
            'note': note
        }

    # Helper for Name Normalization
    def normalize_name_basic(n):
        if not n: return ""
        return str(n).replace('.', ' ').strip().lower()

    # 1. Exact Match (ID + Name)
    for att_key, att_emp in attendance_employees.items():
        for sched_key, sched_emp in schedule_employees.items():
            if att_emp['user_id'] and sched_emp['user_id'] and att_emp['name'] == sched_emp['name'] and att_emp['user_id'] == sched_emp['user_id']:
                employee_mapping[att_key] = create_entry(att_key, sched_key, 'exact')
                break
    
    # 2. Advanced Fuzzy Name Matching (With ID Conflict Guard)
    for att_key, att_emp in attendance_employees.items():
        if att_key not in employee_mapping:
            att_norm = normalize_name_basic(att_emp['name'])
            att_parts = set(att_norm.split())
            att_id = str(att_emp['user_id']).strip() # Get Attendance ID
            
            best_match_key = None
            best_match_score = 0
            
            for sched_key, sched_emp in schedule_employees.items():
                # --- NEW GUARD: ID CONFLICT CHECK ---
                # If both have IDs and they differ, strictly SKIP this candidate.
                sched_id = str(sched_emp['user_id']).strip()
                if att_id and sched_id and att_id != sched_id:
                    continue # Different people (e.g. 10388 != 10550), skip fuzzy match
                # ------------------------------------

                sched_norm = normalize_name_basic(sched_emp['name'])
                sched_parts = set(sched_norm.split())
                
                # Check 1: Sorted Match (e.g. "Maheshwaran S" == "S Maheshwaran")
                if sorted(list(att_parts)) == sorted(list(sched_parts)):
                     best_match_key = sched_key
                     best_match_score = 100
                     break # Stop searching, this is a very strong match

                # Check 2: Subset Match (e.g. "Uma" is in "Uma Srinivas")
                if att_parts.issubset(sched_parts) or sched_parts.issubset(att_parts):
                     # Prioritize matches where at least one significant part (len > 2) matches
                     common = att_parts.intersection(sched_parts)
                     if any(len(p) > 1 for p in common):
                         best_match_key = sched_key
                         best_match_score = 90
                         # Don't break yet, exact sorted match might be later
            
            if best_match_key:
                employee_mapping[att_key] = create_entry(att_key, best_match_key, 'name_only', 'Matched by fuzzy logic')

    # 3. ID Match
    for att_key, att_emp in attendance_employees.items():
        if att_key not in employee_mapping:
            for sched_key, sched_emp in schedule_employees.items():
                if att_emp['user_id'] and sched_emp['user_id'] and att_emp['user_id'] == sched_emp['user_id']:
                    employee_mapping[att_key] = create_entry(att_key, sched_key, 'id_only', 'Matched by ID')
                    break
    
    # 4. Unmatched Attendance
    for att_key in attendance_employees:
        if att_key not in employee_mapping:
            original_dept = attendance_employees[att_key]['department']
            final_dept = dept_alias_map.get(original_dept, original_dept)
            
            employee_mapping[att_key] = {
                'schedule_key': None, 'match_type': 'no_match',
                'attendance_name': attendance_employees[att_key]['name'],
                'attendance_id': attendance_employees[att_key]['user_id'],
                'department': final_dept,
                'note': 'No matching schedule found'
            }
    
    # 5. Schedule Only
    for sched_key, sched_emp in schedule_employees.items():
        found = False
        for mapping in employee_mapping.values():
            if mapping.get('schedule_key') == sched_key:
                found = True; break
        
        if not found:
            key = f"schedule_{sched_key}"
            employee_mapping[key] = {
                'schedule_key': sched_key, 'match_type': 'schedule_only',
                'schedule_name': sched_emp['name'], 'schedule_id': sched_emp['user_id'],
                'department': sched_emp.get('department', 'Unassigned'),
                'note': 'Only in schedule'
            }
    
    st.session_state.match_stats = {
        'exact_matches': sum(1 for m in employee_mapping.values() if m['match_type']=='exact'),
        'total_attendance': len(attendance_employees),
        'total_schedule': len(schedule_employees)
    }
            
    return employee_mapping