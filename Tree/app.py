import json, os, uuid
from datetime import datetime
from flask import Flask, jsonify, render_template, request, Response, abort
import database as db
from models.linked_list import SinglyLinkedList
from models.tree import Tree

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB uploads
UPLOAD_DIR = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
db.init_db()
db.sync_builtin_foods()
db.apply_builtin_images()
BUILTIN = ("Philippines", "South Korea")


# ---------- linked-list loaders (catalog + history are managed as linked lists) ----------
def load_catalog():
    ll = SinglyLinkedList()
    with db.get_conn() as c:
        for r in c.execute("SELECT * FROM Foods ORDER BY country DESC, food_id"):
            ll.append(dict(r))
    return ll


def load_history():
    ll = SinglyLinkedList()
    with db.get_conn() as c:
        for r in c.execute("SELECT * FROM Summary_History ORDER BY history_id DESC"):
            ll.append(dict(r))
    return ll


def img_url(f):
    p = f.get("image_path") or ""
    return p if p.startswith(("http", "/static/")) else "/food-image/%d" % f["food_id"]


def food_json(f):
    return {"id": f["food_id"], "name": f["food_name"], "country": f["country"],
            "description": f["description"], "image": img_url(f), "is_custom": bool(f["is_custom"])}


# ---------- pages ----------
@app.route("/")
def index(): return render_template("index.html", active="home")
@app.route("/history")
def history_page(): return render_template("history.html", active="history")
@app.route("/about")
def about(): return render_template("about.html", active="about")


@app.route("/food-image/<int:fid>")
def food_image(fid):
    f = load_catalog().search(lambda x: x["food_id"] == fid)
    emoji, name = "🌶️", (f["food_name"] if f else "Spicy Dish")
    if f and (f["image_path"] or "").startswith("generated:"):
        emoji = f["image_path"].split(":", 1)[1]
    name = name.replace("&", "&amp;").replace("<", "&lt;")
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           '<stop offset="0" stop-color="#f08a24"/><stop offset="1" stop-color="#7a1f1f"/></linearGradient></defs>'
           '<rect width="400" height="300" fill="url(#g)"/><text x="200" y="175" font-size="110" text-anchor="middle">%s</text>'
           '<text x="200" y="265" font-size="22" fill="#fff4e0" text-anchor="middle" font-family="sans-serif">%s</text></svg>') % (emoji, name[:34])
    return Response(svg, mimetype="image/svg+xml")


# ---------- foods API ----------
@app.route("/api/foods")
def api_foods():
    q = request.args.get("q", "").strip().lower()
    country = request.args.get("country", "")
    res = load_catalog().filter(lambda f: (not q or q in f["food_name"].lower() or q in f["country"].lower())
                                and (not country or (f["country"] not in BUILTIN if country == "other" else f["country"] == country)))
    return jsonify([food_json(f) for f in res.traverse()])


@app.route("/api/foods/<int:fid>/tree")
def api_tree(fid):
    f = load_catalog().search(lambda x: x["food_id"] == fid)
    if not f: abort(404)
    t = db.get_tree(fid)
    return jsonify({"food": food_json(f), "tree": t.root.to_dict(), "node_count": t.count()})


def save_upload(file):
    """Save an uploaded image and return its web path (or '' if none)."""
    if not file or not file.filename:
        return "", None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED:
        return "", "Image must be PNG, JPG, GIF, or WEBP."
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    name = uuid.uuid4().hex + "." + ext
    file.save(os.path.join(UPLOAD_DIR, name))
    return "/static/uploads/" + name, None


def remove_upload(path):
    if path and path.startswith("/static/uploads/"):
        try: os.remove(os.path.join(app.root_path, path.lstrip("/")))
        except OSError: pass


def read_form():
    """Reads multipart form data: text fields plus optional image file or URL."""
    d = request.form
    name, country = d.get("name", "").strip(), d.get("country", "").strip()
    if not name or not country:
        return None, "Dish name and country are required."
    if len(country) > 60 or len(name) > 120:
        return None, "Name or country is too long."
    uploaded, err = save_upload(request.files.get("image_file"))
    if err: return None, err
    url = d.get("image", "").strip()
    image = uploaded or (url if url.startswith("http") else "")
    fields = {k: d.get(k, "").strip() for k in db.FIELD_TITLES}
    return (name, country, d.get("description", "").strip(), image, fields), None


@app.errorhandler(413)
def too_big(e): return jsonify({"error": "Image is too large (max 5 MB)."}), 413


@app.route("/api/foods", methods=["POST"])
def api_add():
    data, err = read_form()
    if err: return jsonify({"error": err}), 400
    name, country, desc, image, fields = data
    fid = db.add_food(name, country, desc, image or "generated:🌶️", True, fields)
    return jsonify({"id": fid}), 201


@app.route("/api/foods/<int:fid>", methods=["GET", "PUT", "DELETE"])
def api_food(fid):
    f = load_catalog().search(lambda x: x["food_id"] == fid)
    if not f: abort(404)
    if request.method == "GET":
        return jsonify(dict(food_json(f), fields=db.get_fields(fid)))
    if not f["is_custom"]:
        return jsonify({"error": "Built-in dishes cannot be changed."}), 403
    if request.method == "DELETE":
        remove_upload(f["image_path"])
        with db.get_conn() as c:
            c.execute("DELETE FROM Foods WHERE food_id=?", (fid,))
        return jsonify({"ok": True})
    data, err = read_form()
    if err: return jsonify({"error": err}), 400
    name, country, desc, image, fields = data
    if image:                       # new image supplied: replace old one
        remove_upload(f["image_path"])
    db.update_food(fid, name, country, desc, image or f["image_path"], fields)
    return jsonify({"ok": True})


# ---------- summary + history ----------
def build_summary(f):
    t = db.get_tree(f["food_id"])
    c = lambda title: (t.find_by_title(title).content if t.find_by_title(title) else "")
    clean = lambda s: "" if s == db.PLACEHOLDER else s
    join = lambda *parts: "\n\n".join(p for p in (clean(x) for x in parts) if p)
    sections = [
        ("Historical Background", join(c("Historical Background"), c("How It Originated"))),
        ("Main Ingredients", clean(c("Main Ingredients"))),
        ("Seasonings and Spices", clean(c("Seasonings and Spices"))),
        ("Cooking Procedure", "\n".join(x for x in (clean(c("Preparation")), clean(c("Cooking Process")), clean(c("Final Presentation"))) if x)),
        ("Cultural Significance", join(c("Cultural Significance"))),
        ("Additional Information", join("Region: " + clean(c("Geographical Origin")) if clean(c("Geographical Origin")) else "",
                                        "Optional ingredients:\n" + clean(c("Optional Ingredients")) if clean(c("Optional Ingredients")) else "")),
    ]
    return {"food_id": f["food_id"], "food_name": f["food_name"], "country": f["country"],
            "description": f["description"], "image": img_url(f),
            "sections": [{"heading": h, "body": b} for h, b in sections if b]}


@app.route("/api/foods/<int:fid>/summary", methods=["POST"])
def api_summary(fid):
    f = load_catalog().search(lambda x: x["food_id"] == fid)
    if not f: abort(404)
    s = build_summary(f)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with db.get_conn() as c:
        cur = c.execute("INSERT INTO Summary_History(food_id,food_name,summary_content,generated_at) VALUES(?,?,?,?)",
                        (fid, f["food_name"], json.dumps(s), now))
    s.update(history_id=cur.lastrowid, generated_at=now)
    return jsonify(s)


def hist_json(h, full=False):
    s = json.loads(h["summary_content"])
    out = {"id": h["history_id"], "food_name": h["food_name"], "country": s.get("country", ""),
           "image": s.get("image", ""), "generated_at": h["generated_at"]}
    if full: out.update(s)
    return out


@app.route("/api/history")
def api_history():
    q = request.args.get("q", "").strip().lower()
    res = load_history().filter(lambda h: not q or q in h["food_name"].lower())
    return jsonify([hist_json(h) for h in res.traverse()])


@app.route("/api/history/<int:hid>", methods=["GET", "DELETE"])
def api_history_item(hid):
    ll = load_history()
    h = ll.search(lambda x: x["history_id"] == hid)
    if not h: abort(404)
    if request.method == "DELETE":
        ll.delete(lambda x: x["history_id"] == hid)   # linked-list delete
        with db.get_conn() as c:
            c.execute("DELETE FROM Summary_History WHERE history_id=?", (hid,))
        return jsonify({"ok": True})
    return jsonify(hist_json(h, True))


if __name__ == "__main__":
    app.run(debug=True)
