import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    try:
        import streamlit as st
        api_key = st.secrets["GROQ_API_KEY"]
    except Exception:
        pass

client = Groq(api_key=api_key)

MODEL_NAME = "openai/gpt-oss-120b"


def ask_llm(prompt, temperature=0):
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    print(ask_llm("Say hello in one sentence."))