"""A check that gives no answer is counted, and the report claims no more than was checked.

A stand-in takes the model's place: no key, no network, no paid call.

    python3 -m unittest discover -s tests
"""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import run  # noqa: E402
from trustfleet import pipeline, verifiers  # noqa: E402

SLOGAN = "claim shipped unverified"  # the words old and new report share


class StandIn:
    """Answers like the model: the claims, then one verdict per check.

    `dead` lists the lenses whose check raises; `reply` is what every other check says.
    """

    def __init__(self, claims=("A is 1.", "B is 2."), dead=(), reply=None):
        self.claims, self.dead = claims, dead
        self.reply = reply if reply is not None else {"verdict": "supported", "evidence": "it is so", "confidence": 1}

    def label(self):
        return "stand-in"

    def json(self, system, user, max_tokens=3000):
        if system.startswith("You extract"):
            return {"claims": list(self.claims)}
        if any(lens in user for lens in self.dead):
            raise RuntimeError("the stand-in gave no answer")
        return self.reply


def cli(llm, *args, err=None):
    out = io.StringIO()
    with mock.patch.object(pipeline, "LLM", lambda: llm), mock.patch.object(sys, "argv", ["run.py", "--demo", *args]):
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err or io.StringIO()):
            code = run.main()
    return code, out.getvalue()


def both(llm, *args):
    """The report and the --json result of the same stand-in."""
    code, report = cli(llm, *args)
    json_code, text = cli(llm, "--json", *args)
    assert (code, json_code) == (0, 0), (code, json_code, report, text)
    return report, json.loads(text)


class ChecksThatGaveNoAnswer(unittest.TestCase):
    def test_all_answer(self):
        report, result = both(StandIn())
        self.assertIn("no extracted claim shipped unverified", report)
        self.assertIn("6 checks, 0 gave no answer.", report)
        self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 0})

    def test_every_check_fails(self):
        report, result = both(StandIn(dead=verifiers.LENSES))
        self.assertNotIn(SLOGAN, report)
        self.assertIn("6 checks, 6 gave no answer", report)
        self.assertIn("no claim was verified", report)
        self.assertIn("no answer 3", report)
        self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 6})
        for claim in result["claims"]:
            self.assertEqual((claim["label"], claim["tally"]["uncertain"], claim["tally"]["no_answer"]), ("yellow", 0, 3))

    def test_one_of_three_fails(self):
        report, result = both(StandIn(dead=(verifiers.LENSES[1],)))
        self.assertNotIn(SLOGAN, report)
        self.assertIn("6 checks, 2 gave no answer", report)
        self.assertIn("not every claim was fully checked", report)
        self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 2})

    def test_no_claim_found(self):
        report, result = both(StandIn(claims=()))
        self.assertNotIn(SLOGAN, report)
        self.assertIn("no claim was found", report)
        self.assertEqual(result.get("checks"), {"sent": 0, "no_answer": 0})

    def test_no_verifier_asked_for(self):
        report, _ = both(StandIn(), "--verifiers", "0")
        self.assertNotIn(SLOGAN, report)
        self.assertIn("no verifier ran", report)

    def test_answers_that_decide_nothing(self):
        report, result = both(StandIn(reply={"verdict": "uncertain", "evidence": "", "confidence": 0}))
        self.assertNotIn(SLOGAN, report)
        self.assertIn("6 checks, 0 gave no answer: no verifier could decide 2 of the claims.", report)
        self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 0})

    def test_a_confidence_that_is_no_number_keeps_the_verdict(self):
        report, result = both(StandIn(reply={"verdict": "supported", "evidence": "it is so", "confidence": "high"}))
        self.assertIn(SLOGAN, report)
        self.assertEqual(result["counts"], {"green": 2, "yellow": 0, "red": 0})
        self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 0})

    def test_a_reply_without_a_verdict_is_no_answer(self):
        for reply in ({"note": "hm"}, {"verdict": "maybe"}, ["supported"]):
            with self.subTest(reply=reply):
                report, result = both(StandIn(reply=reply))
                self.assertNotIn(SLOGAN, report)
                self.assertEqual(result.get("checks"), {"sent": 6, "no_answer": 6})


class Refutations(unittest.TestCase):
    def test_without_evidence_it_counts_as_uncertain(self):
        for evidence in ("", "   ", None):
            with self.subTest(evidence=evidence):
                reply = {"verdict": "refuted", "evidence": evidence, "confidence": 1}
                vote = verifiers.verify_claim("A is 1.", [], StandIn(reply=reply))
                self.assertEqual((vote["label"], vote["tally"]["refuted"], vote["tally"]["uncertain"]), ("yellow", 0, 3))

    def test_with_evidence_it_still_counts(self):
        reply = {"verdict": "refuted", "evidence": "A is 2", "confidence": 1}
        vote = verifiers.verify_claim("A is 1.", [], StandIn(reply=reply))
        self.assertEqual((vote["label"], vote["tally"]["refuted"]), ("red", 3))


class TheDemoIsPaidForOnce(unittest.TestCase):
    def test_saved_copy_of_one_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / "report.txt"
            code, shown = cli(StandIn(), "--save", str(saved))
            self.assertEqual(code, 0)
            self.assertEqual(saved.read_text(encoding="utf-8"), shown)

    def test_a_copy_that_cannot_be_saved_is_said(self):
        with tempfile.TemporaryDirectory() as tmp:
            for target in (str(Path(tmp) / "no-such-folder" / "report.txt"), ""):
                with self.subTest(target=target):
                    err = io.StringIO()
                    code, shown = cli(StandIn(), "--save", target, err=err)
                    self.assertEqual(code, 1)
                    self.assertIn("6 checks, 0 gave no answer.", shown)
                    self.assertIn("the report was not saved", err.getvalue())

    def test_demo_script_runs_the_pipeline_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "demo").mkdir()
            shutil.copy(ROOT / "demo" / "run_demo.sh", Path(tmp) / "demo")
            stand_in = Path(tmp) / "python"
            stand_in.write_text('#!/bin/sh\necho "$@" >> "$CALLS"\n', encoding="utf-8")
            stand_in.chmod(0o755)
            calls = Path(tmp) / "calls.txt"
            env = {"PATH": os.defpath, "PYTHON": str(stand_in), "CALLS": str(calls)}
            subprocess.run(["bash", str(Path(tmp) / "demo" / "run_demo.sh")], env=env, check=True, capture_output=True)
            self.assertEqual(calls.read_text(encoding="utf-8").splitlines(), ["run.py --demo --save demo/last_run.txt"])


if __name__ == "__main__":
    unittest.main()
