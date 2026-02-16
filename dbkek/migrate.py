import json
from db import init_db, get_db
from data import perfumes  # Импортируем ваш список из data.py

def migrate():
    init_db()
    conn = get_db()
    c = conn.cursor()

    # Проверяем, пустая ли база, чтобы не дублировать
    check = c.execute("SELECT count(*) FROM products").fetchone()[0]
    if check > 0:
        print("База данных не пуста. Миграция отменена.")
        return

    print(f"Начинаем перенос {len(perfumes)} товаров...")

    for p in perfumes:
        # Подготовка JSON полей
        notes = json.dumps(p.get('notes', {}), ensure_ascii=False)
        
        # Собираем все остальные поля в details_json
        details = {k: v for k, v in p.items() if k not in ['id', 'name', 'brand', 'category', 'description', 'volume', 'photo', 'photo2', 'notes']}
        details_json = json.dumps(details, ensure_ascii=False) 

        c.execute("""
    INSERT INTO products 
    (name, brand, category, scent_category, description, volume, photo, photo2, notes_json, details_json)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    p.get('name'),
    p.get('brand'),
    p.get('category'),
    json.dumps(p.get('scent_category', []), ensure_ascii=False),  # ← добавь в data.py
    p.get('description'),
    p.get('volume'),
    p.get('photo'),
    p.get('photo2'),
    notes,
    details_json
))
    
    conn.commit()
    conn.close()
    print("Миграция завершена успешно!")

if __name__ == "__main__":
    migrate()