"""Phonebook - small Flask application backed by MySQL (RDS).

Configuration comes from environment variables (set by the systemd service on EC2):
  DB_HOST      RDS endpoint. If unset, the first line of dbserver.endpoint is used.
  DB_PASSWORD  required
  DB_USER      default: admin
  DB_NAME      default: phonebook
  DB_PORT      default: 3306
  APP_PORT     default: 80
"""
import os

import pymysql
from flask import Flask, request, render_template

app = Flask(__name__)

DEVELOPER_NAME = 'Yusuf Şahin'
ENDPOINT_FILE = '/home/ec2-user/phonebook/dbserver.endpoint'


def read_db_host():
    host = os.environ.get('DB_HOST')
    if host:
        return host.strip()
    with open(ENDPOINT_FILE, 'r', encoding='UTF-8') as endpoint_file:
        return endpoint_file.readline().strip()


def read_db_password():
    password = os.environ.get('DB_PASSWORD')
    if not password:
        raise RuntimeError('DB_PASSWORD environment variable is required')
    return password


DB_CONFIG = {
    'host': read_db_host(),
    'user': os.environ.get('DB_USER', 'admin'),
    'password': read_db_password(),
    'database': os.environ.get('DB_NAME', 'phonebook'),
    'port': int(os.environ.get('DB_PORT', '3306')),
    'charset': 'utf8mb4',
    'autocommit': True,
}


def run_query(query, params=(), fetch=None):
    """Run one parameterized query on its own connection.

    A new connection per call avoids stale/shared connections between threads
    and survives RDS restarts. fetch: None, 'one' or 'all'.
    """
    connection = pymysql.connect(**DB_CONFIG)
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            if fetch == 'all':
                return cursor.fetchall()
            if fetch == 'one':
                return cursor.fetchone()
            return None
    finally:
        connection.close()


def init_phonebook_db():
    run_query("""
        CREATE TABLE IF NOT EXISTS phonebook(
            id INT NOT NULL AUTO_INCREMENT,
            name VARCHAR(100) NOT NULL,
            number VARCHAR(100) NOT NULL,
            PRIMARY KEY (id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
    """)


def find_persons(keyword):
    """Return records whose name contains keyword, as a list of dictionaries."""
    rows = run_query(
        "SELECT id, name, number FROM phonebook WHERE name LIKE %s",
        (f"%{keyword.strip().lower()}%",),
        fetch='all',
    )
    persons = [{'id': row[0], 'name': row[1].strip().title(), 'number': row[2]} for row in rows]
    if len(persons) == 0:
        persons = [{'name': 'No Result', 'number': 'No Result'}]
    return persons


def insert_person(name, number):
    row = run_query(
        "SELECT id, name FROM phonebook WHERE name = %s",
        (name.strip().lower(),),
        fetch='one',
    )
    if row is not None:
        return f'Person with name {row[1].title()} already exits.'

    run_query(
        "INSERT INTO phonebook (name, number) VALUES (%s, %s)",
        (name.strip().lower(), number),
    )
    return f'Person {name.strip().title()} added to Phonebook successfully'


def update_person(name, number):
    row = run_query(
        "SELECT id, name FROM phonebook WHERE name = %s",
        (name.strip().lower(),),
        fetch='one',
    )
    if row is None:
        return f'Person with name {name.strip().title()} does not exist.'

    run_query("UPDATE phonebook SET number = %s WHERE id = %s", (number, row[0]))
    return f'Phone record of {name.strip().title()} is updated successfully'


def delete_person(name):
    row = run_query(
        "SELECT id, name FROM phonebook WHERE name = %s",
        (name.strip().lower(),),
        fetch='one',
    )
    if row is None:
        return f'Person with name {name.strip().title()} does not exist, no need to delete.'

    run_query("DELETE FROM phonebook WHERE id = %s", (row[0],))
    return f'Phone record of {name.strip().title()} is deleted from the phonebook successfully'


@app.route('/', methods=['GET', 'POST'])
def find_records():
    if request.method == 'POST':
        keyword = request.form['username']
        persons_app = find_persons(keyword)
        return render_template('index.html', persons_html=persons_app, keyword=keyword,
                               show_result=True, developer_name=DEVELOPER_NAME)
    return render_template('index.html', show_result=False, developer_name=DEVELOPER_NAME)


@app.route('/add', methods=['GET', 'POST'])
def add_record():
    if request.method == 'POST':
        name = request.form['username']
        if name is None or name.strip() == "":
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Name can not be empty',
                                   show_result=False, action_name='save', developer_name=DEVELOPER_NAME)
        elif name.isdecimal():
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Name of person should be text',
                                   show_result=False, action_name='save', developer_name=DEVELOPER_NAME)
        phone_number = request.form['phonenumber']
        if phone_number is None or phone_number.strip() == "":
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Phone number can not be empty',
                                   show_result=False, action_name='save', developer_name=DEVELOPER_NAME)
        elif not phone_number.isdecimal():
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Phone number should be in numeric format',
                                   show_result=False, action_name='save', developer_name=DEVELOPER_NAME)
        result_app = insert_person(name, phone_number)
        return render_template('add-update.html', show_result=True, result_html=result_app,
                               not_valid=False, action_name='save', developer_name=DEVELOPER_NAME)
    return render_template('add-update.html', show_result=False, not_valid=False,
                           action_name='save', developer_name=DEVELOPER_NAME)


@app.route('/update', methods=['GET', 'POST'])
def update_record():
    if request.method == 'POST':
        name = request.form['username']
        if name is None or name.strip() == "":
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Name can not be empty',
                                   show_result=False, action_name='update', developer_name=DEVELOPER_NAME)
        phone_number = request.form['phonenumber']
        if phone_number is None or phone_number.strip() == "":
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Phone number can not be empty',
                                   show_result=False, action_name='update', developer_name=DEVELOPER_NAME)
        elif not phone_number.isdecimal():
            return render_template('add-update.html', not_valid=True,
                                   message='Invalid input: Phone number should be in numeric format',
                                   show_result=False, action_name='update', developer_name=DEVELOPER_NAME)
        result_app = update_person(name, phone_number)
        return render_template('add-update.html', show_result=True, result_html=result_app,
                               not_valid=False, action_name='update', developer_name=DEVELOPER_NAME)
    return render_template('add-update.html', show_result=False, not_valid=False,
                           action_name='update', developer_name=DEVELOPER_NAME)


@app.route('/delete', methods=['GET', 'POST'])
def delete_record():
    if request.method == 'POST':
        name = request.form['username']
        if name is None or name.strip() == "":
            return render_template('delete.html', not_valid=True,
                                   message='Invalid input: Name can not be empty',
                                   show_result=False, developer_name=DEVELOPER_NAME)
        result_app = delete_person(name)
        return render_template('delete.html', show_result=True, result_html=result_app,
                               not_valid=False, developer_name=DEVELOPER_NAME)
    return render_template('delete.html', show_result=False, not_valid=False,
                           developer_name=DEVELOPER_NAME)


if __name__ == '__main__':
    init_phonebook_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('APP_PORT', '80')))