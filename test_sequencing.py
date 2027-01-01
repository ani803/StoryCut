import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

import app
import sequencing as seq


class SequenceIdeas(unittest.TestCase):
    def setUp(self):
        board = [dict(label=f'shot {i}', name='private.mp4', thumb='image-bytes',
                      length=30, start=0) for i in range(101)]
        self.view = dict(id='test', boards=[board], routes=['Start with action'],
                         scripts=['private narration'], brief={'style':'Film'})
        self.data = dict(id='test', route=0, order=[5, 3, 7], brief='a road trip')
        self.reply = json.dumps(dict(ideas=[dict(title='Reverse', reason='End on a pause.', order=[3,2,1])]))
        self.prompt, self.groups = seq.make_prompt(self.view, self.data)

    def test_preview_is_local_and_minimal(self):
        with patch.object(app,'result',self.view), patch.object(seq,'request_ideas') as request:
            result = app.command('/sequence',dict(self.data,action='preview'))
            parsed = app.command('/sequence',dict(self.data,action='parse',reply=self.reply))
            request.assert_not_called()
            with self.assertRaises(ValueError):
                app.command('/sequence',dict(self.data,id='stale',action='api'))
        self.assertEqual(parsed['ideas'][0]['order'], [7,3,5])
        self.assertIn('a road trip',result['prompt'])
        self.assertIn('shot 5',result['prompt'])
        for text in ('private', 'image-bytes', 'shot 0', 'script', 'filename'):
            self.assertNotIn(text, result['prompt'].replace('descriptions',''))
        self.assertEqual(self.data['order'],[5,3,7])

    def test_manual_and_invalid_replies(self):
        for reply in ['3, 2, 1','3 → 2 → 1','```json\n'+self.reply+'\n```']:
            self.assertEqual(seq.parse_ideas(reply,self.groups)[0]['order'], [7,3,5])
        for reply in ['garbage','{}','[1,3]','[1,2,2]','[0,1,2]','[3,2,true]','[1,2,3]','[4,2,1]']:
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                seq.parse_ideas(reply,self.groups)

    def test_long_cut_keeps_all_shots(self):
        _, groups = seq.make_prompt(self.view,dict(self.data,order=list(range(101))))
        self.assertLessEqual(len(groups),48)
        reply = json.dumps(list(range(len(groups),0,-1)))
        order = seq.parse_ideas(reply,groups)[0]['order']
        self.assertEqual(sorted(order), list(range(101)))
        self.assertEqual(order[-3:], [0,1,2])

    def test_api_payloads(self):
        for provider in seq.PROVIDERS:
            with self.subTest(provider=provider):
                var, model, endpoint = seq.PROVIDERS[provider]
                answer = (dict(status='completed',output=[dict(type='reasoning'),
                    dict(type='message',content=[dict(type='output_text',text=self.reply)])])
                    if provider=='openai' else dict(content=[dict(type='text',text=self.reply)]))
                with patch.dict(os.environ,{var:'test-key'}), patch.object(
                        seq.urllib.request,'build_opener') as opener, patch.object(app,'result',self.view):
                    opener.return_value.open.return_value = io.BytesIO(json.dumps(answer).encode())
                    data=app.command('/sequence',dict(self.data,action='api',provider=provider))
                    self.assertEqual(data['ideas'][0]['order'],[7,3,5])
                    req = opener.return_value.open.call_args.args[0]
                    self.assertEqual(req.full_url,endpoint)
                    body=json.loads(req.data)
                    self.assertEqual(body['model'],model)
                    self.assertNotIn(b'test-key',req.data)
                    self.assertNotIn(b'private.mp4',req.data)
                    if provider=='openai':
                        self.assertEqual(body['input'],self.prompt)
                        self.assertFalse(body['store'])
                        self.assertTrue(body['text']['format']['strict'])
                        self.assertEqual(req.get_header('Authorization'),'Bearer test-key')
                    else:
                        self.assertEqual(body['messages'][0]['content'],self.prompt)
                        self.assertEqual(body['output_config']['format']['schema'],seq.SCHEMA)
                        self.assertEqual(req.get_header('X-api-key'),'test-key')

    def test_missing_key_and_provider_error(self):
        with patch.dict(os.environ,{'OPENAI_API_KEY':''}), patch.object(seq.urllib.request,'build_opener') as opener:
            with self.assertRaisesRegex(ValueError,'OPENAI_API_KEY'):
                seq.request_ideas('openai',self.prompt)
            opener.assert_not_called()
        with patch.dict(os.environ,{'ANTHROPIC_API_KEY':'secret'}), patch.object(
                seq.urllib.request,'build_opener') as opener:
            opener.return_value.open.side_effect = urllib.error.HTTPError('url',401,'secret',{},None)
            with self.assertRaisesRegex(ValueError,'ANTHROPIC_API_KEY') as error:
                seq.request_ideas('anthropic',self.prompt)
            self.assertNotIn('secret',str(error.exception))
