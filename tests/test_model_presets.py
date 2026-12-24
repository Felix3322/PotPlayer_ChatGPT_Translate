"""Offline regression tests for installer model presets and token metadata."""
import ast
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
RETIRED = {"gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini"}
LUNA = "gpt-6-luna"
OFFICIAL = "https://api.openai.com/v1/chat/completions"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


class ModelPresetsTest(unittest.TestCase):
    def test_python_presets(self):
        tree = ast.parse(read("releases/build/installer.py"))
        assignment = next(node for node in tree.body if isinstance(node, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "API_PROVIDERS" for t in node.targets))
        providers = ast.literal_eval(assignment.value)
        self.assertFalse(RETIRED & providers.keys())
        self.assertEqual(providers[LUNA]["model"], LUNA)
        self.assertEqual(providers[LUNA]["api_base"], OFFICIAL)
        self.assertTrue(providers["ollama"]["allow_custom_model"])
        self.assertIn("gemini-flash", providers)
        self.assertIn("__CUSTOM__", providers)

    def test_native_and_inno_presets(self):
        cpp = read("releases/build/installer.cpp")
        block = cpp.split("const std::vector<ProviderConfig>& ApiProviders()", 1)[1].split("return providers;", 1)[0]
        pairs = dict(re.findall(r'\{L"([^"]+)",\s*L"([^"]*)"', block))
        ps = read("installer/prepare_installer.ps1")
        providers = re.findall(r"@\{\s*Key\s*=\s*'([^']*)';\s*Model\s*=\s*'([^']*)';([^\n]+)", ps)
        inno = {key: model for key, model, _ in providers}
        for presets in (pairs, inno):
            self.assertFalse(RETIRED & presets.keys())
            self.assertEqual(presets[LUNA], LUNA)
            self.assertTrue({"ollama", "gemini-flash", "__CUSTOM__"} <= presets.keys())
        self.assertRegex(block, r'\{L"ollama"[^\n]*,\s*true\}')
        self.assertTrue(any(key == "__CUSTOM__" and "AllowCustomModel = $true" in rest
                            for key, _, rest in providers))
        self.assertIn(OFFICIAL, block)
        self.assertIn(OFFICIAL, ps)

    def test_limits_are_consistent_and_keep_legacy_custom_models(self):
        source = json.loads(read("installer/model_token_limits.json"))
        bundled = json.loads(read("releases/build/model_token_limits.json"))
        self.assertEqual(source, bundled)
        rules = {(r["type"], r["value"]): r["tokens"] for r in source["rules"]}
        self.assertEqual(rules[("equals", LUNA)], 1050000)
        # Historical IDs may still be used with a third-party compatible API.
        for model in RETIRED:
            self.assertIn(("prefix", model), rules)

    def test_language_examples_and_script_defaults(self):
        strings = json.loads(read("releases/build/language_strings.json"))
        for lang in ("en", "zh"):
            self.assertFalse(any(model in strings[lang]["smallmodel_hint"] for model in RETIRED))
        for path in ("SubtitleTranslate - ChatGPT.as", "SubtitleTranslate - ChatGPT - Without Context.as"):
            script = read(path)
            self.assertIn('GPT_pre_selected_model = "gpt-6-luna"', script)
            self.assertIn("gpt-6-luna|https://api.openai.com/v1/chat/completions", script)


if __name__ == "__main__":
    unittest.main()
