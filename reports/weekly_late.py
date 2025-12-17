import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def create_weekly_late_matrix(df):
    """
    Generates a Matrix Excel file with enforced legend order and fixed cell widths.
    """
    import io
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    
    # --- 1. PREPARE MAIN MATRIX DATA ---
    matrix_df = df[
        (df['Scheduled_Type'] == 'WFO') & 
        (df['Present'] == True) &
        (~df['Status'].str.contains('SHIFT_MISMATCH', case=False, na=False)) & 
        (df['Late_Minutes'] < 240) 
    ].copy()
    
    if matrix_df.empty:
        return None

    unique_dates = sorted(matrix_df['Date_Str'].unique())
    chunk_size = 3  
    date_to_week_map = {date: f"Week {(i // chunk_size) + 1}" for i, date in enumerate(unique_dates)}
    matrix_df['Week_Group'] = matrix_df['Date_Str'].map(date_to_week_map)
    
    def format_cell(row):
        mins = row['Late_Minutes']
        shift = str(row.get('Scheduled_Shift', '')).split('-')[0].strip()
        if mins > 0: return f"{shift}\n{int(mins)}m"
        return f"{shift}\nOK"
    
    matrix_df['Display_Val'] = matrix_df.apply(format_cell, axis=1)
    
    pivot = matrix_df.pivot_table(
        index=['Attendance_Name', 'Department'], 
        columns=['Week_Group', 'Date_Str'], 
        values='Display_Val', 
        aggfunc='first'
    )
    
    # --- 2. PREPARE LEGEND DATA (STRICT ORDER) ---
    # Requested timings mapping
    FALLBACK_TIMINGS = {
        'Morning':   {'start': '07:30 am', 'end': '03:30 pm'},
        'Afternoon': {'start': '03:30 pm', 'end': '11:30 pm'},
        'Night':     {'start': '11:30 pm', 'end': '07:30 am'}
    }
    
    # Define order and create data
    legend_order = ['Morning', 'Afternoon', 'Night']
    legend_data = []
    for shift in legend_order:
        legend_data.append({
            'Shift Name': shift,
            'Start Time': FALLBACK_TIMINGS[shift]['start'],
            'End Time': FALLBACK_TIMINGS[shift]['end']
        })
    legend_df = pd.DataFrame(legend_data)

    # --- 3. WRITE TO EXCEL (SIDE BY SIDE) ---
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        sheet_name = 'Weekly_Analysis'
        pivot.to_excel(writer, sheet_name=sheet_name, startrow=0, startcol=0)
        ws = writer.sheets[sheet_name]
        
        matrix_end_col = len(pivot.columns) + pivot.index.nlevels
        legend_start_col = matrix_end_col + 1 
        legend_df.to_excel(writer, sheet_name=sheet_name, startrow=0, startcol=legend_start_col, index=False)

        # --- 4. STYLING & WIDTHS ---
        header_font = Font(bold=True, color="FFFFFF")
        header_fill_blue = PatternFill("solid", fgColor="1E3A8A")
        header_fill_light = PatternFill("solid", fgColor="3B82F6")
        late_fill = PatternFill("solid", fgColor="FECACA")
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
        
        # Matrix Formatting
        for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=2, max_col=matrix_end_col)):
            for cell in row:
                cell.font = header_font
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.border = thin_border
                cell.fill = header_fill_blue if row_idx == 0 else header_fill_light

        for row in ws.iter_rows(min_row=3, max_col=matrix_end_col):
            for cell in row:
                cell.border = thin_border
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                if cell.column > 2: 
                    val = str(cell.value)
                    if cell.value and "m" in val and "OK" not in val:
                        cell.fill = late_fill
                        cell.font = Font(color="991B1B", bold=True)
        
        # Fix Matrix Widths (Accommodate multi-line text)
        for i in range(1, matrix_end_col + 1):
            col_letter = get_column_letter(i)
            ws.column_dimensions[col_letter].width = 20

        # Legend Formatting
        leg_start = legend_start_col + 1
        leg_end = leg_start + len(legend_df.columns) - 1
        
        for cell in ws[1][legend_start_col:leg_end]:
            cell.fill = header_fill_blue
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center', vertical='center')
            cell.border = thin_border
            
        for row in ws.iter_rows(min_row=2, max_row=len(legend_df)+1, min_col=leg_start, max_col=leg_end):
            for cell in row:
                cell.border = thin_border
                cell.alignment = Alignment(horizontal='center', vertical='center')
        
        # Fix Legend Widths (Auto-fit based on content)
        for i in range(leg_start, leg_end + 1):
            max_len = 0
            col_letter = get_column_letter(i)
            for cell in ws[col_letter]:
                try:
                    if len(str(cell.value)) > max_len: max_len = len(str(cell.value))
                except: pass
            ws.column_dimensions[col_letter].width = max_len + 5

    output.seek(0)
    return output