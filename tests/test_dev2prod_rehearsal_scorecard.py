"""Comprehensive test suite for Dev2Prod Rehearsal Audit Scorecard deliverables."""

import os
import re
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORECARD_PATH = os.path.join(PROJECT_ROOT, "docs", "dev2prod_rehearsal_audit_scorecard.md")


class TestDev2ProdRehearsalScorecard(unittest.TestCase):
    """Verifies technical accuracy, style compliance, and asset requirements."""

    def setUp(self):
        self.assertTrue(os.path.exists(SCORECARD_PATH), f"Scorecard not found at {SCORECARD_PATH}")
        with open(SCORECARD_PATH, "r", encoding="utf-8") as f:
            self.content = f.read()

    def test_scorecard_file_exists_and_non_empty(self):
        self.assertGreater(len(self.content), 500, "Scorecard document is too short")

    def test_metadata_and_commit_sha(self):
        """R3: Document commit SHA efb80b4, project, and region."""
        self.assertIn("efb80b4", self.content)
        self.assertIn("riccardo-blog-test-v1", self.content)
        self.assertIn("us-central1", self.content)

    def test_five_governance_tracks(self):
        """R3: Five-track governance health overview."""
        self.assertIn("Track 1: Binary authorization and AppHub governance", self.content)
        self.assertIn("Track 2: Agent gateway egress and unified access policy", self.content)
        self.assertIn("Track 3: Cloud workstations developer inception", self.content)
        self.assertIn("Track 4: AutoCloud autonomous rollout review", self.content)
        self.assertIn("Track 5: Emergency breakglass alerting", self.content)

    def test_empirical_telemetry_metrics(self):
        """R3: SLA compliance and empirical metrics."""
        self.assertIn("0.02%", self.content)
        self.assertIn("118.5ms", self.content)
        self.assertIn("0.94", self.content)
        self.assertIn("1.5%", self.content)
        self.assertIn("100.0%", self.content)
        self.assertIn("≤ 0.10%", self.content)
        self.assertIn("≤ 250.0ms", self.content)
        self.assertIn("≥ 0.80", self.content)
        self.assertNotIn(r"$\le", self.content)
        self.assertNotIn(r"\text{ms}", self.content)
        self.assertIn("8/8", self.content)
        self.assertIn("9/9", self.content)
        self.assertIn("3/3", self.content)
        self.assertIn("5/5", self.content)
        self.assertIn("12/12", self.content)
        self.assertIn("24/24", self.content)
        self.assertIn("580/580", self.content)

    def test_operational_recommendations(self):
        """R3: Recommendations for Nokia EBC demo and Cloud Deploy release cut."""
        self.assertIn("Nokia EBC demonstration recommendations", self.content)
        self.assertIn("Cloud Deploy production release cut recommendations", self.content)
        self.assertIn("provision_demo_workstation.sh", self.content)
        self.assertIn("teardown_demo_workstation.sh", self.content)

    def test_style_prohibited_terms(self):
        """Official Google Writing Style prohibited terms."""
        prohibited = [
            (r"\bnative\b", "built-in"),
            (r"\bmaster\b", "primary"),
            (r"\bslave\b", "secondary"),
            (r"\bwhitelist\b", "allowlist"),
            (r"\bblacklist\b", "blocklist"),
            (r"\bwalkthroughs?\b", "guide/overview"),
            (r"every step of the way", "all along the way"),
            (r"first[- ]class citizen", "top-level"),
            (r"drink the kool[- ]aid", "fully commit"),
            (r"tipping point", "critical threshold"),
            (r"no can do", "cannot do this"),
            (r"grandfathered", "legacy"),
            (r"\[here\]", "meaningful link text"),
            (r"\bin the hands of\b", "empowerment phrasing"),
            (r"\bneed a hand\b", "need help/support"),
            (r"\bknow where you stand\b", "check your status"),
            (r"\bwalk the walk\b", "delivers/proves"),
            (r"\bget up and running\b", "get started/onboard"),
            (r"\bpure white\b", "plain white"),
            (r"\bwhite lie\b", "minor inaccuracy"),
            (r"\bblack magic\b", "complex logic"),
            (r"\bblack sheep\b", "outlier"),
            (r"\blong time no see\b", "welcome back"),
        ]
        for pattern, replacement in prohibited:
            matches = list(re.finditer(pattern, self.content, re.IGNORECASE))
            self.assertEqual(
                len(matches),
                0,
                f"Prohibited term '{pattern}' found ({len(matches)} occurrences). Use '{replacement}'.",
            )

    def test_style_sentence_length_under_twenty_words(self):
        """Smart Brevity sentence length limit (<20 words)."""
        lines = self.content.split("\n")
        prose_sentences = []
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or line.startswith("|") or line.startswith(">") or line.startswith("![") or line.startswith("```") or re.match(r"^---+$", line):
                continue
            clean_line = re.sub(r"^(?:-|\d+\.)\s+", "", line)
            clean_line = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean_line)
            clean_line = re.sub(r"`([^`]+)`", r"\1", clean_line)
            for s in re.split(r"(?<=[.!?])\s+", clean_line):
                if s.strip():
                    prose_sentences.append(s.strip())

        for sentence in prose_sentences:
            word_count = len(sentence.split())
            self.assertLess(
                word_count,
                20,
                f"Sentence exceeds 19 words ({word_count} words): '{sentence}'",
            )

    def test_style_heading_sentence_case(self):
        """Sentence-style capitalization and brevity for all headings."""
        headings = [l.strip() for l in self.content.split("\n") if l.strip().startswith("#")]
        allowed_proper = {
            "Google", "Cloud", "Conductor", "v3", "Python", "Vertex", "AI",
            "Agent", "Engine", "API", "Gateway", "Model", "Armor", "DLP", "SDK",
            "Go", "HTTP", "HTTP/2", "PyPI", "SLSA", "SBOM", "Cloudpickle", "Nokia",
            "EBC", "AutoCloud", "SPIFFE", "UAP", "CMEK", "VPC", "3GPP", "Dev2Prod",
            "AppHub", "Pub/Sub", "SSD", "SRE", "CEL", "IAP", "IAM", "SLA", "Deploy",
        }
        for heading in headings:
            clean = re.sub(r"^#+\s*", "", heading)
            words = clean.split()
            self.assertLess(len(words), 15, f"Heading exceeds 14 words: '{heading}'")
            is_sub = False
            for i, w in enumerate(words):
                bare = re.sub(r"^[^\w]+|[^\w]+$", "", w)
                if not bare:
                    continue
                if i == 0 or is_sub:
                    is_sub = w.endswith(":")
                    continue
                if w.endswith(":"):
                    is_sub = True
                else:
                    is_sub = False
                if bare[0].isupper() and bare not in allowed_proper:
                    self.fail(
                        f"Heading word '{bare}' in '{heading}' violates sentence-style capitalization."
                    )

    def test_style_table_cells_and_oxford_commas(self):
        """Table cell brevity (<20 words) and serial (Oxford) comma enforcement."""
        table_lines = [l.strip() for l in self.content.split("\n") if l.strip().startswith("|")]
        for line in table_lines:
            if "---" in line:
                continue
            cells = [c.strip() for c in line.split("|")[1:-1]]
            for cell in cells:
                clean_cell = re.sub(r"\*\*([^*]+)\*\*", r"\1", cell)
                word_count = len(clean_cell.split())
                self.assertLess(
                    word_count,
                    20,
                    f"Table cell exceeds 19 words ({word_count} words): '{cell}'",
                )

        conjunction_patterns = [
            r"([A-Za-z0-9_]+),\s+([A-Za-z0-9_]+)\s+and\s+([A-Za-z0-9_]+)",
            r"([A-Za-z0-9_]+),\s+([A-Za-z0-9_]+)\s+or\s+([A-Za-z0-9_]+)",
        ]
        for pattern in conjunction_patterns:
            matches = list(re.finditer(pattern, self.content))
            self.assertEqual(
                len(matches),
                0,
                f"Missing Oxford comma in: {[m.group(0) for m in matches]}. Required format: 'A, B, and C'.",
            )

    def test_style_dashes_in_prose(self):
        """Only en dashes with spaces allowed in prose; no em dashes or double hyphens."""
        lines = [l for l in self.content.split("\n") if not l.strip().startswith("|") and not re.match(r"^---+$", l.strip())]
        cleaned_lines = [re.sub(r"`[^`]+`", "", l) for l in lines]
        prose_text = "\n".join(cleaned_lines)
        em_dashes = list(re.finditer(r"—|--", prose_text))
        self.assertEqual(
            len(em_dashes),
            0,
            f"Prose contains em-dashes or double-hyphens: {em_dashes}. Use en dash with spaces (' – ').",
        )

    def test_style_no_redundant_repeated_phrases(self):
        """Reject redundant repeated 3-word phrases within individual lines."""
        lines = self.content.split("\n")
        for line in lines:
            line = line.strip()
            if not line or line.startswith("|") or line.startswith("#"):
                continue
            words = [re.sub(r"^[^\w]+|[^\w]+$", "", w).lower() for w in line.split()]
            words = [w for w in words if w]
            seen_phrases = set()
            for i in range(len(words) - 2):
                phrase = " ".join(words[i : i + 3])
                if phrase in seen_phrases:
                    self.fail(f"Repeated redundant 3-word phrase '{phrase}' found in line: '{line}'")
                seen_phrases.add(phrase)

    def test_style_required_precise_terms(self):
        """Verify inclusion of required precise technical terms."""
        self.assertIn("Secondary", self.content)
        self.assertIn("blocks", self.content.lower())


if __name__ == "__main__":
    unittest.main()
