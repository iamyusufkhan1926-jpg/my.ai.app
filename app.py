import os
import time
import base64
import requests
import streamlit as st
import streamlit.components.v1 as components
from g4f.client import Client

# --- 1. SETTINGS & TIERS (CODES IN PYTHON) ---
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

# --- 2. READ BROWSER LOCALSTORAGE VIA URL SYNC (REFRESH-PROOF) ---
# On initial page load, sync persistent browser localStorage into query params so refresh never resets timers
if "synced" not in st.query_params:
    components.html("""
    <script>
    const params = new URLSearchParams(window.parent.location.search);
    const used = localStorage.getItem('ykai_used_sec') || '0';
    const lockUntil = localStorage.getItem('ykai_lock_until') || '0';
    const tier = localStorage.getItem('ykai_tier') || 'Free';
    const subStart = localStorage.getItem('ykai_sub_start') || '0';
    params.set('synced', '1');
    params.set('used', used);
    params.set('lock', lockUntil);
    params.set('tier', tier);
    params.set('sub', subStart);
    window.parent.history.replaceState({}, '', '?' + params.toString());
    window.parent.location.reload();
    </script>
    """, height=0)
    st.stop()

now = time.time()

# --- 3. RESTORE SUBSCRIPTION & USAGE FROM SYNCED STORAGE ---
if "active_tier" not in st.session_state:
    q_tier = st.query_params.get("tier", "Free")
    q_sub = float(st.query_params.get("sub", "0") or 0)
    if q_tier in TIERS and q_tier != "Free" and q_sub > 0 and ((now - q_sub) / 86400) < SUBSCRIPTION_DAYS:
        st.session_state.active_tier = q_tier
        st.session_state.sub_start = q_sub
    else:
        st.session_state.active_tier = "Free"
        st.session_state.sub_start = 0

if "used_sec" not in st.session_state:
    st.session_state.used_sec = float(st.query_params.get("used", "0") or 0)
if "lock_until" not in st.session_state:
    st.session_state.lock_until = float(st.query_params.get("lock", "0") or 0)

def sync_to_browser():
    t = st.session_state.active_tier
    s = st.session_state.sub_start
    u = st.session_state.used_sec
    l = st.session_state.lock_until
    components.html(f"""
    <script>
    localStorage.setItem('ykai_tier', '{t}');
    localStorage.setItem('ykai_sub_start', '{s}');
    localStorage.setItem('ykai_used_sec', '{u}');
    localStorage.setItem('ykai_lock_until', '{l}');
    </script>
    """, height=0)

def try_unlock_code(entered_code):
    code = entered_code.strip().upper()
    for tier_name, info in TIERS.items():
        if code and code in info["codes"]:
            st.session_state.active_tier = tier_name
            st.session_state.sub_start = time.time()
            st.session_state.lock_until = 0
            return tier_name
    return None

def render_upgrade_panel():
    st.subheader("💎 Upgrade Your Daily Limit (30-Day Plans)")
    selected_plan = st.radio("Select a monthly plan:", [
        "Lite — ₹100/month (10 hours/day)",
        "Amateur — ₹500/month (15 hours/day)",
        "Pro — ₹1000/month (18 hours/day)",
        "Pro Max — ₹1500/month (24 hours/day)",
    ])
    plan_info = TIERS[selected_plan.split(" — ")[0]]
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Scan Exact Amount: {plan_info['price']}**")
        if os.path.exists(plan_info["qr"]):
            st.image(plan_info["qr"], caption=f"{plan_info['price']} / month", width=220)
        else:
            st.error(f"Missing `{plan_info['qr']}` in GitHub!")
    with col2:
        st.markdown("**Enter Your Activation Code**")
        user_code = st.text_input("Activation Code", type="password", placeholder="e.g. PRO-301", key="main_code")
        if st.button("🔓 Activate Monthly Plan", use_container_width=True):
            if unlocked := try_unlock_code(user_code):
                sync_to_browser()
                st.success(f"🎉 {unlocked} Plan activated for 30 days!")
                time.sleep(0.8)
                st.rerun()
            else:
                st.error("Invalid activation code.")

# --- 4. ENFORCE PAUSE/RESUME ACTIVE TIMER & 24H COOLDOWN ---
active_tier = st.session_state.active_tier
days_left = max(1, int(SUBSCRIPTION_DAYS - ((now - st.session_state.sub_start) / 86400))) if active_tier != "Free" and st.session_state.sub_start else 0
daily_limit_sec = TIERS[active_tier]["hours"] * 3600

if TIERS[active_tier]["hours"] < 24:
    # Check if currently in a 24-hour lockout
    if st.session_state.lock_until > now:
        secs_left = int(st.session_state.lock_until - now)
        st.title(f"⏳ {APP_NAME} — Daily Limit Reached ({active_tier} Plan)")
        st.warning(f"You used all **{TIERS[active_tier]['hours']} hours**. Next session unlocks in **{secs_left // 3600}h {(secs_left % 3600) // 60}m**, or upgrade below:")
        render_upgrade_panel()
        st.stop()
    elif st.session_state.lock_until > 0 and now >= st.session_state.lock_until:
        # 24h cooldown finished -> reset active usage counter to 0
        st.session_state.used_sec = 0
        st.session_state.lock_until = 0
        sync_to_browser()

    # Check if active usage just hit the daily limit
    if st.session_state.used_sec >= daily_limit_sec:
        st.session_state.lock_until = now + (COOLDOWN_HOURS * 3600)
        sync_to_browser()
        st.rerun()

    remaining_sec = max(0, int(daily_limit_sec - st.session_state.used_sec))
else:
    remaining_sec = None

# --- 5. SIDEBAR & LIVE ACTIVE-ONLY COUNTDOWN ---
with st.sidebar:
    st.title(f"{APP_ICON} {APP_NAME}")
    if active_tier == "Pro Max":
        st.success(f"👑 **Pro Max** (24h Unlimited)\n\nValid for **{days_left} days**")
    else:
        badge = f"💎 **{active_tier}**" if active_tier != "Free" else "🆓 **Free Plan**"
        sub_note = f"\n\nValid for **{days_left} days**" if active_tier != "Free" else ""
        st.info(f"{badge} ({TIERS[active_tier]['hours']}h active/day){sub_note}")
        # Live JS countdown that ONLY ticks while the tab is open & pauses automatically when closed
        components.html(f"""
        <div id="timer-box" style="font-family:sans-serif;background:#1A1F2C;color:#00E5FF;padding:10px;border-radius:8px;text-align:center;font-weight:bold;font-size:15px;">
            ⏳ Loading timer...
        </div>
        <script>
        let used = parseFloat(localStorage.getItem('ykai_used_sec') || '{st.session_state.used_sec}');
        const limit = {daily_limit_sec};
        const box = document.getElementById('timer-box');
        function updateUI() {{
            let rem = Math.max(0, Math.floor(limit - used));
            let h = Math.floor(rem / 3600);
            let m = Math.floor((rem % 3600) / 60);
            let s = rem % 60;
            box.innerText = `⏳ Active Time Left: ${{h}}h ${{m}}m ${{s}}s`;
            if (rem <= 0) {{
                localStorage.setItem('ykai_lock_until', String(Math.floor(Date.now()/1000) + {COOLDOWN_HOURS * 3600}));
                window.parent.location.reload();
            }}
        }}
        updateUI();
        setInterval(() => {{
            if (!document.hidden) {{
                used += 1;
                localStorage.setItem('ykai_used_sec', String(used));
                updateUI();
            }}
        }}, 1000);
        </script>
        """, height=52)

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
                    sync_to_browser()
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

# --- 6. CHAT & IMAGE STUDIO ---
if "g4f_client" not in st.session_state:
    st.session_state.g4f_client = Client()

if mode == "💬 Chat":
    st.title(f"{APP_ICON} {APP_NAME}")
    st.caption(f"Plan: **{active_tier}** • Timer pauses automatically when you close the app")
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
