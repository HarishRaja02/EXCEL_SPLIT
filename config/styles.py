import streamlit as st


def load_css():
    st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1E3A8A;
        text-align: center;
        margin-bottom: 1rem;
    }
    .sub-header {
        font-size: 1.5rem;
        color: #3B82F6;
        margin-top: 2rem;
        margin-bottom: 1rem;
    }
    .metric-card {
        background-color: #F8FAFC;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #3B82F6;
        margin-bottom: 1rem;
    }
    .stDataFrame {
        border-radius: 0.5rem;
        overflow: hidden;
    }
    .warning-box {
        background-color: #FEF3C7;
        border: 1px solid #F59E0B;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    .success-box {
        background-color: #D1FAE5;
        border: 1px solid #10B981;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    .info-box {
        background-color: #E0F2FE;
        border: 1px solid #0EA5E9;
        border-radius: 0.5rem;
        padding: 1rem;
        margin: 1rem 0;
    }
    
    /* --- UPDATED DATE CARD --- */
    .date-card {
        background-color: #E0F2FE;
        padding: 1rem;
        border-radius: 0.5rem;
        margin-bottom: 1rem;
        border-left: 4px solid #0EA5E9;
        /* Ensure text is dark and left-aligned */
        color: #000000 !important;
        text-align: left !important;
    }
    .date-card h3 {
        color: #000000 !important;
        margin: 0;
        padding: 0;
    }
    
    .employee-status-card {
        padding: 0.75rem;
        border-radius: 0.5rem;
        margin-bottom: 0.5rem;
        border-left: 4px solid;
        color: #000000 !important;
    }
    .employee-status-card div,
    .employee-status-card small,
    .employee-status-card strong {
        color: #000000 !important;
    }
    .status-present { background-color: #D1FAE5; border-left-color: #10B981; }
    .status-absent { background-color: #FEE2E2; border-left-color: #EF4444; }
    .status-wfh { background-color: #E0F2FE; border-left-color: #0EA5E9; }
    .status-leave { background-color: #FEF3C7; border-left-color: #F59E0B; }
    .status-weekoff { background-color: #EDE9FE; border-left-color: #8B5CF6; }
    .shift-morning { background-color: #F0F9FF; }
    .shift-afternoon { background-color: #FFFBEB; }
    .shift-night { background-color: #F5F3FF; }
    .status-late { background-color: #FEF3C7; border-left-color: #F59E0B; }
    .status-shift-mismatch { background-color: #EEF2FF; border-left-color: #4F46E5; }
    
    .match-exact { border: 2px solid #10B981; }
    .match-name-only { border: 2px dashed #F59E0B; }
    .match-id-only { border: 2px dotted #3B82F6; }
    .no-match { border: 2px solid #EF4444; }
</style>
""", unsafe_allow_html=True)