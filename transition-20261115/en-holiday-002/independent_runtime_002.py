"""Actual owner loop with failing input boundary; no devices or models opened."""
from collections import deque
import json
from pathlib import Path
import sys
import time
from review_paths import output_dir

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'english'))
import holiday_runtime as runtime_module


class Engine:
    def close(self):
        pass


class Output:
    def __init__(self,*args):
        pass
    def flush(self):
        pass
    def close(self):
        pass
    def drain(self,*args,**kwargs):
        pass
    def drain_and_pause(self,*args,**kwargs):
        pass


class Input:
    calls = 0
    def __init__(self,*args):
        pass
    def capture(self,*args):
        type(self).calls += 1
        raise OSError('injected unavailable microphone')


class Pipeline:
    error = None
    def __init__(self,*args):
        self.cancel_token = None
    def start(self,*args,**kwargs):
        pass
    def cancel(self):
        pass
    def join(self,*args):
        return True
    def is_alive(self):
        return False


def main():
    out = output_dir(Path(__file__).parent)
    runtime_module.Engines = Engine
    runtime_module.DeviceSink = Output
    runtime_module.Microphone = Input
    runtime_module.SpeechPipeline = Pipeline
    events = deque(maxlen=32)
    app = runtime_module.HolidayRuntime(lambda name,**fields:events.append({'event':name,**fields}))
    try:
        app.handle('TalkLong')
        deadline = time.monotonic()+1
        while not Input.calls and time.monotonic()<deadline:
            time.sleep(.005)
        time.sleep(.1)
        count = Input.calls
        app.handle('MusicLong')
        before = app.controller.snapshot()
    finally:
        app.close()
    checks = {'input_was_exercised':count>0,'no_unbounded_hot_retry':count<=3,
              'worker_released':not app.worker.is_alive()}
    report = {'kind':'independent_owner_loop_fault_injection','checks':checks,
              'passed':sum(checks.values()),'total':len(checks),'input_calls_in_100ms':count,
              'state_after_error':before,'last_events':list(events),
              'audio_devices_opened':False,'ASR_engine_opened':False,'S3_accepted':False}
    (out/'independent-runtime.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('last_events','state_after_error')},ensure_ascii=False))
    return 0 if all(checks.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
