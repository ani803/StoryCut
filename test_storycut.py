import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from fractions import Fraction as F
import xml.etree.ElementTree as ET
import av,numpy as np
import engine as e
class Project(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.paths=[]
        for i,rate in enumerate([24,F(30000,1001)]):
            p=self.root/f'Test & {i}.mp4'
            self.paths.append(str(p))
            with av.open(str(p),'w') as c:
                v=c.add_stream('mpeg4',rate=rate)
                v.codec_context.width=160;v.codec_context.height=90;v.codec_context.pix_fmt='yuv420p'
                for j in range(120):
                    img=np.zeros((90,160,3),dtype=np.uint8)
                    img[:,:,j//60]=190
                    img[:,j:j+10,:]=255
                    for packet in v.encode(av.VideoFrame.from_ndarray(img,format='rgb24')):c.mux(packet)
                for packet in v.encode():c.mux(packet)
    def test_roundtrip(self):
        cache={}
        for style in e.STYLES:
            for sec in [1,6,30]:
                d=e.prepare(self.paths,'road',style,sec,False,cached=cache)
                self.assertGreaterEqual(len(d['shots']),4)
                for r in range(3):
                    cuts=e.plan(d,r)
                    if r==2:self.assertEqual([c['id'] for c in cuts],sorted(c['id'] for c in cuts))
                    folder=self.root/f'{style}-{sec}-{r}'
                    e.export(d,r,list(range(len(cuts))),d['scripts'][r],folder)
                    xml=ET.parse(folder/'Rough cut.fcpxml')
                    read=lambda obj,k:F(obj.get(k)[:-1])
                    assets={a.get('id'):a for a in xml.findall('.//asset')}
                    time=0;seen={}
                    for c in xml.findall('.//asset-clip'):
                        a=assets[c.get('ref')]
                        self.assertEqual(time,read(c,'offset'))
                        start=read(c,'start');dur=read(c,'duration')
                        self.assertGreater(dur,0)
                        self.assertGreaterEqual(start,read(a,'start'))
                        self.assertLessEqual(start+dur,read(a,'start')+read(a,'duration'))
                        for x,y in seen.setdefault(c.get('ref'),[]):self.assertTrue(start>=y or start+dur<=x)
                        seen[c.get('ref')].append((start,start+dur))
                        time+=dur
                    self.assertEqual(time,read(xml.find('.//sequence'),'duration'))
                    if sec<=6:self.assertEqual(time,sec)
                    else:self.assertTrue(8<time<10)
    def test_vision(self):
        def model(config,prompt,images=()):
            if images:return dict(caption='walking outdoors',fit=.95)
            return dict(lines=['We walked.','We remembered.'])
        with patch.object(e,'ask',model):
            d=e.prepare(self.paths,'trip','Film',5,True)
            self.assertTrue(d['ai'])
            self.assertIn('We walked.',d['scripts'][0])
        with patch.object(e,'ask',side_effect=OSError('not installed')):
            d=e.prepare(self.paths,'trip','Film',5,True)
            self.assertFalse(d['ai'])
            self.assertTrue(d['warnings'])
    def test_timecode(self):
        self.assertEqual(e.tcframes('01:00:00;00',F(30000,1001)),107892)
        self.assertEqual(e.tcframes('01:00:00:00',24),86400)
if __name__=='__main__':unittest.main()
