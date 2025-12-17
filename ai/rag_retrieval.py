def graph_rag_retrieve(G, question):
    """
    Retrieves relevant records from the graph based on the user's question.
    """
    if G is None:
        return None

    q = question.lower()
    results = []
    
    # 1. Search Logic
    # If specific employee mentioned
    target_nodes = []
    
    # Simple keyword search through nodes
    for node, data in G.nodes(data=True):
        if data.get("type") == "Daily_Record":
            emp_name = data.get("employee", "").lower()
            
            # Context Matching
            match = False
            if emp_name in q: 
                match = True
            elif "late" in q and data.get("late_minutes", 0) > 0:
                match = True
            elif "absent" in q and "ABSENT" in str(data.get("status", "")):
                match = True
            elif "summary" in q or "report" in q:
                match = True # Return a sample for summary
            
            if match:
                results.append({
                    "Date": data.get("date"),
                    "Employee": data.get("employee"),
                    "Department": data.get("dept"),
                    "In_Time": data.get("in_time"),
                    "Out_Time": data.get("out_time"),
                    "Late_Minutes": data.get("late_minutes"),
                    "Status": data.get("status")
                })

    # Limit results to avoid token overflow
    return results[:50] if results else None


def handle_attendance_query(user_query, comparison_df):
    if comparison_df is None or comparison_df.empty:
        return "No attendance data is available yet."

    query = user_query.lower()

    # Query: Late by more than 15 minutes
    if "late" in query and "15" in query:
        late_df = comparison_df[
            (comparison_df["Late_Minutes"] > 15) &
            (comparison_df["Scheduled_Type"] == "WFO")
        ]

        if late_df.empty:
            return "No employees were late by more than 15 minutes."

        names = late_df["Attendance_Name"].dropna().unique()
        return (
            "Employees late by more than 15 minutes:\n"
            + "\n".join(f"- {name}" for name in names)
        )

    return "Sorry, I couldn't understand that question yet."

             
# ==========================================
# 🤖 AI CHATBOT MODULE (Graph RAG Integration)
# ==========================================
import json
import networkx as nx # Ensure networkx is installed
from groq import Groq

# Constants
KNOWLEDGE_BASE_CHAT_HISTORY_KEY = "kb_chat_history"