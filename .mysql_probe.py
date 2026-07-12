import pymysql

try:
    conn = pymysql.connect(
        host='localhost',
        user='root',
        password='Bestshoes123',
        database='shoesmart',
        connect_timeout=5,
        read_timeout=5,
        write_timeout=5,
    )
    print('connected')
    with conn.cursor() as cur:
        cur.execute('SELECT COUNT(*) FROM products')
        print('products', cur.fetchone()[0])
    conn.close()
except Exception as exc:
    print(type(exc).__name__, exc)
