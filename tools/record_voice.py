"""Records the app's spoken lines with ElevenLabs, for devices without a voice for a language.

Run it again after changing any text the app reads aloud. Only lines that have no recording yet
are sent, the most used first: questions, replies, scheme names, then scheme details. It never
asks for more characters than the account has left this month.

    $env:ELEVENLABS_API_KEY = "<your key>"     # PowerShell; do not commit the key
    python tools/record_voice.py --dry-run     # counts only, sends nothing
    python tools/record_voice.py

Only the app's own text is sent to ElevenLabs. The website never calls ElevenLabs: it plays the
MP3 files. Needs Node on the computer that records. Audio made on a free ElevenLabs plan may be
used only non-commercially and must credit elevenlabs.io.
"""
import argparse
import http.client
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from spoken_text import plain

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend" / "audio"
API = "https://api.elevenlabs.io"
LANGS = ("te", "hi", "ta", "kn", "ml")  # the order they are recorded in
VOICES = ("Sarah", "Alice", "Matilda", "Jessica", "Laura")  # ElevenLabs default voices, best first


def clip_name(text):
    """The file name of a line. voice.js works out the same name, so the two must match."""
    a, b = 0x811C9DC5, 0x01000193
    for byte in text.encode("utf-8"):
        a = ((a ^ byte) * 0x01000193) & 0xFFFFFFFF
        b = ((b ^ byte) * 0x01000197) & 0xFFFFFFFF
    return f"{a:08x}{b:08x}"


def tiers():
    """(name, [(language, line)]) from the most used lines to the least, exactly as app.js reads them."""
    dump = subprocess.run(
        ["node", "-e", "global.window={};require(process.argv[1]);"
         "process.stdout.write(JSON.stringify(window.SS.strings))", str(ROOT / "frontend" / "js" / "i18n.js")],
        capture_output=True, check=True)
    strings = json.loads(dump.stdout.decode("utf-8"))
    catalog = json.loads((ROOT / "backend" / "catalog.json").read_text(encoding="utf-8"))
    schemes, documents = catalog["schemes"], catalog["documents"]

    def many(text, low, high):
        return [text["reply_many"].replace("{n}", str(n)) for n in range(low, high + 1)]

    def details(lang, text):
        lines = [text["d_docs"], text["d_steps"]]
        for scheme in schemes:
            lines += [documents[doc][lang] for doc in scheme["docs"]]
            lines += [scheme["line"][lang], *scheme["benefit"][lang], scheme["note"][lang], *scheme["steps"][lang]]
        return lines

    picks = [
        ("questions", lambda lang, text: [value for key, value in text.items() if key.startswith("q_")]),
        ("replies", lambda lang, text: [text["reply_one"], text["reply_more"], text["reply_none"],
                                        text["not_caught"], text["not_caught_again"], text["pick_option"],
                                        *(text["need_shown"].replace("{what}", value)
                                          for key, value in text.items() if key.startswith("need_") and key != "need_shown"),
                                        *many(text, 2, 15)]),
        ("scheme names", lambda lang, text: [scheme["name"][lang] for scheme in schemes]),
        ("long replies", lambda lang, text: many(text, 16, len(schemes))),
        ("scheme details", details),
    ]
    seen, result = set(), []
    for name, pick in picks:
        items = []
        for lang in LANGS:
            for line in pick(lang, strings[lang]):
                if line and (lang, line) not in seen:
                    seen.add((lang, line))
                    items.append((lang, line))
        result.append((name, items))
    return result


def path_of(lang, line):
    return OUT / lang / f"{clip_name(line)}.mp3"


class Refused(Exception):
    pass


class ElevenLabs:
    def __init__(self, key):
        self.key = key

    def call(self, path, body=None):
        request = urllib.request.Request(
            API + path, data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"xi-api-key": self.key, "Content-Type": "application/json", "User-Agent": "clip-recorder/1.0"})
        for attempt in range(1, 7):
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    return response.read()
            except urllib.error.HTTPError as error:
                detail = error.read().decode("utf-8", "replace")[:400]
                if error.code != 429 and error.code < 500:
                    raise Refused(f"HTTP {error.code}: {detail}") from None
            except (OSError, http.client.HTTPException):  # a dropped or slow connection
                pass
            time.sleep(3 * attempt)
        raise Refused("no answer after six tries")

    def left(self):
        plan = json.loads(self.call("/v1/user/subscription"))
        return plan["character_limit"] - plan["character_count"], plan.get("tier")

    def voice(self):
        voices = json.loads(self.call("/v2/voices?voice_type=default&page_size=100"))["voices"]
        by_name = {voice["name"].split()[0]: voice for voice in voices}
        women = [voice for voice in voices if (voice.get("labels") or {}).get("gender") == "female"]
        chosen = next((by_name[name] for name in VOICES if name in by_name), (women or voices)[0])
        return chosen["voice_id"], chosen["name"]


def record(api, todo, voice, model, workers):
    """Records `todo` in order until it is done or the month's characters run out."""
    lock, stop = threading.Lock(), threading.Event()
    budget = {"left": api.left()[0], "flying": 0, "made": 0, "sent": 0}
    failures = []

    def one(item):
        lang, line = item
        words = plain(line, lang)
        with lock:
            if stop.is_set():
                return
            if len(words) > budget["left"]:
                budget["left"] = api.left()[0] - budget["flying"]  # the faster models cost less
                if len(words) > budget["left"]:
                    stop.set()
                    return
            budget["left"] -= len(words)
            budget["flying"] += len(words)
        try:
            audio = api.call(f"/v1/text-to-speech/{voice}?output_format=mp3_22050_32",
                             {"text": words, "model_id": model, "language_code": lang})
        except Refused as error:
            with lock:
                budget["flying"] -= len(words)
                failures.append(str(error))
                if len(failures) >= 3 or "quota" in str(error):
                    stop.set()
            return
        target = path_of(lang, line)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(".part")
        temporary.write_bytes(audio)
        temporary.replace(target)
        with lock:
            budget["flying"] -= len(words)
            budget["made"] += 1
            budget["sent"] += len(words)
            if budget["made"] % 50 == 0:
                print(f"  {budget['made']} recorded", flush=True)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(one, todo))
    return budget["made"], budget["sent"], stop.is_set(), failures


def write_lists(groups):
    """An index.json per language, so the page knows which lines it has; old recordings go."""
    for lang in LANGS:
        folder = OUT / lang
        if not folder.is_dir():
            continue
        wanted = {clip_name(line) for _, items in groups for code, line in items if code == lang}
        for old in [*folder.glob("*.mp3"), *folder.glob("*.part")]:
            if old.stem not in wanted or old.suffix == ".part":
                old.unlink()
        names = sorted(path.stem for path in folder.glob("*.mp3"))
        (folder / "index.json").write_text(json.dumps(names, separators=(",", ":")), encoding="utf-8")


def report(groups):
    for name, items in groups:
        have = sum(path_of(lang, line).exists() for lang, line in items)
        waiting = sum(len(plain(line, lang)) for lang, line in items if not path_of(lang, line).exists())
        print(f"{name:15} {have:4} of {len(items):4} recorded, {waiting:6} characters to go")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="count the lines and stop")
    parser.add_argument("--key-file", type=Path, help="read the API key from this file instead")
    parser.add_argument("--model", default="eleven_v4_turbo")
    parser.add_argument("--voice", help="voice id; a default ElevenLabs voice if left out")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--limit", type=int, help="record at most this many lines, to try a voice")
    args = parser.parse_args()
    groups = tiers()
    if args.dry_run:
        report(groups)
        return
    key = args.key_file.read_text(encoding="utf-8") if args.key_file else os.environ.get("ELEVENLABS_API_KEY", "")
    if not key.strip():
        sys.exit("Set ELEVENLABS_API_KEY or pass --key-file.")
    api = ElevenLabs(key.strip())
    left, plan = api.left()
    voice, name = (args.voice, args.voice) if args.voice else api.voice()
    print(f"plan: {plan}, characters left: {left}, voice: {name}, model: {args.model}", flush=True)
    todo = [item for _, items in groups for item in items if not path_of(*item).exists()]
    try:
        made, sent, stopped, failures = record(api, todo[:args.limit], voice, args.model, args.workers)
    finally:
        write_lists(groups)
    print(f"recorded {made} lines ({sent} characters); characters left now: {api.left()[0]}")
    for failure in failures[:3]:
        print("refused:", failure)
    if stopped:
        print("stopped early: run it again when the account has more characters.")
    report(groups)


if __name__ == "__main__":
    main()
