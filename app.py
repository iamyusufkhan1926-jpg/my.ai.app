import os
import time
import base64
import requests
import streamlit as st
import extra_streamlit_components as stx
from g4f.client import Client

# --- 1. SETTINGS & TIERS (CODES DIRECTLY IN PYTHON) ---
APP_NAME, APP_ICON = "Y.K.A.I.", "⚡"
COOLDOWN_HOURS, SUBSCRIPTION_DAYS = 24, 30

TIERS = {
    "Free":    {"hours": 4,  "price": "₹0",    "qr": None,             "codes": []},
    "Lite":    {"hours": 10, "price": "₹100",  "qr": "qr_lite.png",    "codes": ["LITE-101", "LITE-102", "LITE-103", "LITE-104", "LITE-105"]},
    "Amateur": {"hours": 15, "price": "₹500",  "qr": "qr_amateur.png", "codes": ["AMA-201", "AMA-202", "AMA-203", "AMA-204", "AMA-205"]},
    "Pro":     {"hours": 18, "price": "₹1000", "qr": "qr_pro.png",     "codes": ["PRO-301", "PRO-302", "PRO-303", "PRO-304", "PRO-305"]},
    "Pro Max": {"hours": 24, "price": "₹1500", "qr": "qr_promax.png",  "codes": ["MAX-401", "MAX-402", "MAX-403", "MAX-404", "MAX-405"]},
}

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON, layout="centered")
cookie_manager = stx.CookieManager()
now = time.time()

# --- 2. HELPER FUNCTIONS ---
def try_unlock_code(entered_code):
    code = entered_code.strip().upper()
    if not code:
        return None
    for tier_name, info in TIERS.items():
        if code in info["codes"]:
            st.session_state.active_tier = tier_name
            st.session_state.sub_start = time.time()
            cookie_manager.set("ykai_tier", tier_name, key=f"set_{tier_name}")
            cookie_manager.set("ykai_sub_start", str(st.session_state.sub_start), key=f"sub_{tier_name}")
            return tier_name
    return None

def generate_image_bytes(client, prompt_text):
    for m_name in ["flux-pro", "dall-e-3", "flux"]:
        try:
            res = client.images.generate(model=m_name, prompt=prompt_text, response_format="b64_json")
            item = res.data[0]
            if getattr(item, "b64_json", None):
                return base64.b64decode(item.b64_json)
            if getattr(item, "url", None):
                r = requests.get(item.url, timeout=60)
                if r.status_code == 200:
                    return r.content
        except Exception:
            continue
    return None

def render_upgrade_panel():
    st.subheader("💎 Upgrade Your Daily Limit (30-Day Plans)")
    selected_plan = st.radio("Select a monthly plan:", [
        "Lite — ₹100/month (10 hours/day)",
        "Amateur — ₹500/month (15 hours/day)",
        "Pro — ₹1000/month (18 hours/day)",
        "Pro Max — ₹1500/month (24 hours/day)",
    ])
    plan_key = selected_plan.split(" — ")[0]
    plan_info = TIERS[plan_key]

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Scan to Pay Exact Amount: {plan_info['price']}**")
        if os.path.exists(plan_info["qr"]):
            st.image(plan_info["qr"], caption=f"{plan_key} — {plan_info['price']} / month", width=220)
        else:
            st.error(f"Missing `{plan_info['qr']}` in GitHub!")
    with col2:
        st.markdown("**Enter Your Activation Code**")
        user_code = st.text_input("Activation Code", type="password", placeholder="e.g. PRO-301", key="main_code")
        if st.button("🔓 Activate Monthly Plan", use_container_width=True):
            if unlocked := try_unlock_code(user_code):
                st.success(f"🎉 {unlocked} Plan activated for 30 days!")
                time.sleep(0.8)
                st.rerun()
            else:
                st.error("Invalid activation code.")

# --- 3. SUBSCRIPTION & DAILY TIMER CHECK ---
if "active_tier" not in st.session_state:
    saved_tier = cookie_manager.get("ykai_tier")
    saved_sub = cookie_manager.get("ykai_sub_start")
    if saved_tier and saved_tier != "Free" and saved_sub and ((now - float(saved_sub)) / 86400) < SUBSCRIPTION_DAYS:
        st.session_state.active_tier = saved_tier
        st.session_state.sub_start = float(saved_sub)
    else:
        st.session_state.active_tier = "Free"
        st.session_state.sub_start = None

active_tier = st.session_state.active_tier
days_left = max(1, int(SUBSCRIPTION_DAYS - ((now - st.session_state.sub_start) / 86400))) if active_tier != "Free" and st.session_state.sub_start else 0
daily_hours = TIERS[active_tier]["hours"]

if daily_hours < 24:
    if "trial_start" not in st.session_state:
        cookie_trial = cookie_manager.get("ykai_trial_start")
        st.session_state.trial_start = float(cookie_trial) if cookie_trial else now
        if not cookie_trial:
            cookie_manager.set("ykai_trial_start", str(now), key="start_day")

    elapsed = now - st.session_state.trial_start
    if elapsed >= COOLDOWN_HOURS * 3600:
        st.session_state.trial_start = now
        elapsed = 0
        cookie_manager.set("ykai_trial_start", str(now), key="reset_day")

    if elapsed >= daily_hours * 3600:
        secs_left = int((COOLDOWN_HOURS * 3600) - elapsed)
        st.title(f"⏳ {APP_NAME} — Daily Limit Reached ({active_tier} Plan)")
        st.warning(f"Daily **{daily_hours}h** limit reached. Next session opens in **{secs_left // 3600}h {(secs_left % 3600) // 60}m**, or upgrade below:")
        render_upgrade_panel()
        st.stop()
    mins_remaining = int(((daily_hours * 3600) - elapsed) // 60)
else:
    mins_remaining = None

# --- 4. SIDEBAR ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")
    if active_tier == "Pro Max":
        st.success(f"👑 **Pro Max** (24h Unlimited)\n\nValid for **{days_left} days**")
    elif active_tier != "Free":
        st.success(f"💎 **{active_tier}** ({daily_hours}h/day)\n\nValid for **{days_left} days**")
        st.info(f"⏳ Today: **{mins_remaining // 60}h {mins_remaining % 60}m** left")
    else:
        st.info(f"🆓 **Free Plan** (4h/day)\n\n⏳ Today: **{mins_remaining // 60}h {mins_remaining % 60}m** left")

    if active_tier != "Pro Max":
        with st.expander("🚀 Upgrade Daily Hours (QR)", expanded=True):
            side_plan = st.selectbox("Select Plan:", ["Lite (₹100)", "Amateur (₹500)", "Pro (₹1000)", "Pro Max (₹1500)"])
            plan_key = side_plan.split(" (")[0]
            qr_file = TIERS[plan_key]["qr"]
            if os.path.exists(qr_file):
                st.image(qr_file, caption=f"Scan to pay {TIERS[plan_key]['price']} / month")
            else:
                st.error(f"Missing `{qr_file}` in GitHub!")
            side_code = st.text_input("Enter Activation Code", type="password", key="side_code")
            if st.button("🔓 Activate", key="side_act", use_container_width=True):
                if unlocked := try_unlock_code(side_code):
                    st.success(f"🎉 {unlocked} Plan activated!")
                    time.sleep(0.8)
                    st.rerun()
                else:
                    st.error("Invalid code.")

    st.divider()
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Studio"])
    if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# --- 5. CHAT & MULTI-MODEL IMAGE STUDIO ---
if "g4f_client" not in st.session_state:
    st.session_state.g4f_client = Client()

if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption(f"Plan: **{active_tier}** ({daily_hours}h/day) • Ready to help")
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        st.chat_message(msg["role"]).markdown(msg["content"])

    if prompt := st.chat_input("Ask Y.K.A.I. anything..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.chat_message("user").markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    msgs = [{"role": "system", "content": "You are Y.K.A.I., a helpful, sharp, and concise AI assistant."}] + st.session_state.messages[-10:]
                    res = st.session_state.g4f_client.chat.completions.create(model="", messages=msgs)
                    reply = res.choices[0].message.content
                    st.markdown(reply)
                    st.session_state.messages.append({"role": "assistant", "content": reply})
                except Exception as e:
                    st.error(f"Free server is busy right now—please try sending again: {e}")
else:
    st.title(f"🎨 {APP_NAME} — Image Studio")
    col1, col2 = st.columns([2, 1])
    with col1:
        style = st.selectbox("Style Preset:", ["Photorealistic", "Cinematic", "3D Render", "Anime", "Minimalist Logo"])
    with col2:
        boost = st.checkbox("✨ Auto-Enhance", value=False)

    if img_prompt := st.chat_input("Describe a safe image to create..."):
        st.chat_message("user").markdown(img_prompt)
        with st.chat_message("assistant"):
            with st.spinner("Rendering image..."):
                try:
                    final_prompt = f"{img_prompt}, {style} style, sharp focus, high detail"
                    if boost:
                        b_res = st.session_state.g4f_client.chat.completions.create(
                            model="",
                            messages=[
                                {"role": "system", "content": "Expand safe, family-friendly image ideas into 1 vivid visual sentence. If unsafe, reply REFUSED."},
                                {"role": "user", "content": final_prompt}
                            ]
                        )
                        b_text = b_res.choices[0].message.content.strip()
                        if "REFUSED" in b_text or "cannot" in b_text.lower() or "can't" in b_text.lower():
                            st.warning("Please enter a safe, appropriate description.")
                            st.stop()
                        if b_text:
                            final_prompt = b_text

                    img_bytes = generate_image_bytes(st.session_state.g4f_client, final_prompt)
                    if not img_bytes:
