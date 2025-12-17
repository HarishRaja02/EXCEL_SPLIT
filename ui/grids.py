import streamlit as st
import pandas as pd
import numpy as np



def render_employee_grid(df, status_override_class=None, icon_override=None):
    """Helper function to render employee cards in a grid layout"""
    if df.empty:
        st.info("No employees in this category.")
        return

    # Display in columns of 3
    cols = st.columns(3)
    col_idx = 0

    for _, emp in df.iterrows():
        with cols[col_idx]:
            # --- Determine Styles based on Data ---
            
            # Default classes
            status_class = "status-present"
            status_icon = "✅"
            
            # Logic for Styles
            status_str = str(emp['Status']).upper()
            
            if 'ABSENT' in status_str:
                status_class = "status-absent"
                status_icon = "❌"
                # Special override for Schedule Only
                if status_override_class: 
                    status_class = status_override_class
            elif 'LATE' in status_str:
                status_class = "status-late"
                status_icon = "⚠️"
            elif 'LEAVE' in status_str:
                status_class = "status-leave" 
                status_icon = "🗓️"
            elif 'WEEKOFF' in status_str:
                status_class = "status-weekoff"
                status_icon = "🎯"
            elif 'WFH' in status_str:
                status_class = "status-wfh" if 'LOGGED' in status_str else "status-absent"
                status_icon = "🏠"
            elif 'SHIFT_MISMATCH' in status_str:
                 status_class = "status-shift-mismatch"
                 status_icon = "🔵"

            # Allow icon overrides
            if icon_override:
                status_icon = icon_override

            # Match type styling
            match_type = emp.get('Match_Type', '')
            match_class = "no-match"
            if match_type == 'exact': match_class = "match-exact"
            elif match_type == 'name_only': match_class = "match-name-only"
            elif match_type == 'id_only': match_class = "match-id-only"
            elif match_type == 'schedule_only': match_class = "match-id-only"

            # Time formatting
            first_in = emp['First_IN'].strftime('%H:%M') if pd.notna(emp['First_IN']) else 'No IN'
            last_out = emp['Last_OUT'].strftime('%H:%M') if pd.notna(emp['Last_OUT']) else 'No OUT'
            
            name = emp['Attendance_Name'] or emp['Schedule_Name']
            dept = emp.get('Department', '')
            
            # --- HTML Card Generation (Fixed Indentation) ---
            # NOTE: The string below is flush left to prevent Markdown code block rendering
            card_html = f"""
<div class='employee-status-card {status_class} {match_class}'>
    <div style='display: flex; justify-content: space-between; align-items: center;'>
        <div>
            <strong>{name}</strong>
            <br/>
            <small>Sched: {emp['Schedule_ID'] or 'No ID'}</small>
        </div>
        <span style='font-size: 1.2rem;'>{status_icon}</span>
    </div>
    <div style='font-size: 0.9rem; margin-top: 0.5rem;'>
        <div><strong>Match:</strong> {match_type}</div>
        <div><strong>Shift:</strong> {emp['Scheduled_Shift'] or emp['Scheduled_Type']}</div>
        <div><strong>First IN:</strong> {first_in}</div>
        <div><strong>Last OUT:</strong> {last_out}</div>
        <div><strong>Total Hours:</strong> {emp['Total_Hours']}</div>
        <div><strong>Status:</strong> {emp['Status']}</div>
    </div>
</div>
"""
            st.markdown(card_html, unsafe_allow_html=True)

        col_idx = (col_idx + 1) % 3