# Spicy Food Tree Portal

Flask + SQLite app with a custom Singly Linked List (`models/linked_list.py`) and Tree Node (`models/tree.py`).

## Run in the VS Code terminal
```
cd spicy_food_tree
python -m venv venv
venv\Scripts\activate          # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
python -c "import database; database.init_db()"   # optional: the app also initializes the DB on start
python app.py
```
Open http://127.0.0.1:5000 . The database is created at `database/spicy_food.db` with 12 dishes.
To reset everything, delete that file and run again. Needs internet for Inter font and Lucide icons (CDN).
Edit developer info in `templates/about.html`. PDF export uses the browser print dialog (choose "Save as PDF").
