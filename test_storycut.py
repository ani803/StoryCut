import unittest,tempfile,json
import app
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

    def test_cached_vision(self):
        model={'name':'local','digest':'one'}
        cache,vision={},{}
        def run(seconds=5,idea='trip'):
            return e.prepare(self.paths,idea,'Film',seconds,True,cached=cache,
                             model=model,vision_cache=vision)
        def answer(config,prompt,images=()):
            if images:return dict(caption='A bright wall',fit=.8)
            return dict(lines=['A flash of light.'])
        with patch.object(e,'ask',side_effect=answer) as ask, patch.object(e,'scan',wraps=e.scan) as scan:
            first=run()
            calls=ask.call_count
            self.assertTrue(first['ai'])
            run(6)
            self.assertEqual(ask.call_count,calls+3)
            self.assertEqual(scan.call_count,len(self.paths))
            run(6,'new idea')
            self.assertEqual(ask.call_count,2*calls+3)
            model['digest']='two'
            run()
            self.assertEqual(ask.call_count,3*calls+3)
            Path(self.paths[0]).touch()
            run()
            self.assertEqual(scan.call_count,len(self.paths)+1)

    def test_failed_vision_is_atomic(self):
        with patch.object(e,'ask',side_effect=[dict(caption='Partial result',fit=1),dict(caption='',fit=.5)]):
            d=e.prepare(self.paths,'trip','Film',5,True,model={'name':'local'})
        self.assertFalse(d['ai'])
        self.assertFalse(any(d['script_ai']))
        self.assertTrue(all(s['label']!='Partial result' and s['fit']==.5 for s in d['shots']))

    def test_script_fallback_per_route(self):
        def answer(config,prompt,images=()):
            if images:return dict(caption='colour',fit=.75)
            return dict(lines=[' '] if e.ROUTES[1] in prompt else ['A line.'])
        with patch.object(e,'ask',answer):
            d=e.prepare(self.paths,'trip','Film',5,True,model={'name':'local'})
        self.assertEqual(d['script_ai'],[True,False,True])
        self.assertIn(e.ROUTES[1],d['warnings'][0])

    def test_offline_project_and_reordered_export(self):
        self.addCleanup(app.select_sources,[])
        app.select_sources(self.paths)
        brief=dict(idea='test',style='Vintage',seconds=9,ai=True,model='auto')
        with patch.object(app.local_models,'resolve',side_effect=ValueError('offline')):
            app.work(self.paths,brief)
        status=app.command('/status',{})
        self.assertEqual(status['status'],'ready')
        view=status['result']
        self.assertIn('offline',view['warnings'][0])
        self.assertFalse(view['ai'])
        self.assertTrue(app.command('/preview',dict(index=0))['thumb'])
        order=[1,0]
        payload=dict(route=0,order=order,script='Updated script',id=view['id'])
        with patch.object(app,'dialog',return_value=str(self.root)), patch.object(app.os,'startfile',create=True):
            folder=Path(app.command('/export',payload)['folder'])
        data=json.loads((folder/'Analysis.json').read_text(encoding='utf8'))
        self.assertEqual(data['selected_script'],payload['script'])
        self.assertEqual([s['offset'] for s in data['selection']],[0,view['boards'][0][1]['length']])
        self.assertEqual(app.project['plans'][0][0]['offset'],0)
        with self.assertRaisesRegex(ValueError,'another tab'):
            app.command('/export',dict(payload,id='old'))
        app.cancelled.set()
        self.addCleanup(app.cancelled.clear)
        app.work(self.paths,brief)
        self.assertIs(app.result,view)
        self.assertEqual(app.state['status'],'ready')

    def test_source_selection(self):
        self.addCleanup(app.select_sources,[])
        app.select_sources(self.paths[:1])
        with patch.object(app,'dialog',return_value=self.paths):
            self.assertEqual(len(app.command('/pick',{})),2)
        with patch.object(app,'dialog',return_value=()):
            self.assertEqual(len(app.command('/pick',{})),2)
        self.assertEqual(app.command('/remove',{'index':0}),[Path(self.paths[1]).name])
if __name__=='__main__':unittest.main()
