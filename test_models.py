import unittest
from unittest.mock import patch
import local_models as m

class Detection(unittest.TestCase):
    def test_selection(self):
        def fake(endpoint,body=None,**kw):
            if endpoint=='tags':return dict(models=[dict(name=n) for n in ['a','b','gemma4:12b','text','foo:cloud','remote']])
            if endpoint=='ps':return dict(models=[dict(name='b')])
            return dict(capabilities=[] if body['model']=='text' else ['vision'],remote_host=body['model']=='remote')
        with patch.object(m,'api',fake):
            self.assertEqual([i['name'] for i in m.discover()],['gemma4:12b','b','a'])
            self.assertEqual(m.resolve('auto')['name'],'gemma4:12b')
            self.assertEqual(m.resolve('a')['name'],'a')
            with self.assertRaises(ValueError):m.resolve('text')
    def test_offline(self):
        with patch.object(m,'api',side_effect=ValueError('offline')):
            with self.assertRaisesRegex(ValueError,'offline'):m.resolve('auto')
    def test_empty(self):
        with patch.object(m,'api',return_value={'models':[]}):
            with self.assertRaisesRegex(ValueError,'No local vision'):m.resolve('auto')

class Generation(unittest.TestCase):
    def test_schema_and_vision_payload(self):
        with patch.object(m, 'api', return_value={'response':'{"caption":"lake","fit":1}'}) as api:
            answer = m.generate({'name':'vision','thinking':True}, 'test', ['jpeg'], output=m.SHOT)
            self.assertEqual(answer['caption'], 'lake')
            endpoint, body = api.call_args.args
            self.assertEqual(endpoint, 'generate')
            self.assertEqual(body['format'], m.SHOT)
            self.assertEqual(body['images'], ['jpeg'])
            self.assertIs(body['think'], False)
            self.assertFalse(body['stream'])

    def test_invalid_outputs(self):
        for response in [{}, {'response':'[]'}, {'response':'{"partial":'}, {'response':None}]:
            with self.subTest(response=response), patch.object(m, 'api', return_value=response):
                with self.assertRaisesRegex(ValueError, 'invalid JSON'):
                    m.generate({'name':'local'}, 'test')

    def test_false_positive_color(self):
        with patch.object(m,'resolve',return_value={'name':'local'}), patch.object(
                m,'generate',return_value={'color':'infrared'}):
            with self.assertRaisesRegex(ValueError,'misidentified'):
                m.check('auto')

    def test_targeted_discovery(self):
        def fake(endpoint,body=None,**kwargs):
            if endpoint=='tags':
                return {'models':[{'name':'other'}, {'name':'preferred','digest':'v2'}]}
            if endpoint=='ps':
                raise ValueError('unavailable')
            self.assertEqual(body, {'model':'preferred'})
            return {'capabilities':['vision']}
        with patch.object(m,'api',fake):
            self.assertEqual(m.resolve('preferred')['digest'], 'v2')
