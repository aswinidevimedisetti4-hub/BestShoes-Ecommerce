"""
ShoesMart Backend — Flask + MySQL
Run:
    pip install flask flask-mysqldb werkzeug --break-system-packages
    (make sure MySQL is running and schema.sql has been imported)
    python app.py
"""
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import random
from pathlib import Path
import MySQLdb


DEFAULT_IMAGE = 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600&q=80'


def normalize_image_url(image_url):
    if not image_url:
        return DEFAULT_IMAGE
    image_url = str(image_url).strip()
    if image_url.startswith('http://') or image_url.startswith('https://'):
        return image_url
    return DEFAULT_IMAGE

app = Flask(__name__)
app.secret_key = "shoesmart_super_secret_key_2026"

# ── MySQL CONFIG — configurable through environment variables ──────
import os

app.config['MYSQL_HOST'] = os.environ.get('MYSQL_HOST', 'localhost')
app.config['MYSQL_PORT'] = int(os.environ.get('MYSQL_PORT', '3306'))
app.config['MYSQL_USER'] = os.environ.get('MYSQL_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.environ.get('MYSQL_PASSWORD', 'Bestshoes123')
app.config['MYSQL_DB'] = os.environ.get('MYSQL_DB', 'shoesmart')
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'


def initialize_database():
    schema_path = Path(__file__).with_name('schema.sql')
    if not schema_path.exists():
        return

    try:
        conn = MySQLdb.connect(
            host=app.config['MYSQL_HOST'],
            port=app.config['MYSQL_PORT'],
            user=app.config['MYSQL_USER'],
            password=app.config['MYSQL_PASSWORD'],
            connect_timeout=5,
        )
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{app.config['MYSQL_DB']}`")
            cur.execute(f"USE `{app.config['MYSQL_DB']}`")
            cur.execute("SHOW TABLES LIKE 'users'")
            if cur.fetchone():
                return

            sql_text = schema_path.read_text(encoding='utf-8')
            for statement in sql_text.split(';'):
                statement = statement.strip()
                if not statement:
                    continue
                if statement.startswith('--'):
                    continue
                cur.execute(statement)
        conn.commit()
        app.logger.info("Initialized MySQL schema from %s", schema_path)
    except Exception as exc:
        app.logger.warning("MySQL initialization skipped: %s", exc)
    finally:
        try:
            conn.close()
        except Exception:
            pass


initialize_database()
mysql = MySQL(app)


# ════════════════════════════════════════════════════════════
# HELPERS
# ════════════════════════════════════════════════════════════
@app.context_processor
def inject_globals():
    cart = session.get('cart', [])
    return {
        'logged_in': is_logged_in(),
        'current_user_name': session.get('user_name', ''),
        'current_user_role': session.get('user_role', 'user'),
        'cart_count': len(cart),
        'is_admin_user': session.get('user_role') == 'admin',
        'default_image': DEFAULT_IMAGE,
        'normalize_image_url': normalize_image_url,
    }


def is_logged_in():
    return 'user_id' in session

def current_user_id():
    return session.get('user_id')

def login_required(f):
    from functools import wraps
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not is_logged_in():
            flash('Please login to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper

def generate_order_number():
    today = datetime.now().strftime('%Y%m%d')
    rand = random.randint(100, 999)
    return f"SM{today}{rand}"


# ════════════════════════════════════════════════════════════
# HOME / PRODUCT LISTING
# ════════════════════════════════════════════════════════════
@app.route('/')
def home():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM products ORDER BY created_at DESC LIMIT 8")
    products = cur.fetchall()
    cur.close()
    for product in products:
        product['image_url'] = normalize_image_url(product.get('image_url'))
    return render_template('index.html', products=products, logged_in=is_logged_in())


@app.route('/products')
def products():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM products ORDER BY created_at DESC")
    products = cur.fetchall()
    cur.close()
    for product in products:
        product['image_url'] = normalize_image_url(product.get('image_url'))
    return render_template('products.html', products=products, logged_in=is_logged_in())


@app.route('/category/<cat_name>')
def category(cat_name):
    sub = request.args.get('sub', 'all')
    cur = mysql.connection.cursor()
    if sub == 'all':
        cur.execute("SELECT * FROM products WHERE category=%s", (cat_name,))
    else:
        cur.execute("SELECT * FROM products WHERE category=%s AND subcategory=%s", (cat_name, sub))
    products = cur.fetchall()
    cur.close()
    for product in products:
        product['image_url'] = normalize_image_url(product.get('image_url'))
    return render_template('category.html', products=products, category=cat_name, sub=sub, logged_in=is_logged_in())


@app.route('/product/<int:product_id>')
def product_detail(product_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM products WHERE id=%s", (product_id,))
    product = cur.fetchone()
    cur.close()
    if not product:
        return "Product not found", 404
    product['image_url'] = normalize_image_url(product.get('image_url'))
    return render_template('product_detail.html', p=product, logged_in=is_logged_in())


# ════════════════════════════════════════════════════════════
# AUTHENTICATION — SIGNUP / LOGIN / LOGOUT
# ════════════════════════════════════════════════════════════
@app.route('/signup', methods=['GET', 'POST'])
@app.route('/register', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password', '')

        # ── VALIDATION RULES ──────────────────────────────
        errors = []
        if len(first_name) < 2:
            errors.append("First name must be at least 2 characters.")
        if len(last_name) < 1:
            errors.append("Last name is required.")
        if '@' not in email or '.' not in email:
            errors.append("Enter a valid email address.")
        if len(phone) != 10 or not phone.isdigit():
            errors.append("Phone number must be exactly 10 digits.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")

        cur = mysql.connection.cursor()
        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cur.fetchone():
            errors.append("An account with this email already exists.")

        if errors:
            cur.close()
            for e in errors:
                flash(e, 'error')
            return render_template('register.html')

        # ── CREATE USER ────────────────────────────────────
        password_hash = generate_password_hash(password)
        cur.execute(
            "INSERT INTO users (first_name, last_name, email, phone, password_hash) VALUES (%s,%s,%s,%s,%s)",
            (first_name, last_name, email, phone, password_hash)
        )
        mysql.connection.commit()
        user_id = cur.lastrowid
        cur.close()

        # auto-login after signup
        session['user_id'] = user_id
        session['user_name'] = f"{first_name} {last_name}"
        flash('Account created successfully! Welcome to ShoesMart.', 'success')
        return redirect(url_for('home'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cur.fetchone()
        cur.close()

        if not user or not check_password_hash(user['password_hash'], password):
            flash('Invalid email or password.', 'error')
            return render_template('login.html')

        # ── SESSION-BASED AUTH ──────────────────────────────
        session['user_id'] = user['id']
        session['user_name'] = f"{user['first_name']} {user['last_name']}"
        session['user_role'] = user['role']
        flash(f"Welcome back, {user['first_name']}!", 'success')
        return redirect(url_for('home'))

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'success')
    return redirect(url_for('home'))


# ════════════════════════════════════════════════════════════
# WISHLIST — "Unlimited Holds" (unlimited items, no expiry)
# ════════════════════════════════════════════════════════════
@app.route('/wishlist')
@login_required
def wishlist():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.* FROM wishlist w
        JOIN products p ON w.product_id = p.id
        WHERE w.user_id = %s
        ORDER BY w.added_at DESC
    """, (current_user_id(),))
    items = cur.fetchall()
    cur.close()
    return render_template('wishlist.html', items=items, logged_in=True)


@app.route('/wishlist/add/<int:product_id>', methods=['POST'])
@login_required
def wishlist_add(product_id):
    cur = mysql.connection.cursor()
    # business rule: unlimited items allowed, UNIQUE KEY prevents duplicates
    cur.execute(
        "INSERT IGNORE INTO wishlist (user_id, product_id) VALUES (%s,%s)",
        (current_user_id(), product_id)
    )
    mysql.connection.commit()
    cur.execute("SELECT COUNT(*) as cnt FROM wishlist WHERE user_id=%s", (current_user_id(),))
    count = cur.fetchone()['cnt']
    cur.close()
    return jsonify({"success": True, "count": count})


@app.route('/wishlist/remove/<int:product_id>', methods=['POST'])
@login_required
def wishlist_remove(product_id):
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM wishlist WHERE user_id=%s AND product_id=%s", (current_user_id(), product_id))
    mysql.connection.commit()
    cur.close()
    return jsonify({"success": True})


# ════════════════════════════════════════════════════════════
# CART (session-based, not DB — simpler for checkout flow)
# ════════════════════════════════════════════════════════════
def get_cart():
    return session.get('cart', [])

def save_cart(cart):
    session['cart'] = cart

@app.route('/cart/add', methods=['POST'])
def cart_add():
    data = request.get_json()
    cart = get_cart()
    cart.append({
        "product_id": data['product_id'],
        "name": data['name'],
        "price": float(data['price']),
        "img": data['img'],
        "size": data['size']
    })
    save_cart(cart)
    return jsonify({"success": True, "count": len(cart)})

@app.route('/cart')
def cart_page():
    cart = get_cart()
    subtotal = sum(item['price'] for item in cart)
    return render_template('cart.html', cart=cart, subtotal=subtotal, logged_in=is_logged_in())

@app.route('/cart/remove/<int:index>')
def cart_remove(index):
    cart = get_cart()
    if 0 <= index < len(cart):
        cart.pop(index)
    save_cart(cart)
    return redirect(url_for('cart_page'))


# ════════════════════════════════════════════════════════════
# PAYMENT / CHECKOUT SECTION
# ════════════════════════════════════════════════════════════
@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    cart = get_cart()
    if not cart:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('cart_page'))

    subtotal = sum(item['price'] for item in cart)
    delivery_fee = 0 if subtotal >= 1999 else 99
    total = subtotal + delivery_fee

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        city = request.form.get('city', '').strip()
        pincode = request.form.get('pincode', '').strip()
        state = request.form.get('state', '').strip()
        payment_method = request.form.get('payment_method', 'COD')

        # ── VALIDATION ──────────────────────────────────────
        errors = []
        if len(full_name) < 3:
            errors.append("Full name is required.")
        if len(phone) != 10 or not phone.isdigit():
            errors.append("Enter a valid 10-digit phone number.")
        if len(pincode) != 6 or not pincode.isdigit():
            errors.append("Enter a valid 6-digit pincode.")
        if len(address) < 10:
            errors.append("Please enter a complete address.")

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('checkout.html', cart=cart, subtotal=subtotal,
                                    delivery_fee=delivery_fee, total=total, logged_in=True)

        # ── CREATE ORDER IN DATABASE ─────────────────────────
        order_number = generate_order_number()
        # UI-only payment: COD = pending, others = simulated "paid" instantly
        payment_status = 'pending' if payment_method == 'COD' else 'paid'

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO orders
            (user_id, order_number, full_name, email, phone, address, city, pincode, state,
             payment_method, payment_status, subtotal, delivery_fee, total)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (current_user_id(), order_number, full_name, email, phone, address, city, pincode,
              state, payment_method, payment_status, subtotal, delivery_fee, total))
        mysql.connection.commit()
        order_id = cur.lastrowid

        for item in cart:
            cur.execute("""
                INSERT INTO order_items (order_id, product_id, product_name, size, price, quantity)
                VALUES (%s,%s,%s,%s,%s,1)
            """, (order_id, item['product_id'], item['name'], item['size'], item['price']))
        mysql.connection.commit()
        cur.close()

        # clear cart, store last order id for invoice page
        save_cart([])
        session['last_order_id'] = order_id

        return redirect(url_for('order_success', order_id=order_id))

    return render_template('checkout.html', cart=cart, subtotal=subtotal,
                            delivery_fee=delivery_fee, total=total, logged_in=True)


@app.route('/order/success/<int:order_id>')
@login_required
def order_success(order_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM orders WHERE id=%s AND user_id=%s", (order_id, current_user_id()))
    order = cur.fetchone()
    cur.close()
    if not order:
        return redirect(url_for('home'))
    return render_template('order_success.html', order=order)


@app.route('/invoice/<int:order_id>')
@login_required
def invoice(order_id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM orders WHERE id=%s AND user_id=%s", (order_id, current_user_id()))
    order = cur.fetchone()
    cur.execute("SELECT * FROM order_items WHERE order_id=%s", (order_id,))
    items = cur.fetchall()
    cur.close()
    if not order:
        return redirect(url_for('home'))
    return render_template('invoice.html', order=order, items=items)


@app.route('/orders')
@login_required
def order_history():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM orders WHERE user_id=%s ORDER BY created_at DESC", (current_user_id(),))
    orders = cur.fetchall()
    cur.close()
    return render_template('order_history.html', orders=orders, logged_in=True)


@app.route('/order')
@login_required
def order_page():
    return redirect(url_for('order_history'))


# ════════════════════════════════════════════════════════════
# CREATE PAGE — Admin Add Product (full field validation)
# ════════════════════════════════════════════════════════════
@app.route('/admin/create-product', methods=['GET', 'POST'])
@login_required
def create_product():
    if session.get('user_role') != 'admin':
        flash('Admin access required.', 'error')
        return redirect(url_for('home'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        brand = request.form.get('brand', '').strip()
        category = request.form.get('category', '')
        subcategory = request.form.get('subcategory', '').strip()
        price = request.form.get('price', '')
        old_price = request.form.get('old_price', '')
        description = request.form.get('description', '').strip()
        image_url = request.form.get('image_url', '').strip()
        sizes = request.form.getlist('sizes')  # checkboxes
        stock_qty = request.form.get('stock_qty', '0')

        # ── FIELD VALIDATION RULES ───────────────────────────
        errors = []
        if len(name) < 3:
            errors.append("Product name must be at least 3 characters.")
        if len(brand) < 2:
            errors.append("Brand name is required.")
        if category not in ('men', 'women', 'kids'):
            errors.append("Select a valid category.")
        allowed_subcategories = {
            'Sneakers', 'Loafers', 'Boat shoes', 'Espadrilles',
            'Oxfords', 'Derby shoes', 'Brogues', 'Monk straps',
            'Chelsea boots', 'Chukka boots', 'Combat boots', 'Work boots',
            'Running shoes', 'Basketball shoes', 'Training shoes', 'Football/soccer cleats', 'Hiking shoes',
            'Flip-flops', 'Slides', 'Sport sandals'
        }
        if not subcategory or subcategory not in allowed_subcategories:
            errors.append("Select a valid subcategory.")
        try:
            price_val = float(price)
            if price_val <= 0:
                errors.append("Price must be greater than 0.")
        except ValueError:
            errors.append("Price must be a valid number.")
            price_val = 0
        if old_price:
            try:
                old_price_val = float(old_price)
                if old_price_val < price_val:
                    errors.append("Old price must be greater than current price.")
            except ValueError:
                errors.append("Old price must be a valid number.")
                old_price_val = None
        else:
            old_price_val = None
        if not image_url.startswith('http'):
            errors.append("Image URL must be a valid link starting with http.")
        if not sizes:
            errors.append("Select at least one available size.")
        try:
            stock_val = int(stock_qty)
            if stock_val < 0:
                errors.append("Stock quantity cannot be negative.")
        except ValueError:
            errors.append("Stock quantity must be a whole number.")
            stock_val = 0

        if errors:
            for e in errors:
                flash(e, 'error')
            return render_template('create_product.html')

        # ── INSERT INTO DATABASE ─────────────────────────────
        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO products (name, brand, category, subcategory, price, old_price,
                                   description, image_url, sizes_available, stock_qty)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (name, brand, category, subcategory, price_val, old_price_val,
              description, image_url, ','.join(sizes), stock_val))
        mysql.connection.commit()
        cur.close()

        flash(f'Product "{name}" created successfully!', 'success')
        return redirect(url_for('home'))

    return render_template('create_product.html')


@app.route('/admin')
@login_required
def admin_home():
    return redirect(url_for('create_product'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)