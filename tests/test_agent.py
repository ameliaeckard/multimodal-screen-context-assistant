# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Tests recording analysis and report export. It uses a fake model client.
# -------------------------
import json
from pathlib import Path
from types import SimpleNamespace

from src.agent import export_report, analyze, follow_up

class FakeCompletions:
    def __init__(self): self.calls=[]
    def create(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get('response_format'):
            value=json.dumps({'intent':'Debug Python', 'steps':[], 'problems':['Bad output'],
                              'error_present':True, 'error_category':'semantic',
                              'evidence':['67.5 printed'], 'uncertainty':[],
                              'next_step':'Check denominator', 'answer':'Output is incorrect'})
        else: value='Window contains an incorrect average.' if len(self.calls) == 1 else 'The denominator is wrong.'
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=value))])

class FakeClient:
    def __init__(self): self.chat=SimpleNamespace(completions=FakeCompletions())


def test_pipeline_analysis_and_export():
    bundle={'duration':120.0,'audio_present':False,'frames':[], 'transcript':[],
            'windows':[{'start':0,'end':30,'frames':[],'speech':'I expected 90'}],
            'transcription_timing':'none'}
    client=FakeClient()
    report=analyze(bundle, client, task_hint='calculate mean')
    assert report['error_category']=='semantic'
    answer=follow_up(bundle,'What went wrong?',client)
    assert 'denominator' in answer
    exported=export_report(bundle)
    assert 'video_path' not in exported
    assert exported['frame_timestamps']==[]
    assert len(client.chat.completions.calls)==3
