"""Run with python test_thumbnail_pipeline.py from the pipeline folder."""
import unittest
from thumbnail_layouts import axis
from thumbnail_pipeline import filenames, pair_markdown, select_ids


class ThumbnailChecks(unittest.TestCase):
    def test_fit(self):
        offset=axis(1920,1180,.42,.88,140,1180)
        self.assertGreaterEqual(offset+1920*.42,140)
        self.assertLessEqual(offset+1920*.88,1040)
        self.assertTrue(1180-1920 <= offset <= 0)

    def test_impossible_box(self):
        with self.assertRaises(ValueError):
            axis(1404,1080,.44,.85,32,740)

    def test_revision(self):
        names=dict.fromkeys('ABCD')
        self.assertEqual(select_ids(names,['D','B']),['D','B'])
        for ids in [['A','A'],['Q']]:
            with self.assertRaises(ValueError):
                select_ids(names,ids)

    def test_delivery(self):
        items=[dict(id=k,title='Blitzø?') for k in 'ABCD']
        names=filenames(items)
        self.assertEqual(names['A'],'Blitzø - A.jpg')
        md=pair_markdown(dict(designs=items,ranked_ids=list('DAC')),names)
        self.assertEqual(md.count('!['),4)
        self.assertLess(md.index('D — Blitzø?'),md.index('A — Blitzø?'))
        self.assertLess(md.index('Reserve candidates'),md.index('B — Blitzø?'))


if __name__=='__main__':
    unittest.main()

