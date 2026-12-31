import unittest,tempfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from check_script import check
import cue_sheet as c
import voice_guard as guard
import combat_scene

class StudioTests(unittest.TestCase):
    def test_manuscript(self):
        result=check(ROOT/'examples/bridge.txt')
        self.assertEqual((result['speakers'],result['cues']),([0,1,2],4))
        self.assertTrue(result['cast'])

    def test_reject(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'sample.txt'
            for t in ['<|speaker:16|>越界','[SFX:未知虚构槽]\n<|speaker:1|>你好','<|speaker:0|>重复<|speaker:1|>标签']:
                with self.subTest(t=t):
                    p.write_text(t,encoding='utf8')
                    with self.assertRaises(ValueError):check(p)

    def test_slot_sync(self):
        self.assertEqual((ROOT/'Turbo-V3/slots.txt').read_bytes(),(ROOT/'drama3-novel/scripts/slots.txt').read_bytes())
        self.assertGreaterEqual(len(c.SLOTS),761)

    def test_speakers(self):
        for subject,expected in [('男人对着公主',1),('师兄冲着师妹',1),('妻子对丈夫',2),('店主对着姑娘',0)]:
            t='<|speaker:0|>'+subject+'说道：<|speaker:5|>等一下。'
            self.assertEqual(guard.from_text(t).get(5,('',0))[1],expected)

    def test_impact(self):
        for line,key in [('横刀架住重斧','重兵硬架'),('一刀斩断了铁链','破铁重斩'),('没能斩断铁链',None)]:
            events={}
            combat_scene.decorate(events,[line],[0],100,True,lambda k:('SFX',k) in c.SLOTS)
            hits={name for _,name,_ in events.get('0',[])} & {'重兵硬架','破铁重斩'}
            self.assertEqual(hits,{key} if key else set())
