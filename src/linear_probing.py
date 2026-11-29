"""Linear probing hash table."""

from src.hash_table import (
    HashTable as _HashTable,
    TableFullError,
    horner_hash,
    horner_steps,
)


class LinearProbingTable(_HashTable):
    def __init__(self, capacity=8, max_load=0.75):
        super().__init__(capacity=capacity, max_load=max_load, table_type="linear")

    def remove(self, key):
        self._check_key(key)
        home = horner_hash(key, self.capacity)
        index, node, self.last_cost = self._find_linear(key, home)
        if node is None:
            raise KeyError(key)

        self.buckets[index] = None
        self._entries.remove(node)
        self.size -= 1

        cluster_length = 0
        scan = (index + 1) % self.capacity
        while cluster_length < self.capacity - 1 and self.buckets[scan] is not None:
            cluster_length += 1
            scan = (scan + 1) % self.capacity

        scan = (index + 1) % self.capacity
        for _ in range(cluster_length):
            displaced = self.buckets[scan]
            self.buckets[scan] = None
            self._entries.remove(displaced)
            self.size -= 1
            self.put(displaced.key, displaced.value)
            scan = (scan + 1) % self.capacity

        return node.value


HashTable = LinearProbingTable


__all__ = (
    "HashTable",
    "LinearProbingTable",
    "TableFullError",
    "horner_hash",
    "horner_steps",
)
