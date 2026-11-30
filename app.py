# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Provides a read-only Streamlit interface for the recording pipeline. It accepts consented video analysis and follow-up questions.
# -------------------------
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path

import streamlit as st

from src.agent import (analyze, client_from_key, export_report, follow_up,
                       preprocess, transcribe)
from src.pipeline import stamp
from src.api_recovery import classify_failure

st.set_page_config(page_title='Screen Context Assistant', page_icon='🖥️', layout='wide')
st.title('Screen Context Assistant')
st.caption('Upload a screen recording → inspect frames → optionally transcribe and analyze → ask grounded follow-up questions.')

with st.sidebar:
    st.header('Settings')
    mode = st.radio('Mode', ['Offline preview', 'AI analysis'],
                    help='Offline mode extracts frames and audio without any API calls.')
    api_key = st.text_input('OpenAI API key', type='password',
                           help='Only used for AI analysis. Never stored in the report.') if mode == 'AI analysis' else ''
    model = st.text_input('Vision model', value='gpt-4o') if mode == 'AI analysis' else 'gpt-4o'
    fps = st.select_slider('Frames per second', options=[0.25, 0.5, 1.0, 2.0], value=0.5)
    max_frames = st.slider('Max frames', 4, 48, 24, step=4)
    hash_threshold = st.slider('Similar-frame threshold', 0, 12, 2,
                 help='Lower values retain more small visual changes. 0 is safest for subtle errors.')
    st.info('AI analysis sends selected frames and any extracted speech audio to OpenAI. Review recordings for secrets and personal data before enabling it.')
    consent_upload = st.checkbox('I authorize sending this recording evidence and audio to the model service.') if mode == 'AI analysis' else False

uploaded = st.file_uploader('Screen recording', type=['mp4','mov','webm','mkv'])
task_hint = st.text_input('Task context (optional)', placeholder='User is trying to debug a Python script')

if uploaded:
    st.video(uploaded)
    st.caption(f'File: {uploaded.name} · {uploaded.size / (1024*1024):.1f} MB')
    payload = uploaded.getvalue()
    digest = hashlib.sha256(payload).hexdigest()[:16]
    root = Path('outputs') / 'sessions' / digest
    root.mkdir(parents=True, exist_ok=True)
    video_file = root / f'input{Path(uploaded.name).suffix.lower()}'
    if not video_file.exists() or video_file.stat().st_size != len(payload):
        video_file.write_bytes(payload)
    settings = (digest, fps, max_frames, hash_threshold)
    if st.session_state.get('processing_settings') != settings:
        st.session_state.pop('bundle', None)
        st.session_state.pop('history', None)
        st.session_state['processing_settings'] = settings

    if st.button('1. Extract recording evidence', type='primary'):
        try:
            with st.spinner('Extracting frames and checking the audio stream locally...'):
                st.session_state.bundle = preprocess(video_file, root, fps=fps,
                    max_frames=max_frames, hash_threshold=hash_threshold)
            st.session_state.history = []
        except Exception as exc:
            st.error(f'Could not process video: {exc}')

    bundle = st.session_state.get('bundle')
    if bundle:
        st.subheader('Extracted evidence')
        c1,c2,c3 = st.columns(3)
        c1.metric('Duration', stamp(bundle['duration']))
        c2.metric('Retained frames', len(bundle['frames']))
        c3.metric('Audio stream', 'Detected' if bundle['audio_present'] else 'Not detected')
        if bundle['frames']:
            st.caption('These are extracted frames, not AI detections. Small UI changes can be omitted by sampling.')
            cols = st.columns(4)
            for idx, frame in enumerate(bundle['frames']):
                with cols[idx % 4]:
                    st.image(frame['path'], caption=stamp(frame['t']), use_container_width=True)
        else:
            st.warning('No usable frames were extracted. Try a different recording.')
        st.download_button('Download evidence metadata', data=json.dumps(export_report(bundle), indent=2),
                           file_name='screen_evidence.json', mime='application/json')

        if mode == 'Offline preview':
            st.info('Offline preview is working. It extracts video/audio metadata and keyframes, but does not infer intent or diagnose bugs. Select AI analysis for that step.')
        else:
            if not api_key and not os.getenv('OPENAI_API_KEY'):
                st.warning('Enter an API key in the sidebar or set OPENAI_API_KEY to use AI analysis.')
            if st.button('2. Transcribe and analyze with AI', disabled=not consent_upload or not (api_key or os.getenv('OPENAI_API_KEY')) or not bundle['frames']):
                try:
                    client = client_from_key(api_key)
                    with st.spinner('Transcribing audio and analyzing frames. API usage may incur charges...'):
                        if bundle['audio_present']:
                            transcribe(bundle, client)
                        analyze(bundle, client, model=model, task_hint=task_hint)
                    st.session_state.history = []
                except Exception as exc:
                    st.error(classify_failure(exc).message)
            if bundle.get('transcript'):
                with st.expander('Timestamped transcript'):
                    for seg in bundle['transcript']:
                        st.write(f"**{stamp(seg['start'])}** {seg['text']}")
            if bundle.get('untimed_transcript'):
                st.warning('Transcript has no reliable word/segment timestamps.')
                st.write(bundle['untimed_transcript'])
            if bundle.get('report'):
                st.subheader('AI findings (model-generated, not ground truth)')
                st.json(bundle['report'])
                with st.expander('Timeline observations'):
                    for item in bundle.get('summaries',[]):
                        st.markdown(f"**{item['start']}–{item['end']}** {item['summary']}")
                st.download_button('Download analysis JSON', data=json.dumps(export_report(bundle), indent=2),
                                   file_name='screen_analysis.json',mime='application/json')
                st.subheader('Ask about this recording')
                for item in st.session_state.get('history', []):
                    with st.chat_message(item['role']): st.write(item['content'])
                question = st.chat_input('What error appeared around 01:10?', disabled=not consent_upload or not (api_key or os.getenv('OPENAI_API_KEY')))
                if question and consent_upload:
                    try:
                        answer = follow_up(bundle, question, client_from_key(api_key),
                            model=model, history=st.session_state.get('history', []))
                        st.session_state.setdefault('history', []).extend([
                            {'role':'user','content':question}, {'role':'assistant','content':answer}])
                        st.rerun()
                    except Exception as exc:
                        st.error(classify_failure(exc).message)
else:
    st.info('Choose a short recording to begin. Test with a two-minute Python error or form interaction.')
