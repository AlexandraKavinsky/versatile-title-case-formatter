"""Independent examples of the documented capitalization conventions."""

import unittest

from test_formatter import m


class SpecificationTests(unittest.TestCase):
    def test_english(self):
        rules = m.DomainRules(frozenset(), frozenset(), {})
        cases = {
            "turn me on again": "Turn Me On Again",
            "stick it in tonight": "Stick It In Tonight",
            "take it off now": "Take It Off Now",
            "log in today": "Log In Today",
            "a walk through the park": "A Walk through the Park",
            "a walk across the park": "A Walk across the Park",
            "i want to leave": "I Want to Leave",
            "come to me": "Come To Me",
            "a trip to london": "A Trip To London",
            "how to train your dragon": "How to Train Your Dragon",
            "batman vs. superman": "Batman vs. Superman",
            "the story of o’neill": "The Story of O’Neill",
            "a song so sweet": "A Song so Sweet",
            "the end: a new day": "The End: A New Day",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(m.title_case_segment(source, "en", rules), expected)

    def test_custom_rules(self):
        rules = m.DomainRules(
            frozenset({"nasa"}),
            frozenset({"via"}),
            {"iphone": "iPhone", "github": "GitHub"},
        )
        self.assertEqual(
            m.title_case_segment("VIA nasa and IPHONE on GITHUB", "en", rules),
            "via NASA and iPhone on GitHub",
        )

    def test_french(self):
        rules = m.DomainRules(frozenset(), frozenset(), {})
        self.assertEqual(
            m.title_case_segment("le voyage de l’amour", "fr", rules),
            "Le Voyage de L’Amour",
        )

    def test_r01_preserve_spacing(self):
        rules = m.DomainRules(frozenset(), frozenset(), {})
        self.assertEqual(m.title_case_segment("a  new day", "en", rules), "A  New Day")

    def test_r03_punctuation(self):
        rules = m.DomainRules(frozenset(), frozenset(), {})
        for source, expected in (
            ("war and, peace", "War and, Peace"),
            ("a walk in; the park", "A Walk in; the Park"),
            ("state-of-the-art design", "State-Of-The-Art Design"),
            ("the end: a new day", "The End: A New Day"),
        ):
            with self.subTest(source=source):
                self.assertEqual(m.title_case_segment(source, "en", rules), expected)

    def test_r05_noun_context(self):
        rules = m.DomainRules(frozenset(), frozenset(), {})
        self.assertEqual(
            m.title_case_segment("a walk in the park", "en", rules),
            "A Walk in the Park",
        )
        self.assertEqual(
            m.title_case_segment("turn me on again", "en", rules), "Turn Me On Again"
        )

    def test_literals_and_ambiguity(self):
        parts = m.parse_pattern("Studio[ ({process})] - [{skip} - ]{process}")
        status, capture, _ = m.detect_unique(
            "Studio (jane doe) - REF-001 - a new day", parts
        )
        self.assertEqual(status, "match")
        rules = m.DomainRules(frozenset(), frozenset(), {})
        self.assertEqual(
            m.render_parts(parts, m.rebuild_from_capture(capture, rules)),
            "Studio (Jane Doe) - REF-001 - A New Day",
        )
        self.assertEqual(m.detect_unique("studio - a new day", parts)[0], "no_match")
        self.assertEqual(
            m.detect_unique(
                "studio - collection - a new day", m.parse_pattern("{skip} - {process}")
            )[0],
            "ambiguous",
        )

    def test_literal_only_optional_reconstruction(self):
        parts = m.parse_pattern("[REF - ]{process}")
        rules = m.DomainRules(frozenset(), frozenset(), {})
        # A literal-only optional can compete with a full-stem capture.
        self.assertEqual(m.match_pattern("REF - a new day", parts)[0], "ambiguous")
        parts = m.parse_pattern("{skip}[ FINAL] - {process}")
        status, capture, variant = m.match_pattern("ref FINAL - a new day", parts)
        self.assertEqual(status, "match")
        self.assertEqual(
            m.render_parts(variant, m.rebuild_from_capture(capture, rules)),
            "ref FINAL - A New Day",
        )
