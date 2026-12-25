import os
import time
import urllib.parse
import requests
import streamlit as st
import extra_streamlit_components as stx

# --- 1. SETTINGS & BRANDING ---
APP_NAME = "Y.K.A.I."
APP_ICON = "⚡"
STORE_LINK = "https://payhip.com"  # Replace with your free Payhip or Gumroad link

FREE_HOURS = 4        # Number of free hours allowed per day (change to 2 if you want)
COOLDOWN_HOURS = 24   # Hours before the free trial resets

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON)

# --- 2. INITIALIZE COOKIE MANAGER ---
cookie_manager = stx.CookieManager()

# Give cookies a brief moment to load on first render
time.sleep(0.2)

# Check if user already unlocked VIP
if "pro_unlocked" not in st.session_state:
    st.session_state.pro_unlocked = cookie_manager.get("ykai_vip") == "true"

# --- 3. 1-HOUR DAILY TRIAL TIMER LOGIC ---
now = time.time()
trial_start = cookie_manager.get("ykai_trial_start")

if not st.session_state.pro_unlocked:
    if trial_start is None:
        # First visit or 24 hours have passed: start a fresh 1-hour free window!
        trial_start = now
        cookie_manager.set("ykai_trial_start", str(trial_start), key="set_trial")
    else:
        trial_start = float(trial_start)

    elapsed_seconds = now - trial_start
    free_limit_seconds = FREE_HOURS * 3600
    cooldown_limit_seconds = COOLDOWN_HOURS * 3600

    # If 24 hours have passed since yesterday's session started, reset their 1-hour timer
    if elapsed_seconds >= cooldown_limit_seconds:
        trial_start = now
        elapsed_seconds = 0
        cookie_manager.set("ykai_trial_start", str(trial_start), key="reset_trial")

    # Check if their 1-hour free window is over
    if elapsed_seconds >= free_limit_seconds:
        seconds_until_reset = int(cooldown_limit_seconds - elapsed_seconds)
        hours_left = seconds_until_reset // 3600
        mins_left = (seconds_until_reset % 3600) // 60

        st.title(f"⏳ {APP_NAME} — Daily Free Time Ended")
        st.warning(
            f"You have used your **{FREE_HOURS} hour(s)** of free access for today.\n\n"
            f"🕒 Your next free session unlocks automatically in **{hours_left}h {mins_left}m**, "
            f"or you can unlock unlimited 24/7 access now!"
        )

        col1, col2 = st.columns(2)
        with col1:
            st.link_button("💎 Unlock Unlimited Access ($5)", STORE_LINK, use_container_width=True)
        with col2:
            vip_code = st.text_input("Have a VIP Code?", type="password", label_visibility="collapsed", placeholder="Enter VIP Code...")
            if st.button("Unlock Now", use_container_width=True):
                valid_codes = [c.strip() for c in os.environ.get("PRO_CODES", "YKAI-VIP-101").split(",")]
                if vip_code in valid_codes:
                    st.session_state.pro_unlocked = True
                    cookie_manager.set("ykai_vip", "true", key="set_vip")
                    st.rerun()
                else:
                    st.error("Invalid VIP code.")
        st.stop()
    else:
        # Calculate remaining free minutes to show in the sidebar
        mins_remaining = int((free_limit_seconds - elapsed_seconds) // 60)
else:
    mins_remaining = None

# --- 4. SIDEBAR & TIMER DISPLAY ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")
    if st.session_state.pro_unlocked:
        st.success("💎 **VIP Unlimited Active**")
    else:
        st.info(f"⏳ Free Time Left: **{mins_remaining} min**")
        st.link_button("💎 Remove Time Limit ($5)", STORE_LINK, use_container_width=True)

    st.divider()
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Generator"])

    if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# --- 5. MODE 1: TEXT CHAT ---
if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption("Ask me anything!")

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
                    api_messages = [
                        {"role": "system", "content": "You are Y.K.A.I., a helpful, concise, and friendly AI assistant."}
                    ] + st.session_state.messages
                    response = requests.post(
                        "https://pollinations.ai",
                        json={"messages": api_messages, "model": "openai"},
                        timeout=60
                    )
                    response.raise_for_status()
                    st.markdown(response.text)
                    st.session_state.messages.append({"role": "assistant", "content": response.text})
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- 6. MODE 2: IMAGE GENERATOR ---
else:
    st.title(f"🎨 {APP_NAME} — Image Studio")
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
                    st.download_button("Download Image", data=response.content, file_name="ykai_generated.png", mime="image/png")
                except Exception as e:
                    st.error(f"An error occurred: {e}")
