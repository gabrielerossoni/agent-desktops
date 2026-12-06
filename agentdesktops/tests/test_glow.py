import unittest

from agentdesktops.glow import render_glow


class GlowTests(unittest.TestCase):
    def test_optimized_pixels_match_the_qualified_glow(self):
        import hashlib
        cases=[((1920,1080,65,(650,50,620,50,9),10),'a211e40f714b6d95253749e402dcb2af07764c086e2679818c52550c4c247e57'),
            ((120,80,16,None,16),'e106af4829eb8d3ca4b819459bba34c58f2ce537f2719ff19945de4bc52bcc47'),
            ((160,120,12,(45,28,70,24,6),9),'d63208889d7b7d44de56b53593ebe9555537ac7a22e9aa6d2adea5873e12f2e2'),
            ((320,240,26,(2,12,100,30,7),8),'79dde733bba696375ddad890458edb81af9d448dba21f75d99b673ce285146c9')]
        for arguments,expected in cases:self.assertEqual(hashlib.sha256(render_glow(*arguments)).hexdigest(),expected)

    def test_edges_fade_to_a_clear_center(self):
        width, height = 120, 80
        data = render_glow(width, height, 16)
        pixel = lambda x, y: data[(y * width + x) * 4:(y * width + x + 1) * 4]
        self.assertEqual(len(data), width * height * 4)
        self.assertGreater(pixel(0, 40)[3], pixel(5, 40)[3])
        self.assertGreater(pixel(5, 40)[3], pixel(12, 40)[3])
        self.assertEqual(pixel(60, 40), b'\0\0\0\0')
        self.assertEqual(pixel(2, 40), pixel(117, 40))
        self.assertEqual(pixel(60, 2), pixel(60, 77))
        self.assertTrue(all(max(data[index:index + 3]) <= data[index + 3]
                            for index in range(0, len(data), 4)), 'Layered-window pixels must be premultiplied')

    def test_banner_glow_is_local_and_offset_below_the_bar(self):
        width, height = 160, 120
        data = render_glow(width, height, 12, banner=(45, 28, 70, 24, 6), blur=9)
        alpha = lambda x, y: data[(y * width + x) * 4 + 3]
        self.assertGreater(alpha(80, 57), alpha(80, 19))
        self.assertGreater(alpha(80, 57), 0)
        self.assertEqual(alpha(30, 85), 0)

    def test_rejects_invalid_dimensions(self):
        for width, height, extent in ((0, 20, 4), (20, -1, 4), (20, 20, 0)):
            with self.assertRaises(ValueError):
                render_glow(width, height, extent)


if __name__ == '__main__':
    unittest.main()
