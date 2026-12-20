"""Every translation file has exactly the keys and placeholders of strings.json."""

import json
import pathlib
import re
import unittest

BASE = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "kurir"
LANGS = ("en", "de", "th", "id", "ms", "vi", "zh-Hans")


def flatten(node, prefix=""):
    if isinstance(node, dict):
        out = {}
        for key, value in node.items():
            out.update(flatten(value, f"{prefix}{key}."))
        return out
    return {prefix.rstrip("."): node}


def placeholders(text):
    return set(re.findall(r"\{(\w+)\}", text)) if isinstance(text, str) else set()


class TranslationTest(unittest.TestCase):
    def test_all_languages_match_strings_json(self):
        ref = flatten(json.loads((BASE / "strings.json").read_text(encoding="utf-8")))
        for lang in LANGS:
            with self.subTest(lang=lang):
                data = flatten(json.loads((BASE / "translations" / f"{lang}.json").read_text(encoding="utf-8")))
                self.assertEqual(set(data) - set(ref), set(), "keys not in strings.json")
                self.assertEqual(set(ref) - set(data), set(), "keys missing")
                for key, text in ref.items():
                    self.assertEqual(placeholders(data[key]), placeholders(text), key)


if __name__ == "__main__":
    unittest.main()
