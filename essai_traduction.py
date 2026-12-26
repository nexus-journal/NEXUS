"""Essai ponctuel : compare l'ancienne et la nouvelle traduction sur les titres actuels."""

import json
import time

from opus_translator import load_opus

articles = [a for a in json.load(open("news.json", encoding="utf-8"))["articles"] if a.get("originalTitle") and a["originalTitle"] != a["title"]]
translator = load_opus()
assert translator, "modèle indisponible"
start = time.time()
lines = []
for article in articles[:40]:
    lines += [f"EN    {article['originalTitle']}", f"AVANT {article['title']}", f"APRES {translator.translate(article['originalTitle'])}", ""]
for article in articles[:8]:
    text = article.get("originalDescription", "")[:450]
    lines += [f"EN    {text}", f"AVANT {article.get('description', '')}", f"APRES {translator.translate(text)}", ""]
lines.append(f"{len(articles)} articles anglais ; essai en {time.time() - start:.1f} s")
open("essai_traduction.txt", "w", encoding="utf-8").write("\n".join(lines))
