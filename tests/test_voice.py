import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from record_voice import LANGS, OUT, clip_name, tiers

# Questions added after the last recording session. Until they are recorded (tools/record_voice.py
# with an ElevenLabs key) the device's own voice reads them.
NOT_YET_RECORDED = ("q_land_owned",)


def not_yet_recorded(lang):
    script = ("global.window={};require(process.argv[1]);"
              "process.stdout.write(JSON.stringify(process.argv.slice(3).map(k=>window.SS.strings[process.argv[2]][k])))")
    out = subprocess.run(["node", "-e", script, str(ROOT / "frontend" / "js" / "i18n.js"), lang, *NOT_YET_RECORDED],
                         capture_output=True, check=True, encoding="utf-8").stdout
    return set(json.loads(out))


@unittest.skipUnless(shutil.which("node"), "Node reads the page's texts")
class Recordings(unittest.TestCase):
    def test_every_question_is_recorded(self):
        questions = dict(tiers())["questions"]
        self.assertGreaterEqual(len(questions), 5 * 13)
        waiting = {lang: not_yet_recorded(lang) for lang in LANGS}
        for lang, line in questions:
            with self.subTest(lang=lang, line=line):
                recorded = (OUT / lang / f"{clip_name(line)}.mp3").is_file()
                # A line that has since been recorded must come off the list above.
                self.assertEqual(recorded, line not in waiting[lang])

    def test_the_lists_name_the_files_that_exist(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                listed = json.loads((OUT / lang / "index.json").read_text(encoding="utf-8"))
                self.assertEqual(listed, sorted(path.stem for path in (OUT / lang).glob("*.mp3")))

    def test_the_page_names_a_line_as_the_recorder_does(self):
        script = ("const source = require('fs').readFileSync(process.argv[1], 'utf8');"
                  "const clipName = new Function(source.match(/function clipName\\(text\\) \\{[\\s\\S]*?\\n  \\}/)[0]"
                  " + '; return clipName;')();"
                  "process.stdout.write(clipName(process.argv[2]));")
        line = "మీరు ఏ రాష్ట్రంలో ఉంటారు? How old are you? ₹6,000"
        found = subprocess.run(["node", "-e", script, str(ROOT / "frontend" / "js" / "voice.js"), line],
                               capture_output=True, check=True, encoding="utf-8").stdout
        self.assertEqual(found, clip_name(line))


if __name__ == "__main__":
    unittest.main()
