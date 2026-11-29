import unittest

from src.hash_table import HashTable, horner_steps
from src.linear_probing import HashTable as LinearHashTable
from src.linear_probing import TableFullError


TABLE_TYPES = ("chaining", "linear")

# sample.mp4: 칸 수 8에서 GOOGLE과 YONSEI는 둘 다 3번 칸으로 충돌한다.
GOOGLE = "https://google.com"
YONSEI = "https://yonsei.ac.kr"
NAVER = "https://naver.com"
GITHUB = "https://github.com"


def make_table(table_type, **kwargs):
    table_class = HashTable if table_type == "chaining" else LinearHashTable
    return table_class(**kwargs)


class HornerHashTests(unittest.TestCase):
    def test_documented_urls_hash_to_expected_buckets(self):
        expected = (
            (GOOGLE, 3),
            (YONSEI, 3),
            (NAVER, 4),
            (GITHUB, 5),
        )

        for key, bucket in expected:
            with self.subTest(key=key):
                steps = list(horner_steps(key, 8))
                self.assertEqual(steps[-1][3], bucket)

    def test_horner_steps_include_each_character_calculation(self):
        steps = list(horner_steps(GOOGLE, 8))

        self.assertEqual(steps[0], ("h", 0, 104, 0))
        self.assertEqual(steps[1], ("t", 0, 116, 4))
        self.assertEqual(steps[-1][3], 3)

    def test_horner_steps_match_sample_video_calculation(self):
        # 영상의 "호너 해시 계산 과정": 3번째 글자와 마지막(18번째) 글자
        steps = list(horner_steps(GOOGLE, 8))

        self.assertEqual(len(steps), len(GOOGLE))
        self.assertEqual(steps[2], ("t", 4, 116, 0))
        self.assertEqual(steps[-1], ("m", 2, 109, 3))

    def test_every_step_follows_the_horner_formula(self):
        for key in (GOOGLE, YONSEI, "한글 키"):
            with self.subTest(key=key):
                previous = 0
                for index, (char, before, code, after) in enumerate(horner_steps(key, 8)):
                    self.assertEqual(char, key[index])
                    self.assertEqual(before, previous)
                    self.assertEqual(code, ord(char))
                    self.assertEqual(after, (before * 31 + code) % 8)
                    self.assertTrue(0 <= after < 8)
                    previous = after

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

    def test_similar_keys_are_stored_separately(self):
        keys = ("a", "A", "ab", "http://a.com", "https://a.com")
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type)
                for index, key in enumerate(keys):
                    table.put(key, index)

                self.assertEqual(len(table), len(keys))
                for index, key in enumerate(keys):
                    with self.subTest(key=key):
                        self.assertEqual(table.get(key), index)

    def test_falsy_values_are_stored_not_treated_as_missing(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type)
                table.put("zero", 0)
                table.put("blank", "")

                self.assertEqual(table.get("zero"), 0)
                self.assertEqual(table.get("blank"), "")
                self.assertIn("zero", table)
                self.assertIn("blank", table)
                self.assertEqual(len(table), 2)

    def test_colliding_documented_urls_can_both_be_retrieved(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=8, max_load=None)
                table.put(GOOGLE, "google")
                table.put(YONSEI, "yonsei")

                self.assertEqual(table.get(GOOGLE), "google")
                self.assertEqual(table.get(YONSEI), "yonsei")
                self.assertEqual(len(table), 2)

    def test_updating_a_colliding_key_keeps_both_entries(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=8, max_load=None)
                table.put(GOOGLE, "google")
                table.put(YONSEI, "yonsei")

                table.put(YONSEI, "yonsei-new")
                table.put(GOOGLE, "google-new")

                self.assertEqual(table.get(GOOGLE), "google-new")
                self.assertEqual(table.get(YONSEI), "yonsei-new")
                self.assertEqual(len(table), 2)
                self.assertEqual(table.collision_count, 1)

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

    def test_updating_existing_key_never_triggers_resize(self):
        for table_type in TABLE_TYPES:
            with self.subTest(table_type=table_type):
                table = make_table(table_type, capacity=4, max_load=0.75)
                for index in range(3):
                    table.put(f"key-{index}", index)

                for round_number in range(5):
                    table.put("key-0", f"updated-{round_number}")

                self.assertEqual(table.capacity, 4)
                self.assertEqual(len(table), 3)
                self.assertEqual(table.get("key-0"), "updated-4")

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
        first_key = YONSEI
        second_key = GOOGLE
        table.put(first_key, "yonsei")
        table.put(second_key, "google")

        node = table.buckets[3]
        self.assertEqual(node.key, first_key)
        self.assertEqual(node.next.key, second_key)
        self.assertIsNone(node.next.next)
        self.assertEqual(table.collision_count, 1)

    def test_sample_video_layout(self):
        # 영상 순서: naver, yonsei, google, github
        table = HashTable(capacity=8, max_load=None)
        for key in (NAVER, YONSEI, GOOGLE, GITHUB):
            table.put(key, key)

        self.assertEqual(table.buckets[3].key, YONSEI)
        self.assertEqual(table.buckets[3].next.key, GOOGLE)
        self.assertIsNone(table.buckets[3].next.next)
        self.assertEqual(table.buckets[4].key, NAVER)
        self.assertIsNone(table.buckets[4].next)
        self.assertEqual(table.buckets[5].key, GITHUB)
        self.assertIsNone(table.buckets[5].next)
        self.assertEqual(len(table), 4)
        self.assertEqual(table.collision_count, 1)

    def test_last_cost_counts_compared_nodes_and_empty_buckets_cost_zero(self):
        table = HashTable(capacity=8, max_load=None)
        table.put(YONSEI, "yonsei")
        table.put(GOOGLE, "google")

        self.assertEqual(table.get(YONSEI), "yonsei")
        self.assertEqual(table.last_cost, 1)
        self.assertEqual(table.get(GOOGLE), "google")
        self.assertEqual(table.last_cost, 2)
        self.assertNotIn("empty bucket", table)
        self.assertEqual(table.last_cost, 0)

    def test_failed_lookup_in_a_collided_bucket_compares_the_whole_chain(self):
        table = HashTable(capacity=8, max_load=None)
        table.put(YONSEI, "yonsei")
        table.put(GOOGLE, "google")

        self.assertNotIn("#", table)  # "#"도 3번 칸 (ord 35 % 8)
        self.assertEqual(table.last_cost, 2)
        with self.assertRaises(KeyError):
            table.get("#")
        self.assertEqual(table.last_cost, 2)

    def test_capacity_one_chains_every_key_in_one_bucket(self):
        table = HashTable(capacity=1, max_load=None)
        for key in ("a", "b", "c"):
            table.put(key, key.upper())

        self.assertEqual(table.capacity, 1)
        self.assertEqual(len(table), 3)
        self.assertEqual(table.collision_count, 2)
        for key in ("a", "b", "c"):
            with self.subTest(key=key):
                self.assertEqual(table.get(key), key.upper())
        self.assertEqual(table.last_cost, 3)  # "c"는 사슬의 맨 끝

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
        table.put(NAVER, "naver")
        table.put(GOOGLE, "google")
        table.put(YONSEI, "yonsei")
        table.put(GITHUB, "github")

        for key, value, cost in (
            (NAVER, "naver", 1),
            (GOOGLE, "google", 1),
            (YONSEI, "yonsei", 3),
            (GITHUB, "github", 2),
        ):
            with self.subTest(key=key):
                self.assertEqual(table.get(key), value)
                self.assertEqual(table.last_cost, cost)

        self.assertEqual(table.collision_count, 2)
        self.assertEqual(table.buckets[5].home, 3)
        self.assertEqual(table.buckets[6].home, 5)

    def test_sample_video_layout(self):
        # 영상 순서: naver, google, yonsei, github -> 칸 3 google, 4 naver, 5 yonsei, 6 github
        table = LinearHashTable(capacity=8, max_load=None)
        for key in (NAVER, GOOGLE, YONSEI, GITHUB):
            table.put(key, key)

        self.assertEqual(table.buckets[3].key, GOOGLE)
        self.assertEqual(table.buckets[4].key, NAVER)
        self.assertEqual(table.buckets[5].key, YONSEI)
        self.assertEqual(table.buckets[6].key, GITHUB)
        self.assertEqual(len(table), 4)

    def test_probe_wraps_from_last_slot_to_zero(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put("7", "first")
        table.put("/", "wrapped")

        self.assertEqual(table.get("/"), "wrapped")
        self.assertEqual(table.last_cost, 2)
        self.assertEqual(table.buckets[0].key, "/")

    def test_failed_lookup_wraps_around_and_counts_the_empty_slot(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put("7", "first")
        table.put("/", "wrapped")  # 7번 칸이 차 있어 0번 칸으로 넘어감

        self.assertNotIn("?", table)  # "?"도 7번 칸 (ord 63 % 8): 7, 0을 보고 1번 칸이 비어 끝
        self.assertEqual(table.last_cost, 3)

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

    def test_rejected_put_leaves_table_unchanged(self):
        table = LinearHashTable(capacity=3, max_load=None)
        for key in ("first", "second", "third"):
            table.put(key, key)

        with self.assertRaises(TableFullError):
            table.put("new", "value")

        self.assertEqual(len(table), 3)
        self.assertNotIn("new", table)
        for key in ("first", "second", "third"):
            with self.subTest(key=key):
                self.assertEqual(table.get(key), key)

    def test_capacity_one_holds_a_single_key_then_is_full(self):
        table = LinearHashTable(capacity=1, max_load=None)
        table.put("a", "A")

        self.assertEqual(table.get("a"), "A")
        self.assertEqual(table.last_cost, 1)
        with self.assertRaises(TableFullError):
            table.put("b", "B")
        self.assertEqual(len(table), 1)

    def test_failed_lookup_counts_the_empty_slot(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put(GOOGLE, "google")
        table.put(YONSEI, "yonsei")

        self.assertNotIn(NAVER, table)
        self.assertEqual(table.last_cost, 2)

    def test_failed_lookup_walks_the_whole_cluster(self):
        table = LinearHashTable(capacity=8, max_load=None)
        table.put(GOOGLE, "google")  # 3번 칸
        table.put(YONSEI, "yonsei")  # 3번이 차서 4번 칸

        self.assertNotIn("#", table)  # "#"도 3번 칸: 3, 4를 보고 5번 칸이 비어 끝
        self.assertEqual(table.last_cost, 3)


if __name__ == "__main__":
    unittest.main()
