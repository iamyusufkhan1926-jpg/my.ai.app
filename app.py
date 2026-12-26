import os
import time
import urllib.parse
import requests
import streamlit as st
import extra_streamlit_components as stx
from g4f.client import Client
from g4f.client import Client
from g4f.Provider import RetryProvider, PollinationsAI, Blackbox, DDG, PizzaGPT

# --- 1. SETTINGS & TIER CONFIGURATION ---
APP_NAME = "Y.K.A.I."
APP_ICON = "⚡"

COOLDOWN_HOURS = 24
SUBSCRIPTION_DAYS = 30

TIERS = {
    "Free":    {"hours": 4,  "price": "₹0",    "qr": None,             "env_var": None},
    "Lite":    {"hours": 10, "price": "₹100",  "qr": "qr_lite.png",    "env_var": "LITE_CODES"},
    "Amateur": {"hours": 15, "price": "₹500",  "qr": "qr_amateur.png", "env_var": "AMATEUR_CODES"},
    "Pro":     {"hours": 18, "price": "₹1000", "qr": "qr_pro.png",     "env_var": "PRO_CODES"},
    "Pro Max": {"hours": 24, "price": "₹1500", "qr": "qr_promax.png",  "env_var": "PROMAX_CODES"},
}

st.set_page_config(page_title=APP_NAME, page_icon=APP_ICON)

# --- 2. INITIALIZE COOKIE MANAGER ---
cookie_manager = stx.CookieManager()
now = time.time()

# --- 3. CHECK ACTIVE MONTHLY SUBSCRIPTION ---
if "active_tier" not in st.session_state:
    saved_tier = cookie_manager.get("ykai_tier")
    saved_sub_start = cookie_manager.get("ykai_sub_start")

    if saved_tier and saved_tier != "Free" and saved_sub_start:
        days_elapsed = (now - float(saved_sub_start)) / 86400
        if days_elapsed >= SUBSCRIPTION_DAYS:
            st.session_state.active_tier = "Free"
            st.session_state.sub_start = None
        else:
            st.session_state.active_tier = saved_tier
            st.session_state.sub_start = float(saved_sub_start)
    else:
        st.session_state.active_tier = "Free"
        st.session_state.sub_start = None

active_tier = st.session_state.active_tier
if active_tier != "Free" and st.session_state.sub_start:
    days_left_in_month = max(1, int(SUBSCRIPTION_DAYS - ((now - st.session_state.sub_start) / 86400)))
else:
    days_left_in_month = 0

daily_hours_allowed = TIERS[active_tier]["hours"]

def get_secret_value(key_name):
    val = ""
    try:
        if key_name in st.secrets:
            val = str(st.secrets[key_name])
    except Exception:
        pass
    if not val:
        val = os.environ.get(key_name, "")
    return val.strip()

def get_tier_codes(env_var):
    raw = get_secret_value(env_var)
    return [c.strip().upper() for c in raw.split(",") if c.strip()]

def try_unlock_code(entered_code):
    code = entered_code.strip().upper()
    if not code:
        return None
    for tier_name, info in TIERS.items():
        if info["env_var"]:
            valid_list = get_tier_codes(info["env_var"])
            if code in valid_list:
                st.session_state.active_tier = tier_name
                st.session_state.sub_start = time.time()
                cookie_manager.set("ykai_tier", tier_name, key=f"set_{tier_name}")
                cookie_manager.set("ykai_sub_start", str(st.session_state.sub_start), key=f"sub_{tier_name}")
                return tier_name
    return None

def render_upgrade_panel():
    st.subheader("💎 Upgrade Your Daily Limit (30-Day Plans)")
    selected_plan = st.radio(
        "Select a monthly plan to view its fixed-amount QR code:",
        [
            "Lite — ₹100/month (10 hours/day)",
            "Amateur — ₹500/month (15 hours/day)",
            "Pro — ₹1000/month (18 hours/day)",
            "Pro Max — ₹1500/month (24 hours/day)",
        ]
    )
    plan_key = selected_plan.split(" — ")[0]
    plan_info = TIERS[plan_key]

    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown(f"**Scan to Pay Exact Amount: {plan_info['price']}**")
        if os.path.exists(plan_info["qr"]):
            st.image(plan_info["qr"], caption=f"{plan_key} Plan — {plan_info['price']} / month (No less, no more)", width=230)
        else:
            st.error(f"Missing `{plan_info['qr']}` in GitHub! Please upload it next to app.py.")

    with col2:
        st.markdown("**Enter Your Activation Code**")
        st.caption("Paste the code you received after paying:")
        user_code = st.text_input("Activation Code", type="password", placeholder="e.g. PRO-301", key="main_code_input")
        if st.button("🔓 Activate Monthly Plan", use_container_width=True):
            unlocked = try_unlock_code(user_code)
            if unlocked:
                st.success(f"🎉 {unlocked} Plan activated for 30 days!")
                time.sleep(0.8)
                st.rerun()
            else:
                st.error("Invalid activation code. Check Streamlit Secrets and try again.")

# --- 4. DAILY HOURS & 24-HOUR COOLDOWN CHECK ---
if daily_hours_allowed < 24:
    if "trial_start" not in st.session_state:
        cookie_trial = cookie_manager.get("ykai_trial_start")
        if cookie_trial is None:
            st.session_state.trial_start = now
            cookie_manager.set("ykai_trial_start", str(now), key="start_day")
        else:
            st.session_state.trial_start = float(cookie_trial)

    elapsed_seconds = now - st.session_state.trial_start
    limit_seconds = daily_hours_allowed * 3600
    cooldown_seconds = COOLDOWN_HOURS * 3600

    if elapsed_seconds >= cooldown_seconds:
        st.session_state.trial_start = now
        elapsed_seconds = 0
        cookie_manager.set("ykai_trial_start", str(now), key="reset_day")

    if elapsed_seconds >= limit_seconds:
        secs_left = int(cooldown_seconds - elapsed_seconds)
        hrs_left = secs_left // 3600
        mins_left = (secs_left % 3600) // 60

        st.title(f"⏳ {APP_NAME} — Daily Limit Reached ({active_tier} Plan)")
        st.warning(
            f"You have used your **{daily_hours_allowed} hours** for today on the **{active_tier}** plan.\n\n"
            f"🕒 Your next {daily_hours_allowed}-hour session opens automatically in **{hrs_left}h {mins_left}m**, "
            f"or scan a fixed-amount QR code below to upgrade:"
        )
        render_upgrade_panel()
        st.stop()
    else:
        mins_remaining = int((limit_seconds - elapsed_seconds) // 60)
else:
    mins_remaining = None

# --- 5. SIDEBAR STATUS & QR UPGRADE MENU ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")

    if active_tier == "Pro Max":
        st.success(f"👑 **Pro Max Plan** (24h Unlimited)\n\nValid for **{days_left_in_month} days**")
    elif active_tier != "Free":
        st.success(f"💎 **{active_tier} Plan** ({daily_hours_allowed}h/day)\n\nValid for **{days_left_in_month} days**")
        st.info(f"⏳ Today's Time Left: **{mins_remaining // 60}h {mins_remaining % 60}m**")
    else:
        st.info(f"🆓 **Free Plan** (4h/day)\n\n⏳ Time Left Today: **{mins_remaining // 60}h {mins_remaining % 60}m**")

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
                unlocked = try_unlock_code(side_code)
                if unlocked:
                    st.success(f"🎉 {unlocked} Plan activated!")
                    time.sleep(0.8)
                    st.rerun()
                else:
                    st.error("Invalid code. Check Streamlit Secrets.")

    st.divider()
    mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Generator"])

    if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.rerun()

# --- 6. MODE 1: 100% KEYLESS TEXT CHAT (VIA G4F) ---
if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption(f"Current Plan: **{active_tier}** ({daily_hours_allowed} hours/day)")

       if "g4f_client" not in st.session_state:
        st.session_state.g4f_client = Client(
            provider=RetryProvider([PollinationsAI, Blackbox, DDG, PizzaGPT], shuffle=False)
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
                    api_messages = [
                        {"role": "system", "content": "You are Y.K.A.I., a helpful, concise, and friendly AI assistant."}
                    ] + st.session_state.messages[-10:]

                    response = st.session_state.g4f_client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=api_messages,
                    )
                    ai_reply = response.choices[0].message.content

                    st.markdown(ai_reply)
                    st.session_state.messages.append({"role": "assistant", "content": ai_reply})
                except Exception as e:
                    st.error(f"An error occurred: {e}")

# --- 7. MODE 2: 100% KEYLESS IMAGE GENERATOR ---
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
                    encoded_prompt = urllib.parse.quote(image_prompt, safe="")
                    base = "https://" + "image.pollinations.ai/prompt/"
                    image_url = f"{base}{encoded_prompt}?width=768&height=768&nologo=true"
                    response = requests.get(image_url, timeout=60)
                    response.raise_for_status()
                    st.image(response.content, caption=image_prompt)
                    st.download_button(
                        "Download Image",
                        data=response.content,
                        file_name="ykai_generated.png",
                        mime="image/png",
                    )
                except Exception as e:
                    st.error(f"An error occurred: {e}")

