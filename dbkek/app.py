
import os
import json
from flask import Flask, render_template, request, redirect, url_for,jsonify,send_from_directory,send_file
from werkzeug.utils import secure_filename
from db import get_db, init_db
import mimetypes
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'photos'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
from data import perfumes
init_db()

@app.route('/')
def index():
    return redirect(url_for('admin_dashboard'))

@app.route("/api/track", methods=["POST"])
def track_event():
    data = request.get_json(silent=True) or {}

    telegram_id = data.get("telegram_id")
    event = data.get("event")

    if not telegram_id or not event:
        return jsonify({"error": "invalid data"}), 400

    conn = get_db()
    c = conn.cursor()

    # users.tg_id
    c.execute(
        "INSERT OR IGNORE INTO users (tg_id) VALUES (?)",
        (telegram_id,)
    )

    # events.user_id
    c.execute(
        "INSERT INTO events (user_id, event_type) VALUES (?, ?)",
        (telegram_id, event)
    )

    conn.commit()
    conn.close()

    return jsonify({"status": "ok"})
@app.route("/uploads/<path:filename>")
def uploads(filename):
    filename = filename.replace("\\", "/")
    if filename.startswith("photos/"):
        filename = filename[len("photos/"):]

    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

    mime, _ = mimetypes.guess_type(path)
    if mime is None:
        mime = "image/jpeg"  # fallback

    return send_file(path, mimetype=mime)
@app.route("/api/products")
def api_products():
    conn = get_db()
    rows = conn.execute("SELECT * FROM products ORDER BY id ASC").fetchall()
    conn.close()

    products = []
    for r in rows:
        d = dict(r)

        # распарсить json если нужно
        for k in ("notes_json", "details_json"):
            if d.get(k):
                try:
                    d[k] = json.loads(d[k])
                except Exception:
                    pass

        # ✅ URL на фото (самое важное)
        if d.get("photo"):
            d["photo_url"] = request.host_url.rstrip("/") + url_for("uploads", filename=d["photo"])
        else:
            d["photo_url"] = None

        if d.get("photo2"):
            d["photo2_url"] = request.host_url.rstrip("/") + url_for("uploads", filename=d["photo2"])
        else:
            d["photo2_url"] = None

        products.append(d)

    return jsonify(products)
@app.route('/admin')
def admin_dashboard():
    conn = get_db()
    products = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    favorites_total = conn.execute("SELECT COUNT(*) FROM favorites").fetchone()[0]
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    favorites_users = conn.execute("SELECT COUNT(DISTINCT user_id) FROM favorites").fetchone()[0]
    # Собираем статистику по событиям
    rows = conn.execute("""
        SELECT event_type, COUNT(*) as cnt
        FROM events
        GROUP BY event_type
    """).fetchall()

    event_stats = {row["event_type"]: row["cnt"] for row in rows}

    conn.close()

    stats = {
        "users": total_users,
         "favorites_total": favorites_total,
         "favorites_users": favorites_users,
        **event_stats,   # добавляем bot_start/view_perfume/order_click
    }

    return render_template('admin_list.html', products=products, stats=stats)

@app.route('/admin/add', methods=['GET', 'POST'])
def admin_add():
    if request.method == 'POST':
        name = request.form['name']
        brand = request.form['brand']
        category = request.form['category']
        scent_category = request.form['scent_category']
        description = request.form['description']
        volume = request.form['volume']
        
        # Обработка фото
        photo1 = request.files['photo']
        photo2 = request.files['photo2']
        filename1 = ""
        filename2 = ""
        
        if photo1:
            filename1 = secure_filename(photo1.filename)
            photo1.save(os.path.join(app.config['UPLOAD_FOLDER'], filename1))
        
        if photo2:
            filename2 = secure_filename(photo2.filename)
            photo2.save(os.path.join(app.config['UPLOAD_FOLDER'], filename2))

        # Простой JSON для notes (можно расширить форму)
        notes_json = json.dumps({}) 
        details_json = json.dumps({})

        conn = get_db()
        conn.execute("""
    INSERT INTO products 
    (name, brand, category, scent_category, description, volume, photo, photo2, notes_json, details_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    name,
    brand,
    category,
    scent_category,
    description,
    volume,
    filename1,
    filename2,
    notes_json,
    details_json
))
        
        conn.commit()
        conn.close()
        
        return redirect(url_for('admin_dashboard'))
    
    return render_template('admin_add.html')

@app.route("/api/favorites/add", methods=["POST"])
def api_fav_add():
    data = request.get_json(silent=True) or {}
    telegram_id = data.get("telegram_id")
    product_id = data.get("product_id")

    if not telegram_id or not product_id:
        return jsonify({"error": "invalid data"}), 400

    conn = get_db()
    c = conn.cursor()

    c.execute("INSERT OR IGNORE INTO users (tg_id) VALUES (?)", (telegram_id,))
    c.execute(
        "INSERT OR IGNORE INTO favorites (user_id, product_id) VALUES (?, ?)",
        (telegram_id, product_id)
    )

    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/favorites/remove", methods=["POST"])
def api_fav_remove():
    data = request.get_json(silent=True) or {}
    telegram_id = data.get("telegram_id")
    product_id = data.get("product_id")

    if not telegram_id or not product_id:
        return jsonify({"error": "invalid data"}), 400

    conn = get_db()
    conn.execute(
        "DELETE FROM favorites WHERE user_id = ? AND product_id = ?",
        (telegram_id, product_id)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/favorites/<int:telegram_id>")
def api_fav_list(telegram_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT product_id FROM favorites WHERE user_id = ? ORDER BY id DESC",
        (telegram_id,)
    ).fetchall()
    conn.close()
    return jsonify([r["product_id"] for r in rows])

@app.route('/admin/delete/<int:id>')
def admin_delete(id):
    conn = get_db()
    conn.execute("DELETE FROM products WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

if __name__ == "__main__":
    app.run(debug=True, port=5000)