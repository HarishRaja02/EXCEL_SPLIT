import pandas as pd
import numpy as np
def create_weekly_attendance_matrix(df):
    """
    Tab 1: Generates a Weekly Attendance Excel with 2 Sheets.
    Updates:
    - Sheet 1 (Absentees): STRICTLY filters out future dates (Date > Today).
    - Syncs visual 'ABSENT' cells with the 'Count' logic.
    """
    import io
    import re
    from datetime import datetime
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    
    if df is None or df.empty: return None
    
    # 1. Filter: Keep only employees in Shift Chart
    if 'Schedule_Key' in df.columns:
        matrix_df = df[
            df['Schedule_Key'].notna() & 
            (df['Schedule_Key'].astype(str).str.strip() != '')
        ].copy()
    else:
        matrix_df = df.copy()

    if matrix_df.empty: return None

    # 2. Filter: Keep only Tuesday (1), Wednesday (2), Thursday (3)
    if not pd.api.types.is_datetime64_any_dtype(matrix_df['Date']):
        matrix_df['Date'] = pd.to_datetime(matrix_df['Date_Str'])
        
    matrix_df = matrix_df[matrix_df['Date'].dt.dayofweek.isin([1, 2, 3])].copy()
    
    if matrix_df.empty: return None 

    # 3. Generate Week Headers
    unique_dates = sorted(matrix_df['Date_Str'].unique())
    week_buckets = {} 
    for d_str in unique_dates:
        dt = pd.to_datetime(d_str)
        iso_val = dt.isocalendar()[:2]
        if iso_val not in week_buckets: week_buckets[iso_val] = []
        week_buckets[iso_val].append(d_str)
    
    date_to_label_map = {}
    sorted_week_keys = sorted(week_buckets.keys())
    
    for rank, iso_key in enumerate(sorted_week_keys, 1):
        dates_in_week = sorted(week_buckets[iso_key])
        start_date = pd.to_datetime(dates_in_week[0]).strftime('%b %d')
        end_date = pd.to_datetime(dates_in_week[-1]).strftime('%b %d')
        label = f"Week {rank} ({start_date} - {end_date})"
        for d in dates_in_week: date_to_label_map[d] = label

    matrix_df['Week_Group'] = matrix_df['Date_Str'].map(date_to_label_map)

    # --- 4. PRE-CALCULATE COUNTS & STATUS (Global Logic) ---
    
    # Fix Names Globally
    if 'Schedule_Name' in matrix_df.columns:
        matrix_df['Display_Name_Fixed'] = matrix_df['Attendance_Name'].replace(['', 'nan', 'None'], pd.NA).fillna(matrix_df['Schedule_Name'])
    else:
        matrix_df['Display_Name_Fixed'] = matrix_df['Attendance_Name']
    matrix_df['Display_Name_Fixed'] = matrix_df['Display_Name_Fixed'].fillna("Unknown")

    today_date = datetime.now().date()

    # Logic A: Absent Count (For Sheet 1)
    # Count: Scheduled WFO + Not Present + Date <= Today
    def calc_absent_count(row):
        # STRICT FUTURE CHECK: Ignore future dates completely
        if row['Date'].date() > today_date: return 0
        
        s_type = str(row.get('Scheduled_Type', '')).upper()
        present = row.get('Present', False)
        # Check if absent
        if s_type == 'WFO' and (present is False or str(present).lower() == 'false'):
            return 1
        return 0

    matrix_df['Is_Absent_Val'] = matrix_df.apply(calc_absent_count, axis=1)
    
    # Logic B: Short Hours Count (For Sheet 2)
    # Count: Present + Total Hours < 8
    def calc_short_count(row):
        present = row.get('Present', False)
        hours = row.get('Total_Hours', 0)
        # Check if present and worked some hours but less than 8
        if (present is True or str(present).lower() == 'true') and (0 < hours < 8):
            return 1
        return 0

    matrix_df['Is_Short_Val'] = matrix_df.apply(calc_short_count, axis=1)

    # Create Lookup Dictionaries
    absent_counts_lookup = matrix_df.groupby(['Display_Name_Fixed', 'Week_Group'])['Is_Absent_Val'].sum().to_dict()
    short_counts_lookup = matrix_df.groupby(['Attendance_Name', 'Week_Group'])['Is_Short_Val'].sum().to_dict()


    # --- GENERATE EXCEL ---
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        
        # Styles
        header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Dark Blue
        header_font = Font(color="FFFFFF", bold=True)
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
        
        absent_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid") # Light Red
        absent_font = Font(color="9C0006")
        burgundy_fill = PatternFill(start_color="800020", end_color="800020", fill_type="solid")
        white_font = Font(color="FFFFFF")
        gray_fill = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid") # Separator

        # ---------------------------------------------------------------------
        # HELPER: Build Interleaved DataFrame
        # ---------------------------------------------------------------------
        def build_interleaved_sheet(sheet_df, sheet_name, count_lookup_dict, name_col_for_lookup):
            if sheet_df.empty: return
            
            # Pivot
            pivot = sheet_df.pivot_table(
                index=['Display_Name', 'Department', 'Scheduled_Shift'], 
                columns=['Week_Group', 'Date_Str'], 
                values='Display_Val', 
                aggfunc='first'
            )
            
            final_parts = []
            weeks = sorted(list(set([c[0] for c in pivot.columns])), key=lambda x: int(re.search(r'Week (\d+)', x).group(1)))
            
            for week in weeks:
                week_data = pivot[week].copy()
                
                # Add "Count" Column
                week_data['Count'] = week_data.index.get_level_values(0).map(
                    lambda n: count_lookup_dict.get((n, week), 0)
                )
                
                # Add "Separator" Column
                week_data[' '] = "" 
                
                # Rebuild Columns
                week_data.columns = pd.MultiIndex.from_tuples([(week, c) for c in week_data.columns])
                final_parts.append(week_data)
            
            if not final_parts: return

            final_df = pd.concat(final_parts, axis=1)
            final_df.to_excel(writer, sheet_name=sheet_name)
            ws = writer.sheets[sheet_name]
            
            # --- FORMATTING ---
            idx_cols = 3 
            curr_col = idx_cols + 1
            
            # 1. Headers (Row 1 & 2)
            for week in weeks:
                week_part = pivot[week]
                n_dates = len(week_part.columns)
                total_week_cols = n_dates + 2 # +1 Count, +1 Separator
                
                # A. Merge Week Header
                cell = ws.cell(row=1, column=curr_col)
                cell.value = week
                ws.merge_cells(start_row=1, start_column=curr_col, end_row=1, end_column=curr_col + total_week_cols - 2)
                
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
                for c in range(curr_col, curr_col + total_week_cols - 1):
                    ws.cell(row=1, column=c).border = thin_border
                
                # B. Sub-headers
                for i in range(total_week_cols):
                    c_idx = curr_col + i
                    cell_sub = ws.cell(row=2, column=c_idx)
                    cell_sub.fill = header_fill
                    cell_sub.font = header_font
                    cell_sub.border = thin_border
                    cell_sub.alignment = Alignment(horizontal='center', vertical='center')
                    
                    if i == total_week_cols - 1: # Separator
                        cell_sub.value = ""
                        cell_sub.fill = PatternFill(fill_type=None)
                        cell_sub.border = Border()
                
                curr_col += total_week_cols

            # 2. Index Headers
            for c in range(1, 4):
                for r in [1, 2]:
                    cell = ws.cell(row=r, column=c)
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.border = thin_border
            
            # 3. Data Body
            for row in ws.iter_rows(min_row=3):
                for cell in row:
                    header_val = ws.cell(row=2, column=cell.column).value
                    if header_val == " ": # Separator
                         cell.fill = gray_fill
                         cell.border = Border()
                         continue
                         
                    cell.border = thin_border
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    
                    val = str(cell.value)
                    
                    # Highlight Logic
                    if "ABSENT" in val:
                        cell.fill = absent_fill
                        cell.font = absent_font
                    elif "Count" in str(header_val): # The Count Column
                        cell.font = Font(bold=True)
                    elif isinstance(cell.value, str):
                        match = re.search(r'\((\d+\.?\d*)h\)', cell.value)
                        if match:
                            hours = float(match.group(1))
                            if hours > 0 and hours < 8:
                                cell.fill = burgundy_fill
                                cell.font = white_font

            # Auto-width
            for col in ws.columns:
                max_len = 0
                col_letter = get_column_letter(col[0].column)
                for cell in col:
                    try: max_len = max(max_len, len(str(cell.value)))
                    except: pass
                ws.column_dimensions[col_letter].width = max(max_len + 2, 12)

        # ---------------------------------------------------------------------
        # SHEET 1: ABSENTEES (Filtered by Is_Absent_Val to exclude future)
        # ---------------------------------------------------------------------
        # UPDATED: Use 'Is_Absent_Val' == 1 to drive the list. 
        # This ensures we ONLY show rows that were counted as absent (Date <= Today).
        absent_df = matrix_df[matrix_df['Is_Absent_Val'] == 1].copy()
        
        if not absent_df.empty:
            # Use Fixed Name
            absent_df['Display_Name'] = absent_df['Display_Name_Fixed']
            absent_df['Display_Val'] = "ABSENT"
            
            build_interleaved_sheet(absent_df, 'Absentees', absent_counts_lookup, 'Display_Name')
        else:
            writer.book.create_sheet('Absentees')
            writer.book['Absentees'].cell(1,1, "No Absentees (Past/Today)")

        # ---------------------------------------------------------------------
        # SHEET 2: PRESENT
        # ---------------------------------------------------------------------
        present_mask = (matrix_df['Present'] == True) | (matrix_df['Present'].astype(str).str.lower() == 'true')
        present_df = matrix_df[present_mask].copy()
        
        if not present_df.empty:
            present_df['Display_Name'] = present_df['Attendance_Name']
            present_df['Display_Val'] = present_df.apply(lambda x: f"P ({x['Total_Hours']:.1f}h)", axis=1)
            
            build_interleaved_sheet(present_df, 'Present', short_counts_lookup, 'Display_Name')

    output.seek(0)
    return output