import unittest
import xml.etree.ElementTree as ET

from update_news import find_feed_media, larger_image


class ImageTests(unittest.TestCase):
    def test_keeps_the_largest_size_offered_by_the_feed(self):
        item = ET.fromstring(
            '<item xmlns:media="http://search.yahoo.com/mrss/">'
            '<media:content width="140" url="https://example.com/s.jpg"/>'
            '<media:content width="700" url="https://example.com/l.jpg"/></item>'
        )
        self.assertEqual(find_feed_media(item, [])[0], "https://example.com/l.jpg")

    def test_bbc_thumbnail_is_upgraded_only_when_it_exists(self):
        url = "https://ichef.bbci.co.uk/ace/standard/240/cpsprodpb/a.jpg"
        self.assertIn("/800/", larger_image(url, exists=lambda _: True))
        self.assertEqual(larger_image(url, exists=lambda _: False), url)
        self.assertEqual(larger_image("https://example.com/a.jpg", exists=lambda _: True), "https://example.com/a.jpg")


if __name__ == "__main__":
    unittest.main()
