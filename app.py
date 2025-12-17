import streamlit as st
import os
from config.styles import load_css
from core.session import init_session
from core.utils import get_department_from_filename
from parsing.attendance_parser import parse_attendance_file
from parsing.shift_parser import parse_shift_schedule_file
from reports.weekly_late import create_weekly_late_matrix
from mapping.employee_mapping import create_employee_mapping
from processing.attendance_processing import process_attendance_data
from processing.daily_summary import create_daily_attendance_summary
from processing.comparison import compare_attendance_with_schedule
from reports.weekly_attendance import create_weekly_attendance_matrix
from ui.metrics import display_metrics, display_comparison_metrics
from ui.date_view import display_date_comparison
from ai.chatbot_ui import render_chatbot_interface
import streamlit as st
from core.session import init_session
from config.styles import load_css
from ai.chatbot_ui import render_chatbot_interface
from reports.executive_report import generate_layout_c_report
import pandas as pd
import io
import re
import datetime
import numpy as np
import base64
import matplotlib.pyplot as plt
from core.session import init_session
from config.styles import load_css
from processing.comparison import compare_attendance_with_schedule
from ui.metrics import display_comparison_metrics
import utils
from datetime import datetime
from reports.weekly_tailgating import create_weekly_tailgating_matrix
from ui.grids import render_employee_grid
def main():
    load_css()
    init_session()
    # Title
    st.markdown('<h1 class="main-header">Employee Attendance Analysis System</h1>', unsafe_allow_html=True)
    
    # Sidebar for file upload
    with st.sidebar:
        st.markdown("### File Upload")
        
        # Attendance file upload (Multiple)
        st.markdown("**1. Attendance Files (Multiple)**")
        att_files = st.file_uploader(
            "Upload Attendance Excel(s)",
            type=['xls', 'xlsx'],
            help="Upload one or more IN/OUT punch time files (e.g. IT.xls, HR.xls)",
            accept_multiple_files=True,
            key="attendance_uploader"
        )
        
        # Shift schedule file upload (Multiple)
        st.markdown("**2. Shift Schedule Files (Multiple)**")
        shift_files = st.file_uploader(
            "Upload Shift Schedule(s)",
            type=['xls', 'xlsx'],
            help="Upload daily roster(s)",
            accept_multiple_files=True,
            key="shift_uploader"
        )

        
        # Process button
        import os
        if att_files and shift_files:
            if st.button("Process All Files", type="primary", use_container_width=True):
                with st.spinner("Processing files and matching employees..."):
                    
                    # 1. PARSE ATTENDANCE FILES (Multiple)
                    all_att_dfs = []
                    for f in att_files:
                        dept_name = get_department_from_filename(f.name)
                        df = parse_attendance_file(f, dept_name)
                        if df is not None and not df.empty:
                            all_att_dfs.append(df)
                    
                    if all_att_dfs:
                        # Concatenate all departmental data into one Master Attendance DF
                        master_attendance_df = pd.concat(all_att_dfs, ignore_index=True)
                        
                        # 2. PARSE SHIFT FILES (Multiple)
                        master_shift_schedule = {}
                        for f in shift_files:
                            sched = parse_shift_schedule_file(f)
                            if sched:
                                # Merge into master dictionary
                                for date_str, emps in sched.items():
                                    if date_str not in master_shift_schedule:
                                        master_shift_schedule[date_str] = {}
                                    
                                    # We can inject department info here if needed
                                    dept_name = get_department_from_filename(f.name)
                                    for k, v in emps.items():
                                        v['department'] = dept_name
                                        master_shift_schedule[date_str][k] = v

                        if master_shift_schedule:
                            # 3. Create employee mapping
                            employee_mapping = create_employee_mapping(master_attendance_df, master_shift_schedule)
                            st.session_state.employee_mapping = employee_mapping
                            
                            # 4. Process attendance data
                            detailed_df, summary_df = process_attendance_data(master_attendance_df, employee_mapping)
                            
                            if detailed_df is not None and not detailed_df.empty:
                                # Create daily attendance summary
                                attendance_daily = create_daily_attendance_summary(master_attendance_df)
                                
                                # Compare attendance with shift schedule
                                comparison_data = compare_attendance_with_schedule(
                                    attendance_daily, 
                                    master_shift_schedule, 
                                    employee_mapping, 
                                    st.session_state.deviation_config
                                )
                                
                                # Store in session state
                                st.session_state.processed_data = detailed_df
                                st.session_state.employee_summary = summary_df
                                st.session_state.attendance_daily = attendance_daily
                                st.session_state.shift_schedule = master_shift_schedule
                                st.session_state.comparison_data = comparison_data
                                st.session_state.files_processed = True
                                
                                st.success(f"Successfully processed {len(att_files)} attendance files and {len(shift_files)} shift files! Merged duplicate departments.")
                            else:
                                st.error("Failed to process attendance data")
                        else:
                            st.error("Failed to parse shift schedule file(s)")
                    else:
                        st.error("Failed to parse attendance file(s) or files are empty")
        
        # Reset button
        if st.session_state.get('files_processed', False):
            st.markdown("---")
            if st.button("🔄 Reset & Upload New Files", use_container_width=True):
                for key in ['processed_data', 'employee_summary', 'raw_data', 
                          'attendance_daily', 'shift_schedule', 'comparison_data',
                          'employee_mapping', 'files_processed', 'match_stats']:
                    if key in st.session_state:
                        st.session_state[key] = None
                st.session_state.deviation_config = SHIFT_DEVIATION_CONFIG.copy() # Reset config
                st.rerun()
    
    # Main content area
    if not st.session_state.get('files_processed', False):
        if not att_files and not shift_files:
            st.info("👈 **Please upload both files using the sidebar to begin**")
        elif att_files and not shift_files:
            st.info("📄 **Attendance file(s) uploaded.** Please upload shift schedule file(s).")
        elif shift_files and not att_files:
            st.info("📅 **Shift schedule(s) uploaded.** Please upload attendance file(s).")
        else:
            st.info("📋 **Files uploaded.** Click 'Process All Files' to analyze.")
    else:
        # --- NEW: DEPARTMENT FILTER ---
        st.markdown("## 🔍 Global Filter")
        all_depts = sorted(st.session_state.comparison_data['Department'].unique().astype(str))
        selected_dept_filter = st.selectbox("🏢 Select Department:", ["All Departments"] + all_depts)
        
        # --- FILTER DATASETS BASED ON SELECTION ---
        if selected_dept_filter != "All Departments":
            filtered_comparison = st.session_state.comparison_data[st.session_state.comparison_data['Department'] == selected_dept_filter]
            filtered_processed = st.session_state.processed_data[st.session_state.processed_data['Department'] == selected_dept_filter]
            filtered_summary = st.session_state.employee_summary[st.session_state.employee_summary['Department'] == selected_dept_filter]
        else:
            filtered_comparison = st.session_state.comparison_data
            filtered_processed = st.session_state.processed_data
            filtered_summary = st.session_state.employee_summary

        st.markdown(f"## 📊 Analysis Results: {selected_dept_filter}")

        # =============================================================================
        # 1. HELPER FUNCTIONS (DEFINED FIRST TO AVOID NAME ERRORS)
        # =============================================================================
        from openpyxl.styles import PatternFill
        
        def normalize_name_semantic(name):
            """Advanced Semantic Normalization to fix duplicates."""
            if pd.isna(name) or str(name).strip() == '': return ""
            n = str(name).upper().strip()
            
            # Remove system prefixes
            for prefix in ['SCHEDULE_', 'INT', 'EMP', 'ID']:
                if n.startswith(prefix): 
                    n = re.sub(rf"^{prefix}\d*[_ -]?", "", n)

            n = re.sub(r"\d+", "", n)
            n = re.sub(r"\(.*?\)", "", n)
            n = re.sub(r"[-._]", " ", n)
            
            words = [w for w in n.split() if len(w) > 0]
            return " ".join(sorted(words))

        def get_roster_data_row(row, date_key):
            """Finds Roster info using Fuzzy/Smart match."""
            default_res = {
                'Department': row.get('Department', ''), 
                'Scheduled_Type': '', 
                'Scheduled_Shift': '',
                'Found': False
            }
            
            if 'shift_schedule' not in st.session_state: return default_res
            if date_key not in st.session_state.shift_schedule: return default_res
            
            day_schedule = st.session_state.shift_schedule[date_key]
            keys = [row.get('Schedule_Name'), row.get('Attendance_Name'), row.get('Attendance_Key'), row.get('Schedule_Key')]
            
            # 1. Exact Match
            for k in keys:
                if k and k in day_schedule:
                    d = day_schedule[k]
                    return {
                        'Department': row.get('Department', ''),
                        'Scheduled_Type': d.get('shift_type', ''),
                        'Scheduled_Shift': d.get('raw_value', ''),
                        'Found': True
                    }

            # 2. Semantic Match
            norm_targets = [normalize_name_semantic(k) for k in keys if k]
            norm_targets = [t for t in norm_targets if len(t) > 2]
            
            for r_key, r_data in day_schedule.items():
                r_norm = normalize_name_semantic(r_key)
                if len(r_norm) > 2 and r_norm in norm_targets:
                     return {
                        'Department': row.get('Department', ''),
                        'Scheduled_Type': r_data.get('shift_type', ''),
                        'Scheduled_Shift': r_data.get('raw_value', ''),
                        'Found': True
                    }
            return default_res

        def create_excel_download(df, sheet_name="Sheet1"):
            """Generates an Excel file with Orange Highlights for Absentees."""
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name=sheet_name)
                worksheet = writer.sheets[sheet_name]
                
                # Define Orange Highlight (for Absentees)
                orange_fill = PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid")
                
                # Apply Conditional Formatting
                # Iterate through rows (starting at row 2 because row 1 is header)
                for i, row_data in enumerate(df.to_dict('records'), start=2):
                    s_type = str(row_data.get('Scheduled_Type', ''))
                    is_present = row_data.get('Present', False)
                    
                    # CONDITION: Scheduled WFO + Absent (False)
                    if s_type == 'WFO' and (is_present is False or str(is_present).lower() == 'false'):
                        # Highlight the entire row
                        for col in range(1, len(df.columns) + 1):
                            worksheet.cell(row=i, column=col).fill = orange_fill

                # Auto-adjust column widths
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except: pass
                    adjusted_width = (max_length + 2)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
            
            output.seek(0)
            return output

        # -------------------------------------------------------------------------
        # 🩹 GLOBAL DATA REPAIR PATCH
        # -------------------------------------------------------------------------
        if 'filtered_comparison' in locals() and not filtered_comparison.empty:
            
            # 1. ROBUST CANONICAL KEY GENERATOR
            def get_global_canonical_key(name):
                if pd.isna(name) or str(name).strip() == '': return ""
                clean = str(name).split('-')[0]
                clean = clean.strip().lower().replace('.', ' ')
                parts = clean.split()
                for p in parts:
                    if len(p) > 1: return p
                return parts[0] if parts else ""

            # 2. BUILD FAST GLOBAL LOOKUP
            global_punch_map = {}
            if 'processed_data' in st.session_state:
                raw_bio_df = st.session_state.processed_data
                for idx, row in raw_bio_df.iterrows():
                    if pd.isna(row['Date']): continue
                    d_key = row['Date'].strftime('%Y-%m-%d')
                    if d_key not in global_punch_map: global_punch_map[d_key] = {}
                    
                    keys_to_index = []
                    if 'Name' in row and pd.notna(row['Name']):
                        keys_to_index.append(get_global_canonical_key(row['Name']))
                    if 'User ID' in row and pd.notna(row['User ID']):
                        keys_to_index.append(str(row['User ID']).strip())
                    
                    t_val = row.get('Time') 
                    if not isinstance(t_val, datetime):
                        try: t_val = pd.to_datetime(t_val)
                        except: t_val = None
                    
                    if t_val:
                        for k in keys_to_index:
                            if k:
                                if k not in global_punch_map[d_key] or t_val < global_punch_map[d_key][k]['First_IN']:
                                    global_punch_map[d_key][k] = {'First_IN': t_val, 'Name': row.get('Name')}

            # 3. APPLY REPAIR
            def repair_global_row(row):
                if pd.notna(row.get('Scheduled_Shift')):
                    row['Scheduled_Shift'] = str(row['Scheduled_Shift']).split(' - ')[0].strip()

                if pd.isna(row.get('First_IN')):
                    date_str = row['Date'].strftime('%Y-%m-%d')
                    
                    if date_str in global_punch_map:
                        candidates = [row.get('Schedule_Name'), row.get('Attendance_Key')]
                        found_punch = None
                        
                        for cand in candidates:
                            c_key = get_global_canonical_key(cand)
                            if c_key and c_key in global_punch_map[date_str]:
                                found_punch = global_punch_map[date_str][c_key]
                                break
                        
                        if not found_punch:
                            id_match = re.search(r'(INT\d+)', str(row.get('Schedule_Name', '')))
                            if id_match:
                                uid = id_match.group(1)
                                if uid in global_punch_map[date_str]:
                                    found_punch = global_punch_map[date_str][uid]

                        if found_punch:
                            row['First_IN'] = found_punch['First_IN']
                            row['Attendance_Name'] = found_punch['Name'] 
                            row['Status'] = 'Present'
                            row['Present'] = True 
                            
                return row

            filtered_comparison = filtered_comparison.apply(repair_global_row, axis=1)
            
            if 'download_data' in locals():
                download_data = filtered_comparison.copy()
                
        # -------------------------------------------------------------------------
        # END GLOBAL PATCH
        # -------------------------------------------------------------------------

        tab1, tab2, tab3, tab4 = st.tabs([
            "📅 Attendance vs Schedule", 
            "⏱️ Late Analysis",
            "🚨 Tailgating Analysis", 
            "🤖 AI Data Analyst"
        ])

        # --- TAB 1: ATTENDANCE VS SCHEDULE ---
        with tab1:
            st.markdown("### 📋 Attendance vs Schedule Details")
            
            if filtered_comparison is not None and not filtered_comparison.empty:
                col1, col2 = st.columns(2)
                with col1:
                    unique_dates = sorted(filtered_comparison['Date_Str'].unique(), key=lambda x: pd.to_datetime(x))
                    
                    # --- UPDATED: Default to "Select a date" ---
                    date_options = ["Select a date"] + unique_dates
                    selected_date = st.selectbox("Select Date:", options=date_options, index=0, key="tab1_date_select")
                    
                with col2:
                    work_types = sorted(filtered_comparison['Scheduled_Type'].unique())
                    selected_work_type = st.multiselect("Work Type:", options=work_types, default=work_types, key="tab1_work_type")
                
                st.markdown("---")
                
                filtered_table = filtered_comparison.copy()
                
                # Filter by Date (Handle "Select a date" placeholder)
                if selected_date and selected_date != "Select a date":
                    filtered_table = filtered_table[filtered_table['Date_Str'] == selected_date]
                elif selected_date == "Select a date":
                    # Force empty dataframe if placeholder is selected
                    filtered_table = pd.DataFrame() 
                
                if selected_work_type and not filtered_table.empty:
                    filtered_table = filtered_table[filtered_table['Scheduled_Type'].isin(selected_work_type)]
                
                if not filtered_table.empty:
                    
                    # ==========================================
                    # 1. DAILY INSIGHTS & LIST (MOVED TO TOP)
                    # ==========================================
                    
                    # Recalculate daily data for the selected date
                    daily_data_t1 = filtered_comparison[filtered_comparison['Date_Str'] == selected_date].copy()
                    
                    if 'shift_schedule' in st.session_state:
                         daily_data_t1['Roster_Shift'] = daily_data_t1.apply(lambda r: get_roster_data_row(r, r['Date_Str'])['Scheduled_Shift'], axis=1)
                         exclusion_mask = daily_data_t1['Roster_Shift'].str.contains(r'Comp\s*Off|Leave|Holiday', case=False, regex=True, na=False)
                    else:
                         exclusion_mask = daily_data_t1['Scheduled_Shift'].str.contains(r'Comp\s*Off|Leave|Holiday', case=False, regex=True, na=False)
                    
                    wfo_candidates = daily_data_t1[(daily_data_t1['Scheduled_Type'] == 'WFO') & (~exclusion_mask)]
                    expected_wfo = len(wfo_candidates)
                    actual_present_filtered = daily_data_t1[(daily_data_t1['Present'] == True) & (daily_data_t1['Scheduled_Type'] != 'NO_SCHEDULE')]
                    actual_present = len(actual_present_filtered)
                    diff = actual_present - expected_wfo
                    
                    st.markdown("#### 💡 Daily Insights")
                    m1, m2, m3 = st.columns(3)
                    with m1: st.metric("📅 Expected Count (WFO)", expected_wfo)
                    with m2: st.metric("🏢 Actually at Office", actual_present, delta=diff)
                    with m3:
                        if diff < 0: st.metric("⚠️ Shortfall / Absent", abs(diff), delta_color="inverse")
                        elif diff > 0: st.metric("✅ Surplus / Extra", diff)
                        else: st.metric("✨ Perfect Match", "0")

                    st.markdown("#### 📝 Daily Attendance List")
                    checklist_df = daily_data_t1[
                        (daily_data_t1['Scheduled_Type'] != 'NO_SCHEDULE') & 
                        ((daily_data_t1['Scheduled_Type'] != 'WEEKOFF') | (daily_data_t1['Present'] == True)) &
                        (~exclusion_mask)
                    ].copy()
                    
                    if not checklist_df.empty:
                        if 'shift_schedule' in st.session_state:
                             checklist_df['Scheduled_Shift'] = checklist_df.apply(lambda r: get_roster_data_row(r, r['Date_Str'])['Scheduled_Shift'], axis=1)

                        checklist_df['Display_Name'] = checklist_df.apply(lambda x: x['Attendance_Name'] if x['Attendance_Name'] else x['Schedule_Name'], axis=1)
                        def get_shift_display(row):
                            if row['Scheduled_Type'] == 'WFO': return row['Scheduled_Shift'] if row['Scheduled_Shift'] else 'General'
                            return row['Scheduled_Type']
                        checklist_df['Shift_Display'] = checklist_df.apply(get_shift_display, axis=1)
                        checklist_df['Is_Present_Text'] = checklist_df['Present'].apply(lambda x: "Yes" if x else "No")
                        checklist_final = checklist_df[['Display_Name', 'Shift_Display', 'Is_Present_Text']].sort_values('Display_Name')
                        
                        checklist_final['Canon'] = checklist_final['Display_Name'].apply(normalize_name_semantic)
                        checklist_final = checklist_final.drop_duplicates(subset=['Canon'])
                        checklist_final = checklist_final.drop(columns=['Canon'])

                        def color_checklist(row):
                            if row['Is_Present_Text'] == 'Yes': return ['background-color: #064e3b'] * len(row)
                            else: return ['background-color: #660033'] * len(row)
                        st.dataframe(checklist_final.style.apply(color_checklist, axis=1), use_container_width=True, hide_index=True)
                    else:
                        st.info("No scheduled employees found.")
                    
                    st.markdown("---")

                    # ==========================================
                    # 2. DATE & CARDS (MOVED BELOW)
                    # ==========================================
                    display_date_comparison(filtered_comparison, selected_date)
                    
                    st.markdown("---")
                    
                    # ==========================================
                    # 3. DOWNLOAD REPORTS
                    # ==========================================
                    
                    # Define Excel Generator Function
                    def create_daily_report_excel(df):
                        """Generates a 2-sheet Excel with Borders and Dark Blue Headers."""
                        from openpyxl.styles import PatternFill, Font, Border, Side
                        
                        output = io.BytesIO()
                        with pd.ExcelWriter(output, engine='openpyxl') as writer:
                            
                            thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
                            header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Dark Blue
                            header_font = Font(color="FFFFFF", bold=True)
                            
                            # --- SHEET 1: ABSENTEES ---
                            absentee_mask = (df['Scheduled_Type'] == 'WFO') & ((df['Present'] == False) | (df['Present'].astype(str).str.lower() == 'false'))
                            absentees_df = df[absentee_mask].copy()
                            
                            abs_cols = ['Date', 'Day', 'Attendance_Key', 'Department', 'Scheduled_Type', 'Scheduled_Shift', 'Present']
                            abs_cols = [c for c in abs_cols if c in absentees_df.columns]
                            absentees_df = absentees_df[abs_cols]
                            
                            absentees_df.to_excel(writer, index=False, sheet_name="Absentees")
                            ws_abs = writer.sheets["Absentees"]
                            
                            for cell in ws_abs[1]:
                                cell.fill = header_fill
                                cell.font = header_font
                                cell.border = thin_border

                            for row in ws_abs.iter_rows(min_row=2):
                                for cell in row:
                                    cell.border = thin_border

                            for column in ws_abs.columns:
                                max_length = 0
                                column_letter = column[0].column_letter
                                for cell in column:
                                    try:
                                        if len(str(cell.value)) > max_length: max_length = len(str(cell.value))
                                    except: pass
                                ws_abs.column_dimensions[column_letter].width = max_length + 2

                            # --- SHEET 2: PRESENT EMPLOYEES ---
                            present_mask = (df['Present'] == True) | (df['Present'].astype(str).str.lower() == 'true')
                            present_df = df[present_mask].copy()
                            
                            present_df.to_excel(writer, index=False, sheet_name="Present")
                            ws_pre = writer.sheets["Present"]
                            
                            for cell in ws_pre[1]:
                                cell.fill = header_fill
                                cell.font = header_font
                                cell.border = thin_border
                            
                            for row in ws_pre.iter_rows(min_row=2):
                                for cell in row:
                                    cell.border = thin_border
                            
                            burgundy_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                            red_font = Font(color="9C0006")
                            
                            try:
                                met_8_idx = list(present_df.columns).index('Met 8 Hrs') + 1
                            except ValueError:
                                met_8_idx = None
                            
                            if met_8_idx:
                                for i, row_data in enumerate(present_df.to_dict('records'), start=2):
                                    if str(row_data.get('Met 8 Hrs', '')).strip() == 'No':
                                        for col in range(1, len(present_df.columns) + 1):
                                            cell = ws_pre.cell(row=i, column=col)
                                            cell.fill = burgundy_fill
                                            cell.font = red_font
                                            cell.border = thin_border
                            
                            for column in ws_pre.columns:
                                max_length = 0
                                column_letter = column[0].column_letter
                                for cell in column:
                                    try:
                                        if len(str(cell.value)) > max_length: max_length = len(str(cell.value))
                                    except: pass
                                ws_pre.column_dimensions[column_letter].width = max_length + 2

                        output.seek(0)
                        return output

                    # Prepare Daily Excel Data
                    export_df = filtered_table.copy()
                    
                    def pre_populate(r):
                        roster = get_roster_data_row(r, r['Date_Str'])
                        raw_shift = str(roster['Scheduled_Shift']) if roster['Scheduled_Shift'] else ""
                        special_keywords = ['leave', 'wfh', 'comp off', 'compoff', 'weekoff', 'holiday']
                        is_special = any(kw in raw_shift.lower() for kw in special_keywords)
                        final_type = roster['Scheduled_Type']
                        if raw_shift and not is_special: final_type = "WFO"
                        return pd.Series({
                            'Date': r['Date_Str'], 'Day': r['Day'], 'Attendance_Key': r.get('Attendance_Key', ''),
                            'Department': r.get('Department', ''), 'Attendance_Name': r.get('Attendance_Name', ''),
                            'Scheduled_Type': final_type, 'Scheduled_Shift': raw_shift,
                            'Total Work Hours': r.get('Total_Hours', 0.0), 'Found_In_Roster': roster['Found']
                        })

                    temp_df = export_df.apply(pre_populate, axis=1)
                    temp_df = temp_df[temp_df['Found_In_Roster'] == True].copy()
                    
                    def should_exclude(row):
                        shift_val = str(row['Scheduled_Shift']).lower()
                        total_hrs = row['Total Work Hours']
                        is_present = (pd.notna(total_hrs) and total_hrs > 0)
                        keywords = ['leave', 'wfh', 'comp off', 'compoff', 'weekoff']
                        is_absence_shift = any(k in shift_val for k in keywords)
                        if is_absence_shift and not is_present: return True
                        return False

                    temp_df['Exclude'] = temp_df.apply(should_exclude, axis=1)
                    temp_df = temp_df[temp_df['Exclude'] == False].copy()
                    
                    daily_excel_data = None
                    if not temp_df.empty:
                        temp_df['Raw_Name'] = temp_df.apply(lambda x: x['Attendance_Name'] if pd.notna(x['Attendance_Name']) and str(x['Attendance_Name']).strip() else x['Attendance_Key'], axis=1)
                        temp_df['Canonical_Name'] = temp_df['Raw_Name'].apply(normalize_name_semantic)
                        
                        def consolidate_rows(group):
                            group = group.sort_values('Attendance_Key', ascending=False)
                            return pd.Series({
                                'Date': group['Date'].iloc[0], 'Day': group['Day'].iloc[0],
                                'Attendance_Key': group['Attendance_Key'].iloc[0], 'Department': group['Department'].iloc[0],
                                'Attendance_Name': group['Attendance_Name'].max(),
                                'Scheduled_Type': group['Scheduled_Type'].replace('', pd.NA).dropna().iloc[0] if not group['Scheduled_Type'].replace('', pd.NA).dropna().empty else '',
                                'Scheduled_Shift': group['Scheduled_Shift'].replace('', pd.NA).dropna().iloc[0] if not group['Scheduled_Shift'].replace('', pd.NA).dropna().empty else '',
                                'Total Work Hours': group['Total Work Hours'].max()
                            })

                        final_data = temp_df.groupby(['Date', 'Canonical_Name']).apply(consolidate_rows).reset_index(drop=True)
                        final_data['Present'] = final_data['Total Work Hours'] > 0
                        final_data['Met 8 Hrs'] = final_data['Total Work Hours'].apply(lambda x: "Yes" if pd.notna(x) and x >= 8 else "No")
                        
                        cols_order = ['Date', 'Day', 'Attendance_Key', 'Department', 'Scheduled_Type', 'Scheduled_Shift', 'Present', 'Total Work Hours', 'Met 8 Hrs']
                        final_data = final_data[cols_order]

                        daily_excel_data = create_daily_report_excel(final_data)

                    # Prepare Weekly Matrix Data
                    weekly_att_file = create_weekly_attendance_matrix(filtered_comparison)

                    st.markdown("#### 📥 Download Reports")
                    d_col1, d_col2 = st.columns(2)
                    
                    with d_col1:
                        if daily_excel_data:
                            st.download_button(
                                label="📥 Download Daily Excel (.xlsx)",
                                data=daily_excel_data,
                                file_name=f"attendance_schedule_{selected_date}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                use_container_width=True
                            )
                        else:
                            st.warning("No daily data available.")
                        
                        st.markdown("---")
                        st.markdown("##### 📊 Executive Report")
                        
                        exec_report_data = generate_layout_c_report(filtered_comparison, filtered_summary)
                        
                        if exec_report_data:
                            st.download_button(
                                label="📥 Download Executive Dashboard (.xlsx)",
                                data=exec_report_data,
                                file_name="Executive_Attendance_Report.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                use_container_width=True,
                                key="exec_download_btn"
                            )
                        else:
                            st.warning("Not enough data for Executive Report.")
                    
                    with d_col2:
                        if weekly_att_file:
                            st.download_button(
                                label="📥 Download Weekly Matrix (.xlsx)",
                                data=weekly_att_file,
                                file_name="Weekly_Attendance_Matrix.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                use_container_width=True
                            )
                        else:
                            st.warning("No weekly data available.")

                else:
                    if selected_date == "Select a date":
                        st.info("👈 **Please select a date above to view details.**")
                    else:
                        st.info("No data matches the selected filters.")
            else:
                st.warning("No data available.")

        # --- TAB 2: DAILY DASHBOARD & LATE ANALYSIS ---
        with tab2:
            st.markdown("### ⏱️ Late Arrivals Analysis")

            if filtered_comparison is not None and not filtered_comparison.empty:
                col_ctrl1, col_ctrl2 = st.columns([2, 1])
                with col_ctrl1:
                    unique_dates = sorted(filtered_comparison['Date_Str'].unique(), key=lambda x: pd.to_datetime(x))
                    
                    # --- UPDATED: Default to "Select a date" ---
                    date_options = ["Select a date"] + unique_dates
                    
                    # Custom format function to handle the placeholder text safely
                    def format_date_option(x):
                        if x == "Select a date": return x
                        try:
                            return f"{x} ({pd.to_datetime(x).strftime('%A')})"
                        except:
                            return str(x)

                    selected_date_tab2 = st.selectbox(
                        "Select Date to Analyze:",
                        options=date_options,
                        format_func=format_date_option,
                        index=0,
                        key="tab2_global_date"
                    )
                with col_ctrl2:
                    grace_time = st.slider("Late Grace Time (Minutes):", 0, 60, 10, 1)

            st.markdown("---")

            if selected_date_tab2 and selected_date_tab2 != "Select a date":
                daily_data = filtered_comparison[filtered_comparison['Date_Str'] == selected_date_tab2].copy()
                
                # Exclusion Mask logic is needed for Late Analysis
                if 'shift_schedule' in st.session_state:
                     daily_data['Roster_Shift'] = daily_data.apply(lambda r: get_roster_data_row(r, r['Date_Str'])['Scheduled_Shift'], axis=1)
                     exclusion_mask = daily_data['Roster_Shift'].str.contains(r'Comp\s*Off|Leave|Holiday', case=False, regex=True, na=False)
                else:
                     exclusion_mask = daily_data['Scheduled_Shift'].str.contains(r'Comp\s*Off|Leave|Holiday', case=False, regex=True, na=False)

                # --- PREPARE DATA FOR DOWNLOADS ---
                download_data = daily_data[
                    (daily_data['Scheduled_Type'] != 'NO_SCHEDULE') & 
                    (~exclusion_mask) & 
                    (daily_data['Present'] == True) &
                    (~daily_data['Status'].str.contains('SHIFT_MISMATCH', case=False, na=False)) &
                    (daily_data['Late_Minutes'] > grace_time)
                ].copy()

                # --- LOGIC INJECTION: Repair Data with Smart Key Matching ---
                def get_smart_key(name):
                    if pd.isna(name) or str(name).strip() == '': return ""
                    parts = str(name).strip().lower().replace('.', ' ').split()
                    for part in parts:
                        if len(part) > 1: return part 
                    return parts[0] if parts else ""

                def repair_late_minutes(row):
                    if 'shift_schedule' in st.session_state:
                        date_key = row['Date_Str']
                        if date_key in st.session_state.shift_schedule:
                            day_roster = st.session_state.shift_schedule[date_key]
                            target = get_smart_key(row.get('Attendance_Name'))
                            found_shift_start = None
                            for r_name, r_info in day_roster.items():
                                if get_smart_key(r_name) == target:
                                    found_shift_start = r_info.get('start_time')
                                    break
                            if found_shift_start and pd.notna(row['First_IN']):
                                try:
                                    if isinstance(found_shift_start, str): s_time = datetime.strptime(found_shift_start, "%H:%M").time()
                                    else: s_time = found_shift_start
                                    shift_dt = datetime.combine(row['Date'], s_time)
                                    diff = (row['First_IN'] - shift_dt).total_seconds() / 60
                                    return diff
                                except: pass
                    return row['Late_Minutes']

                if 'shift_schedule' in st.session_state:
                    download_data['Late_Minutes'] = download_data.apply(repair_late_minutes, axis=1)

                # --- EXPORT BUTTONS SECTION ---
                st.markdown(f"#### 📥 Export Reports")
                col_dl1, col_dl2 = st.columns(2)
                
                # 1. Daily Report Button
                with col_dl1:
                    if not download_data.empty:
                        export_df_tab2 = download_data.copy()
                        def format_late_duration(mins):
                            if mins <= 0: return "0 mins"
                            if mins < 60: return f"{int(mins)} mins"
                            else: return f"{int(mins // 60)} hrs {int(mins % 60)} mins"
                        export_df_tab2['Shift_Compliance'] = export_df_tab2['Late_Minutes'].apply(format_late_duration)
                        if 'shift_schedule' in st.session_state:
                             export_df_tab2['Scheduled_Shift'] = export_df_tab2.apply(lambda r: get_roster_data_row(r, r['Date_Str'])['Scheduled_Shift'], axis=1)

                        cols_tab2 = ['Date_Str', 'Day', 'Attendance_Key', 'Department', 'Attendance_Name', 'Scheduled_Shift', 'First_IN', 'Shift_Compliance', 'Late_Minutes']
                        final_rename_tab2 = {
                            'Date_Str': 'Date', 'Attendance_Name': 'attendance_name', 'Attendance_Key': 'Attendance_key',
                            'Department': 'department', 'Scheduled_Shift': 'scheduled_shift', 'First_IN': 'first_in', 'Shift_Compliance': 'Late By' 
                        }
                        export_final_tab2 = export_df_tab2[cols_tab2].rename(columns=final_rename_tab2)
                        export_final_tab2['Canon'] = export_final_tab2['attendance_name'].apply(normalize_name_semantic)
                        export_final_tab2 = export_final_tab2.drop_duplicates(subset=['Canon']).drop(columns=['Canon'])
                        
                        # Custom Excel Generator
                        def create_late_excel(df, sheet_name="Sheet1"):
                            output = io.BytesIO()
                            from openpyxl.styles import PatternFill, Font, Border, Side, Alignment
                            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                                columns_to_write = [c for c in df.columns if c != 'Late_Minutes']
                                df.to_excel(writer, index=False, sheet_name=sheet_name, columns=columns_to_write)
                                worksheet = writer.sheets[sheet_name]
                                
                                # Styles
                                header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Dark Blue
                                header_font = Font(color="FFFFFF", bold=True)
                                thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
                                
                                # Apply Header Style (Dark Blue)
                                for cell in worksheet[1]:
                                    cell.fill = header_fill
                                    cell.font = header_font
                                    cell.border = thin_border
                                    cell.alignment = Alignment(horizontal='center', vertical='center')

                                # Apply Data Styles (Borders Only)
                                for i, row_data in enumerate(df.to_dict('records'), start=2):
                                    for col_idx, col_name in enumerate(columns_to_write, 1):
                                        cell = worksheet.cell(row=i, column=col_idx)
                                        cell.border = thin_border 
                                
                                # Auto-width
                                for column in worksheet.columns:
                                    max_len = 0
                                    col_letter = column[0].column_letter
                                    for cell in column:
                                        try:
                                            if len(str(cell.value)) > max_len: max_len = len(str(cell.value))
                                        except: pass
                                    worksheet.column_dimensions[col_letter].width = max_len + 2
                            output.seek(0)
                            return output

                        excel_data_tab2 = create_late_excel(export_final_tab2, "Daily_Late_Report")
                        st.download_button(
                            label=f"📥 Download Late Report ({selected_date_tab2})",
                            data=excel_data_tab2,
                            file_name=f"Late_Report_{selected_date_tab2}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True
                        )
                    else:
                        st.info("No late employees found for this date.")

                # 2. Weekly Report Button
                with col_dl2:
                    matrix_excel = create_weekly_late_matrix(filtered_comparison)
                    if matrix_excel:
                        st.download_button(
                            label="📥 Download Weekly Matrix (.xlsx)",
                            data=matrix_excel,
                            file_name="Weekly_Late_Matrix.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True
                        )
                    else:
                        st.info("No data available for weekly matrix.")

                # --- GRAPH SECTION ---
                daily_late_data = download_data[
                    (download_data['Late_Minutes'] < 240)
                ].copy()
                
                st.markdown(f"#### 📅 Top 5 Latecomers on {selected_date_tab2}")
                
                if not daily_late_data.empty:
                    daily_late_data['Canon'] = daily_late_data['Attendance_Name'].apply(normalize_name_semantic)
                    daily_late_data = daily_late_data.drop_duplicates(subset=['Canon'])
                    
                    top_5_day = daily_late_data.sort_values('Late_Minutes', ascending=False).head(5)
                    top_5_day['Late_Hours'] = top_5_day['Late_Minutes'] / 60
                    
                    import matplotlib.pyplot as plt
                    fig, ax = plt.subplots(figsize=(10, 5))
                    
                    names = top_5_day['Attendance_Name'].tolist()
                    hours = top_5_day['Late_Hours'].tolist()
                    minutes_val = top_5_day['Late_Minutes'].tolist() 
                    
                    x_pos = range(len(names))
                    bars = ax.bar(x_pos, hours, color='#EF4444', alpha=0.9, width=0.5)
                    
                    ax.set_xticks(x_pos)
                    ax.set_xticklabels(names, rotation=45, ha='right') 
                    ax.set_ylabel("Late Hours")
                    
                    for bar, mins in zip(bars, minutes_val):
                        height = bar.get_height()
                        if mins <= 59: label_txt = f"{int(mins)}m"
                        else: label_txt = f"{mins/60:.1f}h"
                        ax.text(bar.get_x() + bar.get_width()/2., height, label_txt,
                                ha='center', va='bottom', color='black', fontweight='bold')

                    st.pyplot(fig)

                    st.markdown(f"#### 📋 List of Late Employees (> {grace_time} mins)")
                    display_full_list = daily_late_data.sort_values('Late_Minutes', ascending=False).copy()
                    display_full_list['Punch IN'] = display_full_list['First_IN'].apply(lambda x: x.strftime('%H:%M') if x else '')
                    display_full_list['Duration'] = display_full_list['Late_Minutes'].apply(lambda m: f"{int(m)} min" if m < 60 else f"{int(m//60)}h {int(m%60)}m")
                    st.dataframe(display_full_list[['Attendance_Name', 'Department', 'Scheduled_Shift', 'Punch IN', 'Duration']], hide_index=True)
                else:
                    st.success("🎉 No employees were late by more than the grace period.")

                st.markdown("---")

                # --- INDIVIDUAL LATE HISTORY ---
                selected_dt_obj = pd.to_datetime(selected_date_tab2)
                selected_month_str = selected_dt_obj.strftime('%B %Y')
                
                st.markdown(f"#### 👤 Individual Late History ({selected_month_str})")
                
                roster_names = []
                if 'shift_schedule' in st.session_state:
                    for date_key, emps in st.session_state.shift_schedule.items():
                        if pd.to_datetime(date_key).strftime('%B %Y') == selected_month_str:
                            roster_names.extend(emps.keys())
                    roster_names = sorted(list(set(roster_names)))
                else:
                    roster_names = sorted(filtered_comparison['Schedule_Name'].dropna().unique())

                if roster_names:
                    col_ind1, col_ind2 = st.columns([1, 2])
                    with col_ind1: 
                        selected_emp_late_hist = st.selectbox("Select Employee:", roster_names, key="tab2_ind_late_select")
                    
                    target_key = get_smart_key(selected_emp_late_hist)
                    
                    def check_match(row):
                        bio_key = get_smart_key(row.get('Attendance_Name'))
                        if bio_key == target_key: return True
                        sch_key = get_smart_key(row.get('Schedule_Name'))
                        if sch_key == target_key: return True
                        return False

                    mask_match = filtered_comparison.apply(check_match, axis=1)
                    mask_month = filtered_comparison['Date'].dt.strftime('%B %Y') == selected_month_str
                    
                    emp_data_month = filtered_comparison[mask_match & mask_month].copy()
                    
                    # EXCLUSION LOGIC: Late > 4 hours OR Status is SHIFT_MISMATCH
                    emp_late_records = emp_data_month[
                        (emp_data_month['Scheduled_Type'] == 'WFO') & 
                        (emp_data_month['Present'] == True) & 
                        (emp_data_month['Late_Minutes'] > grace_time) &
                        (emp_data_month['Late_Minutes'] < 240) & 
                        (~emp_data_month['Status'].str.contains('SHIFT_MISMATCH', case=False, na=False))
                    ].copy()
                    
                    m1, m2, m3 = st.columns(3)
                    with m1: st.metric("Times Late", f"{len(emp_late_records)}")
                    with m2: st.metric("Total Duration", f"{int(emp_late_records['Late_Minutes'].sum())} min")
                    with m3: 
                        avg_val = emp_late_records['Late_Minutes'].mean() if len(emp_late_records) > 0 else 0
                        st.metric("Avg Late Duration", f"{int(avg_val)} min")
                    
                    if not emp_late_records.empty:
                        emp_late_records['Date_Str'] = emp_late_records['Date'].dt.strftime('%B %d, %Y')
                        emp_late_records['Actual_IN'] = emp_late_records['First_IN'].apply(lambda x: x.strftime('%H:%M:%S') if pd.notna(x) else '-')
                        emp_late_records['Duration_Fmt'] = emp_late_records['Late_Minutes'].apply(lambda m: f"{int(m)} min" if m < 60 else f"{m/60:.1f} hrs")
                        
                        if 'shift_schedule' in st.session_state:
                             def get_exact_roster_val(r):
                                 try: lookup_date = r['Date'].strftime('%Y-%m-%d')
                                 except: return ""
                                 s_key = r.get('Schedule_Key')
                                 if s_key and lookup_date in st.session_state.shift_schedule:
                                     return st.session_state.shift_schedule[lookup_date].get(s_key, {}).get('raw_value', '')
                                 if lookup_date in st.session_state.shift_schedule:
                                     day_sched = st.session_state.shift_schedule[lookup_date]
                                     target = str(r.get('Schedule_Name') or r.get('Attendance_Name') or "").lower().strip()
                                     parts = target.replace('.', ' ').split()
                                     target_clean = next((p for p in parts if len(p)>1), parts[0] if parts else "")
                                     if target_clean:
                                         for name, info in day_sched.items():
                                             n_clean = str(name).lower().strip().replace('.', ' ').split()
                                             n_clean = next((p for p in n_clean if len(p)>1), n_clean[0] if n_clean else "")
                                             if n_clean == target_clean: return info.get('raw_value', '')
                                 return ""
                             emp_late_records['Scheduled_Shift'] = emp_late_records.apply(get_exact_roster_val, axis=1)
                        
                        st.dataframe(emp_late_records[['Date_Str', 'Scheduled_Shift', 'Actual_IN', 'Duration_Fmt']].sort_values('Date_Str'), hide_index=True, use_container_width=True)
                    else:
                        st.info(f"No late records found for **{selected_emp_late_hist}**.")
                else:
                    st.info("No employees found in Shift Chart.")
            else:
                st.info("👈 **Please select a date above to view analysis.**")


        # --- TAB 3: TAILGATING ANALYSIS (Updated with Nested Details) ---
        with tab3:
            st.markdown("### 🚨 Tailgating Analysis")
            if filtered_summary is not None and not filtered_summary.empty:
                # 1. Charts Section
                all_dates_summary = sorted(filtered_summary['Date'].unique())
                month_options_summary = sorted(set([d.strftime('%B %Y') for d in all_dates_summary]))
                selected_month_summary = st.selectbox("Select Month (Overview):", options=month_options_summary, index=len(month_options_summary)-1 if month_options_summary else 0, key="tab3_month_select")
                
                summary_data_filtered = filtered_summary[filtered_summary['Date'].dt.strftime('%B %Y') == selected_month_summary].copy()
                issue_data = summary_data_filtered[summary_data_filtered['Has Issue'] == True].copy()
                
                if not issue_data.empty:
                    tailgate_leaderboard = issue_data.groupby(['Name', 'Department']).agg(
                        Days_With_Issues=('Date', 'count'),
                        Total_IN_Events=('IN Events', 'sum'),
                        Total_OUT_Events=('OUT Events', 'sum')
                    ).sort_values('Days_With_Issues', ascending=False).reset_index()
                    
                    st.markdown("### 📊 Top 5 Employees with Missing Punches")
                    top_issues = tailgate_leaderboard.head(5)
                    import matplotlib.pyplot as plt
                    fig, ax = plt.subplots(figsize=(8, 4))
                    x_pos = range(len(top_issues))
                    ax.bar(x_pos, top_issues['Days_With_Issues'], align='center', color='#EF4444') 
                    ax.set_xticks(x_pos)
                    ax.set_xticklabels(top_issues['Name'], rotation=45, ha='right')
                    ax.set_ylabel('Days with Issues')
                    ax.set_title(f"Top Missing Punches ({selected_month_summary})")
                    st.pyplot(fig)
                else:
                    st.success(f"✅ No tailgating or missing punch issues detected.")

                st.markdown("---")
                
                # 2. Download Reports Section
                st.markdown("### 📥 Download Reports")
                col_d1, col_d2 = st.columns(2)
                
                with col_d1:
                    st.markdown("#### Option 1: Daily Basis")
                    dl_unique_dates = sorted(filtered_comparison['Date_Str'].unique())
                    dl_date_options = ["Select a date"] + dl_unique_dates
                    dl_selected_date = st.selectbox("Select Date for Detail Report:", dl_date_options, index=0, key="tab3_dl_date")
                    
                    if dl_selected_date and dl_selected_date != "Select a date":
                        # ... (Keep existing Excel generation logic for Tab 3 Option 1) ...
                        # For brevity in this snippet, ensure your existing export logic is here.
                        pass 
                    else:
                        st.info("👈 **Please select a date above to view daily report.**")

                with col_d2:
                    st.markdown("#### Option 2: Weekly Basis")
                    weekly_tail_file = create_weekly_tailgating_matrix(filtered_summary)
                    if weekly_tail_file:
                        st.download_button(
                            label="📥 Download Weekly Tailgating (.xlsx)",
                            data=weekly_tail_file,
                            file_name="Weekly_Tailgating_Matrix.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True
                        )
                    else:
                        st.info("No data available for weekly matrix.")
                
                st.markdown("---")
                
                # ==========================================
                # 3. INDIVIDUAL EMPLOYEE DETAILS (NESTED)
                # ==========================================
                st.markdown("### 👤 Individual Employee Details")
                
                col_ind1, col_ind2 = st.columns(2)
                with col_ind1:
                    all_emp_names = sorted(filtered_summary['Name'].unique())
                    sel_ind_emp = st.selectbox("Select Employee:", all_emp_names, key="ind_emp_details_select")
                with col_ind2:
                    sel_ind_month = st.selectbox("Select Month:", month_options_summary, key="ind_month_details_select")
                
                # --- NEW SUB-TABS NAVIGATION ---
                subtab_daily, subtab_detailed = st.tabs(["📅 Daily Summary", "📋 Detailed Punch Logs"])
                
                if sel_ind_emp and sel_ind_month:
                    ind_mask = (
                        (filtered_summary['Name'] == sel_ind_emp) & 
                        (filtered_summary['Date'].dt.strftime('%B %Y') == sel_ind_month)
                    )
                    ind_summary_data = filtered_summary[ind_mask].copy()
                    
                    # --- SUB-TAB 1: DAILY SUMMARY ---
                    with subtab_daily:
                        if not ind_summary_data.empty:
                            total_days_worked = len(ind_summary_data)
                            total_hours_sum = ind_summary_data['Total Hours'].sum()
                            avg_hours = ind_summary_data['Total Hours'].mean()
                            
                            m1, m2, m3 = st.columns(3)
                            with m1: st.metric("Total Days Worked", total_days_worked)
                            with m2: st.metric("Total Hours", f"{total_hours_sum:.1f}")
                            with m3: st.metric("Avg Hours/Day", f"{avg_hours:.1f}")
                            
                            ind_summary_data['Date_Fmt'] = ind_summary_data['Date'].dt.strftime('%B %d, %Y')
                            ind_summary_data['In_Time_Str'] = ind_summary_data['First IN'].apply(lambda x: x.strftime('%H:%M:%S') if pd.notna(x) else '-')
                            ind_summary_data['Out_Time_Str'] = ind_summary_data['Last OUT'].apply(lambda x: x.strftime('%H:%M:%S') if pd.notna(x) else '-')
                            ind_summary_data['Total Hours'] = ind_summary_data['Total Hours'].apply(lambda x: f"{x:.6f}") 
                            
                            cols_to_show = ['Date_Fmt', 'User ID', 'Name', 'In_Time_Str', 'Out_Time_Str', 'Total Hours', 'IN Events', 'OUT Events']
                            rename_map = {'Date_Fmt': 'Date', 'In_Time_Str': 'First IN', 'Out_Time_Str': 'Last OUT'}
                            
                            final_view = ind_summary_data[cols_to_show].rename(columns=rename_map).sort_values('Date')
                            
                            def highlight_unequal_events(row):
                                in_ev = row['IN Events']
                                out_ev = row['OUT Events']
                                if in_ev != out_ev: return ['background-color: #881337; color: white'] * len(row)
                                else: return [''] * len(row)

                            st.dataframe(final_view.style.apply(highlight_unequal_events, axis=1), use_container_width=True, hide_index=True)
                            st.info("⚠️ Highlighted rows indicate unequal IN/OUT events (Tailgating or Missing Punch).")
                        else:
                            st.warning(f"No attendance records found for **{sel_ind_emp}** in **{sel_ind_month}**.")

                    # --- SUB-TAB 2: DETAILED PUNCH LOGS (MOVED FROM TAB 4) ---
                    with subtab_detailed:
                        if filtered_processed is not None and not filtered_processed.empty:
                            emp_detailed_data = filtered_processed[
                                (filtered_processed['Name'] == sel_ind_emp) &
                                (filtered_processed['Date'].dt.strftime('%B %Y') == sel_ind_month)
                            ]
                            
                            if not emp_detailed_data.empty:
                                for date, date_group in emp_detailed_data.groupby('Date'):
                                    st.markdown(f"**Date:** {date.strftime('%B %d, %Y')}")
                                    st.dataframe(date_group[['Info', 'Time', 'Duration (hours)']], hide_index=True)
                            else:
                                st.warning(f"No detailed logs found for **{sel_ind_emp}** in **{sel_ind_month}**.")
                        else:
                            st.warning("No detailed processed data available.")

        # --- TAB 4: AI DATA ANALYST (Previously Tab 5) ---
        with tab4:
            st.markdown("### 🤖 AI Data Analyst")
            render_chatbot_interface()

if __name__ == "__main__":
    main()