import pandas as pd
from datetime import datetime
import io

def create_weekly_tailgating_matrix(summary_df):
    """
    Tab 3: Generates a Weekly Tailgating/Punch Integrity Matrix.
    Cell Content: IN/OUT Counts (e.g., "IN:2 \n OUT:1") or "NO_DATA"
    """
    import io
    from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    
    if summary_df is None or summary_df.empty: return None
    
    matrix_df = summary_df.copy()
    matrix_df['Date_Str'] = matrix_df['Date'].dt.strftime('%Y-%m-%d')
    
    # 1. Generate Week Groups
    unique_dates = sorted(matrix_df['Date_Str'].unique())
    chunk_size = 3 
    date_to_week_map = {date: f"Week {(i // chunk_size) + 1}" for i, date in enumerate(unique_dates)}
    matrix_df['Week_Group'] = matrix_df['Date_Str'].map(date_to_week_map)
    
    # 2. Define Cell Content Logic
    def get_punch_status(row):
        in_c = row.get('IN Events', 0)
        out_c = row.get('OUT Events', 0)
        
        if in_c == 0 and out_c == 0: return "NO_DATA" # Explicitly mark no data
        if in_c == out_c: return "OK"
        return f"IN:{in_c}\nOUT:{out_c}" # Mismatch

    matrix_df['Display_Val'] = matrix_df.apply(get_punch_status, axis=1)
    
    # 3. Pivot (Fill NaNs with NO_DATA for missing dates)
    pivot = matrix_df.pivot_table(
        index=['Name', 'Department'], 
        columns=['Week_Group', 'Date_Str'], 
        values='Display_Val', 
        aggfunc='first'
    ).fillna("NO_DATA")
    
    # 4. Excel Formatting
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        pivot.to_excel(writer, sheet_name='Weekly_Tailgating')
        ws = writer.sheets['Weekly_Tailgating']
        
        # Styles
        header_fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid") # Dark Blue
        header_font = Font(color="FFFFFF", bold=True)
        thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
        
        fill_mismatch = PatternFill("solid", fgColor="FECACA") # Light Red
        fill_ok = PatternFill("solid", fgColor="F3F4F6")       # Light Grey
        
        # Apply Header Styles (Rows 1 & 2)
        for row in ws.iter_rows(min_row=1, max_row=2):
            for cell in row:
                cell.fill = header_fill
                cell.font = header_font
                cell.border = thin_border
                cell.alignment = Alignment(horizontal='center', vertical='center')

        # Format Data Cells
        for row in ws.iter_rows(min_row=3):
            for cell in row:
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                cell.border = thin_border
                
                if cell.column > 2 and cell.value:
                    val = str(cell.value)
                    if "IN:" in val: # Mismatch detected
                        cell.fill = fill_mismatch
                        cell.font = Font(color="991B1B", bold=True)
                    elif "OK" in val:
                        cell.fill = fill_ok
                        cell.font = Font(color="374151")
                    # NO_DATA cells will have default white background

        # Auto-width
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                try: 
                    lines = str(cell.value).split('\n')
                    max_len = max(max_len, max(len(l) for l in lines))
                except: pass
            ws.column_dimensions[col_letter].width = max_len + 4

    output.seek(0)
    return output