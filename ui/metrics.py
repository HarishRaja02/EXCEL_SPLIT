import streamlit as st
def display_metrics(summary_df):
    """Display key metrics in a nice layout"""
    if summary_df is None or summary_df.empty:
        return
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_employees = summary_df['Name'].nunique()
        st.metric("👥 Total Employees", total_employees)
    
    with col2:
        total_days = len(summary_df['Date'].unique())
        st.metric("📅 Total Days", total_days)
    
    with col3:
        avg_hours = summary_df['Total Hours'].mean() if len(summary_df) > 0 else 0
        st.metric("⏱️ Avg Hours/Day", f"{avg_hours:.1f}")
    
    with col4:
        total_sessions = summary_df['Total Sessions'].sum()
        st.metric("🔄 Total Sessions", total_sessions)

def display_comparison_metrics(comparison_df, match_stats):
    """Display comparison metrics"""
    if comparison_df is None or comparison_df.empty:
        return
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_days = comparison_df['Date_Str'].nunique()
        st.metric("📅 Total Days", total_days)
    
    with col2:
        wfo_days = len(comparison_df[comparison_df['Scheduled_Type'] == 'WFO'])
        st.metric("👔 WFO Days", wfo_days)
    
    with col3:
        if match_stats:
            exact_matches = match_stats.get('exact_matches', 0)
            total_attendance = match_stats.get('total_attendance', 0)
            match_rate = (exact_matches / total_attendance * 100) if total_attendance > 0 else 0
            st.metric("🎯 Match Rate", f"{match_rate:.1f}%", delta=f"{exact_matches}/{total_attendance}")
    
    with col4:
        # Calculate Compliance only for WFO scheduled days
        wfo_data = comparison_df[comparison_df['Scheduled_Type'] == 'WFO']
        compliant_wfo = len(wfo_data[wfo_data['Compliance'] == 'COMPLIANT'])
        total_wfo = len(wfo_data)
        
        compliance_rate = (compliant_wfo / total_wfo * 100) if total_wfo > 0 else 0
        st.metric("📊 WFO Compliance", f"{compliance_rate:.1f}%", delta=f"{compliant_wfo}/{total_wfo}")
