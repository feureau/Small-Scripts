import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from speech_edit_engine.bridges import audit_bridges, classify


class TestPresenterPacing(unittest.TestCase):
    def test_approved_sentence_breaks(self):
        for pause, head in [(380,140), (360,180), (340,140), (400,180),
                            (380,200), (340,200), (400,160), (380,180), (380,180)]:
            self.assertEqual(classify([pause-head]*3, [head]*3, True)['flags'], [])

    def test_continuation_and_sentence_differ(self):
        self.assertEqual(classify([120]*3, [80]*3, False)['flags'], [])
        self.assertIn('tight', classify([120]*3, [80]*3, True)['flags'])

    def test_dead_air_and_uncertain_noise(self):
        for head in (820, 420, 540):
            self.assertIn('excess_lead', classify([100]*3, [head]*3, True)['flags'])
        self.assertIn('uncertain', classify([20, 80, None], [80]*3, True)['flags'])

    def test_mono_offset_and_missing_media(self):
        events = [dict(event_id=i, source_id=i, src_in=0, src_out=48,
                       src_rate='24/1', text='Sentence.') for i in range(3)]
        with TemporaryDirectory() as folder:
            files = []
            for i, (start, end) in enumerate([(0, 1.9), (.26, 2)]):
                path = Path(folder) / f'{i}.wav'
                t = np.arange(48000) / 24000
                sf.write(path, .1*np.sin(2*np.pi*300*t)*(t>=start)*(t<end), 24000)
                files.append(dict(source_id=i, fullband_wav=str(path),
                                  audio_to_video_offset_sec=-.04 if i else 0))
            a, b = audit_bridges(dict(events=events, extractions=files))
            self.assertEqual((a['tail_ms'], a['lead_ms']), (100, 220))
            self.assertEqual(b['flags'], ['unmeasured'])


    def test_cadence_precedence(self):
        near = {'sentence': [480, 500, 520, 540, 560]}
        session = {'sentence': [320, 340, 360, 380, 400]}
        result = classify([260]*3, [260]*3, True,
                          profiles=[('section', near), ('session', session)])
        self.assertEqual(result['pacing_basis'], 'section')
        self.assertEqual(result['flags'], [])
        result = classify([260]*3, [260]*3, True,
                          profiles=[('section', {'sentence': [520]}), ('session', session)])
        self.assertEqual(result['pacing_basis'], 'session')
        self.assertIn('long', result['flags'])

    def test_intentional_hold_and_clause(self):
        self.assertEqual(classify([500]*3, [450]*3, True, kind='hold')['flags'], [])
        self.assertEqual(classify([120]*3, [130]*3, False, kind='clause')['flags'], [])
