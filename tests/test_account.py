"""The sign-in that keeps answers on the device (frontend/js/account.js), run with Node."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNT = ROOT / "frontend" / "js" / "account.js"

# A page's storage and address bar, kept in memory, and Google tokens like the ones it sends back.
SETUP = """
const box = () => { const kept = new Map(); return { getItem: k => kept.get(k) ?? null,
  setItem: (k, v) => kept.set(k, String(v)), removeItem: k => kept.delete(k) }; };
global.localStorage = box();
global.sessionStorage = box();
global.location = { href: 'https://site.example/index.html?lang=te#x', pathname: '/', search: '', hash: '',
  assign(url) { this.went = url; } };
global.history = { replaceState(state, title, url) { this.url = url; location.hash = ''; } };
global.window = { crypto: globalThis.crypto };
require(process.argv[1]);
const account = window.SS.account;
window.SS.GOOGLE_CLIENT_ID = 'our-client';
const part = o => Buffer.from(JSON.stringify(o)).toString('base64url');
const token = claims => `${part({ alg: 'RS256' })}.${part({ iss: 'https://accounts.google.com',
  aud: 'our-client', sub: '1234567890', given_name: 'రాము', email: 'ramu@example.com', nonce: 'n1',
  exp: Math.floor(Date.now() / 1000) + 600, ...claims })}.signature`;
const details = { profile: { occupation: 'farmer', state: 'TS', age: 35 }, skipped: [], ready: ['bank'], lang: 'te' };
const failed = promise => promise.then(() => 'no error', error => error.message);
const out = {};
(async () => {
"""
END = """
  out.stored = localStorage.getItem('schemesathi-accounts');
  process.stdout.write(JSON.stringify(out));
})();
"""


@unittest.skipUnless(shutil.which("node"), "Node runs the page's script")
class SignIn(unittest.TestCase):
    def run_script(self, body):
        done = subprocess.run(["node", "-e", SETUP + body + END, str(ACCOUNT)],
                              capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_a_pin_account_keeps_the_answers_and_only_its_pin_opens_them(self):
        out = self.run_script("""
          await account.create('Ramu', '4821', details);
          out.signedIn = account.current().name;
          account.signOut();
          out.afterSignOut = account.current();
          const [{ id }] = account.list();
          out.wrong = await failed(account.signIn(id, '0000'));
          out.saved = await account.signIn(id, '4821');
          out.taken = await failed(account.create('ramu', '1111', details));
          await account.save({ ...details, profile: { occupation: 'vendor' } });
          account.signOut();
          out.changed = (await account.signIn(id, '4821')).profile;
          account.remove(id);
          out.left = account.list();
        """)
        self.assertEqual(out["signedIn"], "Ramu")
        self.assertIsNone(out["afterSignOut"])
        self.assertEqual((out["wrong"], out["taken"]), ("wrong_pin", "name_taken"))
        self.assertEqual(out["saved"]["profile"], {"occupation": "farmer", "state": "TS", "age": 35})
        self.assertEqual(out["changed"], {"occupation": "vendor"})
        self.assertEqual(out["left"], [])

    def test_nothing_is_stored_in_the_clear(self):
        out = self.run_script("""
          await account.create('Ramu', '4821', details);
          await account.signInWithGoogle(token({}), 'n1', details);
        """)
        for words in ("farmer", "4821", "1234567890", "ramu@example.com"):
            with self.subTest(words=words):
                self.assertNotIn(words, out["stored"])

    def test_google_finds_the_same_answers_again_and_refuses_other_tokens(self):
        out = self.run_script("""
          out.first = await account.signInWithGoogle(token({}), 'n1', details);
          account.signOut();
          out.again = await account.signInWithGoogle(token({}), 'n1', { profile: {} });
          out.refused = [
            await failed(account.signInWithGoogle(token({ aud: 'someone-else' }), 'n1', details)),
            await failed(account.signInWithGoogle(token({ exp: 1 }), 'n1', details)),
            await failed(account.signInWithGoogle(token({ iss: 'https://evil.example' }), 'n1', details)),
            await failed(account.signInWithGoogle(token({ nonce: 'other' }), 'n1', details))];
        """)
        self.assertEqual((out["first"]["name"], out["first"]["saved"]), ("రాము", None))
        self.assertEqual(out["again"]["saved"]["profile"]["occupation"], "farmer")
        self.assertEqual(out["refused"], ["google"] * 4)

    def test_google_sign_in_leaves_for_google_and_reads_only_the_answer_it_asked_for(self):
        out = self.run_script("""
          account.goToGoogle('te', details);
          const asked = new URL(location.went);
          out.page = asked.origin + asked.pathname;
          out.asked = Object.fromEntries(asked.searchParams);
          location.hash = '#state=made-up&id_token=' + token({});
          out.forged = account.googleReturn();
          account.goToGoogle('te', details);
          const second = new URL(location.went).searchParams;
          const answer = '#state=' + second.get('state') + '&id_token=' + token({ nonce: second.get('nonce') });
          location.hash = answer;
          const back = account.googleReturn();
          out.addressAfter = history.url;
          out.answers = back.answers;
          out.name = (await account.signInWithGoogle(back.credential, back.nonce, back.answers)).name;
          location.hash = answer;
          out.again = account.googleReturn();
          account.goToGoogle('te', details);
          location.hash = '#error=access_denied&state=' + new URL(location.went).searchParams.get('state');
          out.turnedBack = account.googleReturn().credential;
          location.hash = '#signin';
          out.otherHash = account.googleReturn();
        """)
        self.assertEqual(out["page"], "https://accounts.google.com/o/oauth2/v2/auth")
        asked = out["asked"]
        self.assertEqual({k: asked[k] for k in ("client_id", "redirect_uri", "response_type", "scope", "prompt", "hl")}, {
            "client_id": "our-client", "redirect_uri": "https://site.example/", "response_type": "id_token",
            "scope": "openid profile", "prompt": "select_account", "hl": "te"})
        self.assertNotEqual(asked["state"], asked["nonce"])
        self.assertNotIn("farmer", json.dumps(asked))  # the answers are not sent to Google
        self.assertIsNone(out["forged"])
        self.assertEqual(out["addressAfter"], "/")
        self.assertEqual(out["answers"]["profile"]["occupation"], "farmer")
        self.assertEqual(out["name"], "రాము")
        self.assertIsNone(out["again"])
        self.assertIsNone(out["turnedBack"])
        self.assertIsNone(out["otherHash"])

    def test_saving_after_delete_does_not_bring_the_record_back(self):
        out = self.run_script("""
          await account.create('Ramu', '4821', details);
          const { id } = account.current();
          const saving = account.save(details);
          account.remove(id);
          await saving;
          out.left = account.list();
        """)
        self.assertEqual(out["left"], [])


if __name__ == "__main__":
    unittest.main()
