from groq import Groq

def get_groq_client():
    """Initialize Groq Client with the key from your provided file"""
    try:
        return Groq(
            api_key=""
        )
    except Exception as e:
        st.error(f"Groq client error: {e}")
        return None