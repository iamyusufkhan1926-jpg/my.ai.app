import os, time, base64, io, requests
import numpy as np
import imageio.v2 as imageio
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
from g4f.client import Client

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

if "synced" not in st.query_params:
    js_sync = "<script>const p=new URLSearchParams(window.parent.location.search);p.set('synced','1');p.set('used',localStorage.getItem('ykai_used_sec')||'0');p.set('lock',localStorage.getItem('ykai_lock_until')||'0');p.set('tier',localStorage.getItem('ykai_tier')||'Free');p.set('sub',localStorage.getItem('ykai_sub_start')||'0');window.parent.history.replaceState({},'','?'+p.toString());window.parent.location.reload();</script>"
    components.html(js_sync, height=0)
    st.stop()

now = time.time()
if "active_tier" not in st.session_state:
    qt, qs = st.query_params.get("tier", "Free"), float(st.query_params.get("sub", "0") or 0)
    if qt in TIERS and qt != "Free" and qs > 0 and ((now - qs) / 86400) < SUBSCRIPTION_DAYS:
        st.session_state.active_tier, st.session_state.sub_start = qt, qs
    else:
        st.session_state.active_tier, st.session_state.sub_start = "Free", 0

st.session_state.setdefault("used_sec", float(st.query_params.get("used", "0") or 0))
st.session_state.setdefault("lock_until", float(st.query_params.get("lock", "0") or 0))

def sync_to_browser():
    js = f"<script>localStorage.setItem('ykai_tier','{st.session_state.active_tier}');localStorage.setItem('ykai_sub_start','{st.session_state.sub_start}');localStorage.setItem('ykai_used_sec','{st.session_state.used_sec}');localStorage.setItem('ykai_lock_until','{st.session_state.lock_until}');</script>"
    components.html(js, height=0)

def try_unlock_code(entered):
    code = entered.strip().upper()
    for t_name, info in TIERS.items():
        if code and code in info["codes"]:
            st.session_state.active_tier, st.session_state.sub_start, st.session_state.lock_until = t_name, time.time(), 0
            return t_name
    return None

def fetch_raw_image(client, fp):
    for mn in ["flux-pro", "dall-e-3", "flux"]:
        try:
            res = client.images.generate(model=mn, prompt=fp, response_format="b64_json")
            it = res.data[0]
            img = base64.b64decode(it.b64_json) if getattr(it, "b64_json", None) else requests.get(it.url, timeout=60).content
            if img:
                return img
        except Exception:
            continue
    return None

def process_image_request(client, prompt_text, style_name, uploaded_img):
    fp = f"{prompt_text}, {style_name} style, sharp focus, high detail"
    if uploaded_img:
        uploaded_img.seek(0)
        b64_img = base64.b64encode(uploaded_img.read()).decode()
        mime = uploaded_img.type or "image/jpeg"
        try:
            vis = client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": [
                {"type": "text", "text": f"Describe this photo in detail, then apply this edit: '{prompt_text}' in {style_name} style. Output ONLY the final combined 1-paragraph image prompt."},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64_img}"}}
            ]}])
            desc = vis.choices[0].message.content.strip()
            if desc and "can't" not in desc.lower() and "sorry" not in desc.lower():
                fp = desc
        except Exception:
            fp = f"Based on the uploaded photo, {prompt_text}, {style_name} style, sharp focus"
    img = fetch_raw_image(client, fp)
    if img:
        st.image(img, caption=fp)
        st.download_button("Download Edited Image", data=img, file_name="ykai_edited.png", mime="image/png")
    else:
        st.error("Free image servers are busy right now. Please try again in a few seconds.")

def process_video_request(client, prompt_text):
    # 1. Try direct g4f AI video generation first
    try:
        if hasattr(client, "media") and hasattr(client.media, "generate"):
            v_res = client.media.generate(model="sora", prompt=prompt_text)
            v_url = getattr(v_res.data[0], "url", None)
            if v_url:
                v_bytes = requests.get(v_url, timeout=90).content
                st.video(v_bytes)
                st.download_button("Download MP4 Video", data=v_bytes, file_name="ykai_video.mp4", mime="video/mp4")
                return
    except Exception:
        pass

    # 2. Reliable Free Fallback: Generate 3 cinematic scenes and render a smooth zoomed MP4 video
    scenes = [
        f"{prompt_text}, wide establishing shot, cinematic lighting, 8k",
        f"{prompt_text}, dynamic medium action shot, dramatic angle, 8k",
        f"{prompt_text}, close-up detailed shot, golden hour lighting, 8k"
    ]
    frames = []
    for sc in scenes:
        raw = fetch_raw_image(client, sc)
        if raw:
            pil = Image.open(io.BytesIO(raw)).convert("RGB").resize((640, 640))
            for step in range(20):
                z = 1.0 + (step * 0.005)
                nw, nh = int(640 / z), int(640 / z)
                left, top = (640 - nw) // 2, (640 - nh) // 2
                zoomed = pil.crop((left, top, left + nw, top + nh)).resize((640, 640))
                frames.append(np.array(zoomed))
    if frames:
        imageio.mimsave("ykai_video.mp4", frames, fps=12)
        with open("ykai_video.mp4", "rb") as f:
            v_bytes = f.read()
        st.video(v_bytes)
        st.download_button("Download MP4 Video", data=v_bytes, file_name="ykai_video.mp4", mime="video/mp4")
    else:
        st.error("Free video servers are busy right now. Please try again in a few seconds.")

def render_upgrade_panel():
    st.subheader("💎 Upgrade Your Daily Limit (30-Day Plans)")
    sel = st.radio("Select a monthly plan:", [
        "Lite — ₹100/month (10 hours/day)", "Amateur — ₹500/month (15 hours/day)",
        "Pro — ₹1000/month (18 hours/day)", "Pro Max — ₹1500/month (24 hours/day)",
    ])
    info = TIERS[sel.split(" — ")[0]]
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**Scan Exact Amount: {info['price']}**")
        st.image(info["qr"], caption=f"{info['price']} / month", width=220) if os.path.exists(info["qr"]) else st.error(f"Missing `{info['qr']}`!")
    with c2:
        st.markdown("**Enter Your Activation Code**")
        uc = st.text_input("Activation Code", type="password", placeholder="e.g. PRO-301", key="main_code")
        if st.button("🔓 Activate Monthly Plan", use_container_width=True):
            if unlocked := try_unlock_code(uc):
                sync_to_browser(); st.success(f"🎉 {unlocked} Plan activated for 30 days!"); time.sleep(0.8); st.rerun()
            else:
                st.error("Invalid activation code.")

def run_app():
    active_tier = st.session_state.active_tier
    days_left = max(1, int(SUBSCRIPTION_DAYS - ((now - st.session_state.sub_start) / 86400))) if active_tier != "Free" and st.session_state.sub_start else 0
    daily_limit_sec = TIERS[active_tier]["hours"] * 3600

    if TIERS[active_tier]["hours"] < 24:
        if st.session_state.lock_until > now:
            sl = int(st.session_state.lock_until - now)
            st.title(f"⏳ {APP_NAME} — Daily Limit Reached ({active_tier} Plan)")
            st.warning(f"You used all **{TIERS[active_tier]['hours']} hours**. Next session unlocks in **{sl // 3600}h {(sl % 3600) // 60}m**, or upgrade below:")
            render_upgrade_panel(); st.stop()
        elif st.session_state.lock_until > 0 and now >= st.session_state.lock_until:
            st.session_state.used_sec, st.session_state.lock_until = 0, 0
            sync_to_browser()
        if st.session_state.used_sec >= daily_limit_sec:
            st.session_state.lock_until = now + (COOLDOWN_HOURS * 3600)
            sync_to_browser(); st.rerun()

    with st.sidebar:
        st.title(f"{APP_ICON} {APP_NAME}")
        if active_tier == "Pro Max":
            st.success(f"👑 **Pro Max** (24h Unlimited)\n\nValid for **{days_left} days**")
        else:
            badge = f"💎 **{active_tier}**" if active_tier != "Free" else "🆓 **Free Plan**"
            sub_note = f"\n\nValid for **{days_left} days**" if active_tier != "Free" else ""
            st.info(f"{badge} ({TIERS[active_tier]['hours']}h active/day){sub_note}")
            timer_html = f"<div id='tbox' style='font-family:sans-serif;background:#1A1F2C;color:#00E5FF;padding:10px;border-radius:8px;text-align:center;font-weight:bold;font-size:15px;'>⏳ Loading...</div><script>let used=parseFloat(localStorage.getItem('ykai_used_sec')||'{st.session_state.used_sec}');const lim={daily_limit_sec},box=document.getElementById('tbox');function upd(){{let r=Math.max(0,Math.floor(lim-used));box.innerText='⏳ Active Left: '+Math.floor(r/3600)+'h '+Math.floor((r%3600)/60)+'m '+(r%60)+'s';if(r<=0){{localStorage.setItem('ykai_lock_until',String(Math.floor(Date.now()/1000)+{COOLDOWN_HOURS*3600}));window.parent.location.reload();}}}}upd();setInterval(()=>{{if(!document.hidden){{used+=1;localStorage.setItem('ykai_used_sec',String(used));upd();}}}},1000);</script>"
            components.html(timer_html, height=50)
                if active_tier != "Pro Max":
            with st.expander("🚀 Upgrade Daily Hours (QR)", expanded=True):
                sp = st.selectbox("Select Plan:", ["Lite (₹100)", "Amateur (₹500)", "Pro (₹1000)", "Pro Max (₹1500)"])
                pk = sp.split(" (")[0]
                st.image(TIERS[pk]["qr"], caption=f"Scan to pay {TIERS[pk]['price']} / month") if os.path.exists(TIERS[pk]["qr"]) else st.error(f"Missing `{TIERS[pk]['qr']}`!")
                sc = st.text_input("Enter Activation Code", type="password", key="side_code")
                if st.button("🔓 Activate", key="side_act", use_container_width=True):
                    if unlocked := try_unlock_code(sc):
                        sync_to_browser(); st.success(f"🎉 {unlocked} Plan activated!"); time.sleep(0.8); st.rerun()
                    else:
                        st.error("Invalid code.")
        st.divider()
        mode = st.radio("Choose a tool:", ["💬 Chat", "🎨 Image Studio & Editor", "🎬 Video Studio"])
        if mode == "💬 Chat" and st.button("🗑️ Clear Chat"):
            st.session_state.messages = []; st.rerun()

    st.session_state.setdefault("g4f_client", Client())
    if mode == "💬 Chat":
        st.title(f"{APP_ICON} {APP_NAME}")
        st.caption(f"Plan: **{active_tier}** • Timer pauses when closed")
        st.session_state.setdefault("messages", [])
        for m in st.session_state.messages:
            st.chat_message(m["role"]).markdown(m["content"])
        if prompt := st.chat_input("Ask Y.K.A.I. anything..."):
            st.session_state.messages.append({"role": "user", "content": prompt})
            st.chat_message("user").markdown(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        msgs = [{"role": "system", "content": "You are Y.K.A.I., a helpful AI assistant."}] + st.session_state.messages[-10:]
                        reply = st.session_state.g4f_client.chat.completions.create(model="", messages=msgs).choices[0].message.content
                        st.markdown(reply)
                        st.session_state.messages.append({"role": "assistant", "content": reply})
                    except Exception as e:
                        st.error(f"Busy—try again: {e}")
    elif mode == "🎨 Image Studio & Editor":
        st.title(f"🎨 {APP_NAME} — Image Studio & Editor")
        uploaded = st.file_uploader("1. Upload a photo to edit (or leave empty to generate new):", type=["png", "jpg", "jpeg"])
        if uploaded:
            st.image(uploaded, caption="Original Photo", width=240)
        style = st.selectbox("2. Choose Style Preset:", ["Photorealistic", "Cinematic", "3D Render", "Anime", "Minimalist Logo"])
        hint = "3. Type your edit (e.g., 'change background to Paris')..." if uploaded else "3. Describe a safe image to create..."
        if img_p := st.chat_input(hint):
            st.chat_message("user").markdown(img_p)
            with st.chat_message("assistant"):
                with st.spinner("AI is inspecting and editing your photo..." if uploaded else "Rendering image..."):
                    process_image_request(st.session_state.g4f_client, img_p, style, uploaded)
    else:
        st.title(f"🎬 {APP_NAME} — Video Studio")
        st.caption("Describe a scene and wait ~30 seconds for your playable MP4 video to render!")
        if vid_p := st.chat_input("Describe the video you want to create..."):
            st.chat_message("user").markdown(vid_p)
            with st.chat_message("assistant"):
                with st.spinner("Generating playable MP4 video..."):
                    process_video_request(st.session_state.g4f_client, vid_p)

run_app()
