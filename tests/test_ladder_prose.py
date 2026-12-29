import unittest
from unittest.mock import patch
from scripts.run_ladder_prose import ProseMatcher


class Tokenizer:
    def __init__(self): self.encodes = 0
    def encode(self, text, **kw):
        self.encodes += 1
        return list(text)
    def decode(self, ids, **kw): return ''.join(ids)


class ProseTests(unittest.TestCase):
    def test_full_prompt_match_cache_and_determinism(self):
        tokenizer = Tokenizer()
        matcher = ProseMatcher('A natural passage. '*1000, tokenizer)
        def build(p): return 'instructions:' + ('<context>'+p['_prose']+'</context>' if p else '')
        with patch('scripts.run_ladder_prose.count', side_effect=lambda t,p: len(p)):
            p, prompt, audit = matcher.match(build, 300, 400, 'seed:case:1')
            self.assertLessEqual(abs(len(prompt)-300), 2)
            self.assertEqual((p,prompt,audit), matcher.match(build,300,400,'seed:case:1'))
            self.assertLessEqual(audit['matching_checks'],12)
            self.assertEqual(tokenizer.encodes,1)
            self.assertEqual(set(p), {'_prose'})
            _, prompt, _ = matcher.match(build,500,200,'seed:case:2')
            self.assertLessEqual(len(prompt),200)

    def test_no_reference_adds_no_text(self):
        matcher=ProseMatcher('text '*1000,Tokenizer())
        with patch('scripts.run_ladder_prose.count',return_value=10):
            p, prompt, _=matcher.match(lambda p:'conventional',10,100,'key')
            self.assertIsNone(p)
            self.assertEqual(prompt,'conventional')


if __name__ == '__main__': unittest.main()
