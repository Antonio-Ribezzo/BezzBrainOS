import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from bezzbrainos.storage.memory import Memory
from bezzbrainos.storage.personal_memory import PersonalMemory
from bezzbrainos.tools.semantic_tools import (PREFIX, BY_ID, available_tools, parse_proposal, instructions,
                            hide_preview, InvalidProposal)
from bezzbrainos.tools.execution_engine import numeric_answer


def frame(tool, args, language='en'):
    return PREFIX + json.dumps({'tool':tool,'args':args,'language':language},ensure_ascii=False,separators=(',',':'))


class ProtocolTests(unittest.TestCase):
    def test_valid_numeric_proposal(self):
        tool, request = parse_proposal(frame('calculator', {'expression':'57*3'},'it'), available_tools())
        self.assertEqual(tool.id,'calculator');self.assertTrue(request.italian)
        self.assertEqual(numeric_answer(request),'= 171')

    def test_schema_rejects_bad_values_and_unknown_tools(self):
        cases = [frame('shell', {'command':'dir'}), frame('calculator', {'expression':'__import__("os")'}),
                 frame('calculator', {'expression':57}),frame('calculator',{'expression':'2+2','extra':'5'}),
                 frame('days_until',{'end':'2027-02-30'}),frame('percentage',{'percent':'NaN','base':'1'}),
                 frame('memory_list',{'category':'all'}),frame('document_search',{'query':'x'*121}),
                 frame('calculator',{'expression':'2+2','unit':'shell'}),frame('usage_summary',{},'xx'),PREFIX+'{"tool":"calculator","tool":"usage_summary","args":{},"language":"en"}',
                 PREFIX+'not JSON',frame('calculator',{'expression':'3*57'})+'\nAnd some advice.']
        for item in cases:
            with self.subTest(item=item):
                with self.assertRaises(InvalidProposal):parse_proposal(item,available_tools())

    def test_disabled_scopes_and_explicit_document_scope(self):
        offered=available_tools(personal_memory=False,knowledge=False)
        self.assertNotIn('memory_list',{t.id for t in offered});self.assertNotIn('document_list',{t.id for t in offered})
        self.assertNotIn('memory_list(',instructions(offered))
        with self.assertRaises(InvalidProposal):parse_proposal(frame('memory_list',{'category':'goals'}),offered)
        with self.assertRaises(InvalidProposal):parse_proposal(frame('calculator',{'expression':'3*57'}),available_tools(document_scope=True))

    def test_ordinary_response_and_preview(self):
        self.assertIsNone(parse_proposal('This is a normal answer.',available_tools()))
        self.assertTrue(hide_preview('PAIOS_'));self.assertTrue(hide_preview(PREFIX+'{"tool":'))
        self.assertFalse(hide_preview('Here is the answer.'))


