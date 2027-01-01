import os

import streamlit as st
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="LangChain Chatbot")
st.title("LangChain Chatbot")

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    st.error("Set the OPENAI_API_KEY environment variable before starting the app.")
    st.stop()

base_url = os.getenv("OPENAI_BASE_URL")
model = os.getenv("OPENAI_MODEL", "openai/gpt-oss-120b")

# Groq keys use Groq's OpenAI-compatible API endpoint.
if not base_url and api_key.startswith("gsk_"):
    base_url = "https://api.groq.com/openai/v1"

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask me anything"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    history = [
        SystemMessage(content="You are a helpful assistant."),
        *[
            HumanMessage(content=message["content"])
            if message["role"] == "user"
            else AIMessage(content=message["content"])
            for message in st.session_state.messages
        ],
    ]
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                response = ChatOpenAI(
                    model=model,
                    temperature=0.7,
                    api_key=api_key,
                    base_url=base_url,
                    timeout=30,
                    max_retries=0,
                ).invoke(history)
            except Exception as exc:
                st.error(f"Model request failed: {type(exc).__name__}: {exc}")
                st.stop()
        st.markdown(response.content)
    st.session_state.messages.append(
        {"role": "assistant", "content": response.content}
    )