import networkx as nx

def build_attendance_graph_from_df(df):
    """
    Builds a Knowledge Graph from the processed comparison dataframe.
    Maps version2.py columns to the graph structure.
    """
    if df is None or df.empty:
        return None

    G = nx.DiGraph()

    for _, row in df.iterrows():
        # Map version2.py columns to Graph nodes
        emp_name = str(row.get("Attendance_Name", "Unknown"))
        if emp_name == "nan" or not emp_name:
            emp_name = str(row.get("Schedule_Name", "Unknown"))
            
        shift = str(row.get("Scheduled_Shift", "General"))
        date_str = str(row.get("Date_Str", ""))
        
        # Create Employee Node
        # We make the node unique per date to handle daily logs, 
        # or we can keep it simple. Let's make it detailed.
        node_id = f"{emp_name}_{date_str}"
        
        G.add_node(
            node_id,
            type="Daily_Record",
            employee=emp_name,
            date=date_str,
            in_time=str(row.get("First_IN", "")),
            out_time=str(row.get("Last_OUT", "")),
            late_minutes=row.get("Late_Minutes", 0),
            status=row.get("Status", ""),
            dept=row.get("Department", "")
        )

        # Links
        G.add_node(emp_name, type="Employee")
        G.add_edge(emp_name, node_id, relation="HAS_RECORD")
        
        G.add_node(shift, type="Shift")
        G.add_edge(node_id, shift, relation="ASSIGNED_TO")

    return G