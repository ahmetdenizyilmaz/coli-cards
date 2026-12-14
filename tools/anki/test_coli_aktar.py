"""Offline tests with invented input. Run with python -m unittest discover -s tools/anki."""
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import coli_aktar as cli


class ConverterTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len({p.slug for p in cli.PROFILES}), 4)
        self.assertEqual(len({p.digest for p in cli.PROFILES}), 4)
        for p in cli.PROFILES:
            self.assertRegex(p.digest, '^[a-f0-9]{64}$')
        with redirect_stdout(io.StringIO()) as text:
            self.assertEqual(cli.main(['--list']), 0)
        for p in cli.PROFILES:
            self.assertIn(p.url, text.getvalue())
            self.assertIn(p.digest, text.getvalue())

    def test_front_keeps_example_without_meaning(self):
        data = cli.split_vocab(['brisk sıfat<br>A brisk walk is refreshing.', 'tempolu<br>Eş Anlamlıları: energetic'])
        word, _, question, answer, _ = cli.vocab('Deneme', data)
        self.assertEqual(word, 'brisk')
        self.assertIn('A brisk walk', cli.plain(question))
        self.assertIn('A brisk walk', cli.plain(answer))
        self.assertIn('tempolu', answer)
        self.assertIn('energetic', answer)
        self.assertNotIn('tempolu', question)
        self.assertNotIn('energetic', question)

    def test_one_sided_source(self):
        data = cli.split_vocab(['horizon=ufuk', ''])
        _, _, q, a, _ = cli.vocab('Test', data)
        self.assertIn('horizon', q)
        self.assertNotIn('ufuk', q)
        self.assertIn('ufuk', a)

    def test_safe_markup_and_missing_media(self):
        used = set()
        html = cli.clean('<script>bad()</script><i onclick="bad()">x</i><img src="my%20image.jpg">',
                         {'my image.jpg': '0'}, used)
        self.assertNotIn('bad', html)
        self.assertNotIn('onclick', html)
        self.assertEqual(used, {'my image.jpg'})
        with self.assertRaises(ValueError):
            cli.clean('<img src="https://example.org/image.png">', {}, set())

    def test_cloze_and_reverse(self):
        _, _, q, a, _ = cli.exam(['x&nbsp;{{c1::y::harf}} z', 'ek'], 'Cloze', 0, 'Test', {}, set())
        self.assertIn('x [harf] z', cli.plain(q))
        self.assertNotIn('x y z', cli.plain(q))
        self.assertIn('x y z', cli.plain(a))
        self.assertNotIn('ek', q)
        self.assertIn('ek', a)
        _, _, q, a, _ = cli.exam(['bir', 'iki'], 'Basic', 1, 'T', {}, set())
        self.assertIn('iki', q)
        self.assertNotIn('bir', q)
        self.assertIn('bir', a)

    def test_separate_occlusion_masks_and_answer_note(self):
        fields = [''] * 11
        fields[7] = 'yalnızca arkada'
        used = set()
        for i, name in [(2, 'base.jpg'), (3, 'q.svg'), (9, 'a.svg')]:
            fields[i] = '<img src="' + name + '">'
        _, _, q, a, _ = cli.mask(fields, 'Test', {'base.jpg', 'q.svg', 'a.svg'}, used)
        self.assertIn('id="io-overlay"', q)
        self.assertIn('q.svg', q)
        self.assertNotIn('a.svg', q)
        self.assertIn('a.svg', a)
        self.assertNotIn('yalnızca arkada', q)
        self.assertIn('yalnızca arkada', a)
        self.assertEqual(used, {'base.jpg', 'q.svg', 'a.svg'})

    def test_unknown_file_is_not_parsed(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'new.apkg'
            p.write_bytes(b'not a supported file')
            with patch.object(cli, 'ZipFile', side_effect=AssertionError('opened untrusted content')):
                with self.assertRaises(ValueError):
                    cli.build(p)
            self.assertFalse((p.parent / 'Coli').exists())

    def test_end_to_end_with_small_invented_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'sample.apkg'
            db = sqlite3.connect(':memory:')
            try:
                db.executescript('''
                create table col(models text, decks text);
                create table notes(id integer, guid text, mid integer, flds text);
                create table cards(id integer, nid integer, did integer, ord integer);
                ''')
                db.execute('insert into col values (?,?)', ('{"1":{"name":"Basic"}}', '{"1":{"name":"Test"}}'))
                for n, data in enumerate(['sky\x1fgök', 'sky\x1fgök', 'sky\x1fgökyüzü']):
                    db.execute('insert into notes values (?,?,1,?)', (n, str(n), data))
                    db.execute('insert into cards values (?,?,1,0)', (n, n))
                db.commit()
                with ZipFile(p, 'w') as z:
                    z.writestr('collection.anki2', db.serialize())
                    z.writestr('media', '{}')
            finally:
                db.close()
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            profile = cli.Profile('test', 'Test', 1, 'anki-'+'0'*32, 3, digest)
            with patch.object(cli, 'PROFILES', [profile]), patch.dict(cli.REVIEW, {profile: {2}}):
                cli.build(p)
                target = p.parent / 'Coli' / 'test.flashpack'
                generated = target.read_bytes()
                with ZipFile(target) as z:
                    self.assertEqual(z.namelist(), ['deck.json'])
                    self.assertEqual(len(json.loads(z.read('deck.json'))['cards']), 1)
                    self.assertIsNone(z.testzip())
                with self.assertRaises(FileExistsError):
                    cli.build(p)
                self.assertEqual(generated, target.read_bytes())
                cli.build(p, replace=True)
                self.assertEqual(generated, target.read_bytes())
                cli.build(p, replace=True, include_unchecked=True)
                with ZipFile(target) as z:
                    self.assertEqual(len(json.loads(z.read('deck.json'))['cards']), 2)
                self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    unittest.main()
