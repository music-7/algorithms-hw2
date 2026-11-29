import unittest

from src.linear_probing import LinearProbingTable, TableFullError


GOOGLE = "https://google.com"
YONSEI = "https://yonsei.ac.kr"
NAVER = "https://naver.com"
GITHUB = "https://github.com"


class LinearProbingTableTests(unittest.TestCase):
    def test_empty_lookup_update_and_length(self):
        table = LinearProbingTable()

        self.assertEqual(len(table), 0)
        self.assertNotIn("missing", table)
        with self.assertRaises(KeyError):
            table.get("missing")

        table.put("key", "first")
        table.put("key", "updated")

        self.assertEqual(table.get("key"), "updated")
        self.assertIn("key", table)
        self.assertEqual(len(table), 1)

    def test_empty_unicode_and_falsy_values_are_supported(self):
        table = LinearProbingTable()
        table.put("", 0)
        table.put("한글 키", "")

        self.assertEqual(table.get(""), 0)
        self.assertEqual(table.get("한글 키"), "")
        self.assertEqual(len(table), 2)

    def test_collisions_are_stored_and_updated_separately(self):
        table = LinearProbingTable(capacity=8, max_load=None)
        table.put(GOOGLE, "google")
        table.put(YONSEI, "yonsei")
        table.put(YONSEI, "yonsei-updated")

        self.assertEqual(table.get(GOOGLE), "google")
        self.assertEqual(table.get(YONSEI), "yonsei-updated")
        self.assertEqual(table.collision_count, 1)
        self.assertEqual(len(table), 2)

    def test_resize_preserves_all_entries(self):
        table = LinearProbingTable(capacity=4, max_load=0.75)
        items = [(f"key-{index}", index) for index in range(12)]

        for key, value in items:
            table.put(key, value)

        self.assertGreater(table.capacity, 4)
        self.assertEqual(len(table), len(items))
        for key, value in items:
            with self.subTest(key=key):
                self.assertEqual(table.get(key), value)

    def test_probe_wraps_from_last_slot_to_zero(self):
        table = LinearProbingTable(capacity=8, max_load=None)
        table.put("7", "first")
        table.put("/", "wrapped")

        self.assertEqual(table.get("/"), "wrapped")
        self.assertEqual(table.last_cost, 2)
        self.assertEqual(table.buckets[0].key, "/")

    def test_failed_lookup_wraps_and_counts_the_empty_slot(self):
        table = LinearProbingTable(capacity=8, max_load=None)
        table.put("7", "first")
        table.put("/", "wrapped")

        self.assertNotIn("?", table)
        self.assertEqual(table.last_cost, 3)

    def test_full_fixed_table_stops_lookup_and_rejects_new_key(self):
        table = LinearProbingTable(capacity=3, max_load=None)
        for key in ("first", "second", "third"):
            table.put(key, key)

        self.assertNotIn("missing", table)
        self.assertEqual(table.last_cost, 3)
        with self.assertRaises(KeyError):
            table.get("missing")
        self.assertEqual(table.last_cost, 3)

        with self.assertRaises(TableFullError):
            table.put("new", "value")

        table.put("first", "updated")
        self.assertEqual(table.get("first"), "updated")

    def test_capacity_one_becomes_full_after_one_entry(self):
        table = LinearProbingTable(capacity=1, max_load=None)
        table.put("a", "A")

        self.assertEqual(table.get("a"), "A")
        self.assertEqual(table.last_cost, 1)
        with self.assertRaises(TableFullError):
            table.put("b", "B")
        self.assertEqual(len(table), 1)

    def test_remove_preserves_probe_chain_and_returns_value(self):
        table = LinearProbingTable(capacity=8, max_load=None)
        table.put(GOOGLE, "google")
        table.put(YONSEI, "yonsei")
        table.put("#", "third")

        self.assertEqual(table.remove(GOOGLE), "google")
        self.assertNotIn(GOOGLE, table)
        self.assertEqual(table.get(YONSEI), "yonsei")
        self.assertEqual(table.get("#"), "third")
        self.assertEqual(len(table), 2)

    def test_remove_missing_key_raises_key_error(self):
        table = LinearProbingTable()

        with self.assertRaises(KeyError):
            table.remove("missing")


if __name__ == "__main__":
    unittest.main()
