import os

import streamlit as st
from dotenv import load_dotenv
from project.agent import build_agent

load_dotenv()

st.set_page_config(page_title="LangChain Chatbot")
st.title("LangChain Chatbot")

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    st.error("Set the OPENAI_API_KEY environment variable before starting the app.")
    st.stop()

base_url = os.getenv("OPENAI_BASE_URL")
model = os.getenv("OPENAI_MODEL", "openai/gpt-oss-120b")
tavily_api_key = os.getenv("TAVILY_API_KEY")

# Groq keys use Groq's OpenAI-compatible API endpoint.
if not base_url and api_key.startswith("gsk_"):
    base_url = "https://api.groq.com/openai/v1"

if not tavily_api_key:
    st.info("Set TAVILY_API_KEY to enable web search. Weather search is available without it.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Ask me anything"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                agent = build_agent(
                    api_key=api_key,
                    model=model,
                    base_url=base_url,
                )
                response = agent.invoke(
                    {
                        "messages": [
                            {"role": message["role"], "content": message["content"]}
                            for message in st.session_state.messages
                        ]
                    },
                    config={"recursion_limit": 10},
                )
            except Exception as exc:
                st.error(f"Assistant request failed: {type(exc).__name__}: {exc}")
                st.stop()
        answer = response["messages"][-1].content
        st.markdown(answer)
    st.session_state.messages.append(
        {"role": "assistant", "content": answer}
    )