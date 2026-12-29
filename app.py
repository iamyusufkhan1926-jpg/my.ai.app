import os
import re
import base64
import asyncio
import streamlit as st
import streamlit.components.v1 as components
from g4f.client import Client
import edge_tts

APP_NAME, APP_ICON = "Y.K.A.I.", "🎶"
st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="centered")

st.title(f"{APP_ICON} {APP_NAME}")
st.caption("Ask me anything, or tell me to **sing a song** for Nani & Nanu!")

st.session_state.setdefault("client", Client())
st.session_state.setdefault("messages", [])

with st.sidebar:
    st.header("Celebration Mode 🎉")
    st.info("Turn your speaker volume to **100%**, then type:\n\n**Sing a happy anniversary song for Nani and Nanu!**")
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

def play_loud_audio(mp3_bytes):
    b64 = base64.b64encode(mp3_bytes).decode()
    components.html(f"""
    <audio id="song" controls autoplay style="width:100%;">
        <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
    </audio>
    <script>
        const a = document.getElementById('song');
        a.volume = 1.0;
        a.play().catch(() => {{}});
    </script>
    """, height=60)

async def make_neural_voice(text):
    communicate = edge_tts.Communicate(text, "hi-IN-SwaraNeural", rate="-5%", pitch="+4Hz")
    out = b""
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            out += chunk["data"]
    return out

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "audio" in msg:
            st.audio(msg["audio"], format="audio/mp3")

if prompt := st.chat_input("Say something or tell me to sing a song..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.chat_message("user").markdown(prompt)

    wants_song = any(w in prompt.lower() for w in ["sing", "song", "gaana", "gao", "music", "anniversary", "mubarak"])

    with st.chat_message("assistant"):
        with st.spinner("Taiyaar ho raha hoon..." if wants_song else "Thinking..."):
            try:
                sys_prompt = (
                    "You are Y.K.A.I., a loving AI singer. Write a short, emotional, rhyming anniversary song in Hindi-Urdu mix (Roman script) for Nani and Nanu. Output ONLY the lyrics with ♪ ♫ and no extra talk."
                    if wants_song else
                    "You are Y.K.A.I., a helpful, warm, and concise AI assistant."
                )
                msgs = [{"role": "system", "content": sys_prompt}] + [
                    {"role": m["role"], "content": m["content"]} for m in st.session_state.messages[-8:]
                ]
                reply = st.session_state.client.chat.completions.create(model="", messages=msgs).choices[0].message.content
                st.markdown(reply)

                msg_data = {"role": "assistant", "content": reply}
                if wants_song:
                    if os.path.exists("anniversary_song.mp3"):
                        with open("anniversary_song.mp3", "rb") as f:
                            audio_bytes = f.read()
                    else:
                        clean_text = re.sub(r"[#*♪♫🎵🎶_]", "", reply)
                        audio_bytes = asyncio.run(make_neural_voice(clean_text))

                    play_loud_audio(audio_bytes)
                    msg_data["audio"] = audio_bytes

                st.session_state.messages.append(msg_data)
            except Exception as e:
                st.error(f"Server busy—please try again: {e}")
