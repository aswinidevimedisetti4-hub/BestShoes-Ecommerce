import re
import sys
import time
from urllib.parse import urlparse

from app import app, mysql


def fail(message):
    print(f'FAIL: {message}')
    sys.exit(1)


def ok(message):
    print(f'OK: {message}')


def assert_status(response, expected, label):
    if response.status_code != expected:
        fail(f'{label}: expected {expected}, got {response.status_code}')
    ok(f'{label} -> {response.status_code}')


email = f"smoke_{int(time.time())}@example.com"
password = "SmokePass123!"
first_name = "Smoke"
last_name = "Tester"
phone = "9876543210"

with app.test_request_context('/'):
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name, image_url, price, sizes_available FROM products ORDER BY created_at DESC LIMIT 1")
    product = cur.fetchone()
    if not product:
        fail('No products found in the database')
    product_id = product['id']
    product_size = product['sizes_available'].split(',')[0].strip()
    product_name = product['name']
    product_price = float(product['price'])
    product_image = product['image_url']
    cur.execute("DELETE FROM users WHERE email=%s", (email,))
    mysql.connection.commit()
    cur.close()
    ok(f'Using product {product_id} / {product_name} / size {product_size}')

    client = app.test_client()

    resp = client.get('/')
    assert_status(resp, 200, 'home page')
    if b'ShoesMart' not in resp.data:
        fail('home page did not render ShoesMart markup')

    resp = client.get('/register')
    assert_status(resp, 200, 'register page')
    if b'Create Account' not in resp.data:
        fail('register page did not render correctly')

    resp = client.post('/register', data={
        'first_name': first_name,
        'last_name': last_name,
        'email': email,
        'phone': phone,
        'password': password,
    }, follow_redirects=False)
    if resp.status_code not in (302, 303):
        fail(f'register submit expected redirect, got {resp.status_code}')
    ok('register submit -> redirect')

    resp = client.get('/products')
    assert_status(resp, 200, 'products listing')
    if product_name.encode() not in resp.data:
        fail('products listing does not include product data')

    resp = client.get(f'/product/{product_id}')
    assert_status(resp, 200, 'product detail')
    if product_name.encode() not in resp.data:
        fail('product detail page does not include product name')

    resp = client.post('/wishlist/add/%s' % product_id)
    assert_status(resp, 200, 'wishlist add')
    if b'"success":true' not in resp.data.lower():
        fail('wishlist add did not return success JSON')

    resp = client.post('/cart/add', json={
        'product_id': product_id,
        'name': product_name,
        'price': product_price,
        'img': product_image,
        'size': product_size,
    })
    assert_status(resp, 200, 'cart add')
    if b'"success":true' not in resp.data.lower():
        fail('cart add did not return success JSON')

    resp = client.get('/cart')
    assert_status(resp, 200, 'cart page')
    if product_name.encode() not in resp.data:
        fail('cart page does not show added product')

    resp = client.get('/checkout')
    assert_status(resp, 200, 'checkout page')
    if b'Delivery Details' not in resp.data:
        fail('checkout template did not render correctly')

    checkout_form = {
        'full_name': f'{first_name} {last_name}',
        'email': email,
        'phone': phone,
        'address': '221 Smoke Test Street, Test Area',
        'city': 'Test City',
        'pincode': '533001',
        'state': 'Andhra Pradesh',
        'payment_method': 'COD',
    }
    resp = client.post('/checkout', data=checkout_form, follow_redirects=False)
    if resp.status_code not in (302, 303):
        fail(f'checkout submit expected redirect, got {resp.status_code}')
    location = resp.headers.get('Location', '')
    if '/order/success/' not in location:
        fail(f'checkout redirect did not point to order success: {location}')
    ok(f'checkout submit -> redirect to {location}')

    parsed = urlparse(location)
    order_id_match = re.search(r'/order/success/(\d+)', parsed.path)
    if not order_id_match:
        fail(f'could not parse order id from {location}')
    order_id = int(order_id_match.group(1))
    ok(f'created order id {order_id}')

    resp = client.get(location)
    assert_status(resp, 200, 'order success page')
    if b'Order Placed Successfully' not in resp.data:
        fail('order success page did not render correctly')

    resp = client.get(f'/invoice/{order_id}')
    assert_status(resp, 200, 'invoice page')
    if b'Invoice #' not in resp.data:
        fail('invoice page did not render correctly')

    resp = client.get('/orders')
    assert_status(resp, 200, 'order history page')
    if b'My Orders' not in resp.data:
        fail('order history page did not render correctly')

    resp = client.get('/logout', follow_redirects=False)
    if resp.status_code not in (302, 303):
        fail(f'logout expected redirect, got {resp.status_code}')
    ok('logout -> redirect')

    resp = client.post('/login', data={'email': email, 'password': password}, follow_redirects=False)
    if resp.status_code not in (302, 303):
        fail(f'login expected redirect, got {resp.status_code}')
    ok('login submit -> redirect')

    resp = client.get('/admin')
    if resp.status_code not in (302, 303):
        fail(f'admin route expected redirect for non-admin user, got {resp.status_code}')
    ok('admin route reachable')

    cur = mysql.connection.cursor()
    cur.execute('DELETE FROM users WHERE email=%s', (email,))
    mysql.connection.commit()
    cur.close()
    ok('cleanup complete')

    print('SMOKE TEST PASSED')
