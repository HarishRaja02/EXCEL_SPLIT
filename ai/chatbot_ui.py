import streamlit as st
import json

from ai.groq_client import get_groq_client
from ai.graph_builder import build_attendance_graph_from_df
from ai.rag_retrieval import graph_rag_retrieve
from ai.prompts import SYSTEM_PROMPT, USER_RULES_PROMPT

KNOWLEDGE_BASE_CHAT_HISTORY_KEY = "knowledge_base_chat_history"
def render_chatbot_interface():
    """
    Renders the AI Tab using the logic from gr.py
    """
    
    # ---- Session State Init ----
    if KNOWLEDGE_BASE_CHAT_HISTORY_KEY not in st.session_state:
        st.session_state[KNOWLEDGE_BASE_CHAT_HISTORY_KEY] = []

    # ---- 1. Auto-Load Data from Previous Tabs ----
    # Instead of uploading, we check if data exists in memory
    if st.session_state.comparison_data is not None and not st.session_state.comparison_data.empty:
        
        # Build graph if not already built or if data changed
        if "kb_graph_hash" not in st.session_state or st.session_state.kb_graph_hash != len(st.session_state.comparison_data):
            with st.spinner("🧠 Building Knowledge Graph from processed data..."):
                df = st.session_state.comparison_data
                st.session_state.kb_graph = build_attendance_graph_from_df(df)
                
                # Convert DF to CSV string for fallback text context
                st.session_state.kb_text_content = df.to_csv(index=False)
                st.session_state.kb_graph_hash = len(df)
                st.success("Attendance data loaded into AI Context.")
    else:
        st.info("⚠️ No attendance data found. Please process files in the sidebar first.")
        # Optional: Keep the file uploader from gr.py as a fallback if you want
        uploaded_file = st.file_uploader("Or upload an external Knowledge Base (PDF/TXT)", type=["pdf", "txt", "csv"])
        if uploaded_file:
            # (Logic from gr.py to extract text would go here if needed)
            pass
        return

    # ---- 2. Chat History Display ----
    # Display clear button
    col1, col2 = st.columns([6, 1])
    with col2:
        if st.button("Clear Chat"):
            st.session_state[KNOWLEDGE_BASE_CHAT_HISTORY_KEY] = []
            st.rerun()

    for msg in st.session_state[KNOWLEDGE_BASE_CHAT_HISTORY_KEY]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # ---- 3. Chat Input & Processing ----
    user_question = st.chat_input("Ask about attendance, late comers, shifts...")

    if user_question:
        # Add User Message
        st.session_state[KNOWLEDGE_BASE_CHAT_HISTORY_KEY].append({
            "role": "user",
            "content": user_question
        })
        with st.chat_message("user"):
            st.markdown(user_question)

        # Generate AI Response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                client = get_groq_client()
                if client:
                    # RAG: Retrieve context
                    graph_data = graph_rag_retrieve(
                        st.session_state.kb_graph,
                        user_question
                    )

                    # Format Context
                    if graph_data:
                        knowledge_base_text = json.dumps(graph_data, indent=2)
                    else:
                        # Fallback to first 200 rows of raw text if graph lookup failed
                        knowledge_base_text = st.session_state.kb_text_content[:20000]

                    # 🔒 STRICT PROMPT FROM gr.py
                    

                    try:
                        response = client.chat.completions.create(
                            model="llama-3.3-70b-versatile",
                            messages=[
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt}
                            ],
                            temperature=0.3,
                            max_tokens=2000
                        )
                        answer = response.choices[0].message.content.strip()
                        st.markdown(answer)
                        
                        st.session_state[KNOWLEDGE_BASE_CHAT_HISTORY_KEY].append({
                            "role": "assistant",
                            "content": answer
                        })
                    except Exception as e:
                        st.error(f"Error calling AI: {str(e)}")