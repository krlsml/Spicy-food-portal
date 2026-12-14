import os, sqlite3, json
from datetime import datetime
from models.tree import Tree
from seed_data import FOODS, IMAGES

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, "database", "spicy_food.db")
PLACEHOLDER = "Information not yet provided for this dish."
# form field -> tree node title (used for edit/summary lookups)
FIELD_TITLES = {"history": "Historical Background", "how": "How It Originated",
                "region": "Geographical Origin", "culture": "Cultural Significance",
                "main": "Main Ingredients", "spices": "Seasonings and Spices",
                "optional": "Optional Ingredients", "prep": "Preparation",
                "cook": "Cooking Process", "plating": "Final Presentation"}


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS Foods(
            food_id INTEGER PRIMARY KEY AUTOINCREMENT, food_name TEXT NOT NULL,
            country TEXT NOT NULL, description TEXT, image_path TEXT, is_custom INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS Food_Tree_Nodes(
            node_id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_id INTEGER NOT NULL REFERENCES Foods(food_id) ON DELETE CASCADE,
            parent_id INTEGER REFERENCES Food_Tree_Nodes(node_id) ON DELETE CASCADE,
            node_title TEXT NOT NULL, node_type TEXT NOT NULL, node_content TEXT, node_order INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS Summary_History(
            history_id INTEGER PRIMARY KEY AUTOINCREMENT,
            food_id INTEGER REFERENCES Foods(food_id) ON DELETE SET NULL,
            food_name TEXT NOT NULL, summary_content TEXT NOT NULL, generated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS App_Info(key TEXT PRIMARY KEY, value TEXT);
        """)
        c.execute("INSERT OR REPLACE INTO App_Info VALUES('app_name','Spicy Food Tree Portal')")
        if c.execute("SELECT COUNT(*) FROM Foods").fetchone()[0] == 0:
            for f in FOODS:
                fields = dict(history=f["h"], how=f["o"], region=f["r"], culture=f["u"],
                              main="\n".join(f["m"]), spices="\n".join(f["s"]),
                              optional="\n".join(f["p"]), prep="\n".join(f["pr"]),
                              cook="\n".join(f["ck"]), plating="\n".join(f["pl"]))
                add_food(f["n"], f["c"], f["d"], IMAGES.get(f["n"], "generated:" + f["e"]), False, fields, c)


def sync_builtin_foods():
    """Add built-in dishes that older databases do not have yet."""
    with get_conn() as c:
        have = {r[0] for r in c.execute("SELECT food_name FROM Foods WHERE is_custom=0")}
        for f in FOODS:
            if f["n"] not in have:
                fields = dict(history=f["h"], how=f["o"], region=f["r"], culture=f["u"],
                              main="\n".join(f["m"]), spices="\n".join(f["s"]),
                              optional="\n".join(f["p"]), prep="\n".join(f["pr"]),
                              cook="\n".join(f["ck"]), plating="\n".join(f["pl"]))
                add_food(f["n"], f["c"], f["d"], IMAGES.get(f["n"], "generated:" + f["e"]), False, fields, c)


def apply_builtin_images():
    """Upgrade built-in dishes that still use a generated picture to their real photo."""
    with get_conn() as c:
        for name, path in IMAGES.items():
            if os.path.exists(os.path.join(BASE, path.lstrip("/"))):
                c.execute("UPDATE Foods SET image_path=? WHERE food_name=? AND is_custom=0 AND image_path LIKE 'generated:%'", (path, name))


def tree_spec(name, desc, f):
    """Nested (title, type, content, children). Optional leaf nodes are skipped when empty."""
    g = lambda k: (f.get(k) or "").strip()
    d = lambda k: g(k) or PLACEHOLDER
    def opt(title, key):
        return [(title, "subcategory", g(key), [])] if g(key) else []
    origin = [("Historical Background", "subcategory", d("history"), opt("How It Originated", "how")),
              ("Geographical Origin", "subcategory", d("region"), opt("Cultural Significance", "culture"))]
    ingr = [("Main Ingredients", "subcategory", d("main"), []),
            ("Seasonings and Spices", "subcategory", d("spices"), []),
            ("Optional Ingredients", "subcategory", d("optional"), [])]
    proc = [("Preparation", "subcategory", d("prep"), []),
            ("Cooking Process", "subcategory", d("cook"), []),
            ("Final Presentation", "subcategory", d("plating"), [])]
    return (name, "root", desc or PLACEHOLDER, [
        ("Origin", "category", "Where %s comes from, its history, and what it means culturally." % name, origin),
        ("Ingredients", "category", "Everything needed to make %s, from the base to the heat." % name, ingr),
        ("Procedure", "category", "How to prepare, cook, and serve %s." % name, proc)])


def _insert(c, food_id, spec, parent, order):
    title, ntype, content, kids = spec
    cur = c.execute("INSERT INTO Food_Tree_Nodes(food_id,parent_id,node_title,node_type,node_content,node_order) VALUES(?,?,?,?,?,?)",
                    (food_id, parent, title, ntype, content, order))
    for i, k in enumerate(kids):
        _insert(c, food_id, k, cur.lastrowid, i)


def add_food(name, country, desc, image, is_custom, fields, conn=None):
    own = conn is None
    c = conn or get_conn()
    cur = c.execute("INSERT INTO Foods(food_name,country,description,image_path,is_custom) VALUES(?,?,?,?,?)",
                    (name, country, desc, image, 1 if is_custom else 0))
    fid = cur.lastrowid
    _insert(c, fid, tree_spec(name, desc, fields), None, 0)
    if own:
        c.commit(); c.close()
    return fid


def update_food(fid, name, country, desc, image, fields):
    with get_conn() as c:
        c.execute("UPDATE Foods SET food_name=?,country=?,description=?,image_path=? WHERE food_id=?",
                  (name, country, desc, image, fid))
        c.execute("DELETE FROM Food_Tree_Nodes WHERE food_id=?", (fid,))
        _insert(c, fid, tree_spec(name, desc, fields), None, 0)


def get_tree(fid):
    with get_conn() as c:
        rows = c.execute("SELECT * FROM Food_Tree_Nodes WHERE food_id=? ORDER BY node_order, node_id", (fid,)).fetchall()
    return Tree.build([dict(r) for r in rows])


def get_fields(fid):
    tree, out = get_tree(fid), {}
    for k, t in FIELD_TITLES.items():
        n = tree.find_by_title(t)
        out[k] = "" if (not n or n.content == PLACEHOLDER) else n.content
    return out
