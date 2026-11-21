"""No devices, native engines, live files or live logs are written by these checks."""
from pathlib import Path
import contextlib,hashlib,io,json,os,subprocess,sys,unittest,uuid
from unittest.mock import patch
PENDING=Path(__file__).resolve().parent
LIVE=PENDING.parent
sys.path.insert(0,str(PENDING))
from router import Router
from event_log import EventLog

class PendingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.router=Router(LIVE/'tf-card')
        cls.work=PENDING/'test-output'/uuid.uuid4().hex;cls.work.mkdir(parents=True)
    def test_current_feeling_modifiers_and_polite_vocatives(self):
        cases=[('I am happy today.','feelings.happy'),('I feel happy now.','feelings.happy'),
          ('Today I am happy.','feelings.happy'),('Now I am feeling very sad.','feelings.sad'),
          ('I am scared right now.','feelings.scared'),('I am angry at the moment.','feelings.angry'),
          ('Buddy, I feel happy today.','feelings.happy'),('I am happy today, Buddy.','feelings.happy'),
          ('Thank you, Buddy.','identity.thanks'),('Buddy, thank you.','identity.thanks'),
          ('Thanks for your help, Buddy.','identity.thanks'),('Buddy, thanks.','identity.thanks'),
          ('I am not happy today.','sharing.feeling_negated'),('Now I am not sad.','sharing.feeling_negated'),
          ('Buddy I am not happy now.','sharing.feeling_negated')]
        for q,aid in cases:
            with self.subTest(q=q):self.assertEqual(self.router.route(q).answer_id,aid)
    def test_preserve_scope_actor_negation_and_quotation(self):
        cases=[('"I am happy today"','boundary.quoted'),('My friend said I am happy today','boundary.quoted'),
          ('"Thank you Buddy"','boundary.quoted'),('I am not happy today','sharing.feeling_negated'),
          ('Do not thank Buddy','boundary.negation'),('No thank you Buddy','boundary.negation'),
          ('I wish I could feel happy today','boundary.wish'),('I wish Dad would comfort me','sharing.actor_wish'),
          ('I am happy today and sad now','boundary.compound')]
        for q,aid in cases:
            with self.subTest(q=q):self.assertEqual(self.router.route(q).answer_id,aid)
        for q in ['My mom is happy today','Buddy is happy today','Thank my mom Buddy','I will be happy tomorrow','I was happy yesterday','Tell Buddy I feel happy now']:
            with self.subTest(q=q):
                self.assertNotIn(self.router.route(q).answer_id,['feelings.happy','feelings.sad','identity.thanks'])
    def test_preserve_all_72_existing_questions(self):
        for item in self.router.entries:
            for q in item['questions']:
                with self.subTest(q=q):self.assertEqual(self.router.route(q).answer_id,item['answer_id'])
    def test_all_events_append_and_never_overwrite_existing_records(self):
        path=self.work/'append-fixture.jsonl';sentinel=b'{"fixture":"preserved-old-test-record"}\n';path.write_bytes(sentinel)
        logger=EventLog(path,source_mode='unit_fixture_not_real_microphone')
        events=['ready','listening','capture_progress','capture_completed','actual_microphone_asr','standby_ignored','decision','actual_nano_tts','turn_played','cancelled','idle_return','error','audio_released','exited']
        with contextlib.redirect_stdout(io.StringIO()):
            for event in events:logger.emit(event,origin='unit_fixture',fixture=True)
        data=path.read_bytes();self.assertTrue(data.startswith(sentinel))
        records=[json.loads(line) for line in data.decode('utf8').splitlines()[1:]]
        self.assertEqual([r['event'] for r in records],events)
        self.assertEqual([r['sequence'] for r in records],list(range(1,len(events)+1)))
        self.assertEqual(len({r['session_id'] for r in records}),1)
        self.assertTrue(all(r['timestamp'].endswith('+08:00') and r['source_mode']=='unit_fixture_not_real_microphone' for r in records))
        with self.assertRaises(ValueError):logger.emit('bad_fixture',raw_audio=b'do not store')
    def test_early_cli_failure_logged_before_any_device_or_engine(self):
        path=self.work/'failure-fixture.jsonl';env=dict(os.environ);env['PYTHONPATH']=str(LIVE);env['PYTHONDONTWRITEBYTECODE']='1'
        # Pending router has no tf-card. This deliberately fails before Engines()
        # or Audio(), exercising actual __main__ fatal event logging.
        p=subprocess.run([sys.executable,'-B','-X','utf8',str(PENDING/'demo.py'),'--text','fixture','--log',str(path)],env=env,cwd=PENDING,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(p.returncode,1)
        records=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
        self.assertEqual([r['event'] for r in records],['log_started','error'])
        self.assertEqual(records[-1]['error_type'],'RuntimeError');self.assertTrue(records[-1]['fatal'])
        self.assertTrue(all(r['source_mode']=='text_test' for r in records))
    def test_capture_progress_without_opening_any_real_device(self):
        sys.path.insert(1,str(LIVE))
        import numpy as np
        import audio_loop
        blocks=np.zeros((320,1),np.int16)
        class Stream:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):return blocks.copy(),False
        class Keys:
            def poll(self):pass
        audio=object.__new__(audio_loop.Audio);audio.playing=False;audio.recording=False;audio.threshold=450;audio.input=None;audio.keys=Keys()
        progress=[]
        with patch.object(audio_loop.sd,'InputStream',return_value=Stream()),patch.object(audio_loop.time,'monotonic',side_effect=iter(range(30))):
            reason,pcm=audio.capture(True,on_progress=lambda **m:progress.append(m))
        self.assertEqual(reason,'idle');self.assertIsNone(pcm);self.assertFalse(audio.recording)
        self.assertEqual([m['elapsed_s'] for m in progress],[5,10,15,20])
        self.assertTrue(all(m['peak_rms']==0 and not m['speech_started'] for m in progress))
    def test_live_sources_unchanged(self):
        baseline=json.loads((PENDING/'BASELINE.json').read_text())
        for name,want in baseline['base_sha256'].items():
            self.assertEqual(hashlib.sha256((LIVE/name).read_bytes()).hexdigest(),want,name)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(PendingChecks)
    capture=io.StringIO();result=unittest.TextTestRunner(stream=capture,verbosity=2).run(suite)
    (PENDING/'CHECK_RESULT.txt').write_text(capture.getvalue(),encoding='utf-8');print(capture.getvalue())
    (PENDING/'CHECK_RESULT.json').write_text(json.dumps({'tests':result.testsRun,'passed':result.wasSuccessful(),'failures':len(result.failures),'errors':len(result.errors),'live_sources_unchanged':True if result.wasSuccessful() else 'see_checks','real_audio_devices_opened':False,'native_engines_invoked':False,'real_user_turns':0,'applied_to_live':False},indent=2)+'\n')
    sys.exit(0 if result.wasSuccessful() else 1)
