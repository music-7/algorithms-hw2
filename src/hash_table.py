"""Horner hashing and hash tables with chaining or linear probing."""


def horner_steps(key, capacity):
    if not isinstance(key, str):
        raise TypeError("key must be a string")
    if not isinstance(capacity, int) or isinstance(capacity, bool):
        raise TypeError("capacity must be an integer")
    if capacity <= 0:
        raise ValueError("capacity must be positive")

    steps = []
    value = 0
    for character in key:
        codepoint = ord(character)
        next_value = (31 * value + codepoint) % capacity
        steps.append((character, value, codepoint, next_value))
        value = next_value
    return steps


def horner(key, capacity):
    steps = horner_steps(key, capacity)
    if not steps:
        return 0
    return steps[-1][3]


horner_hash = horner


class TableFullError(Exception):
    """Raised when a fixed-size linear probing table has no empty slot."""


class Node:
    __slots__ = ("key", "value", "next", "home")

    def __init__(self, key, value, home):
        self.key = key
        self.value = value
        self.next = None
        self.home = home


class HashTable:
    """A hash table using separate chaining or linear probing."""

    def __init__(self, capacity=8, max_load=0.75, table_type="chaining"):
        if not isinstance(capacity, int) or isinstance(capacity, bool):
            raise TypeError("capacity must be an integer")
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if table_type not in ("chaining", "linear"):
            raise ValueError("table_type must be 'chaining' or 'linear'")
        if max_load is not None:
            if isinstance(max_load, bool) or not isinstance(max_load, (int, float)):
                raise TypeError("max_load must be a positive number or None")
            if max_load <= 0:
                raise ValueError("max_load must be positive")

        self.capacity = capacity
        self.max_load = max_load
        self.table_type = table_type
        self.buckets = [None] * capacity
        self.size = 0
        self.last_cost = 0
        self._entries = []

    @property
    def table(self):
        return self.buckets

    @property
    def load_factor(self):
        return self.size / self.capacity

    def __len__(self):
        return self.size

    def _check_key(self, key):
        if not isinstance(key, str):
            raise TypeError("key must be a string")

    def _find_chained(self, key, home):
        node = self.buckets[home]
        cost = 0
        while node is not None:
            cost += 1
            if node.key == key:
                return node, cost
            node = node.next
        return None, cost

    def _find_linear(self, key, home):
        cost = 0
        for offset in range(self.capacity):
            index = (home + offset) % self.capacity
            node = self.buckets[index]
            cost += 1
            if node is None or node.key == key:
                return index, node, cost
        return None, None, cost

    def put(self, key, value):
        self._check_key(key)
        home = horner(key, self.capacity)

        if self.table_type == "chaining":
            node = self.buckets[home]
            if node is None:
                node = Node(key, value, home)
                self.buckets[home] = node
                self._entries.append(node)
                self.size += 1
            else:
                while True:
                    if node.key == key:
                        node.value = value
                        return
                    if node.next is None:
                        new_node = Node(key, value, home)
                        node.next = new_node
                        self._entries.append(new_node)
                        self.size += 1
                        break
                    node = node.next
        else:
            index, node, _ = self._find_linear(key, home)
            if node is not None:
                node.value = value
                return
            if index is None:
                if self.max_load is None:
                    raise TableFullError("hash table is full")
                self._resize(self.capacity * 2)
                home = horner(key, self.capacity)
                index, node, _ = self._find_linear(key, home)
            node = Node(key, value, home)
            self.buckets[index] = node
            self._entries.append(node)
            self.size += 1

        self._grow_if_needed()

    def get(self, key):
        self._check_key(key)
        home = horner(key, self.capacity)
        if self.table_type == "chaining":
            node, self.last_cost = self._find_chained(key, home)
            if node is None:
                raise KeyError(key)
            return node.value

        _, node, self.last_cost = self._find_linear(key, home)
        if node is None:
            raise KeyError(key)
        return node.value

    def __contains__(self, key):
        if not isinstance(key, str):
            self.last_cost = 0
            return False
        home = horner(key, self.capacity)
        if self.table_type == "chaining":
            node, self.last_cost = self._find_chained(key, home)
            return node is not None
        _, node, self.last_cost = self._find_linear(key, home)
        return node is not None

    def _grow_if_needed(self):
        if self.max_load is not None and self.load_factor > self.max_load:
            self._resize(self.capacity * 2)

    def _resize(self, capacity):
        old_type = self.table_type
        entries = [(node.key, node.value) for node in self._entries]

        self.capacity = capacity
        self.buckets = [None] * capacity
        self.size = 0
        self._entries = []
        for key, value in entries:
            home = horner(key, capacity)
            if old_type == "chaining":
                head = self.buckets[home]
                new_node = Node(key, value, home)
                if head is None:
                    self.buckets[home] = new_node
                else:
                    tail = head
                    while tail.next is not None:
                        tail = tail.next
                    tail.next = new_node
                self.size += 1
            else:
                index = home
                while self.buckets[index] is not None:
                    index = (index + 1) % capacity
                new_node = Node(key, value, home)
                self.buckets[index] = new_node
                self.size += 1
            self._entries.append(new_node)

    @property
    def collision_count(self):
        if self.table_type == "chaining":
            collisions = 0
            for head in self.buckets:
                length = 0
                node = head
                while node is not None:
                    length += 1
                    node = node.next
                if length > 1:
                    collisions += length - 1
            return collisions

        collisions = 0
        for index, node in enumerate(self.buckets):
            if node is not None and node.home != index:
                collisions += 1
        return collisions

    @property
    def collisions(self):
        return self.collision_count

    def bucket_nodes(self, index):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("index must be an integer")
        if index < 0 or index >= self.capacity:
            raise IndexError(index)
        if self.table_type == "linear":
            node = self.buckets[index]
            return [] if node is None else [node]

        nodes = []
        node = self.buckets[index]
        while node is not None:
            nodes.append(node)
            node = node.next
        return nodes

    def items(self):
        result = []
        for index in range(self.capacity):
            for node in self.bucket_nodes(index):
                result.append((node.key, node.value))
        return result


class ChainingHashTable(HashTable):
    def __init__(self, capacity=8, max_load=0.75):
        super().__init__(capacity, max_load, "chaining")


class LinearProbingHashTable(HashTable):
    def __init__(self, capacity=8, max_load=0.75):
        super().__init__(capacity, max_load, "linear")
