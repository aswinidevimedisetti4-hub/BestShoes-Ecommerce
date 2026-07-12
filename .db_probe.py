from app import app, mysql

print('before')
with app.test_request_context('/'):
    print('in-ctx')
    cur = mysql.connection.cursor()
    print('cursor-ok')
    cur.close()
print('done')
