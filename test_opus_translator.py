import unittest

from opus_translator import OpusTranslator, split_sentences


class SplitTests(unittest.TestCase):
    def test_splits_sentences_and_keeps_abbreviations(self):
        text = "The U.S. Senate met. Dr. Smith spoke! What happens next? Nobody knows."
        self.assertEqual(split_sentences(text), ["The U.S. Senate met.", "Dr. Smith spoke!", "What happens next?", "Nobody knows."])

    def test_keeps_numbers_and_single_sentence(self):
        self.assertEqual(split_sentences("A record of 19.69 seconds"), ["A record of 19.69 seconds"])
        self.assertEqual(split_sentences("   "), [])

    def test_translates_every_sentence(self):
        class Tokens:
            def encode(self, text, **_): return [text]
            def convert_ids_to_tokens(self, ids): return ids
            def convert_tokens_to_ids(self, tokens): return tokens
            def decode(self, ids, **_): return ids[0].upper()

        class Engine:
            def translate_batch(self, batch, **_):
                return [type("R", (), {"hypotheses": [item]})() for item in batch]

        self.assertEqual(OpusTranslator(Engine(), Tokens()).translate("One. Two."), "ONE. TWO.")


if __name__ == "__main__":
    unittest.main()
