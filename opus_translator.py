"""Traduction anglais-français avec OPUS-MT (Helsinki-NLP, licence CC-BY 4.0).

Exécutée pendant la collecte, sur processeur, sans service payant ni clé.
Le modèle travaille phrase par phrase : les résumés sont découpés puis réassemblés.
"""

import os
import re

MODEL_NAME = "Helsinki-NLP/opus-mt-tc-big-en-fr"
MODEL_DIR = os.path.expanduser(os.environ.get("NEXUS_OPUS_DIR", "~/.cache/nexus-opus"))

_ABBREVIATIONS = r"(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bSt\.)(?<!\bU\.S\.)(?<!\bU\.K\.)(?<!\bU\.N\.)(?<!\bvs\.)(?<!\bNo\.)"
_SENTENCE_END = re.compile(_ABBREVIATIONS + r"(?<=[.!?…])[\"”’']?\s+(?=[\"“‘']?[A-Z0-9])")


def split_sentences(text):
    """Découpe sans perdre de caractères autres que les espaces de séparation."""
    parts, start = [], 0
    for match in _SENTENCE_END.finditer(text):
        end = match.start() + len(match.group().rstrip())
        parts.append(text[start:end])
        start = match.end()
    parts.append(text[start:])
    return [part.strip() for part in parts if part.strip()]


class OpusTranslator:
    def __init__(self, engine, tokenizer):
        self.engine = engine
        self.tokenizer = tokenizer

    def translate(self, text):
        sentences = split_sentences(text)
        if not sentences:
            return text
        batch = [
            self.tokenizer.convert_ids_to_tokens(self.tokenizer.encode(sentence, truncation=True, max_length=400))
            for sentence in sentences
        ]
        results = self.engine.translate_batch(batch, beam_size=4, max_decoding_length=400, no_repeat_ngram_size=5)
        return " ".join(
            self.tokenizer.decode(
                self.tokenizer.convert_tokens_to_ids(result.hypotheses[0]), skip_special_tokens=True
            )
            for result in results
        )


def load_opus():
    """Retourne le traducteur, ou None si le modèle n'est pas disponible."""
    if not os.path.isfile(os.path.join(MODEL_DIR, "model.bin")):
        return None
    try:
        import ctranslate2
        from transformers import MarianTokenizer

        engine = ctranslate2.Translator(MODEL_DIR, device="cpu", compute_type="int8")
        return OpusTranslator(engine, MarianTokenizer.from_pretrained(MODEL_DIR))
    except Exception as error:  # le repli sur Argos reste possible
        print(f"ATTENTION TRADUCTION OPUS-MT : {error}")
        return None
