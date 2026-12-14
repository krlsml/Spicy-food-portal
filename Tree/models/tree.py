"""Custom Tree Node / Tree structure for the food hierarchy."""


class TreeNode:
    def __init__(self, node_id, title, node_type, content="", parent=None):
        self.node_id = node_id
        self.title = title
        self.node_type = node_type    # root | category | subcategory
        self.content = content
        self.parent = parent          # parent reference
        self.children = []            # children collection
        self.expanded = True

    def add_child(self, child):
        child.parent = self
        self.children.append(child)
        return child

    def to_dict(self):
        return {"id": self.node_id, "title": self.title, "type": self.node_type,
                "content": self.content, "expanded": self.expanded,
                "children": [c.to_dict() for c in self.children]}


class Tree:
    def __init__(self):
        self.root = None

    def create_root(self, node_id, title, content=""):
        self.root = TreeNode(node_id, title, "root", content)
        return self.root

    def add_child(self, parent_id, node_id, title, node_type, content=""):
        parent = self.find(parent_id)
        if parent is None:
            raise ValueError("Parent not found")
        return parent.add_child(TreeNode(node_id, title, node_type, content))

    def traverse(self, node=None):
        """Pre-order traversal."""
        node = node or self.root
        if node is None:
            return
        yield node
        for c in node.children:
            yield from self.traverse(c)

    def find(self, node_id):
        for n in self.traverse():
            if n.node_id == node_id:
                return n
        return None

    def find_by_title(self, title):
        for n in self.traverse():
            if n.title == title:
                return n
        return None

    def toggle(self, node_id):
        n = self.find(node_id)
        if n and n.children:
            n.expanded = not n.expanded
        return n

    def count(self):
        return sum(1 for _ in self.traverse())

    @classmethod
    def build(cls, rows):
        """Dynamically build a tree from DB rows (ordered by node_order)."""
        tree, made = cls(), {}
        for r in rows:                      # pass 1: create every node
            if r["parent_id"] is None:
                made[r["node_id"]] = tree.create_root(r["node_id"], r["node_title"], r["node_content"])
            else:
                made[r["node_id"]] = TreeNode(r["node_id"], r["node_title"], r["node_type"], r["node_content"])
        for r in rows:                      # pass 2: link parents and children in sibling order
            if r["parent_id"] in made:
                made[r["parent_id"]].add_child(made[r["node_id"]])
        return tree
