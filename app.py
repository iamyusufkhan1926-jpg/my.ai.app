import io
import re
import base64
import streamlit as st
import streamlit.components.v1 as components
from g4f.client import Client
from gtts import gTTS

# --- SETTINGS (ENTER NUMBER OF YEARS BELOW) ---
APP_NAME, APP_ICON = "Y.K.A.I.", "🎶"
MARRIED_YEARS = "48"  # <-- Change this to the exact number of years Nani & Nanu have been married!

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="centered")

st.title(f"{APP_ICON} {APP_NAME}")
st.caption("Ask me anything, or tell me to **sing a song** for Nani & Nanu!")

st.session_state.setdefault("client", Client())
st.session_state.setdefault("messages", [])

with st.sidebar:
    st.header("Celebration Mode 🎉")
    st.info("Turn your speaker or phone volume to **100%**, then type:\n\n**Sing an anniversary song for Nani and Nanu!**")
    if st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

def play_loud_song(mp3_bytes):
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
        with st.spinner("Awaz set kar raha hoon..." if wants_song else "Thinking..."):
            try:
                sys_prompt = (
                    f"You are Y.K.A.I., a joyful, loving AI singer. Write a short, heartfelt, rhythmic, rhyming anniversary song in a sweet Hindi-Urdu mix (written in Roman Hindi/Urdu script so it is easy to read and pronounce aloud) celebrating Nani and Nanu's {MARRIED_YEARS} years of marriage together. Include warm wishes, pyaar, dua, and happiness. Output ONLY the song lyrics with musical notes like ♪ ♫ and NO intro or outro text!"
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
                    clean_text = re.sub(r"[#*♪♫🎵🎶_]", "", reply)
                    buf = io.BytesIO()
                    gTTS(text=clean_text, lang="hi", slow=False).write_to_fp(buf)
                    audio_bytes = buf.getvalue()
                    play_loud_song(audio_bytes)
                    msg_data["audio"] = audio_bytes

                st.session_state.messages.append(msg_data)
            except Exception as e:
                st.error(f"Free server is busy—please try sending again: {e}")
