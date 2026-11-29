"""Linear probing hash table."""

from src.hash_table import (
    HashTable as _HashTable,
    TableFullError,
    horner_hash,
    horner_steps,
)


class HashTable(_HashTable):
    def __init__(self, capacity=8, max_load=0.75):
        super().__init__(capacity=capacity, max_load=max_load, table_type="linear")


__all__ = ("HashTable", "TableFullError", "horner_hash", "horner_steps")
