import streamlit as st
import pandas as pd
from ui.grids import render_employee_grid


def display_date_comparison(date_df, date_str):
    """Display comparison for a specific date using TABS"""
    date_data = date_df[date_df['Date_Str'] == date_str]
    
    if date_data.empty:
        st.warning(f"No data found for {date_str}")
        return
    
    date_obj = pd.to_datetime(date_str)
    day_of_week = date_obj.strftime('%A')
    
    # --- HEADER ---
    st.markdown(f"""
    <div class='date-card'>
        <h3>📅 {date_str} ({day_of_week})</h3>
    </div>
    """, unsafe_allow_html=True)
    
    # --- DATA PREPARATION ---
    
    # 1. Identify ALL Absentees (Status = ABSENT)
    all_absent = date_data[date_data['Status'] == 'ABSENT']
    
    # 2. Identify Shift Mismatches
    shift_mismatch = date_data[date_data['Status'].str.contains('SHIFT_MISMATCH', na=False)]
    
    # 3. Prepare Shift Data (Morning/Afternoon/Night)
    # CHANGE: We do NOT exclude 'all_absent' indices here. 
    # This ensures absentees appear in their respective shift tabs too.
    wfo_data = date_data[
        (date_data['Scheduled_Type'] == 'WFO') & 
        (~date_data.index.isin(shift_mismatch.index))
    ]
    
    morning_shift = wfo_data[wfo_data['Scheduled_Shift'] == 'Morning']
    afternoon_shift = wfo_data[wfo_data['Scheduled_Shift'] == 'Afternoon']
    night_shift = wfo_data[wfo_data['Scheduled_Shift'] == 'Night']
    
    # 4. Other Statuses
    leaves = date_data[date_data['Scheduled_Type'] == 'LEAVE']
    weekoffs = date_data[date_data['Scheduled_Type'] == 'WEEKOFF']
    
    # Others: Anyone not caught in the above buckets
    # Note: We must ensure we don't double count 'Others' if they are already in shift tabs
    others = date_data[~date_data.index.isin(
        morning_shift.index.union(afternoon_shift.index).union(night_shift.index)
        .union(leaves.index).union(weekoffs.index)
        .union(shift_mismatch.index) 
        # We don't exclude all_absent here because they are likely captured in morning/afternoon/night
        # If an absentee has NO shift info, they will fall into 'others' automatically
    )]
    
    # --- PREPARE TABS ---
    tabs_mapping = {}
    
    if not morning_shift.empty: tabs_mapping[f"Morning ({len(morning_shift)})"] = morning_shift
    if not afternoon_shift.empty: tabs_mapping[f"Afternoon ({len(afternoon_shift)})"] = afternoon_shift
    if not night_shift.empty: tabs_mapping[f"Night ({len(night_shift)})"] = night_shift
    
    if not shift_mismatch.empty: tabs_mapping[f"⚠️ MISMATCH ({len(shift_mismatch)})"] = shift_mismatch
    
    # Consolidated ABSENT Tab (Shows duplicates from above tabs, which is requested)
    if not all_absent.empty: tabs_mapping[f" ABSENT ({len(all_absent)})"] = all_absent
    
    if not leaves.empty: tabs_mapping[f"Leave ({len(leaves)})"] = leaves
    if not weekoffs.empty: tabs_mapping[f"Weekoff ({len(weekoffs)})"] = weekoffs
    if not others.empty: tabs_mapping[f"Non-Scheduled ({len(others)})"] = others
    
    # --- RENDER HORIZONTAL TABS ---
    if tabs_mapping:
        tab_labels = list(tabs_mapping.keys())
        st_tabs = st.tabs(tab_labels)
        
        for i, label in enumerate(tab_labels):
            with st_tabs[i]:
                df_to_render = tabs_mapping[label]
                
                # Visual overrides for the specific "ABSENT" tab to make it distinct
                override_class = None
                override_icon = None
                
                # Only apply special 'Question Mark' icon to the dedicated ABSENT tab
                # In the Shift tabs, they will appear with standard Red X (Status: Absent)
                if " ABSENT (" in label: 
                    override_class = "status-shift-mismatch" # Red border style
                    override_icon = "❓"
                
                render_employee_grid(
                    df_to_render, 
                    status_override_class=override_class, 
                    icon_override=override_icon
                )
    else:
        st.info("No data available for this date.")