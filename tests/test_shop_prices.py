"""Holy Mountain flask prices share the same progression as the shop."""
import unittest

from harness import load_mod


class ShopPrices(unittest.TestCase):
    def test_plain_ink_is_always_cheaper_than_dyed_at_the_same_tier(self):
        g = load_mod().globals()
        tiers = [g.sheet_tier_at(0, y) for y in (0, 1536, 3072, 6300, 6656, 8704, 10752, 20000)]
        self.assertEqual([1, 2, 3, 4, 5, 6, 7, 7], tiers)
        plain = [g.sheet_ink_price("ink", t) for t in tiers]
        self.assertEqual(sorted(plain), plain)
        for key in ("azure", "oil", "swift", "gold"):
            dyed = [g.sheet_ink_price(key, t) for t in tiers]
            self.assertEqual(sorted(dyed), dyed)
            for price, upgrade in zip(plain, dyed):
                self.assertLess(price, upgrade)
                self.assertLess(price // 20, upgrade // 20)  # half price rounded down to tens
