"""
database.py - POS System completo con: caja por usuario, caja chica, proveedores.
"""

import sqlite3, os, sys, hashlib, secrets
from datetime import datetime


def _get_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

BASE_DIR = _get_base_dir()
DB_NAME  = os.path.join(BASE_DIR, "pos_database.db")


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _add_col(conn, table, col, typ):
    existing = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if col not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")


# ── Contraseñas ─────────────────────────────────────────────────────────────
def hash_password(pw, salt=None):
    if salt is None: salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 100_000)
    return f"{salt}${h.hex()}"

def verify_password(pw, stored):
    try: salt, _ = stored.split("$")
    except ValueError: return False
    return hash_password(pw, salt) == stored


# ── Init ─────────────────────────────────────────────────────────────────────
def init_db():
    conn = get_connection(); c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS suppliers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, contact_name TEXT, phone TEXT,
        email TEXT, address TEXT, notes TEXT, created_at TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        barcode TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
        category TEXT DEFAULT 'General', cost_price REAL DEFAULT 0,
        sale_price REAL NOT NULL, stock INTEGER DEFAULT 0,
        min_stock INTEGER DEFAULT 5, supplier_id INTEGER,
        active INTEGER DEFAULT 1, created_at TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS customers(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, phone TEXT, email TEXT,
        address TEXT, created_at TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
        full_name TEXT, role TEXT DEFAULT 'cajero',
        active INTEGER DEFAULT 1, created_at TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS sales(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT, user_id INTEGER, cash_register_id INTEGER,
        customer_id INTEGER, subtotal REAL, discount REAL,
        tax REAL, total REAL, payment_method TEXT,
        amount_paid REAL, change_given REAL,
        status TEXT DEFAULT 'completada')""")

    c.execute("""CREATE TABLE IF NOT EXISTS sale_items(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sale_id INTEGER, product_id INTEGER, product_name TEXT,
        quantity REAL, unit_price REAL, subtotal REAL)""")

    c.execute("""CREATE TABLE IF NOT EXISTS cash_register(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER, closed_by_user_id INTEGER,
        open_datetime TEXT, close_datetime TEXT,
        opening_amount REAL, closing_amount_expected REAL,
        closing_amount_actual REAL, difference REAL,
        notes TEXT, status TEXT DEFAULT 'abierta')""")

    c.execute("""CREATE TABLE IF NOT EXISTS petty_cash(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cash_register_id INTEGER NOT NULL, user_id INTEGER,
        date TEXT, concept TEXT NOT NULL, amount REAL NOT NULL)""")

    c.execute("""CREATE TABLE IF NOT EXISTS technical_reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT, user_id INTEGER, title TEXT, observation TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS xbox_stations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, active INTEGER DEFAULT 1, created_at TEXT)""")

    c.execute("""CREATE TABLE IF NOT EXISTS xbox_sessions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        station_id INTEGER NOT NULL, user_id INTEGER,
        start_time TEXT, end_time TEXT,
        amount_paid REAL, minutes_allowed REAL,
        price_per_hour_used REAL,
        status TEXT DEFAULT 'activa')""")

    c.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT)""")

    conn.commit()

    # migraciones de compatibilidad
    for tbl, col, typ in [
        ("cash_register","closed_by_user_id","INTEGER"),
        ("sales","cash_register_id","INTEGER"),
        ("products","supplier_id","INTEGER"),
    ]:
        try: _add_col(conn, tbl, col, typ)
        except Exception: pass
    conn.commit()

    defaults = {
        "xbox_price_per_hour":"20",
        "business_name":"Mi Negocio","business_address":"","business_phone":"",
        "business_rfc":"","currency_symbol":"$","tax_rate":"16",
        "tax_included_in_price":"0","receipt_footer":"¡Gracias por su compra!",
        "low_stock_alert":"1",
    }
    for k,v in defaults.items():
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)",(k,v))

    c.execute("SELECT COUNT(*) as n FROM xbox_stations")
    if c.fetchone()["n"] == 0:
        for i in range(1, 5):
            c.execute("INSERT INTO xbox_stations(name,active,created_at) VALUES(?,1,?)",
                      (f"Xbox {i}", datetime.now().isoformat()))

    c.execute("SELECT COUNT(*) as n FROM users")
    if c.fetchone()["n"] == 0:
        c.execute("INSERT INTO users(username,password_hash,full_name,role,active,created_at)"
                  " VALUES(?,?,?,?,1,?)",
                  ("admin",hash_password("admin123"),"Administrador","admin",datetime.now().isoformat()))

    conn.commit(); conn.close()


# ── Configuracion ────────────────────────────────────────────────────────────
def get_setting(key, default=""):
    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
    conn.close()
    return row["value"] if row else default

def get_all_settings():
    conn = get_connection()
    rows = conn.execute("SELECT key,value FROM settings").fetchall()
    conn.close()
    return {r["key"]:r["value"] for r in rows}

def set_setting(key, value):
    conn = get_connection()
    conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(key,str(value)))
    conn.commit(); conn.close()


# ── Usuarios ─────────────────────────────────────────────────────────────────
def authenticate_user(username, password):
    conn = get_connection()
    row = conn.execute("SELECT * FROM users WHERE username=? AND active=1",(username,)).fetchone()
    conn.close()
    if row and verify_password(password, row["password_hash"]): return dict(row)
    return None

def get_all_users():
    conn = get_connection()
    rows = conn.execute("SELECT id,username,full_name,role,active FROM users ORDER BY username").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def create_user(username, password, full_name, role):
    conn = get_connection()
    conn.execute("INSERT INTO users(username,password_hash,full_name,role,active,created_at) VALUES(?,?,?,?,1,?)",
                 (username,hash_password(password),full_name,role,datetime.now().isoformat()))
    conn.commit(); conn.close()

def update_user(user_id, full_name, role, active, new_password=None):
    conn = get_connection()
    if new_password:
        conn.execute("UPDATE users SET full_name=?,role=?,active=?,password_hash=? WHERE id=?",
                     (full_name,role,active,hash_password(new_password),user_id))
    else:
        conn.execute("UPDATE users SET full_name=?,role=?,active=? WHERE id=?",(full_name,role,active,user_id))
    conn.commit(); conn.close()

def delete_user(user_id):
    conn = get_connection()
    conn.execute("DELETE FROM users WHERE id=?",(user_id,))
    conn.commit(); conn.close()


# ── Proveedores ──────────────────────────────────────────────────────────────
def get_all_suppliers():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def search_suppliers(text):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM suppliers WHERE name LIKE ? OR contact_name LIKE ? OR phone LIKE ? ORDER BY name",
                        (f"%{text}%",f"%{text}%",f"%{text}%")).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_supplier(supplier_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM suppliers WHERE id=?",(supplier_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def create_supplier(name, contact_name, phone, email, address, notes):
    conn = get_connection(); c = conn.cursor()
    c.execute("INSERT INTO suppliers(name,contact_name,phone,email,address,notes,created_at) VALUES(?,?,?,?,?,?,?)",
              (name,contact_name,phone,email,address,notes,datetime.now().isoformat()))
    conn.commit(); sid = c.lastrowid; conn.close()
    return sid

def update_supplier(supplier_id, name, contact_name, phone, email, address, notes):
    conn = get_connection()
    conn.execute("UPDATE suppliers SET name=?,contact_name=?,phone=?,email=?,address=?,notes=? WHERE id=?",
                 (name,contact_name,phone,email,address,notes,supplier_id))
    conn.commit(); conn.close()

def delete_supplier(supplier_id):
    conn = get_connection()
    conn.execute("UPDATE products SET supplier_id=NULL WHERE supplier_id=?",(supplier_id,))
    conn.execute("DELETE FROM suppliers WHERE id=?",(supplier_id,))
    conn.commit(); conn.close()

def get_supplier_products(supplier_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM products WHERE supplier_id=? AND active=1 ORDER BY name",(supplier_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Productos ────────────────────────────────────────────────────────────────
def get_product_by_barcode(barcode):
    conn = get_connection()
    row = conn.execute("SELECT * FROM products WHERE barcode=? AND active=1",(barcode,)).fetchone()
    conn.close()
    return dict(row) if row else None

def search_products(text):
    conn = get_connection()
    rows = conn.execute(
        "SELECT p.*,s.name as supplier_name FROM products p LEFT JOIN suppliers s ON p.supplier_id=s.id "
        "WHERE p.active=1 AND(p.name LIKE ? OR p.barcode LIKE ? OR p.category LIKE ?) ORDER BY p.name",
        (f"%{text}%",f"%{text}%",f"%{text}%")).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_all_products(include_inactive=False):
    conn = get_connection()
    w = "" if include_inactive else "WHERE p.active=1 "
    rows = conn.execute(f"SELECT p.*,s.name as supplier_name FROM products p LEFT JOIN suppliers s ON p.supplier_id=s.id {w}ORDER BY p.name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_low_stock_products():
    conn = get_connection()
    rows = conn.execute(
        "SELECT p.*,s.name as supplier_name FROM products p LEFT JOIN suppliers s ON p.supplier_id=s.id "
        "WHERE p.active=1 AND p.stock<=p.min_stock ORDER BY p.stock ASC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def create_product(barcode, name, category, cost_price, sale_price, stock, min_stock, supplier_id=None):
    conn = get_connection()
    # Si el codigo de barras ya existe pero pertenece a un producto eliminado
    # (desactivado), lo reactivamos y actualizamos sus datos en vez de
    # intentar insertar uno nuevo (la columna barcode es UNICA a nivel de
    # toda la tabla, sin importar si esta activo o no).
    existing = conn.execute("SELECT id,active FROM products WHERE barcode=?", (barcode,)).fetchone()
    if existing and existing["active"] == 0:
        conn.execute(
            "UPDATE products SET name=?,category=?,cost_price=?,sale_price=?,stock=?,min_stock=?,"
            "supplier_id=?,active=1 WHERE id=?",
            (name, category, cost_price, sale_price, stock, min_stock, supplier_id, existing["id"])
        )
        conn.commit(); conn.close()
        return existing["id"]
    if existing and existing["active"] == 1:
        conn.close()
        raise ValueError("UNIQUE constraint failed: ya existe un producto activo con ese codigo de barras.")
    c = conn.cursor()
    c.execute("INSERT INTO products(barcode,name,category,cost_price,sale_price,stock,min_stock,supplier_id,active,created_at) VALUES(?,?,?,?,?,?,?,?,1,?)",
                 (barcode,name,category,cost_price,sale_price,stock,min_stock,supplier_id,datetime.now().isoformat()))
    conn.commit(); new_id = c.lastrowid; conn.close()
    return new_id

def update_product(product_id, barcode, name, category, cost_price, sale_price, stock, min_stock, supplier_id=None):
    conn = get_connection()
    conn.execute("UPDATE products SET barcode=?,name=?,category=?,cost_price=?,sale_price=?,stock=?,min_stock=?,supplier_id=? WHERE id=?",
                 (barcode,name,category,cost_price,sale_price,stock,min_stock,supplier_id,product_id))
    conn.commit(); conn.close()

def adjust_stock(product_id, delta):
    conn = get_connection()
    conn.execute("UPDATE products SET stock=stock+? WHERE id=?",(delta,product_id))
    conn.commit(); conn.close()

def deactivate_product(product_id):
    conn = get_connection()
    conn.execute("UPDATE products SET active=0 WHERE id=?",(product_id,))
    conn.commit(); conn.close()

def get_distinct_categories():
    conn = get_connection()
    rows = conn.execute("SELECT DISTINCT category FROM products WHERE category IS NOT NULL AND category!='' ORDER BY category").fetchall()
    conn.close()
    return [r["category"] for r in rows]


# ── Clientes ─────────────────────────────────────────────────────────────────
def get_all_customers():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM customers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def search_customers(text):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? OR email LIKE ? ORDER BY name",
                        (f"%{text}%",f"%{text}%",f"%{text}%")).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def create_customer(name, phone, email, address):
    conn = get_connection()
    conn.execute("INSERT INTO customers(name,phone,email,address,created_at) VALUES(?,?,?,?,?)",
                 (name,phone,email,address,datetime.now().isoformat()))
    conn.commit(); conn.close()

def update_customer(customer_id, name, phone, email, address):
    conn = get_connection()
    conn.execute("UPDATE customers SET name=?,phone=?,email=?,address=? WHERE id=?",(name,phone,email,address,customer_id))
    conn.commit(); conn.close()

def delete_customer(customer_id):
    conn = get_connection()
    conn.execute("DELETE FROM customers WHERE id=?",(customer_id,))
    conn.commit(); conn.close()

def get_customer_purchase_history(customer_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM sales WHERE customer_id=? ORDER BY date DESC",(customer_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Ventas ───────────────────────────────────────────────────────────────────
def create_sale(user_id, customer_id, items, subtotal, discount, tax, total,
                payment_method, amount_paid, change_given, cash_register_id=None):
    conn = get_connection(); c = conn.cursor()
    c.execute("INSERT INTO sales(date,user_id,cash_register_id,customer_id,subtotal,discount,tax,total,"
              "payment_method,amount_paid,change_given,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,'completada')",
              (datetime.now().isoformat(),user_id,cash_register_id,customer_id,
               subtotal,discount,tax,total,payment_method,amount_paid,change_given))
    sale_id = c.lastrowid
    for item in items:
        c.execute("INSERT INTO sale_items(sale_id,product_id,product_name,quantity,unit_price,subtotal) VALUES(?,?,?,?,?,?)",
                  (sale_id,item["product_id"],item["product_name"],item["quantity"],item["unit_price"],item["subtotal"]))
        if item["product_id"]:
            c.execute("UPDATE products SET stock=stock-? WHERE id=?",(item["quantity"],item["product_id"]))
    conn.commit(); conn.close()
    return sale_id

def cancel_sale(sale_id):
    conn = get_connection(); c = conn.cursor()
    for item in c.execute("SELECT * FROM sale_items WHERE sale_id=?",(sale_id,)).fetchall():
        if item["product_id"]:
            c.execute("UPDATE products SET stock=stock+? WHERE id=?",(item["quantity"],item["product_id"]))
    c.execute("UPDATE sales SET status='cancelada' WHERE id=?",(sale_id,))
    conn.commit(); conn.close()

def get_sale(sale_id):
    conn = get_connection()
    sale  = conn.execute("SELECT * FROM sales WHERE id=?",(sale_id,)).fetchone()
    items = conn.execute("SELECT * FROM sale_items WHERE sale_id=?",(sale_id,)).fetchall()
    conn.close()
    return (dict(sale),[dict(i) for i in items]) if sale else (None,[])

def get_sales_between(date_from, date_to):
    conn = get_connection()
    rows = conn.execute(
        "SELECT s.*,u.full_name as cashier_name,c.name as customer_name "
        "FROM sales s LEFT JOIN users u ON s.user_id=u.id LEFT JOIN customers c ON s.customer_id=c.id "
        "WHERE date(s.date) BETWEEN date(?) AND date(?) ORDER BY s.date DESC",(date_from,date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_best_selling_products(date_from, date_to, limit=10):
    conn = get_connection()
    rows = conn.execute(
        "SELECT si.product_name,SUM(si.quantity) as total_qty,SUM(si.subtotal) as total_sold "
        "FROM sale_items si JOIN sales s ON si.sale_id=s.id "
        "WHERE date(s.date) BETWEEN date(?) AND date(?) AND s.status='completada' "
        "GROUP BY si.product_name ORDER BY total_qty DESC LIMIT ?",(date_from,date_to,limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_sales_summary(date_from, date_to):
    conn = get_connection()
    row = conn.execute(
        "SELECT COUNT(*) as num_sales,COALESCE(SUM(total),0) as total_revenue,"
        "COALESCE(SUM(tax),0) as total_tax,COALESCE(SUM(discount),0) as total_discount "
        "FROM sales WHERE date(date) BETWEEN date(?) AND date(?) AND status='completada'",(date_from,date_to)).fetchone()
    by_method = conn.execute(
        "SELECT payment_method,COUNT(*) as cnt,COALESCE(SUM(total),0) as total "
        "FROM sales WHERE date(date) BETWEEN date(?) AND date(?) AND status='completada' GROUP BY payment_method",
        (date_from,date_to)).fetchall()
    conn.close()
    return dict(row),[dict(r) for r in by_method]

def get_today_summary():
    today = datetime.now().strftime("%Y-%m-%d")
    conn  = get_connection()
    summary = conn.execute(
        "SELECT COUNT(*) as num_sales,COALESCE(SUM(total),0) as total_revenue,"
        "COALESCE(SUM(tax),0) as total_tax FROM sales WHERE date(date)=? AND status='completada'",(today,)).fetchone()
    last = conn.execute(
        "SELECT s.id,s.date,s.total,s.payment_method,u.full_name as cashier_name "
        "FROM sales s LEFT JOIN users u ON s.user_id=u.id "
        "WHERE date(s.date)=? AND s.status='completada' ORDER BY s.date DESC LIMIT 8",(today,)).fetchall()
    conn.close()
    return dict(summary),[dict(r) for r in last]


# ── Caja (por usuario) ───────────────────────────────────────────────────────
def get_open_cash_register(user_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM cash_register WHERE status='abierta' AND user_id=? ORDER BY id DESC LIMIT 1",(user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_open_cash_registers():
    conn = get_connection()
    rows = conn.execute(
        "SELECT cr.*,u.full_name as user_name FROM cash_register cr "
        "LEFT JOIN users u ON cr.user_id=u.id WHERE cr.status='abierta' ORDER BY cr.open_datetime").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def open_cash_register(user_id, opening_amount):
    conn = get_connection(); c = conn.cursor()
    c.execute("INSERT INTO cash_register(user_id,open_datetime,opening_amount,status) VALUES(?,?,?,'abierta')",
              (user_id,datetime.now().isoformat(),opening_amount))
    conn.commit(); rid = c.lastrowid; conn.close()
    return rid

def close_cash_register(register_id, closing_amount_actual, closed_by_user_id, notes=""):
    conn = get_connection()
    reg = conn.execute("SELECT * FROM cash_register WHERE id=?",(register_id,)).fetchone()
    cash_sales = conn.execute(
        "SELECT COALESCE(SUM(total),0) as t FROM sales "
        "WHERE cash_register_id=? AND status='completada' AND payment_method='Efectivo'",(register_id,)).fetchone()["t"]
    petty_exp  = conn.execute(
        "SELECT COALESCE(SUM(amount),0) as t FROM petty_cash WHERE cash_register_id=? AND amount<0",(register_id,)).fetchone()["t"]
    petty_inc  = conn.execute(
        "SELECT COALESCE(SUM(amount),0) as t FROM petty_cash WHERE cash_register_id=? AND amount>0",(register_id,)).fetchone()["t"]
    expected   = reg["opening_amount"] + cash_sales + petty_inc + petty_exp
    difference = closing_amount_actual - expected
    conn.execute(
        "UPDATE cash_register SET close_datetime=?,closing_amount_expected=?,closing_amount_actual=?,"
        "difference=?,notes=?,status='cerrada',closed_by_user_id=? WHERE id=?",
        (datetime.now().isoformat(),expected,closing_amount_actual,difference,notes,closed_by_user_id,register_id))
    conn.commit(); conn.close()
    return expected, difference

def get_cash_register(register_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT cr.*,u.full_name as user_name,u2.full_name as closed_by_name "
        "FROM cash_register cr LEFT JOIN users u ON cr.user_id=u.id "
        "LEFT JOIN users u2 ON cr.closed_by_user_id=u2.id WHERE cr.id=?",(register_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_cash_register_history(user_id=None, limit=30):
    conn = get_connection()
    if user_id is None:
        rows = conn.execute(
            "SELECT cr.*,u.full_name as user_name,u2.full_name as closed_by_name "
            "FROM cash_register cr LEFT JOIN users u ON cr.user_id=u.id "
            "LEFT JOIN users u2 ON cr.closed_by_user_id=u2.id ORDER BY cr.id DESC LIMIT ?",(limit,)).fetchall()
    else:
        rows = conn.execute(
            "SELECT cr.*,u.full_name as user_name,u2.full_name as closed_by_name "
            "FROM cash_register cr LEFT JOIN users u ON cr.user_id=u.id "
            "LEFT JOIN users u2 ON cr.closed_by_user_id=u2.id "
            "WHERE cr.user_id=? ORDER BY cr.id DESC LIMIT ?",(user_id,limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def clear_closed_cash_registers(user_id=None):
    conn = get_connection()
    if user_id is None:
        conn.execute("DELETE FROM cash_register WHERE status='cerrada'")
    else:
        conn.execute("DELETE FROM cash_register WHERE status='cerrada' AND user_id=?",(user_id,))
    conn.commit(); conn.close()


# ── Caja chica ───────────────────────────────────────────────────────────────
def add_petty_cash_movement(cash_register_id, user_id, concept, amount):
    conn = get_connection()
    conn.execute("INSERT INTO petty_cash(cash_register_id,user_id,date,concept,amount) VALUES(?,?,?,?,?)",
                 (cash_register_id,user_id,datetime.now().isoformat(),concept,amount))
    conn.commit(); conn.close()

def get_petty_cash_movements(cash_register_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT pc.*,u.full_name as user_name FROM petty_cash pc "
        "LEFT JOIN users u ON pc.user_id=u.id WHERE pc.cash_register_id=? ORDER BY pc.date",(cash_register_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_petty_cash_summary(cash_register_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN amount<0 THEN amount ELSE 0 END),0) as total_expenses,"
        "COALESCE(SUM(CASE WHEN amount>0 THEN amount ELSE 0 END),0) as total_income,"
        "COUNT(*) as num_movements FROM petty_cash WHERE cash_register_id=?",(cash_register_id,)).fetchone()
    conn.close()
    return dict(row)

def delete_petty_cash_movement(movement_id):
    conn = get_connection()
    conn.execute("DELETE FROM petty_cash WHERE id=?",(movement_id,))
    conn.commit(); conn.close()


# ── Reportes tecnicos ────────────────────────────────────────────────────────
def create_technical_report(user_id, title, observation):
    conn = get_connection(); c = conn.cursor()
    c.execute("INSERT INTO technical_reports(date,user_id,title,observation) VALUES(?,?,?,?)",
              (datetime.now().isoformat(),user_id,title,observation))
    conn.commit(); rid = c.lastrowid; conn.close()
    return rid

def get_all_technical_reports():
    conn = get_connection()
    rows = conn.execute(
        "SELECT tr.*,u.full_name as author_name FROM technical_reports tr "
        "LEFT JOIN users u ON tr.user_id=u.id ORDER BY tr.date DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_technical_report(report_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT tr.*,u.full_name as author_name FROM technical_reports tr "
        "LEFT JOIN users u ON tr.user_id=u.id WHERE tr.id=?",(report_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def delete_technical_report(report_id):
    conn = get_connection()
    conn.execute("DELETE FROM technical_reports WHERE id=?",(report_id,))
    conn.commit(); conn.close()


# ── Xbox / Renta por horas ───────────────────────────────────────────────────
def get_xbox_price_per_hour():
    return float(get_setting("xbox_price_per_hour", "20") or 20)

def set_xbox_price_per_hour(value):
    set_setting("xbox_price_per_hour", value)

def get_all_xbox_stations(include_inactive=False):
    conn = get_connection()
    if include_inactive:
        rows = conn.execute("SELECT * FROM xbox_stations ORDER BY id").fetchall()
    else:
        rows = conn.execute("SELECT * FROM xbox_stations WHERE active=1 ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def add_xbox_station(name):
    conn = get_connection(); c = conn.cursor()
    c.execute("INSERT INTO xbox_stations(name,active,created_at) VALUES(?,1,?)",
              (name, datetime.now().isoformat()))
    conn.commit(); sid = c.lastrowid; conn.close()
    return sid

def rename_xbox_station(station_id, name):
    conn = get_connection()
    conn.execute("UPDATE xbox_stations SET name=? WHERE id=?", (name, station_id))
    conn.commit(); conn.close()

def deactivate_xbox_station(station_id):
    conn = get_connection()
    conn.execute("UPDATE xbox_stations SET active=0 WHERE id=?", (station_id,))
    conn.commit(); conn.close()

def get_active_xbox_session(station_id):
    """Devuelve la sesion activa de una estacion, o None si esta libre."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM xbox_sessions WHERE station_id=? AND status='activa' ORDER BY id DESC LIMIT 1",
        (station_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_active_xbox_sessions():
    conn = get_connection()
    rows = conn.execute(
        "SELECT xs.*, st.name as station_name, u.full_name as user_name "
        "FROM xbox_sessions xs LEFT JOIN xbox_stations st ON xs.station_id=st.id "
        "LEFT JOIN users u ON xs.user_id=u.id WHERE xs.status='activa' ORDER BY xs.start_time").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def start_xbox_session(station_id, user_id, amount_paid, extra_minutes=0):
    """
    Inicia una sesion. El tiempo permitido se calcula automaticamente con el
    precio por hora vigente al momento de iniciar (si despues cambia el
    precio en Configuracion, las sesiones que ya estan corriendo NO se ven
    afectadas, solo las nuevas que se inicien).
    extra_minutes permite sumar minutos de cortesia/ajuste manual si se necesita.
    """
    price_per_hour = get_xbox_price_per_hour()
    minutes_allowed = (amount_paid / price_per_hour) * 60 if price_per_hour > 0 else 0
    minutes_allowed += extra_minutes
    conn = get_connection(); c = conn.cursor()
    c.execute(
        "INSERT INTO xbox_sessions(station_id,user_id,start_time,amount_paid,minutes_allowed,"
        "price_per_hour_used,status) VALUES(?,?,?,?,?,?,'activa')",
        (station_id, user_id, datetime.now().isoformat(), amount_paid, minutes_allowed, price_per_hour)
    )
    conn.commit(); sid = c.lastrowid; conn.close()
    return sid, minutes_allowed

def add_time_to_session(session_id, additional_amount):
    """Agrega tiempo a una sesion activa cuando el cliente paga mas (recarga)."""
    conn = get_connection()
    session = conn.execute("SELECT * FROM xbox_sessions WHERE id=?", (session_id,)).fetchone()
    price_per_hour = session["price_per_hour_used"] or get_xbox_price_per_hour()
    additional_minutes = (additional_amount / price_per_hour) * 60 if price_per_hour > 0 else 0
    conn.execute(
        "UPDATE xbox_sessions SET amount_paid=amount_paid+?, minutes_allowed=minutes_allowed+? WHERE id=?",
        (additional_amount, additional_minutes, session_id)
    )
    conn.commit(); conn.close()
    return additional_minutes

def end_xbox_session(session_id):
    conn = get_connection()
    conn.execute("UPDATE xbox_sessions SET end_time=?, status='finalizada' WHERE id=?",
                 (datetime.now().isoformat(), session_id))
    conn.commit(); conn.close()

def get_xbox_sessions_between(date_from, date_to):
    conn = get_connection()
    rows = conn.execute(
        "SELECT xs.*, st.name as station_name, u.full_name as user_name "
        "FROM xbox_sessions xs LEFT JOIN xbox_stations st ON xs.station_id=st.id "
        "LEFT JOIN users u ON xs.user_id=u.id "
        "WHERE date(xs.start_time) BETWEEN date(?) AND date(?) ORDER BY xs.start_time DESC",
        (date_from, date_to)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_xbox_revenue_today():
    today = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_paid),0) as total, COUNT(*) as cnt "
        "FROM xbox_sessions WHERE date(start_time)=?", (today,)).fetchone()
    conn.close()
    return dict(row)
