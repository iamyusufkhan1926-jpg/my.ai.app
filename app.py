import urllib.parse
import requests
import streamlit as st

# --- 1. CUSTOM BRANDING ---
APP_NAME = "Y.K.A.I."
APP_ICON = "⚡"
WELCOME_TEXT = "Welcome to Y.K.A.I.! Ask me anything or generate custom AI art — 100% free, no setup needed."

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON)

# --- 2. SIDEBAR CONTROLS ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Generator"])
    st.divider()
    if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# --- 3. MODE 1: AUTOMATIC TEXT CHAT (FREE, NO API KEY NEEDED) ---
if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption(WELCOME_TEXT)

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
                    # Send conversation history so the AI remembers context
                    api_messages = [
                        {"role": "system", "content": "You are Y.K.A.I., a helpful, concise, and friendly AI assistant."}
                    ] + st.session_state.messages

                    response = requests.post(
                        "https://pollinations.ai",
                        json={"messages": api_messages, "model": "openai"},
                        timeout=60
                    )
                    response.raise_for_status()
                    ai_reply = response.text

                    st.markdown(ai_reply)
                    st.session_state.messages.append({"role": "assistant", "content": ai_reply})
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- 4. MODE 2: AUTOMATIC IMAGE GENERATOR (FREE, NO API KEY NEEDED) ---
else:
    st.title(f"{APP_ICON} {APP_NAME} — Image Studio")
    st.caption("Describe an image and wait ~15 seconds for it to generate.")
    image_prompt = st.chat_input("Describe the image you want to create...")

    if image_prompt:
        with st.chat_message("user"):
            st.markdown(image_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Generating image..."):
                try:
                    encoded_prompt = urllib.parse.quote(image_prompt)
                    image_url = f"https://pollinations.ai{encoded_prompt}?width=768&height=768&nologo=true"
                    response = requests.get(image_url, timeout=60)
                    response.raise_for_status()

                    st.image(response.content, caption=image_prompt)
                    st.download_button(
                        label="Download Image",
                        data=response.content,
                        file_name="ykai_generated.png",
                        mime="image/png",
                    )
                except Exception as e:
                    st.error(f"An error occurred: {e}")
