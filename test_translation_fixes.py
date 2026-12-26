import unittest

from update_news import fix_translation


class TranslationFixTests(unittest.TestCase):
    def test_pounds_are_not_euros(self):
        self.assertEqual(fix_translation("UK falls £170m short", "Il manque 170 millions d’euros"), "Il manque 170 millions de livres")

    def test_real_euros_are_kept(self):
        self.assertEqual(fix_translation("€5 and £3", "5 euros"), "5 euros")

    def test_el_nino_and_crushes(self):
        self.assertEqual(fix_translation("El Nino", "El Nio"), "El Niño")
        self.assertEqual(fix_translation("40 killed in crushes", "40 tués dans des écrasements"), "40 tués dans des bousculades")
        self.assertEqual(fix_translation("Crush kills 21", "Le crush tue 21 personnes"), "La bousculade tue 21 personnes")


if __name__ == "__main__":
    unittest.main()
