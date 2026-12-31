import tempfile
import unittest
import time
from pathlib import Path
from bezzbrainos.storage.memory import Memory
from bezzbrainos.storage.personal_memory import PersonalMemory, candidates, context_block, MAX_CONTEXT, declarations_only

class ExtractionTests(unittest.TestCase):
    def test_user_statements(self):
        self.assertEqual(candidates('I am a software developer. I study management engineering. My goal is to build a business.'), [
            ('identity','I am a software developer.'),('identity','I study management engineering.'),('goals','My goal is to build a business.')])
    def test_declarations_only_not_mixed_request(self):
        self.assertTrue(declarations_only('I am a software developer. I study management engineering.'))
        for q in ['I am a software developer. What does my CV say?', 'I am a software developer. Explain ACID.', 'I am a software developer?', 'I am a software developer. I study engineering. My goal is to build a business. I prefer English.', '']:
            self.assertFalse(declarations_only(q),q)

    def test_name(self):
        self.assertEqual(candidates('My name is Morgan.'), [('identity','My name is Morgan.')])
    def test_questions_and_quotes(self):
        for q in ['Should I become a software developer?', '"I am a software developer."', 'I am a software developer?', 'Imagine I am a software developer.', 'I used to work as a developer.', 'Do not remember this. I am a software developer.', '```I am a software developer.```']:
            self.assertEqual(candidates(q),[],q)
    def test_sensitive_skip(self):
        for q in ['I work for a company. My password is abc.', 'I prefer to use my credit card.', 'I work at a client site with confidential material.']:
            self.assertEqual(candidates(q),[])
    def test_explicit_and_projects(self):
        self.assertEqual(candidates('Remember that I prefer concise answers.'),[('preferences','I prefer concise answers.')])
        self.assertEqual(candidates("I'm working on Project Aster."), [('projects',"I'm working on Project Aster.")])

