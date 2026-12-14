"""Custom Singly Linked List (no Python list used for storage)."""


class ListNode:
    def __init__(self, data):
        self.data = data      # data field
        self.next = None      # next pointer


class SinglyLinkedList:
    def __init__(self):
        self.head = None      # head pointer
        self.size = 0

    def append(self, data):
        """Add a node at the tail."""
        new = ListNode(data)
        if self.head is None:
            self.head = new
        else:
            cur = self.head
            while cur.next:
                cur = cur.next
            cur.next = new
        self.size += 1

    def delete(self, match):
        """Delete the first node whose data satisfies match(data). Returns True if deleted."""
        cur, prev = self.head, None
        while cur:
            if match(cur.data):
                if prev:
                    prev.next = cur.next
                else:
                    self.head = cur.next
                self.size -= 1
                return True
            prev, cur = cur, cur.next
        return False

    def search(self, match):
        """Return data of the first node that satisfies match(data), else None."""
        cur = self.head
        while cur:
            if match(cur.data):
                return cur.data
            cur = cur.next
        return None

    def traverse(self):
        """Yield data from head to tail."""
        cur = self.head
        while cur:
            yield cur.data
            cur = cur.next

    def filter(self, match):
        """Return a NEW linked list holding only matching nodes."""
        out = SinglyLinkedList()
        for d in self.traverse():
            if match(d):
                out.append(d)
        return out

    def __len__(self):
        return self.size
