import unittest

from src.hash_table import HashTable, horner_steps
from src.linear_probing import HashTable as LinearHashTable
from src.linear_probing import TableFullError


TABLE_TYPES = ("chaining", "linear")


def make_table(table_type, **kwargs):
    table_class = HashTable if table_type == "chaining" else LinearHashTable
    return table_class(**kwargs)


class HornerHashTests(unittest.TestCase):
    def test_documented_urls_hash_to_expected_buckets(self):
        expected = (
            ("https://google.com", 3),
            ("https://yonsei.ac.kr", 3),
            ("https://naver.com", 4),
            ("https://github.com", 5),
        )

        for key, bucket in expected:
            with self.subTest(key=key):
                steps = list(horner_steps(key, 8))
                self.assertEqual(steps[-1][3], bucket)

    def test_horner_steps_include_each_character_calculation(self):
        steps = list(horner_steps("https://google.com", 8))

        self.assertEqual(steps[0], ("h", 0, 104, 0))
        self.assertEqual(steps[1], ("t", 0, 116, 4))
        self.assertEqual(steps[-1][3], 3)

    def test_empty_and_unicode_keys_have_valid_horner_steps(self):
        self.assertEqual(list(horner_steps("", 8)), [])

        steps = list(horner_steps("한", 8))
        self.assertEqual(steps, [("한", 0, ord("한"), ord("한") % 8)])

    def test_capacity_one_always_maps_to_bucket_zero(self):
        steps = list(horner_steps("any key", 1))

        self.assertTrue(steps)
        self.assertTrue(all(step[3] == 0 for step in steps))


class HashTableCommonTests(unittest.TestCase):
    def test_empty_lookup_update_and_length(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type)

                self.assertEqual(len(table), 0)
                self.assertNotIn("missing", table)
                with self.assertRaises(KeyError):
                    table.get("missing")

                table.put("key", "first")
                table.put("key", "updated")

                self.assertEqual(table.get("key"), "updated")
                self.assertIn("key", table)
                self.assertEqual(len(table), 1)

    def test_empty_and_unicode_string_keys_are_supported(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type)
                table.put("", "empty")
                table.put("한글 키", "unicode")

                self.assertEqual(table.get(""), "empty")
                self.assertEqual(table.get("한글 키"), "unicode")
                self.assertEqual(len(table), 2)

    def test_colliding_documented_urls_can_both_be_retrieved(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=8, max_load=None)
                table.put("https://google.com", "google")
                table.put("https://yonsei.ac.kr", "yonsei")

                self.assertEqual(table.get("https://google.com"), "google")
                self.assertEqual(table.get("https://yonsei.ac.kr"), "yonsei")
                self.assertEqual(len(table), 2)

    def test_resize_happens_only_after_load_exceeds_threshold(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=4, max_load=0.75)
                original_items = [(f"key-{index}", index) for index in range(4)]

                for key, value in original_items[:3]:
                    table.put(key, value)
                self.assertEqual(table.capacity, 4)

                table.put(*original_items[3])
                self.assertEqual(table.capacity, 8)
                self.assertEqual(len(table), 4)
                for key, value in original_items:
                    with self.subTest(key=key):
                        self.assertEqual(table.get(key), value)

    def test_many_items_remain_retrievable_after_resize(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=1)
                items = [(f"key-{index}", f"value-{index}") for index in range(40)]

                for key, value in items:
                    table.put(key, value)

                self.assertGreater(table.capacity, 1)
                self.assertEqual(len(table), len(items))
                for key, value in items:
                    with self.subTest(key=key):
                        self.assertEqual(table.get(key), value)

    def test_max_load_none_disables_resize(self):
        table = HashTable(capacity=4, max_load=None)
        items = [(f"key-{index}", index) for index in range(12)]

        for key, value in items:
            table.put(key, value)

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 12)
        for key, value in items:
            with self.subTest(key=key):
                self.assertEqual(table.get(key), value)


class ChainingHashTableTests(unittest.TestCase):
    def test_colliding_nodes_are_appended_and_end_with_none(self):
        table = HashTable(capacity=8, max_load=None)
        first_key = "https://yonsei.ac.kr"
        second_key = "https://google.com"
        table.put(first_key, "yonsei")
        table.put(second_key, "google")

        node = table.buckets[3]
        self.assertEqual(node.key, first_key)
        self.assertEqual(node.next.key, second_key)
        self.assertIsNone(node.next.next)
        self.assertEqual(table.collision_count, 1)

    def test_last_cost_counts_compared_nodes_and_empty_buckets_cost_zero(self):
        table = HashTable(capacity=8, max_load=None)
        table.put("https://yonsei.ac.kr", "yonsei")
        table.put("https://google.com", "google")

        self.assertEqual(table.get("https://yonsei.ac.kr"), "yonsei")
        self.assertEqual(table.last_cost, 1)
        self.assertEqual(table.get("https://google.com"), "google")
        self.assertEqual(table.last_cost, 2)
        self.assertNotIn("empty bucket", table)
        self.assertEqual(table.last_cost, 0)

    def test_chaining_supports_load_greater_than_one_when_resize_disabled(self):
        table = HashTable(capacity=4, max_load=None)
        for index in range(12):
            table.put(f"key-{index}", index)

        self.assertEqual(table.capacity, 4)
        self.assertEqual(len(table), 12)
        self.assertGreater(len(table) / table.capacity, 1)


class LinearProbingHashTableTests(unittest.TestCase):
    def test_collisions_probe_next_slots_and_count_displaced_keys(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put("https://naver.com", "naver")
        table.put("https://google.com", "google")
        table.put("https://yonsei.ac.kr", "yonsei")
        table.put("https://github.com", "github")

        for key, value, cost in (
            ("https://naver.com", "naver", 1),
            ("https://google.com", "google", 1),
            ("https://yonsei.ac.kr", "yonsei", 3),
            ("https://github.com", "github", 2),
        ):
            with self.subTest(key=key):
                self.assertEqual(table.get(key), value)
                self.assertEqual(table.last_cost, cost)

        self.assertEqual(table.collision_count, 2)
        self.assertEqual(table.buckets[5].home, 3)
        self.assertEqual(table.buckets[6].home, 5)

    def test_probe_wraps_from_last_slot_to_zero(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put("7", "first")
        table.put("/", "wrapped")

        self.assertEqual(table.get("/"), "wrapped")
        self.assertEqual(table.last_cost, 2)
        self.assertEqual(table.buckets[0].key, "/")

    def test_full_fixed_table_stops_lookup_and_rejects_new_key(self):
        table = LinearHashTable(capacity=3, max_load=None)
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

    def test_failed_lookup_counts_the_empty_slot(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put("https://google.com", "google")
        table.put("https://yonsei.ac.kr", "yonsei")

        self.assertNotIn("https://naver.com", table)
        self.assertEqual(table.last_cost, 2)


if __name__ == "__main__":
    unittest.main()
