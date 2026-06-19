import sqlite3
import os
from werkzeug.security import generate_password_hash
from datetime import datetime, timedelta

def get_db_connection(db_path):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db(db_path):
    db_dir = os.path.dirname(db_path)
    if not os.path.exists(db_dir):
        os.makedirs(db_dir)

    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    # Admins Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL
    )
    ''')

    # Categories Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT
    )
    ''')

    # Books Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        isbn TEXT UNIQUE NOT NULL,
        publisher TEXT,
        category_id INTEGER,
        edition TEXT,
        year INTEGER,
        total_copies INTEGER NOT NULL DEFAULT 1,
        available_copies INTEGER NOT NULL DEFAULT 1,
        shelf_location TEXT,
        FOREIGN KEY (category_id) REFERENCES categories (id) ON DELETE SET NULL
    )
    ''')

    # Members Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT,
        address TEXT,
        membership_type TEXT CHECK(membership_type IN ('Student', 'Faculty', 'Public')),
        join_date TEXT NOT NULL,
        expiry_date TEXT NOT NULL,
        status TEXT CHECK(status IN ('Active', 'Expired', 'Suspended')) DEFAULT 'Active'
    )
    ''')

    # Book Issues Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS book_issues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id INTEGER,
        book_id INTEGER,
        issue_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        status TEXT CHECK(status IN ('Issued', 'Returned', 'Renewed')) DEFAULT 'Issued',
        FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE,
        FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE CASCADE
    )
    ''')

    # Fines Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS fines (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        issue_id INTEGER,
        amount REAL NOT NULL DEFAULT 0.0,
        status TEXT CHECK(status IN ('Unpaid', 'Paid')) DEFAULT 'Unpaid',
        paid_date TEXT,
        FOREIGN KEY (issue_id) REFERENCES book_issues (id) ON DELETE CASCADE
    )
    ''')

    # Reservations Table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS reservations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        member_id INTEGER,
        book_id INTEGER,
        reservation_date TEXT NOT NULL,
        status TEXT CHECK(status IN ('Pending', 'Fulfilled', 'Cancelled')) DEFAULT 'Pending',
        FOREIGN KEY (member_id) REFERENCES members (id) ON DELETE CASCADE,
        FOREIGN KEY (book_id) REFERENCES books (id) ON DELETE CASCADE
    )
    ''')

    conn.commit()
    seed_data(conn)
    conn.close()

def seed_data(conn):
    cursor = conn.cursor()

    # 1. Seed Admin
    cursor.execute("SELECT COUNT(*) FROM admins")
    if cursor.fetchone()[0] == 0:
        hashed_password = generate_password_hash("admin123")
        cursor.execute("INSERT INTO admins (username, password) VALUES (?, ?)", ("admin", hashed_password))

    # 2. Seed Categories
    cursor.execute("SELECT COUNT(*) FROM categories")
    if cursor.fetchone()[0] == 0:
        categories = [
            ("Programming", "Books about coding, languages, algorithms, and software development"),
            ("Design", "Books detailing UI/UX design, graphics, color theory, and wireframing"),
            ("Marketing", "Digital marketing, brand management, SEO, and copywriting"),
            ("Language", "Foreign languages, grammar, linguistics, and literature studies"),
            ("Music", "Music theory, biographies of artists, instrument tutorials"),
            ("Photography", "Shutter speeds, framing, lighting techniques, and photo editing"),
            ("Business", "Entrepreneurship, economics, finance, and corporate management"),
            ("Data Science", "Statistics, data manipulation, visualization, and big data"),
            ("AI/ML", "Neural networks, machine learning models, deep learning, and NLP"),
            ("Web Development", "Frontend, backend, HTML, CSS, JavaScript, and web frameworks"),
            ("Mobile Development", "iOS development with Swift, Android development with Kotlin"),
            ("Cyber Security", "Ethical hacking, network defense, security audits, and cryptography")
        ]
        cursor.executemany("INSERT INTO categories (name, description) VALUES (?, ?)", categories)
    
    conn.commit()

    # Get Category IDs
    cursor.execute("SELECT id, name FROM categories")
    cat_map = {row['name']: row['id'] for row in cursor.fetchall()}

    # 3. Seed Books
    cursor.execute("SELECT COUNT(*) FROM books")
    if cursor.fetchone()[0] == 0:
        books = [
            ("Clean Code", "Robert C. Martin", "978-0132350884", "Prentice Hall", cat_map["Programming"], "1st", 2008, 5, 5, "Shelf A-1"),
            ("Introduction to Algorithms", "Thomas H. Cormen", "978-0262033848", "MIT Press", cat_map["Programming"], "3rd", 2009, 3, 3, "Shelf A-2"),
            ("Don't Make Me Think", "Steve Krug", "978-0321965516", "New Riders", cat_map["Design"], "3rd", 2014, 4, 4, "Shelf B-1"),
            ("The Design of Everyday Things", "Don Norman", "978-0465050659", "Basic Books", cat_map["Design"], "Revised", 2013, 6, 6, "Shelf B-2"),
            ("Influence: The Psychology of Persuasion", "Robert B. Cialdini", "978-0061241895", "Harper Business", cat_map["Marketing"], "Revised", 2006, 5, 5, "Shelf C-1"),
            ("Learn Spanish Fast", "Margarita Madrigal", "978-0446387532", "Warner Books", cat_map["Language"], "1st", 1953, 4, 4, "Shelf D-1"),
            ("The Rest is Noise", "Alex Ross", "978-0312427719", "Picador", cat_map["Music"], "1st", 2008, 3, 3, "Shelf E-2"),
            ("Understanding Exposure", "Bryan Peterson", "978-1607748502", "Amphoto Books", cat_map["Photography"], "4th", 2016, 3, 3, "Shelf F-1"),
            ("The Lean Startup", "Eric Ries", "978-0307887894", "Crown Business", cat_map["Business"], "1st", 2011, 8, 8, "Shelf G-1"),
            ("Zero to One", "Peter Thiel", "978-0804139298", "Crown Business", cat_map["Business"], "1st", 2014, 6, 6, "Shelf G-2"),
            ("Python for Data Analysis", "Wes McKinney", "978-1491957660", "O'Reilly Media", cat_map["Data Science"], "2nd", 2017, 7, 7, "Shelf H-1"),
            ("Hands-On Machine Learning", "Aurélien Géron", "978-1492032649", "O'Reilly Media", cat_map["AI/ML"], "2nd", 2019, 5, 5, "Shelf I-1"),
            ("Deep Learning", "Ian Goodfellow", "978-0262035613", "MIT Press", cat_map["AI/ML"], "1st", 2016, 4, 4, "Shelf I-2"),
            ("Eloquent JavaScript", "Marijn Haverbeke", "978-1593279509", "No Starch Press", cat_map["Web Development"], "3rd", 2018, 5, 5, "Shelf J-1"),
            ("Learning Web Design", "Jennifer Robbins", "978-1491960202", "O'Reilly Media", cat_map["Web Development"], "5th", 2018, 5, 5, "Shelf J-2"),
            ("iOS Programming: The Big Nerd Ranch Guide", "Christian Keur", "978-0135264027", "Big Nerd Ranch Guides", cat_map["Mobile Development"], "7th", 2020, 3, 3, "Shelf K-1"),
            ("The Web Application Hacker's Handbook", "Dafydd Stuttard", "978-1118026472", "Wiley", cat_map["Cyber Security"], "2nd", 2011, 4, 4, "Shelf L-1")
        ]
        cursor.executemany("""
        INSERT INTO books (title, author, isbn, publisher, category_id, edition, year, total_copies, available_copies, shelf_location)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, books)

    # 4. Seed Members
    cursor.execute("SELECT COUNT(*) FROM members")
    if cursor.fetchone()[0] == 0:
        today = datetime.now()
        members = [
            ("Alice Smith", "alice@example.com", "555-0101", "123 Academic Way", "Student", 
             (today - timedelta(days=200)).strftime('%Y-%m-%d'), (today + timedelta(days=165)).strftime('%Y-%m-%d'), "Active"),
            ("Dr. Bob Jones", "bob@example.com", "555-0102", "456 Faculty Lane", "Faculty", 
             (today - timedelta(days=500)).strftime('%Y-%m-%d'), (today + timedelta(days=230)).strftime('%Y-%m-%d'), "Active"),
            ("Charlie Brown", "charlie@example.com", "555-0103", "789 Public St", "Public", 
             (today - timedelta(days=100)).strftime('%Y-%m-%d'), (today - timedelta(days=5)).strftime('%Y-%m-%d'), "Expired"),
            ("Diana Prince", "diana@example.com", "555-0104", "12 Amazon Ave", "Faculty", 
             (today - timedelta(days=150)).strftime('%Y-%m-%d'), (today + timedelta(days=215)).strftime('%Y-%m-%d'), "Active"),
            ("Evan Wright", "evan@example.com", "555-0105", "456 Broadway Rd", "Student", 
             (today - timedelta(days=30)).strftime('%Y-%m-%d'), (today + timedelta(days=335)).strftime('%Y-%m-%d'), "Active"),
            ("Fiona Gallagher", "fiona@example.com", "555-0106", "111 South Side", "Public", 
             (today - timedelta(days=120)).strftime('%Y-%m-%d'), (today + timedelta(days=245)).strftime('%Y-%m-%d'), "Suspended")
        ]
        cursor.executemany("""
        INSERT INTO members (full_name, email, phone, address, membership_type, join_date, expiry_date, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, members)

    conn.commit()

    # Get Book and Member IDs
    cursor.execute("SELECT id, title, category_id, available_copies FROM books")
    book_rows = cursor.fetchall()
    book_map = {row['title']: (row['id'], row['category_id'], row['available_copies']) for row in book_rows}

    cursor.execute("SELECT id, full_name FROM members")
    member_map = {row['full_name']: row['id'] for row in cursor.fetchall()}

    # 5. Seed Book Issues
    cursor.execute("SELECT COUNT(*) FROM book_issues")
    if cursor.fetchone()[0] == 0:
        today = datetime.now()
        # Alice Smith (Student) borrows Programming and AI books
        # Bob Jones (Faculty) borrows Data Science and AI/ML books
        # Diana Prince (Faculty) borrows Business and Marketing books
        # Evan Wright (Student) borrows Web Dev and Programming books
        # Charlie Brown (Public) borrows photography & music books (now returned)
        
        issues = [
            # Member, Book, IssueDate, DueDate, ReturnDate, Status
            ("Alice Smith", "Clean Code", (today - timedelta(days=30)).strftime('%Y-%m-%d'), (today - timedelta(days=16)).strftime('%Y-%m-%d'), (today - timedelta(days=15)).strftime('%Y-%m-%d'), "Returned"),
            ("Alice Smith", "Hands-On Machine Learning", (today - timedelta(days=12)).strftime('%Y-%m-%d'), (today + timedelta(days=2)).strftime('%Y-%m-%d'), None, "Issued"),
            ("Dr. Bob Jones", "Deep Learning", (today - timedelta(days=45)).strftime('%Y-%m-%d'), (today - timedelta(days=15)).strftime('%Y-%m-%d'), None, "Issued"), # Overdue!
            ("Dr. Bob Jones", "Python for Data Analysis", (today - timedelta(days=10)).strftime('%Y-%m-%d'), (today + timedelta(days=20)).strftime('%Y-%m-%d'), None, "Issued"),
            ("Diana Prince", "The Lean Startup", (today - timedelta(days=60)).strftime('%Y-%m-%d'), (today - timedelta(days=46)).strftime('%Y-%m-%d'), (today - timedelta(days=45)).strftime('%Y-%m-%d'), "Returned"),
            ("Diana Prince", "Influence: The Psychology of Persuasion", (today - timedelta(days=5)).strftime('%Y-%m-%d'), (today + timedelta(days=9)).strftime('%Y-%m-%d'), None, "Issued"),
            ("Evan Wright", "Eloquent JavaScript", (today - timedelta(days=20)).strftime('%Y-%m-%d'), (today - timedelta(days=6)).strftime('%Y-%m-%d'), (today - timedelta(days=7)).strftime('%Y-%m-%d'), "Returned"),
            ("Evan Wright", "Learning Web Design", (today - timedelta(days=5)).strftime('%Y-%m-%d'), (today + timedelta(days=9)).strftime('%Y-%m-%d'), None, "Issued"),
            ("Charlie Brown", "Understanding Exposure", (today - timedelta(days=80)).strftime('%Y-%m-%d'), (today - timedelta(days=66)).strftime('%Y-%m-%d'), (today - timedelta(days=65)).strftime('%Y-%m-%d'), "Returned"),
            ("Charlie Brown", "The Rest is Noise", (today - timedelta(days=50)).strftime('%Y-%m-%d'), (today - timedelta(days=36)).strftime('%Y-%m-%d'), (today - timedelta(days=40)).strftime('%Y-%m-%d'), "Returned")
        ]

        for m_name, b_name, iss_date, d_date, ret_date, stat in issues:
            m_id = member_map.get(m_name)
            b_id, cat_id, av_copies = book_map.get(b_name)
            cursor.execute("""
            INSERT INTO book_issues (member_id, book_id, issue_date, due_date, return_date, status)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (m_id, b_id, iss_date, d_date, ret_date, stat))
            
            # If still issued, reduce available copy count
            if stat == "Issued":
                cursor.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (b_id,))

    # 6. Seed Fines (Generate an active fine for Dr. Bob Jones because of overdue issue of Deep Learning)
    cursor.execute("SELECT COUNT(*) FROM fines")
    if cursor.fetchone()[0] == 0:
        # Find Dr. Bob Jones' active overdue issue ID
        m_id = member_map.get("Dr. Bob Jones")
        b_id, _, _ = book_map.get("Deep Learning")
        cursor.execute("SELECT id FROM book_issues WHERE member_id = ? AND book_id = ? AND status = 'Issued'", (m_id, b_id))
        issue_row = cursor.fetchone()
        if issue_row:
            issue_id = issue_row['id']
            # Insert a fine of $15.00
            cursor.execute("INSERT INTO fines (issue_id, amount, status) VALUES (?, 15.00, 'Unpaid')", (issue_id,))

        # Also add a paid fine history
        m_id_alice = member_map.get("Alice Smith")
        b_id_clean = book_map.get("Clean Code")[0]
        cursor.execute("SELECT id FROM book_issues WHERE member_id = ? AND book_id = ? AND status = 'Returned'", (m_id_alice, b_id_clean))
        issue_row_alice = cursor.fetchone()
        if issue_row_alice:
            issue_id_alice = issue_row_alice['id']
            cursor.execute("INSERT INTO fines (issue_id, amount, status, paid_date) VALUES (?, 2.00, 'Paid', ?)", (issue_id_alice, today.strftime('%Y-%m-%d')))

    # 7. Seed Reservations
    cursor.execute("SELECT COUNT(*) FROM reservations")
    if cursor.fetchone()[0] == 0:
        m_id_alice = member_map.get("Alice Smith")
        b_id_dl = book_map.get("Deep Learning")[0]
        cursor.execute("INSERT INTO reservations (member_id, book_id, reservation_date, status) VALUES (?, ?, ?, 'Pending')", 
                       (m_id_alice, b_id_dl, today.strftime('%Y-%m-%d')))

    conn.commit()
