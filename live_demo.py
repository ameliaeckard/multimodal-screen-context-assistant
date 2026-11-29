"""Run: streamlit run live_demo.py. Captures only while this page is active and consented."""
import os
import time

import streamlit as st
from src.live import capture_primary, observe_model, observe_ocr, screen_changed
from src.api_recovery import classify_failure

st.set_page_config(page_title="Live Screen Observer", page_icon="🖥️", layout="wide")
st.title("Read-only Live Screen Observer")
st.caption("Observe the primary display with explicit consent. No clicks, keyboard input, or file modifications.")
mode = st.radio("Inference", ["Local OCR (no upload)", "Vision-language model"], horizontal=True)
model = st.text_input("Vision model", value="gpt-4o-mini") if mode.startswith("Vision") else None
key = st.text_input("OpenAI API key", type="password") if mode.startswith("Vision") else ""
consent_screen = st.checkbox("I authorize this app to capture my primary screen while I use this page.")
consent_upload = st.checkbox("I authorize sending screen images to the configured model service.") if mode.startswith("Vision") else False
st.info("Run on your own desktop, not a remote server. Crop or close private content before sharing a screen. This does not record audio.")

if "live_observations" not in st.session_state:
    st.session_state.live_observations = []
if "live_previous_image" not in st.session_state:
    st.session_state.live_previous_image = None
if "live_running" not in st.session_state:
    st.session_state.live_running = False

allowed = consent_screen and (not mode.startswith("Vision") or (consent_upload and bool(key or os.getenv("OPENAI_API_KEY"))))
left, middle, right = st.columns(3)
observe_once = left.button("Observe once", disabled=not allowed)
if middle.button("Start watching (max 15 captures)", disabled=not allowed):
    st.session_state.live_running = True
if right.button("Stop watching") or not allowed:
    st.session_state.live_running = False

if st.button("Clear observations and last screenshot"):
    st.session_state.live_running = False
    st.session_state.live_observations = []
    st.session_state.live_previous_image = None


def observe():
    if not allowed:
        raise PermissionError("Capture/upload permissions were not granted")
    current = capture_primary(authorized=consent_screen)
    if not screen_changed(st.session_state.live_previous_image, current):
        return
    previous = st.session_state.live_observations[-1]["summary"] if st.session_state.live_observations else ""
    if mode.startswith("Vision"):
        from openai import OpenAI
        result = observe_model(current, OpenAI(api_key=key or os.environ["OPENAI_API_KEY"], timeout=60, max_retries=0),
                               authorized_upload=consent_upload, model=model,
                               previous_summary=previous)
    else:
        result = observe_ocr(current, previous_summary=previous)
    st.session_state.live_previous_image = current
    st.session_state.live_observations.append({"time": time.strftime("%H:%M:%S"), **result})
    st.session_state.live_observations = st.session_state.live_observations[-15:]


if observe_once:
    try:
        observe()
    except Exception as exc:
        st.error(classify_failure(exc).message)


@st.fragment(run_every="3s")
def watch():
    if st.session_state.live_running:
        if not allowed or len(st.session_state.live_observations) >= 15:
            st.session_state.live_running = False
        else:
            try:
                observe()
            except Exception as exc:
                st.error(classify_failure(exc).message)
                st.session_state.live_running = False
    st.caption("Watching" if st.session_state.live_running else "Not watching")
    for item in reversed(st.session_state.live_observations):
        with st.expander(f"{item['time']} · {item['summary'][:90]}", expanded=True):
            st.write(item["summary"])
            if item.get("issues"):
                st.write("Issues and suggested fixes")
                st.json(item["issues"])
            if item.get("uncertainty"):
                st.write("Uncertainty")
                st.json(item["uncertainty"])
            if item.get("changes"):
                st.write("Observed changes")
                st.json(item["changes"])

watch()
