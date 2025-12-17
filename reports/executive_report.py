import pandas as pd
import re
import xlsxwriter
import streamlit as st
from datetime import datetime
from reports.weekly_attendance import create_weekly_attendance_matrix
from reports.weekly_late import create_weekly_late_matrix
from reports.weekly_tailgating import create_weekly_tailgating_matrix


def generate_layout_c_report(comparison_df, summary_df):
    """
    Generates the 'Layout C' Executive Report.
    
    This function maintains the EXACT logic for Sheet 1 and Sheet 2 
    and appends the Weekly Matrix reports as Sheets 3, 4, 5, and 6.
    """
    import io
    from openpyxl import load_workbook
    from copy import copy
    
    output = io.BytesIO()
    
    if comparison_df.empty or summary_df.empty:
        return None

    # =========================================================
    # 1. HELPER: SMART ROSTER LOOKUP (Tab 2 Logic)
    # =========================================================
    def normalize_name_semantic_internal(name):
        if pd.isna(name) or str(name).strip() == '': return ""
        n = str(name).upper().strip()
        for prefix in ['SCHEDULE_', 'INT', 'EMP', 'ID']:
            n = re.sub(rf"^{prefix}\d*[_ -]?", "", n)
        n = re.sub(r"\d+", "", n)
        n = re.sub(r"\(.*?\)", "", n)
        n = re.sub(r"[-._]", " ", n)
        words = [w for w in n.split() if len(w) > 0]
        return " ".join(sorted(words))

    def get_smart_shift(row):
        raw_shift = str(row.get('Scheduled_Shift', ''))
        if 'shift_schedule' in st.session_state:
            date_key = row['Date_Str']
            if date_key in st.session_state.shift_schedule:
                day_schedule = st.session_state.shift_schedule[date_key]
                keys = [row.get('Schedule_Name'), row.get('Attendance_Name'), row.get('Attendance_Key'), row.get('Schedule_Key')]
                for k in keys:
                    if k and k in day_schedule:
                        return day_schedule[k].get('raw_value', raw_shift)
                norm_targets = [normalize_name_semantic_internal(k) for k in keys if k]
                norm_targets = [t for t in norm_targets if len(t) > 2]
                for r_key, r_data in day_schedule.items():
                    r_norm = normalize_name_semantic_internal(r_key)
                    if len(r_norm) > 2 and r_norm in norm_targets:
                        return r_data.get('raw_value', raw_shift)
        return raw_shift

    # =========================================================
    # 2. PREPARE DATA WITH TAB 2 LOGIC
    # =========================================================
    df_calc = comparison_df.copy()
    df_calc['Date'] = pd.to_datetime(df_calc['Date'])
    df_calc['Real_Shift'] = df_calc.apply(get_smart_shift, axis=1)
    
    exclusion_pattern = r'Leave|Comp\s*Off|WFH|Holiday|Week\s*Off'
    is_excluded = df_calc['Real_Shift'].astype(str).str.contains(exclusion_pattern, case=False, regex=True, na=False)
    is_wfo = df_calc['Scheduled_Type'] == 'WFO'
    is_present = df_calc['Present'] == True
    is_not_no_schedule = df_calc['Scheduled_Type'] != 'NO_SCHEDULE'

    df_expected = df_calc[is_wfo & ~is_excluded].copy()
    stats_expected = df_expected.groupby('Date').size().reset_index(name='Expected')

    df_present = df_calc[is_present & is_not_no_schedule].copy()
    stats_present = df_present.groupby('Date').size().reset_index(name='Present')

    daily_stats = pd.merge(stats_expected, stats_present, on='Date', how='outer').fillna(0)
    daily_stats['Absent'] = (daily_stats['Expected'] - daily_stats['Present']).clip(lower=0)
    daily_stats['Date_Label'] = daily_stats['Date'].dt.strftime('%b %d')
    daily_stats = daily_stats.sort_values('Date')

    try:
        last_active_date = df_calc.loc[df_calc['Present'] == True, 'Date'].max()
        if pd.notna(last_active_date):
            daily_stats = daily_stats[daily_stats['Date'] <= last_active_date]
    except Exception:
        pass 

    def clean_shift_name(s):
        s = str(s).split('-')[0].strip()
        if s in ['Morning', 'Afternoon', 'Night', 'General']: return s
        if 'Morning' in s: return 'Morning'
        if 'Afternoon' in s: return 'Afternoon'
        if 'Night' in s: return 'Night'
        return 'General'

    df_expected['Clean_Shift'] = df_expected['Real_Shift'].apply(clean_shift_name)
    df_present['Clean_Shift'] = df_present['Real_Shift'].apply(clean_shift_name)
    
    pivot_exp = df_expected.groupby(['Date', 'Clean_Shift']).size().unstack(fill_value=0)
    pivot_pres = df_present.groupby(['Date', 'Clean_Shift']).size().unstack(fill_value=0)
    
    all_shifts = sorted(list(set(pivot_exp.columns) | set(pivot_pres.columns)))
    shift_pivot = pd.DataFrame(index=daily_stats['Date'])
    
    for shift in all_shifts:
        shift_pivot[(shift, 'Expected')] = pivot_exp[shift] if shift in pivot_exp.columns else 0
        shift_pivot[(shift, 'Present')] = pivot_pres[shift] if shift in pivot_pres.columns else 0

    if pd.notna(last_active_date):
        shift_pivot = shift_pivot[shift_pivot.index <= last_active_date]

    # =========================================================
    # 3. OTHER DATA (Unchanged)
    # =========================================================
    strict_late_df = df_calc[
        (is_wfo) & (is_present) & 
        (df_calc['Late_Minutes'] > 10) & (df_calc['Late_Minutes'] < 240) & 
        (~df_calc['Status'].str.contains('SHIFT_MISMATCH', case=False, na=False))
    ].copy()
    strict_late_df['Canon_Name'] = strict_late_df['Attendance_Name'].apply(normalize_name_semantic_internal)
    late_freq = strict_late_df.groupby('Canon_Name').agg(Days_Late=('Date', 'count'), Display_Name=('Attendance_Name', 'first')).reset_index()
    top_late_freq = late_freq.nlargest(5, 'Days_Late')

    tailgate_source = df_calc.copy()
    def count_events(row):
        in_str = str(row.get('IN_Times', ''))
        out_str = str(row.get('OUT_Times', ''))
        in_list = [x for x in in_str.split(',') if x.strip() and x != 'No IN']
        out_list = [x for x in out_str.split(',') if x.strip() and x != 'No OUT']
        return len(in_list), len(out_list)
    counts = tailgate_source.apply(count_events, axis=1)
    tailgate_source['Calc_IN'] = [x[0] for x in counts]
    tailgate_source['Calc_OUT'] = [x[1] for x in counts]
    tailgate_issues = tailgate_source[(tailgate_source['Calc_IN'] != tailgate_source['Calc_OUT']) & ((tailgate_source['Calc_IN'] > 0) | (tailgate_source['Calc_OUT'] > 0))].copy()
    tailgate_issues['Canon_Name'] = tailgate_issues['Attendance_Name'].apply(normalize_name_semantic_internal)
    tailgate_daily = tailgate_issues.groupby('Date')['Canon_Name'].nunique().reset_index(name='Issue_Count')
    tailgate_daily['Date_Label'] = tailgate_daily['Date'].dt.strftime('%b %d')
    tailgate_daily = tailgate_daily.sort_values('Date')

    # =========================================================
    # 4. EXCEL GENERATION (EXACT SHEET 1 & 2 LOGIC)
    # =========================================================
    workbook = xlsxwriter.Workbook(output, {'in_memory': True})
    
    fmt_header_strip = workbook.add_format({'bold': True, 'font_color': 'white', 'bg_color': '#203764', 'font_size': 16, 'valign': 'vcenter'})
    fmt_sub_header = workbook.add_format({'font_color': 'white', 'bg_color': '#203764', 'font_size': 12, 'valign': 'vcenter', 'align': 'right'})
    fmt_section_header = workbook.add_format({'bold': True, 'font_size': 14, 'font_color': '#203764', 'bottom': 2, 'bottom_color': '#203764'})
    fmt_table_head_main = workbook.add_format({'bold': True, 'font_color': 'white', 'bg_color': '#1E3A8A', 'border': 1, 'align': 'center', 'valign': 'vcenter'})
    fmt_table_head_sub = workbook.add_format({'bold': True, 'font_color': 'black', 'bg_color': '#BFDBFE', 'border': 1, 'align': 'center'})
    fmt_cell = workbook.add_format({'border': 1, 'align': 'center'})
    fmt_cell_date = workbook.add_format({'border': 1, 'align': 'center', 'num_format': 'mmm dd, yyyy'})
    fmt_cell_bold = workbook.add_format({'border': 1, 'align': 'center', 'bold': True})

    ws_dash = workbook.add_worksheet("Dashboard")
    ws_dash.set_zoom(85)
    ws_dash.hide_gridlines(2)
    ws_dash.merge_range('A1:K2', "  HR ATTENDANCE EXECUTIVE DASHBOARD", fmt_header_strip)
    ws_dash.write('K1', f"Report Date: {datetime.now().strftime('%Y-%m-%d')}", fmt_sub_header)

    ws_data = workbook.add_worksheet("ChartData")
    ws_data.hide()
    ws_data.write_row('A1', ['Date', 'Expected', 'Present', 'Absent'])
    ws_data.write_column('A2', daily_stats['Date_Label'])
    ws_data.write_column('B2', daily_stats['Expected'])
    ws_data.write_column('C2', daily_stats['Present'])
    ws_data.write_column('D2', daily_stats['Absent'])
    ws_data.write_row('F1', ['Name', 'Days_Late'])
    ws_data.write_column('F2', top_late_freq['Display_Name'])
    ws_data.write_column('G2', top_late_freq['Days_Late'])
    ws_data.write_row('I1', ['Date', 'Issue_Count'])
    ws_data.write_column('I2', tailgate_daily['Date_Label'])
    ws_data.write_column('J2', tailgate_daily['Issue_Count'])
    
    data_len = len(daily_stats)
    late_len = len(top_late_freq)
    tail_len = len(tailgate_daily)
    
    ws_dash.write('B4', "1. Daily Attendance (Expected vs Present)", fmt_section_header)
    chart1 = workbook.add_chart({'type': 'column'})
    chart1.add_series({'name': 'Expected', 'categories': ['ChartData', 1, 0, data_len, 0], 'values': ['ChartData', 1, 1, data_len, 1], 'fill': {'color': '#D9D9D9'}, 'gap': 50})
    chart1.add_series({'name': 'Present', 'categories': ['ChartData', 1, 0, data_len, 0], 'values': ['ChartData', 1, 2, data_len, 2], 'fill': {'color': '#203764'}})
    chart1.set_title({'none': True})
    chart1.set_x_axis({'name': 'Date', 'interval_unit': 1, 'text_axis': True})
    chart1.set_y_axis({'name': 'Count'})
    chart1.set_size({'width': 800, 'height': 300})
    ws_dash.insert_chart('B6', chart1) 

    ws_dash.write('B23', "2. Daily Absent Trend", fmt_section_header)
    chart2 = workbook.add_chart({'type': 'column'})
    chart2.add_series({'name': 'Absent Count', 'categories': ['ChartData', 1, 0, data_len, 0], 'values': ['ChartData', 1, 3, data_len, 3], 'fill': {'color': '#C00000'}})
    chart2.set_title({'none': True})
    chart2.set_x_axis({'name': 'Date', 'interval_unit': 1, 'text_axis': True})
    chart2.set_y_axis({'name': 'Count'})
    chart2.set_size({'width': 800, 'height': 300})
    ws_dash.insert_chart('B25', chart2)

    ws_dash.write('B42', "3. Top 5 Late Comers (Frequency)", fmt_section_header)
    chart3 = workbook.add_chart({'type': 'bar'})
    chart3.add_series({'name': 'Days Late', 'categories': ['ChartData', 1, 5, late_len, 5], 'values': ['ChartData', 1, 6, late_len, 6], 'fill': {'color': '#ED7D31'}, 'data_labels': {'value': True}})
    chart3.set_title({'none': True})
    chart3.set_x_axis({'name': 'Days Late (>10 mins)'})
    chart3.set_size({'width': 800, 'height': 300})
    ws_dash.insert_chart('B44', chart3)

    ws_dash.write('B61', "4. Daily Tailgating Trend", fmt_section_header)

    chart4 = workbook.add_chart({'type': 'column'})
    chart4.add_series({
    'name': '',
    'values':     ['ChartData', 1, 9, tail_len, 9],
    'fill': {'color': '#7030A0'},
    'data_labels': {
        'value': True,
        'category': False,
        'series_name': False,
        'legend_key': False,
        'leader_lines': False,   # ✅ THIS IS THE KEY
        'position': 'outside_end',
        'num_format': '0'
    }
})


    chart4.set_title({'none': True})
    chart4.set_legend({'none': True})   # ✅ IMPORTANT
    chart4.set_x_axis({
        'text_axis': True,
        'interval_unit': 1,
        'name': 'Date'
    })
    chart4.set_y_axis({'name': 'Incidents'})
    chart4.set_size({'width': 800, 'height': 300})

    ws_dash.insert_chart('B63', chart4)


    ws_stats = workbook.add_worksheet("Daily & Shift Stats")
    ws_stats.set_zoom(90)
    ws_stats.hide_gridlines(2)

    ws_stats.write('B2', "DAILY ATTENDANCE OVERVIEW", fmt_section_header)
    ws_stats.write_row('B4', ['Date', 'Expected', 'Present', 'Absent', 'Percentage'], fmt_table_head_main)
    
    start_row = 4
    for idx, row in daily_stats.iterrows():
        r = start_row + idx
        perc = (row['Present'] / row['Expected'] * 100) if row['Expected'] > 0 else 0
        ws_stats.write(r, 1, row['Date'], fmt_cell_date)
        ws_stats.write(r, 2, row['Expected'], fmt_cell)
        ws_stats.write(r, 3, row['Present'], fmt_cell_bold)
        ws_stats.write(r, 4, row['Absent'], fmt_cell)
        ws_stats.write(r, 5, f"{perc:.1f}%", fmt_cell)
    ws_stats.set_column('B:F', 15)

    t2_col_start = 8
    ws_stats.write(1, t2_col_start, "SHIFT-WISE SEGREGATION", fmt_section_header)
    shifts = sorted(list(set([c[0] for c in shift_pivot.columns])))
    ws_stats.merge_range(3, t2_col_start, 4, t2_col_start, "Date", fmt_table_head_main)
    col_ptr = t2_col_start + 1
    for shift in shifts:
        ws_stats.merge_range(3, col_ptr, 3, col_ptr+1, shift.upper(), fmt_table_head_main)
        ws_stats.write(4, col_ptr, "Expected", fmt_table_head_sub)
        ws_stats.write(4, col_ptr+1, "Present", fmt_table_head_sub)
        col_ptr += 2
        
    data_start_row = 5
    shift_pivot = shift_pivot.reindex(daily_stats['Date']).fillna(0)
    for i, (date, row) in enumerate(shift_pivot.iterrows()):
        r = data_start_row + i
        ws_stats.write(r, t2_col_start, date, fmt_cell_date)
        col_ptr = t2_col_start + 1
        for shift in shifts:
            ws_stats.write(r, col_ptr, int(row.get((shift, 'Expected'), 0)), fmt_cell)
            ws_stats.write(r, col_ptr+1, int(row.get((shift, 'Present'), 0)), fmt_cell_bold)
            col_ptr += 2
    ws_stats.set_column(t2_col_start, col_ptr, 12)
    workbook.close()

    # =========================================================
    # 5. INTEGRATE ANALYTICAL REPORTS (SHEETS 3, 4, 5, 6)
    # =========================================================
    output.seek(0)
    master_wb = load_workbook(output)
    
    def append_from_helper(buffer, sheet_names):
        if not buffer: return
        sub_wb = load_workbook(buffer)
        for s_name in sheet_names:
            if s_name in sub_wb.sheetnames:
                source = sub_wb[s_name]
                target = master_wb.create_sheet(title=s_name)
                # Copy values and formatting
                for row in source:
                    for cell in row:
                        new_cell = target.cell(row=cell.row, column=cell.column, value=cell.value)
                        if cell.has_style:
                            new_cell.font = copy(cell.font)
                            new_cell.border = copy(cell.border)
                            new_cell.fill = copy(cell.fill)
                            new_cell.number_format = copy(cell.number_format)
                            new_cell.protection = copy(cell.protection)
                            new_cell.alignment = copy(cell.alignment)
                # Dimensions
                for sc_name, sc_dim in source.column_dimensions.items():
                    target.column_dimensions[sc_name].width = sc_dim.width
                # Merges
                for merge in source.merged_cells.ranges:
                    target.merge_cells(str(merge))

    # Append Sheets using existing helper functions strictly
    append_from_helper(create_weekly_attendance_matrix(comparison_df), ['Absentees', 'Present'])
    append_from_helper(create_weekly_late_matrix(comparison_df), ['Weekly_Analysis'])
    append_from_helper(create_weekly_tailgating_matrix(summary_df), ['Weekly_Tailgating'])

    final_output = io.BytesIO()
    master_wb.save(final_output)
    final_output.seek(0)
    return final_output







