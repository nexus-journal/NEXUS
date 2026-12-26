#!/usr/bin/env python3
"""Validate the static NEXUS V5.9 app before publication."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import json
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
HTML_PATH = ROOT / "index.html"
MANIFEST_PATH = ROOT / "manifest.json"
SW_PATH = ROOT / "sw.js"
REQUIRED_IDS = {
    "page-home", "page-dossiers", "page-news", "page-library", "page-studio",
    "collectionLabel", "verificationLabel", "newsStories", "briefingPlay",
    "coverageGroups", "memoryEvents", "caughtUp", "reminderTime", "paletteChoices", "accentColor", "voiceSelect", "wipeData", "paletteChoices", "accentColor", "sourceStatus", "mediaCatalog",
    "libraryStories", "readerBackdrop", "readerMedia", "audioDock",
    "fontSizeRange", "topicPreferences", "sourcePreferences",
}


class AuditParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.scripts: list[str] = []
        self._in_script = False
        self._script_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if values.get("id"):
            self.ids.append(values["id"] or "")
        if tag.lower() == "script":
            self._in_script = True
            self._script_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self._script_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "script" and self._in_script:
            self.scripts.append("".join(self._script_parts))
            self._in_script = False
            self._script_parts = []


def main() -> int:
    if not HTML_PATH.is_file() or HTML_PATH.stat().st_size < 10000:
        raise SystemExit("index.html absent ou anormalement petit.")
    source = HTML_PATH.read_text(encoding="utf-8")
    parser = AuditParser()
    parser.feed(source)
    parser.close()

    # Le code vit dans des fichiers à part : ils sont vérifiés comme le script principal.
    for name in ("decouverte.js", "app.js"):
        if f'src="./{name}"' not in source or not (ROOT / name).is_file():
            raise SystemExit(f"Script absent : {name}.")
        parser.scripts.append((ROOT / name).read_text(encoding="utf-8"))
    if 'href="./styles.css"' not in source or not (ROOT / "styles.css").is_file():
        raise SystemExit("Feuille de style absente.")

    duplicates = sorted({item for item in parser.ids if parser.ids.count(item) > 1})
    missing = sorted(REQUIRED_IDS - set(parser.ids))
    if duplicates:
        raise SystemExit("Identifiants HTML dupliques : " + ", ".join(duplicates))
    if missing:
        raise SystemExit("Identifiants HTML absents : " + ", ".join(missing))
    if not parser.scripts or not any("function refreshNews" in script for script in parser.scripts):
        raise SystemExit("Script principal NEXUS introuvable.")

    try:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise SystemExit(f"manifest.json invalide : {error}") from error
    if manifest.get("name") != "NEXUS Intelligence" or manifest.get("theme_color") != "#0b0d0e":
        raise SystemExit("Manifest NEXUS incoherent avec le theme Noir architectural.")

    sw = SW_PATH.read_text(encoding="utf-8")
    for key in ("nexus-v8", "app.js", "styles.css", "decouverte.js", "news.json", "events.json", "event_history.json"):
        if key not in sw:
            raise SystemExit(f"Service worker incomplet : {key} absent.")

    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js indisponible : impossible de verifier la syntaxe JavaScript.")
    with tempfile.TemporaryDirectory() as temp_dir:
        for index, script in enumerate(parser.scripts):
            if not script.strip():
                continue
            script_path = Path(temp_dir) / f"inline-{index}.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run([node, "--check", str(script_path)], capture_output=True, text=True)
            if result.returncode:
                raise SystemExit("Syntaxe JavaScript invalide :\n" + result.stderr)

    print(
        f"NEXUS V5.9 OK : {len(parser.ids)} identifiants uniques, "
        f"{len(parser.scripts)} script(s) verifie(s), manifest et service worker coherents."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
