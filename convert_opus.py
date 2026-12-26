"""Télécharge le modèle OPUS-MT et le convertit au format CTranslate2 (une seule fois, puis mis en cache)."""

import os

from ctranslate2.converters import TransformersConverter
from transformers import MarianTokenizer

from opus_translator import MODEL_DIR, MODEL_NAME

if os.path.isfile(os.path.join(MODEL_DIR, "model.bin")):
    print("Modèle OPUS-MT déjà présent.")
else:
    TransformersConverter(MODEL_NAME).convert(MODEL_DIR, quantization="int8", force=True)
    MarianTokenizer.from_pretrained(MODEL_NAME).save_pretrained(MODEL_DIR)
    print("Modèle OPUS-MT converti.")
