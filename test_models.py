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
