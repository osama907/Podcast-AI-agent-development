import streamlit as st
import requests

# FastAPI backend URL
BASE_URL = "http://localhost:8000"

st.set_page_config(page_title="Podcast AI", page_icon="🎙️", layout="centered")

st.title("🎙️ Podcast AI Assistant")
st.write("Process podcast RSS feeds and ask AI personas about them.")

# --- RSS Feed Processor ---
st.subheader("1️⃣ Process an RSS Feed")
rss_url = st.text_input("Enter RSS Feed URL:")

if st.button("Process Feed"):
    if rss_url.strip():
        with st.spinner("Processing feed... This may take a while ⏳"):
            try:
                response = requests.post(f"{BASE_URL}/process_rss", params={"rss_url": rss_url})
                if response.status_code == 200:
                    st.success(response.json()["message"])
                else:
                    st.error(f"Error: {response.text}")
            except Exception as e:
                st.error(f"Failed to connect to backend: {e}")
    else:
        st.warning("Please enter an RSS feed URL.")

# --- Ask a Question ---
st.subheader("2️⃣ Ask a Question")
question = st.text_input("Enter your question:")

if st.button("Ask"):
    if question.strip():
        with st.spinner("Getting AI responses..."):
            try:
                response = requests.get(f"{BASE_URL}/ask", params={"question": question})
                if response.status_code == 200:
                    data = response.json()
                    st.markdown("### 📜 Summary")
                    st.write(data["summary"])

                    st.markdown("### 👥 Persona Responses")
                    for persona, answer in data["individual_responses"].items():
                        st.markdown(f"**{persona}**:")
                        st.write(answer)
                else:
                    st.error(f"Error: {response.text}")
            except Exception as e:
                st.error(f"Failed to connect to backend: {e}")
    else:
        st.warning("Please enter a question.")
