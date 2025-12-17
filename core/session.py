import streamlit as st
from config.settings import SHIFT_DEVIATION_CONFIG

def init_session():
    defaults = {
        "processed_data": None,
        "employee_summary": None,
        "raw_data": None,
        "shift_schedule": None,
        "attendance_daily": None,
        "comparison_data": None,
        "employee_mapping": {},
        "parsing_info": {},
        "attendance_file": None,
        "shift_file": None,
        "files_processed": False,
        "deviation_config": SHIFT_DEVIATION_CONFIG.copy(),
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
