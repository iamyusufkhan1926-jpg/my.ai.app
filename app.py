import io
import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="My AI Studio", page_icon="🎨")

if "client" not in st.session_state:
    st.session_state.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

# Sidebar mode switcher
with st.sidebar:
    st.header("Mode")
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Generator"])

# --- MODE 1: TEXT CHAT ---
if mode == "💬 Chat":
    st.title("🤖 My AI Assistant")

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

# --- MODE 2: IMAGE GENERATOR ---
else:
    st.title("🎨 AI Image Generator")
    image_prompt = st.chat_input("Describe the image you want to create...")

    if image_prompt:
        with st.chat_message("user"):
            st.markdown(image_prompt)

        with st.chat_message("assistant"):
            with st.spinner("Generating image..."):
                try:
                    response = st.session_state.client.models.generate_content(
                        model="gemini-3.1-flash-lite-image",
                        contents=image_prompt,
                        config=types.GenerateContentConfig(
                            response_modalities=["IMAGE"]
                        ),
                    )
                    image_found = False
                    for part in response.parts:
                        if part.inline_data:
                            img = part.as_image()
                            st.image(img, caption=image_prompt)

                            # Convert to bytes for the download button
                            buf = io.BytesIO()
                            img.save(buf, format="PNG")
                            st.download_button(
                                label="Download Image",
                                data=buf.getvalue(),
                                file_name="ai_generated.png",
                                mime="image/png",
                            )
                            image_found = True

                    if not image_found:
                        st.warning("No image was returned. Try rephrasing your prompt.")
                except Exception as e:
                    st.error(f"An error occurred: {e}")
