import unittest, tempfile, json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
import thumbnail_history as h
import thumbnail_frames as frames

class Upgrade(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)/'Project'
        for d in ['Design','Notes','Review/Scouting']:
            (self.p/d).mkdir(parents=True)
        self.b=dict(url='https://youtu.be/DBhiSfi7RCo')
        self.file=self.p/'data.json'

    def test_reports(self):
        r=dict(video_url=self.b['url'],verdict='Insufficient impressions',
               variants=[dict(title='Blitzø',watch_time_share_percent=None)])
        self.file.write_text(json.dumps(r))
        for _ in range(2): h.report(self.p,self.b,self.file)
        self.assertEqual(len(list(h.rows(self.p.parent/'_Channel/experiments.jsonl'))),1)
        with self.assertRaises(ValueError): h.report(self.p,dict(url='https://youtu.be/X0yt9DVY_ws'),self.file)
        r['variants'][0]['watch_time_share_percent']=101
        self.file.write_text(json.dumps(r))
        with self.assertRaises(ValueError): h.report(self.p,self.b,self.file)

    def test_pool(self):
        pool=dict(audience=dict.fromkeys(['belief','challenge','character','stakes','curiosity','payoff'],'test'),
                  candidates=[dict(id=i,title=f'Title {i}',scores=h.WEIGHTS,evidence='0:10',payoff='0:30',
                                   question='q',visual='v',difference='d') for i in range(15)],selected=[1,2,3])
        self.file.write_text(json.dumps(pool))
        h.concepts(self.p,self.b,self.file)
        pool['selected']=[1,1,2]
        self.file.write_text(json.dumps(pool))
        with self.assertRaises(ValueError): h.concepts(self.p,self.b,self.file)

    def test_rejected(self):
        d=h.channel(self.p.parent)
        h.append(d/'rejected_concepts.jsonl',dict(title='Striker wants a martyr',reason='repeat'))
        self.assertEqual(h.similar(self.p.parent,'Striker martyr')[0][4],'repeat')

    def test_interruption(self):
        self.file.touch()
        a=SimpleNamespace(video=self.file,action='extract',seconds=[1,2],timeout=3)
        calls=[]
        def simulate(video,t,path,timeout):
            calls.append(t)
            if len(calls) in (2,3): raise OSError('failed seek')
            Image.new('RGB',(4,4)).save(path)
        with patch.object(frames,'decode',side_effect=simulate):
            with self.assertRaises(OSError): frames.process(self.p,a,'test')
            frames.resume(self.p,a,str)
            self.assertEqual(calls,[1,2,2,2])
            self.assertEqual(len(list(h.rows(self.p/'Notes/frames.jsonl'))),2)
            self.assertFalse((self.p/'Notes/frame-job.json').exists())
            (self.p/'Design/test-1.000.png').write_bytes(b'edited')
            with self.assertRaises(FileExistsError): frames.process(self.p,a,'test')

