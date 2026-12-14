"""Bilingual format checks. No narrated content or TTS is required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from check_script import PARTS, inspect


def episode(seconds, zh_seconds=None):
    def block(line, pause):
        parts = [f'[PART {n}: {title}]\n{line}' + ('...' if n == 5 else '.')
                 for n, title in enumerate(PARTS)]
        body = f'\n<break time="{pause}s"/>\n'.join(parts)
        fence = chr(96) * 3
        return (f'{fence}text\n[BGM_START:Forest:0.14]\n[BGM_DURATION:45MIN]\n\n'
                f'<break time="4s"/>\n{body}\n[BGM_FADE:25]\n{fence}\n')
    return block('The light fades', seconds) + block('微光渐暗', zh_seconds or seconds)


class ScriptTests(unittest.TestCase):
    def test_half_second_steps(self):
        for name in ('vintage', '古典', '古典类', '复古', '复古类', 'classic', None):
            for seconds in (7, 7.5, 8, '8.0'):
                with self.subTest(category=name, seconds=seconds):
                    report = inspect(episode(seconds), name)
                    self.assertEqual(report['errors'], [])
                    self.assertEqual(report['explicit_pause_seconds'], 4 + 5 * float(seconds))

    def test_fantasy_only_eight(self):
        for name in ('fantasy', '第二世界幻想', '第二世界幻想类', '第二幻想世界'):
            self.assertFalse(inspect(episode(8), name)['errors'])
            for seconds in (7, 7.5):
                errors = inspect(episode(seconds), name)['errors']
                self.assertEqual(len(errors), 10)  # one error per language per boundary
                self.assertTrue(all('expected 8s' in error for error in errors))

    def test_range_and_pairing(self):
        for seconds in (6.5, 7.25, 8.5):
            self.assertTrue(inspect(episode(seconds), 'vintage')['errors'])
        self.assertIn('EN/ZH: markup sequence differs.', inspect(episode(7, 8))['errors'])

    def test_empty_translation_and_attached_pause(self):
        empty = episode(8).replace('微光渐暗.', '', 1)
        self.assertIn('ZH Part 0: missing narration.', inspect(empty)['errors'])
        inline = episode(8).replace('.\n<break', '.<break', 1)
        self.assertTrue(any('missing standalone' in e for e in inspect(inline)['errors']))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            sample = Path(folder) / 'episode.md'
            sample.write_text(episode(7.5), encoding='utf-8-sig')
            for category, code in [('vintage', 0), ('fantasy', 1), ('other', 2)]:
                cmd = [sys.executable, '-B', '-X', 'utf8', str(SCRIPTS / 'check_script.py'),
                       str(sample), '--category', category, '--wpm', '125']
                result = subprocess.run(cmd, capture_output=True, encoding='utf-8')
                self.assertEqual(result.returncode, code, result.stderr)
                if code < 2:
                    self.assertFalse(json.loads(result.stdout)['duration_estimate']['actual_tts_verified'])
