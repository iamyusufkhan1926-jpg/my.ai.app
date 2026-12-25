import os
import urllib.parse
import requests
import streamlit as st
from google import genai
from google.genai import types

# --- 1. CUSTOM BRANDING (Change these to make it yours!) ---
APP_NAME = "Y.K.A.I."
APP_ICON = "ai.generated.png"
WELCOME_TEXT = "Welcome! Ask me anything or generate custom AI art."

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON)

# --- 2. PASSWORD PROTECTION ---
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        return True

    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption("Private access only. Enter the password to continue.")
    password_input = st.text_input("App Password", type="password")

    if st.button("Unlock App"):
        correct_password = os.environ.get("APP_PASSWORD")
        if correct_password and password_input == correct_password:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect password. Please try again.")
    return False

if not check_password():
    st.stop()

# --- 3. INITIALIZE GEMINI CLIENT ---
if "client" not in st.session_state:
    st.session_state.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# --- 4. SIDEBAR CONTROLS ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Generator"])
    st.divider()
    if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.session_state.chat_session = st.session_state.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction="You are a helpful, concise, and friendly AI assistant.",
                temperature=0.7,
            )
        )
        st.rerun()

# --- 5. MODE 1: TEXT CHAT ---
if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption(WELCOME_TEXT)

    if "chat_session" not in st.session_state:
        st.session_state.chat_session = st.session_state.client.chats.create(
            model="gemini-3.5-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction="You are a helpful, concise, and friendly AI assistant.",
                temperature=0.7,
            )
        )

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if user_prompt := st.chat_input("Type your message here..."):
        st.session_state.messages.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    response = st.session_state.chat_session.send_message(user_prompt)
                    st.markdown(response.text)
                    st.session_state.messages.append({"role": "assistant", "content": response.text})
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- 6. MODE 2: IMAGE GENERATOR ---
else:
    st.title("🎨 AI Image Generator")
    st.caption("Describe an image and wait ~15 seconds for it to generate.")
    image_prompt = st.chat_input("Describe the image you want to create...")

    if image_prompt:
        with st.chat_message("user"):
            st.markdown(image_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Generating image..."):
                try:
                    encoded_prompt = urllib.parse.quote(image_prompt)
                    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=768&height=768&nologo=true"
                    response = requests.get(image_url, timeout=60)
                    response.raise_for_status()

                    st.image(response.content, caption=image_prompt)
                    st.download_button(
                        label="Download Image",
                        data=response.content,
                        file_name="ai_generated.png",
                        mime="image/png",
                    )
                except Exception as e:
                    st.error(f"An error occurred: {e}")
