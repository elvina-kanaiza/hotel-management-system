from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'olliad_hms_secret'
DB = 'olliad.db'


login_manager = LoginManager(app)
login_manager.login_view = 'login'          
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'error'


class User(UserMixin):
    def __init__(self, user_id, username, role):
        self.id = user_id
        self.username = username
        self.role = role


@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    row = conn.execute('SELECT * FROM users WHERE user_id=?', (user_id,)).fetchone()
    conn.close()
    if row:
        return User(row['user_id'], row['username'], row['role'])
    return None



def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


@app.context_processor
def inject_now():
    return {'now': datetime.now().strftime('%d %b %Y')}



def init_db():
    conn = get_db()
    c = conn.cursor()

    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'staff'
    )''')

    
    c.execute('SELECT COUNT(*) FROM users')
    if c.fetchone()[0] == 0:
        c.execute(
            'INSERT INTO users (username, password_hash, role) VALUES (?,?,?)',
            ('admin', generate_password_hash('admin123'), 'admin')
        )

    c.execute('''CREATE TABLE IF NOT EXISTS guests (
        guest_id INTEGER PRIMARY KEY AUTOINCREMENT,
        national_id TEXT UNIQUE NOT NULL,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS rooms (
        room_id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_number TEXT UNIQUE NOT NULL,
        room_type TEXT NOT NULL,
        floor INTEGER,
        price REAL NOT NULL,
        status TEXT DEFAULT 'available'
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS reservations (
        reserve_id INTEGER PRIMARY KEY AUTOINCREMENT,
        guest_id INTEGER,
        room_id INTEGER,
        check_in TEXT NOT NULL,
        check_out TEXT NOT NULL,
        status TEXT DEFAULT 'confirmed',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(guest_id) REFERENCES guests(guest_id),
        FOREIGN KEY(room_id) REFERENCES rooms(room_id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS payments (
        payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
        reserve_id INTEGER,
        amount REAL NOT NULL,
        payment_method TEXT NOT NULL,
        payment_date TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(reserve_id) REFERENCES reservations(reserve_id)
    )''')

    
    c.execute('SELECT COUNT(*) FROM rooms')
    if c.fetchone()[0] == 0:
        rooms = []
        for floor in range(1, 11):
            for r in range(1, 12):
                num = f"{floor}{str(r).zfill(2)}"
                rtype = 'Deluxe Suite' if r <= 2 else 'Standard'
                price = 8500.0 if rtype == 'Deluxe Suite' else 4500.0
                rooms.append((num, rtype, floor, price, 'available'))
        c.executemany(
            'INSERT INTO rooms (room_number, room_type, floor, price, status) VALUES (?,?,?,?,?)',
            rooms
        )

    conn.commit()
    conn.close()



@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        conn = get_db()
        row = conn.execute(
            'SELECT * FROM users WHERE username=?', (username,)
        ).fetchone()
        conn.close()
        if row and check_password_hash(row['password_hash'], password):
            login_user(User(row['user_id'], row['username'], row['role']))
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        flash('Invalid username or password.', 'error')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))



@app.route('/')
@login_required
def dashboard():
    conn = get_db()
    total_rooms = conn.execute('SELECT COUNT(*) FROM rooms').fetchone()[0]
    available = conn.execute("SELECT COUNT(*) FROM rooms WHERE status='available'").fetchone()[0]
    occupied = conn.execute("SELECT COUNT(*) FROM rooms WHERE status='occupied'").fetchone()[0]
    total_guests = conn.execute('SELECT COUNT(*) FROM guests').fetchone()[0]
    total_reservations = conn.execute('SELECT COUNT(*) FROM reservations').fetchone()[0]
    revenue = conn.execute('SELECT COALESCE(SUM(amount),0) FROM payments').fetchone()[0]
    recent_res = conn.execute('''
        SELECT r.reserve_id, g.first_name||" "||g.last_name AS guest,
               ro.room_number, r.check_in, r.check_out, r.status
        FROM reservations r
        JOIN guests g ON r.guest_id=g.guest_id
        JOIN rooms ro ON r.room_id=ro.room_id
        ORDER BY r.created_at DESC LIMIT 5
    ''').fetchall()
    conn.close()
    return render_template('dashboard.html',
        total_rooms=total_rooms, available=available, occupied=occupied,
        total_guests=total_guests, total_reservations=total_reservations,
        revenue=revenue, recent_res=recent_res)



@app.route('/guests')
@login_required
def guests():
    conn = get_db()
    rows = conn.execute('SELECT * FROM guests ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('guests.html', guests=rows)


@app.route('/guests/add', methods=['GET', 'POST'])
@login_required
def add_guest():
    if request.method == 'POST':
        try:
            conn = get_db()
            conn.execute(
                'INSERT INTO guests (national_id, first_name, last_name, email, phone) VALUES (?,?,?,?,?)',
                (request.form['national_id'], request.form['first_name'],
                 request.form['last_name'], request.form['email'], request.form['phone'])
            )
            conn.commit()
            conn.close()
            flash('Guest registered successfully.', 'success')
            return redirect(url_for('guests'))
        except sqlite3.IntegrityError:
            flash('National ID already exists.', 'error')
    return render_template('guest_form.html')



@app.route('/rooms')
@login_required
def rooms():
    conn = get_db()
    floor_filter = request.args.get('floor', '')
    type_filter = request.args.get('type', '')
    status_filter = request.args.get('status', '')
    query = 'SELECT * FROM rooms WHERE 1=1'
    params = []
    if floor_filter:
        query += ' AND floor=?'; params.append(floor_filter)
    if type_filter:
        query += ' AND room_type=?'; params.append(type_filter)
    if status_filter:
        query += ' AND status=?'; params.append(status_filter)
    query += ' ORDER BY floor, room_number'
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return render_template('rooms.html', rooms=rows,
        floor_filter=floor_filter, type_filter=type_filter, status_filter=status_filter)


@app.route('/rooms/<int:room_id>/status', methods=['POST'])
@login_required
def update_room_status(room_id):
    new_status = request.form['status']
    conn = get_db()
    conn.execute('UPDATE rooms SET status=? WHERE room_id=?', (new_status, room_id))
    conn.commit()
    conn.close()
    flash('Room status updated.', 'success')
    return redirect(url_for('rooms'))



@app.route('/reservations')
@login_required
def reservations():
    conn = get_db()
    rows = conn.execute('''
        SELECT r.reserve_id, g.first_name||" "||g.last_name AS guest,
               ro.room_number, ro.room_type, r.check_in, r.check_out, r.status
        FROM reservations r
        JOIN guests g ON r.guest_id=g.guest_id
        JOIN rooms ro ON r.room_id=ro.room_id
        ORDER BY r.created_at DESC
    ''').fetchall()
    conn.close()
    return render_template('reservations.html', reservations=rows)


@app.route('/reservations/new', methods=['GET', 'POST'])
@login_required
def new_reservation():
    conn = get_db()
    if request.method == 'POST':
        guest_id = request.form['guest_id']
        room_id = request.form['room_id']
        check_in = request.form['check_in']
        check_out = request.form['check_out']
        if check_in >= check_out:
            flash('Check-out must be after check-in.', 'error')
        else:
            conn.execute(
                'INSERT INTO reservations (guest_id, room_id, check_in, check_out) VALUES (?,?,?,?)',
                (guest_id, room_id, check_in, check_out)
            )
            conn.execute("UPDATE rooms SET status='occupied' WHERE room_id=?", (room_id,))
            conn.commit()
            flash('Reservation created.', 'success')
            conn.close()
            return redirect(url_for('reservations'))
    guests_list = conn.execute(
        'SELECT guest_id, first_name||" "||last_name AS name FROM guests'
    ).fetchall()
    avail_rooms = conn.execute(
        "SELECT room_id, room_number, room_type, price FROM rooms WHERE status='available'"
    ).fetchall()
    conn.close()
    return render_template('reservation_form.html', guests=guests_list, rooms=avail_rooms)


@app.route('/reservations/<int:res_id>/checkout', methods=['POST'])
@login_required
def checkout(res_id):
    conn = get_db()
    res = conn.execute('SELECT * FROM reservations WHERE reserve_id=?', (res_id,)).fetchone()
    if res:
        conn.execute("UPDATE reservations SET status='checked_out' WHERE reserve_id=?", (res_id,))
        conn.execute("UPDATE rooms SET status='available' WHERE room_id=?", (res['room_id'],))
        conn.commit()
        flash('Guest checked out successfully.', 'success')
    conn.close()
    return redirect(url_for('reservations'))



@app.route('/billing')
@login_required
def billing():
    conn = get_db()
    rows = conn.execute('''
        SELECT p.payment_id, g.first_name||" "||g.last_name AS guest,
               ro.room_number, p.amount, p.payment_method, p.payment_date
        FROM payments p
        JOIN reservations r ON p.reserve_id=r.reserve_id
        JOIN guests g ON r.guest_id=g.guest_id
        JOIN rooms ro ON r.room_id=ro.room_id
        ORDER BY p.payment_date DESC
    ''').fetchall()
    conn.close()
    return render_template('billing.html', payments=rows)


@app.route('/billing/new', methods=['GET', 'POST'])
@login_required
def new_payment():
    conn = get_db()
    if request.method == 'POST':
        conn.execute(
            'INSERT INTO payments (reserve_id, amount, payment_method) VALUES (?,?,?)',
            (request.form['reserve_id'], request.form['amount'], request.form['payment_method'])
        )
        conn.commit()
        flash('Payment recorded.', 'success')
        conn.close()
        return redirect(url_for('billing'))
    res_list = conn.execute('''
        SELECT r.reserve_id, g.first_name||" "||g.last_name AS guest, ro.room_number,
               ro.price, r.check_in, r.check_out
        FROM reservations r
        JOIN guests g ON r.guest_id=g.guest_id
        JOIN rooms ro ON r.room_id=ro.room_id
        WHERE r.status != 'cancelled'
        ORDER BY r.created_at DESC
    ''').fetchall()
    conn.close()
    return render_template('payment_form.html', reservations=res_list)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)