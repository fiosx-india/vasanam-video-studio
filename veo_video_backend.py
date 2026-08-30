"""
வசனம் — Veo 3.1 Video Backend (Streamlit)
-------------------------------------------
இது Google Veo 3.1-ஐ SERVER-SIDE-ல் அழைக்கும். Browser CORS பிரச்சனையே வராது,
API key-யும் browser-க்கு exposed ஆகாது (Streamlit secrets-ல் safe-ஆ இருக்கும்).

DEPLOY பண்ணுவது எப்படி (Streamlit Cloud):
1. இந்த file-ஐ உங்க GitHub repo-வுல (nifty-market-intelligence அல்லது புதிய repo) push பண்ணுங்க.
2. Streamlit Cloud-ல் "New app" -> இந்த file-ஐ point பண்ணுங்க.
3. App Settings -> Secrets -ல் இதை சேருங்க:
       GOOGLE_API_KEY = "AIza..."
   (aistudio.google.com/apikey-ல் இருந்து, billing enable பண்ணிய key)
4. Deploy. இந்த page-ஐ "வசனம்" website-ஓட scene text-ஐ paste பண்ணி video generate பண்ணலாம்.
"""

import time
import json
import requests
import streamlit as st

st.set_page_config(page_title="வசனம் — Video Backend", page_icon="🎬", layout="centered")

BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

st.title("🎬 வசனம் — Veo 3.1 Video Generator")
st.caption("Server-side generation · CORS-free · உங்க Streamlit Cloud-ல் இயங்குது")

# ---------- API key from secrets (never shown to the browser) ----------
api_key = st.secrets.get("GOOGLE_API_KEY", "")
if not api_key:
    st.error(
        "GOOGLE_API_KEY secrets-ல் இல்ல. Streamlit Cloud App Settings → Secrets-ல் "
        "GOOGLE_API_KEY = \"AIza...\" சேருங்க."
    )
    st.stop()

st.divider()

# ---------- Inputs: paste the scene JSON from vasanam-studio.html, or type directly ----------
st.subheader("1. காட்சி விவரம்")

mode = st.radio(
    "எப்படி input கொடுக்கிறீர்கள்?",
    ["வசனம் website-ல் இருந்து JSON paste பண்ணுங்க", "நேரடியா prompt எழுதுங்கள்"],
    horizontal=False,
)

veo_prompt = ""
if mode.startswith("வசனம்"):
    raw_json = st.text_area(
        "Scene JSON (Browser console-ல் இருந்து அல்லது 'வசனம்' response-ஐ paste பண்ணுங்க)",
        height=180,
        placeholder='{"scene_heading": "...", "summary": "...", "dialogue": [...]}',
    )
    if raw_json.strip():
        try:
            data = json.loads(raw_json)
            dialogue_txt = " ".join(
                f'{d.get("character","")}: "{d.get("line","")}"' for d in data.get("dialogue", [])
            )
            veo_prompt = (
                f'{data.get("scene_heading","")}. {data.get("summary","")} '
                f'Cinematic style, natural lighting, realistic motion. {dialogue_txt}'
            ).strip()
            st.text_area("உருவாக்கப்பட்ட Veo Prompt (edit பண்ணலாம்)", value=veo_prompt, height=120, key="auto_prompt")
            veo_prompt = st.session_state.get("auto_prompt", veo_prompt)
        except json.JSONDecodeError as e:
            st.warning(f"JSON சரியில்ல: {e}")
else:
    veo_prompt = st.text_area(
        "Veo Prompt",
        height=140,
        placeholder="A close up of a fisherman finding an old letter washed ashore at dawn, cinematic style...",
    )

st.subheader("2. Settings")
col1, col2, col3 = st.columns(3)
with col1:
    aspect_ratio = st.selectbox("Aspect Ratio", ["9:16", "16:9"], index=0)
with col2:
    resolution = st.selectbox("Resolution", ["720p", "1080p"], index=0)
with col3:
    duration = st.selectbox("Duration", ["8", "6", "4"], index=0)

st.info(
    f"மதிப்பீடு செலவு: 720p 8s ≈ $0.80–$1.20 · 1080p 8s அதிகமா இருக்கும். "
    "Blocked ஆனா charge இல்ல. Video 2 நாட்கள்தான் Google server-ல் இருக்கும்."
)

st.divider()

# ---------- Generate ----------
if st.button("🎥 Video உருவாக்குங்கள்", type="primary", use_container_width=True, disabled=not veo_prompt.strip()):
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    body = {
        "instances": [{"prompt": veo_prompt}],
        "parameters": {
            "aspectRatio": aspect_ratio,
            "resolution": resolution,
            "durationSeconds": duration,
            "personGeneration": "allow_all",
        },
    }

    with st.status("🎬 Veo 3.1-க்கு request அனுப்பப்படுகிறது...", expanded=True) as status:
        try:
            start_res = requests.post(
                f"{BASE_URL}/models/veo-3.1-generate-preview:predictLongRunning",
                headers=headers,
                json=body,
                timeout=30,
            )
            start_res.raise_for_status()
            op_name = start_res.json().get("name")
            if not op_name:
                st.error("operation name கிடைக்கவில்லை.")
                st.stop()

            status.update(label="⏳ Rendering... (1-6 நிமிடம் ஆகலாம்)")
            done = False
            final_status = None
            attempts = 0
            while not done and attempts < 40:
                attempts += 1
                time.sleep(10)
                poll_res = requests.get(f"{BASE_URL}/{op_name}", headers=headers, timeout=30)
                poll_res.raise_for_status()
                final_status = poll_res.json()
                done = final_status.get("done", False)
                status.update(label=f"⏳ Rendering... ({attempts * 10}s கழிந்தது)")

            if not done:
                st.error("Timeout — நேரம் ரொம்ப ஆகுது. கொஞ்ச நேரம் கழிச்சு மறுபடி முயற்சி பண்ணுங்க.")
                st.stop()

            if final_status.get("error"):
                st.error(f"Generation failed: {final_status['error'].get('message', 'unknown error')}")
                st.stop()

            samples = (
                final_status.get("response", {})
                .get("generateVideoResponse", {})
                .get("generatedSamples", [])
            )
            if not samples:
                st.error("Video கிடைக்கவில்லை — response காலி.")
                st.stop()

            video_uri = samples[0]["video"]["uri"]
            status.update(label="⬇ Video download ஆகிறது...")
            video_res = requests.get(video_uri, headers=headers, timeout=60)
            video_res.raise_for_status()
            video_bytes = video_res.content

            status.update(label="✅ முடிந்தது!", state="complete")

            st.video(video_bytes)
            st.download_button(
                "⬇ Video Download",
                data=video_bytes,
                file_name="vasanam_scene.mp4",
                mime="video/mp4",
                use_container_width=True,
            )

        except requests.exceptions.HTTPError as e:
            st.error(f"API Error ({e.response.status_code}): {e.response.text[:300]}")
        except Exception as e:
            st.error(f"பிழை: {e}")
