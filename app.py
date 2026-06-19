import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, make_response
from datetime import datetime, timedelta
import pandas as pd
import sqlite3

from config import Config
from models.database import init_db, get_db_connection
from ml.predictor import BookRecommender
from ml.train_model import train_and_save_model

app = Flask(__name__)
app.config.from_object(Config)

# Ensure Database and directories exist on startup
with app.app_context():
    init_db(app.config['DATABASE'])
    # Automatically train the ML model on startup if not already trained
    if not os.path.exists(app.config['MODEL_PATH']):
        print("Training recommendation model for the first time...")
        train_and_save_model(app.config['MODEL_PATH'])

# Instantiate the Recommender Engine
recommender = BookRecommender(app.config['DATABASE'], app.config['MODEL_PATH'])

# --- Session & Authentication Filter ---
@app.before_request
def check_login():
    # Protected endpoints that require admin login
    exempt_routes = ['login', 'static']
    if request.endpoint and request.endpoint not in exempt_routes:
        if 'admin_logged_in' not in session:
            flash("Please sign in to access the portal.", "error")
            return redirect(url_for('login'))

# Context processor for shared template values
@app.context_processor
def inject_today():
    return {
        'today_str': datetime.now().strftime('%Y-%m-%d'),
        'default_due_date': (datetime.now() + timedelta(days=14)).strftime('%Y-%m-%d')
    }

# --- AUTHENTICATION ROUTES ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'admin_logged_in' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        conn = get_db_connection(app.config['DATABASE'])
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM admins WHERE username = ?", (username,))
        admin = cursor.fetchone()
        conn.close()
        
        from werkzeug.security import check_password_hash
        if admin and check_password_hash(admin['password'], password):
            session['admin_logged_in'] = True
            session['username'] = username
            flash("Welcome back, administrator!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid credentials. Please try again.", "error")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Successfully signed out.", "success")
    return redirect(url_for('login'))

# --- DASHBOARD & ANALYTICS ---
@app.route('/')
@app.route('/dashboard')
def dashboard():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # 1. Total counts for widgets
    cursor.execute("SELECT COUNT(*) FROM books")
    total_books = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT title) FROM books")
    distinct_titles = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM members")
    total_members = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM members WHERE status = 'Active'")
    active_members = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM book_issues WHERE status IN ('Issued', 'Renewed')")
    active_loans = cursor.fetchone()[0]
    
    # Calculate overdue loans
    today_str = datetime.now().strftime('%Y-%m-%d')
    cursor.execute("SELECT COUNT(*) FROM book_issues WHERE status IN ('Issued', 'Renewed') AND due_date < ?", (today_str,))
    overdue_loans = cursor.fetchone()[0]
    
    stats = {
        'total_books': total_books,
        'distinct_titles': distinct_titles,
        'total_members': total_members,
        'active_members': active_members,
        'active_loans': active_loans,
        'overdue_loans': overdue_loans
    }
    
    # 2. Charts Data Aggregations
    # Chart A: Category book counts
    cursor.execute("""
        SELECT c.name, COUNT(b.id) as count 
        FROM categories c
        LEFT JOIN books b ON b.category_id = c.id
        GROUP BY c.name
    """)
    cat_rows = cursor.fetchall()
    chart_category_books = {
        'labels': [r['name'] for r in cat_rows],
        'data': [r['count'] for r in cat_rows]
    }
    
    # Chart B: Monthly issues vs returns (last 6 months)
    # Generate list of past 6 months
    months = []
    for i in range(5, -1, -1):
        dt = datetime.now() - timedelta(days=i*30)
        months.append(dt.strftime('%Y-%m'))
        
    chart_monthly_issues = {
        'labels': months,
        'issues': [],
        'returns': []
    }
    
    for m in months:
        cursor.execute("SELECT COUNT(*) FROM book_issues WHERE issue_date LIKE ?", (f"{m}%",))
        chart_monthly_issues['issues'].append(cursor.fetchone()[0])
        
        cursor.execute("SELECT COUNT(*) FROM book_issues WHERE return_date LIKE ?", (f"{m}%",))
        chart_monthly_issues['returns'].append(cursor.fetchone()[0])
        
    # Chart C: Fine Collection Trends (sum grouped by month)
    chart_fine_trends = {
        'labels': months,
        'data': []
    }
    for m in months:
        cursor.execute("SELECT SUM(amount) FROM fines WHERE status = 'Paid' AND paid_date LIKE ?", (f"{m}%",))
        amt = cursor.fetchone()[0]
        chart_fine_trends['data'].append(amt if amt else 0.0)
        
    # Chart D: Popular Books (Top 5)
    cursor.execute("""
        SELECT b.title, COUNT(i.id) as count 
        FROM books b
        JOIN book_issues i ON i.book_id = b.id
        GROUP BY b.title
        ORDER BY count DESC
        LIMIT 5
    """)
    pop_rows = cursor.fetchall()
    chart_popular_books = {
        'labels': [r['title'] for r in pop_rows],
        'data': [r['count'] for r in pop_rows]
    }
    
    charts = {
        'category_books': chart_category_books,
        'monthly_issues': chart_monthly_issues,
        'fine_trends': chart_fine_trends,
        'popular_books': chart_popular_books
    }
    
    # 3. Recent Transactions
    cursor.execute("""
        SELECT i.issue_date, i.due_date, i.status, i.return_date, b.title, m.full_name 
        FROM book_issues i
        JOIN books b ON i.book_id = b.id
        JOIN members m ON i.member_id = m.id
        ORDER BY i.id DESC
        LIMIT 5
    """)
    recent_activities = []
    for r in cursor.fetchall():
        is_overdue = False
        if r['status'] in ['Issued', 'Renewed'] and r['due_date'] < today_str:
            is_overdue = True
        recent_activities.append({
            'title': r['title'],
            'full_name': r['full_name'],
            'issue_date': r['issue_date'],
            'due_date': r['due_date'],
            'status': r['status'],
            'is_overdue': is_overdue
        })
        
    conn.close()
    
    return render_template('dashboard.html', stats=stats, charts=charts, recent_activities=recent_activities)

# --- CATEGORY MANAGEMENT ---
@app.route('/categories')
def categories():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.*, COUNT(b.id) as book_count 
        FROM categories c
        LEFT JOIN books b ON b.category_id = c.id
        GROUP BY c.id
    """)
    cats = cursor.fetchall()
    conn.close()
    return render_template('categories.html', categories=cats)

@app.route('/categories/add', methods=['POST'])
def add_category():
    name = request.form.get('name')
    description = request.form.get('description')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO categories (name, description) VALUES (?, ?)", (name, description))
        conn.commit()
        flash("Category created successfully!", "success")
    except sqlite3.IntegrityError:
        flash("Category name already exists.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('categories'))

@app.route('/categories/edit/<int:cat_id>', methods=['POST'])
def edit_category(cat_id):
    name = request.form.get('name')
    description = request.form.get('description')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE categories SET name = ?, description = ? WHERE id = ?", (name, description, cat_id))
        conn.commit()
        flash("Category updated successfully!", "success")
    except sqlite3.IntegrityError:
        flash("Category name already exists.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('categories'))

@app.route('/categories/delete/<int:cat_id>', methods=['POST'])
def delete_category(cat_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
        conn.commit()
        flash("Category deleted successfully.", "success")
    except sqlite3.Error as e:
        flash(f"Error deleting category: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('categories'))

# --- BOOK MANAGEMENT ---
@app.route('/books')
def books():
    search_query = request.args.get('search', '')
    selected_category = request.args.get('category_id', '')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # Fetch all categories for filter dropdown
    cursor.execute("SELECT id, name FROM categories")
    categories = cursor.fetchall()
    
    query = """
        SELECT b.*, c.name as category_name 
        FROM books b
        LEFT JOIN categories c ON b.category_id = c.id
        WHERE 1=1
    """
    params = []
    
    if search_query:
        query += " AND (b.title LIKE ? OR b.author LIKE ? OR b.isbn LIKE ?)"
        lk = f"%{search_query}%"
        params.extend([lk, lk, lk])
        
    if selected_category:
        query += " AND b.category_id = ?"
        params.append(selected_category)
        
    cursor.execute(query, params)
    books = cursor.fetchall()
    conn.close()
    
    return render_template('books.html', books=books, categories=categories, 
                           search_query=search_query, selected_category=selected_category)

@app.route('/books/add', methods=['POST'])
def add_book():
    title = request.form.get('title')
    author = request.form.get('author')
    isbn = request.form.get('isbn')
    publisher = request.form.get('publisher')
    category_id = request.form.get('category_id')
    edition = request.form.get('edition')
    year = request.form.get('year')
    total_copies = int(request.form.get('total_copies', 1))
    shelf_location = request.form.get('shelf_location')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO books (title, author, isbn, publisher, category_id, edition, year, total_copies, available_copies, shelf_location)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (title, author, isbn, publisher, category_id, edition, year, total_copies, total_copies, shelf_location))
        conn.commit()
        flash("Book added to catalogue successfully!", "success")
    except sqlite3.IntegrityError:
        flash("A book with this ISBN already exists.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('books'))

@app.route('/books/edit/<int:book_id>', methods=['POST'])
def edit_book(book_id):
    title = request.form.get('title')
    author = request.form.get('author')
    isbn = request.form.get('isbn')
    publisher = request.form.get('publisher')
    category_id = request.form.get('category_id')
    edition = request.form.get('edition')
    year = request.form.get('year')
    total_copies = int(request.form.get('total_copies'))
    shelf_location = request.form.get('shelf_location')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        # Determine how many copies were currently issued
        cursor.execute("SELECT total_copies, available_copies FROM books WHERE id = ?", (book_id,))
        book = cursor.fetchone()
        issued_copies = book['total_copies'] - book['available_copies']
        
        # New available copies calculated as: new total - currently issued copies
        new_available = total_copies - issued_copies
        if new_available < 0:
            flash("Cannot reduce total copies below active checkout loans count.", "error")
            return redirect(url_for('books'))
            
        cursor.execute("""
            UPDATE books 
            SET title = ?, author = ?, isbn = ?, publisher = ?, category_id = ?, 
                edition = ?, year = ?, total_copies = ?, available_copies = ?, shelf_location = ?
            WHERE id = ?
        """, (title, author, isbn, publisher, category_id, edition, year, total_copies, new_available, shelf_location, book_id))
        conn.commit()
        flash("Book details updated successfully.", "success")
    except sqlite3.IntegrityError:
        flash("A book with this ISBN already exists.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('books'))

@app.route('/books/delete/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        # Check if there are active loans
        cursor.execute("SELECT COUNT(*) FROM book_issues WHERE book_id = ? AND status IN ('Issued', 'Renewed')", (book_id,))
        if cursor.fetchone()[0] > 0:
            flash("Cannot delete a book that is currently checked out by members.", "error")
        else:
            cursor.execute("DELETE FROM books WHERE id = ?", (book_id,))
            conn.commit()
            flash("Book deleted successfully.", "success")
    except sqlite3.Error as e:
        flash(f"Error deleting book: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('books'))

# --- MEMBER MANAGEMENT & AI PORTAL ---
@app.route('/members')
def members():
    search_query = request.args.get('search', '')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    query = "SELECT * FROM members WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND (full_name LIKE ? OR email LIKE ? OR phone LIKE ?)"
        lk = f"%{search_query}%"
        params.extend([lk, lk, lk])
        
    cursor.execute(query, params)
    member_rows = cursor.fetchall()
    
    # For each member, generate their AI recommendations
    members_list = []
    for row in member_rows:
        recs = recommender.predict_recommendations(row['id'], top_n=3)
        members_list.append({
            'member': row,
            'recommendations': recs
        })
        
    # Also fetch all books & active statuses for checkout references in standard views
    cursor.execute("SELECT id, title, author, available_copies, total_copies FROM books")
    books = cursor.fetchall()
    
    conn.close()
    return render_template('members.html', members=members_list, books=books, search_query=search_query)

@app.route('/members/add', methods=['POST'])
def add_member():
    full_name = request.form.get('full_name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    address = request.form.get('address')
    membership_type = request.form.get('membership_type')
    duration_months = int(request.form.get('duration_months', 12))
    
    today = datetime.now()
    join_date = today.strftime('%Y-%m-%d')
    expiry_date = (today + timedelta(days=duration_months*30)).strftime('%Y-%m-%d')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO members (full_name, email, phone, address, membership_type, join_date, expiry_date, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Active')
        """, (full_name, email, phone, address, membership_type, join_date, expiry_date))
        conn.commit()
        
        # Retrain ML model since we have a new member
        train_and_save_model(app.config['MODEL_PATH'])
        
        flash("New member profile created successfully!", "success")
    except sqlite3.IntegrityError:
        flash("Email address is already registered.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('members'))

@app.route('/members/edit/<int:member_id>', methods=['POST'])
def edit_member(member_id):
    full_name = request.form.get('full_name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    address = request.form.get('address')
    membership_type = request.form.get('membership_type')
    status = request.form.get('status')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("""
            UPDATE members 
            SET full_name = ?, email = ?, phone = ?, address = ?, membership_type = ?, status = ?
            WHERE id = ?
        """, (full_name, email, phone, address, membership_type, status, member_id))
        conn.commit()
        
        # Retrain ML model
        train_and_save_model(app.config['MODEL_PATH'])
        
        flash("Member details updated successfully.", "success")
    except sqlite3.IntegrityError:
        flash("Email address is already registered.", "error")
    finally:
        conn.close()
        
    return redirect(url_for('members'))

@app.route('/members/delete/<int:member_id>', methods=['POST'])
def delete_member(member_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        # Check active checkouts
        cursor.execute("SELECT COUNT(*) FROM book_issues WHERE member_id = ? AND status IN ('Issued', 'Renewed')", (member_id,))
        if cursor.fetchone()[0] > 0:
            flash("Cannot delete a member with active book checkouts. Check in books first.", "error")
        else:
            cursor.execute("DELETE FROM members WHERE id = ?", (member_id,))
            conn.commit()
            flash("Member profile deleted.", "success")
    except sqlite3.Error as e:
        flash(f"Error: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('members'))

# --- ISSUE & RETURN MANAGEMENT ---
@app.route('/loans')
def loans():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # 1. Fetch active loans (Issued or Renewed status)
    cursor.execute("""
        SELECT i.*, b.title as book_title, b.isbn, m.full_name as member_name, m.membership_type 
        FROM book_issues i
        JOIN books b ON i.book_id = b.id
        JOIN members m ON i.member_id = m.id
        WHERE i.status IN ('Issued', 'Renewed')
        ORDER BY i.id DESC
    """)
    issues = cursor.fetchall()
    
    active_loans = []
    today_str = datetime.now().strftime('%Y-%m-%d')
    for issue in issues:
        is_overdue = issue['due_date'] < today_str
        active_loans.append({
            'id': issue['id'],
            'book_title': issue['book_title'],
            'isbn': issue['isbn'],
            'member_name': issue['member_name'],
            'membership_type': issue['membership_type'],
            'issue_date': issue['issue_date'],
            'due_date': issue['due_date'],
            'status': issue['status'],
            'is_overdue': is_overdue
        })
        
    # 2. Fetch active members and books for the issue book dropdown
    cursor.execute("SELECT id, full_name, membership_type, status FROM members WHERE status = 'Active'")
    members = cursor.fetchall()
    
    cursor.execute("SELECT id, title, author, available_copies, total_copies FROM books WHERE available_copies > 0")
    books = cursor.fetchall()
    
    conn.close()
    return render_template('issue_return.html', active_loans=active_loans, members=members, books=books)

@app.route('/loans/issue', methods=['POST'])
def issue_loan():
    member_id = request.form.get('member_id')
    book_id = request.form.get('book_id')
    due_date = request.form.get('due_date')
    issue_date = datetime.now().strftime('%Y-%m-%d')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # Check book availability
    cursor.execute("SELECT available_copies FROM books WHERE id = ?", (book_id,))
    book = cursor.fetchone()
    
    if not book or book['available_copies'] <= 0:
        flash("Book is currently out of stock.", "error")
        conn.close()
        return redirect(url_for('loans'))
        
    try:
        # Create issue record
        cursor.execute("""
            INSERT INTO book_issues (member_id, book_id, issue_date, due_date, status)
            VALUES (?, ?, ?, ?, 'Issued')
        """, (member_id, book_id, issue_date, due_date))
        
        # Decrement available copy count
        cursor.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,))
        
        # If there is a pending reservation for this member and book, satisfy it
        cursor.execute("""
            UPDATE reservations 
            SET status = 'Fulfilled' 
            WHERE member_id = ? AND book_id = ? AND status = 'Pending'
        """, (member_id, book_id))
        
        conn.commit()
        
        # Retrain ML model since borrow history changed
        train_and_save_model(app.config['MODEL_PATH'])
        
        flash("Book issued successfully!", "success")
    except sqlite3.Error as e:
        flash(f"Database error: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('loans'))

@app.route('/loans/renew/<int:loan_id>', methods=['POST'])
def renew_loan(loan_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    cursor.execute("SELECT due_date FROM book_issues WHERE id = ?", (loan_id,))
    loan = cursor.fetchone()
    
    if not loan:
        flash("Loan record not found.", "error")
        conn.close()
        return redirect(url_for('loans'))
        
    # Extend due date by 14 days
    current_due = datetime.strptime(loan['due_date'], '%Y-%m-%d')
    new_due = (current_due + timedelta(days=14)).strftime('%Y-%m-%d')
    
    try:
        cursor.execute("UPDATE book_issues SET due_date = ?, status = 'Renewed' WHERE id = ?", (new_due, loan_id))
        conn.commit()
        flash(f"Borrow term successfully renewed. New due date is {new_due}.", "success")
    except sqlite3.Error as e:
        flash(f"Error: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('loans'))

@app.route('/loans/return/<int:loan_id>', methods=['POST'])
def return_loan(loan_id):
    today = datetime.now()
    return_date = today.strftime('%Y-%m-%d')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM book_issues WHERE id = ?", (loan_id,))
    loan = cursor.fetchone()
    
    if not loan:
        flash("Loan record not found.", "error")
        conn.close()
        return redirect(url_for('loans'))
        
    book_id = loan['book_id']
    due_date = datetime.strptime(loan['due_date'], '%Y-%m-%d')
    
    try:
        # Mark return
        cursor.execute("UPDATE book_issues SET return_date = ?, status = 'Returned' WHERE id = ?", (return_date, loan_id))
        # Increment book availability
        cursor.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id = ?", (book_id,))
        
        # Calculate overdues & fines
        if today > due_date:
            overdue_days = (today - due_date).days
            # Fine rate: $0.50 per day
            fine_amount = overdue_days * 0.50
            
            cursor.execute("INSERT INTO fines (issue_id, amount, status) VALUES (?, ?, 'Unpaid')", (loan_id, fine_amount))
            flash(f"Book returned. Overdue by {overdue_days} days. Fine of ${fine_amount:.2f} generated.", "warning")
        else:
            flash("Book returned on time. Active loan settled.", "success")
            
        conn.commit()
        
        # Check reservations queue. If a pending reservation exists, flag it in log
        cursor.execute("""
            SELECT r.*, m.full_name, b.title 
            FROM reservations r
            JOIN members m ON r.member_id = m.id
            JOIN books b ON r.book_id = b.id
            WHERE r.book_id = ? AND r.status = 'Pending'
            ORDER BY r.id ASC LIMIT 1
        """, (book_id,))
        pending_res = cursor.fetchone()
        if pending_res:
            flash(f"Notice: Book '{pending_res['title']}' is reserved by member '{pending_res['full_name']}'. Fulfill in Reservations tab.", "info")
            
        # Retrain ML model since return history changed
        train_and_save_model(app.config['MODEL_PATH'])
        
    except sqlite3.Error as e:
        flash(f"Error processing return: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('loans'))

# --- FINES MANAGEMENT ---
@app.route('/fines')
def fines():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # Unpaid Fines
    cursor.execute("""
        SELECT f.*, b.title as book_title, m.full_name as member_name, i.due_date, i.issue_date
        FROM fines f
        JOIN book_issues i ON f.issue_id = i.id
        JOIN books b ON i.book_id = b.id
        JOIN members m ON i.member_id = m.id
        WHERE f.status = 'Unpaid'
        ORDER BY f.id DESC
    """)
    unpaid_rows = cursor.fetchall()
    
    unpaid_fines = []
    today = datetime.now()
    for row in unpaid_rows:
        due_dt = datetime.strptime(row['due_date'], '%Y-%m-%d')
        days_overdue = (today - due_dt).days if today > due_dt else 0
        unpaid_fines.append({
            'id': row['id'],
            'member_name': row['member_name'],
            'book_title': row['book_title'],
            'due_date': row['due_date'],
            'amount': row['amount'],
            'days_overdue': days_overdue
        })
        
    # Paid Fines
    cursor.execute("""
        SELECT f.*, b.title as book_title, m.full_name as member_name
        FROM fines f
        JOIN book_issues i ON f.issue_id = i.id
        JOIN books b ON i.book_id = b.id
        JOIN members m ON i.member_id = m.id
        WHERE f.status = 'Paid'
        ORDER BY f.paid_date DESC
    """)
    paid_fines = cursor.fetchall()
    
    # Financial Summaries
    cursor.execute("SELECT SUM(amount) FROM fines WHERE status = 'Unpaid'")
    unpaid_total = cursor.fetchone()[0] or 0.0
    
    cursor.execute("SELECT SUM(amount) FROM fines WHERE status = 'Paid'")
    paid_total = cursor.fetchone()[0] or 0.0
    
    totals = {'unpaid': unpaid_total, 'paid': paid_total}
    
    conn.close()
    return render_template('fines.html', unpaid_fines=unpaid_fines, paid_fines=paid_fines, totals=totals)

@app.route('/fines/pay/<int:fine_id>', methods=['POST'])
def pay_fine(fine_id):
    today_str = datetime.now().strftime('%Y-%m-%d')
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE fines SET status = 'Paid', paid_date = ? WHERE id = ?", (today_str, fine_id))
        conn.commit()
        flash("Fine collected and marked as settled.", "success")
    except sqlite3.Error as e:
        flash(f"Error collecting payment: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('fines'))

# --- RESERVATION SYSTEM ---
@app.route('/reservations')
def reservations():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # Fetch Reservations queue
    cursor.execute("""
        SELECT r.*, b.title as book_title, b.available_copies, b.total_copies, m.full_name as member_name 
        FROM reservations r
        JOIN books b ON r.book_id = b.id
        JOIN members m ON r.member_id = m.id
        ORDER BY r.id DESC
    """)
    res_list = cursor.fetchall()
    
    # Fetch active members and all books for Hold queues
    cursor.execute("SELECT id, full_name, status FROM members WHERE status = 'Active'")
    members = cursor.fetchall()
    
    cursor.execute("SELECT id, title, author, available_copies, total_copies FROM books")
    books = cursor.fetchall()
    
    conn.close()
    return render_template('reservations.html', reservations=res_list, members=members, books=books)

@app.route('/reservations/add', methods=['POST'])
def add_reservation():
    member_id = request.form.get('member_id')
    book_id = request.form.get('book_id')
    res_date = datetime.now().strftime('%Y-%m-%d')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        # Check if already reserved
        cursor.execute("""
            SELECT COUNT(*) FROM reservations 
            WHERE member_id = ? AND book_id = ? AND status = 'Pending'
        """, (member_id, book_id))
        if cursor.fetchone()[0] > 0:
            flash("Member already holds a pending reservation for this book.", "warning")
        else:
            cursor.execute("""
                INSERT INTO reservations (member_id, book_id, reservation_date, status)
                VALUES (?, ?, ?, 'Pending')
            """, (member_id, book_id, res_date))
            conn.commit()
            flash("Book successfully reserved and queued.", "success")
    except sqlite3.Error as e:
        flash(f"Error creating reservation: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('reservations'))

@app.route('/reservations/cancel/<int:res_id>', methods=['POST'])
def cancel_reservation(res_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE reservations SET status = 'Cancelled' WHERE id = ?", (res_id,))
        conn.commit()
        flash("Reservation cancelled.", "success")
    except sqlite3.Error as e:
        flash(f"Error: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('reservations'))

@app.route('/reservations/fulfill/<int:res_id>', methods=['POST'])
def fulfill_reservation(res_id):
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM reservations WHERE id = ?", (res_id,))
    res = cursor.fetchone()
    
    if not res:
        flash("Reservation record not found.", "error")
        conn.close()
        return redirect(url_for('reservations'))
        
    member_id = res['member_id']
    book_id = res['book_id']
    
    # Check book availability
    cursor.execute("SELECT available_copies FROM books WHERE id = ?", (book_id,))
    book = cursor.fetchone()
    
    if not book or book['available_copies'] <= 0:
        flash("No available copies to fulfill this reservation. Return other loans first.", "error")
        conn.close()
        return redirect(url_for('reservations'))
        
    issue_date = datetime.now().strftime('%Y-%m-%d')
    due_date = (datetime.now() + timedelta(days=14)).strftime('%Y-%m-%d')
    
    try:
        # Fulfill reservation status
        cursor.execute("UPDATE reservations SET status = 'Fulfilled' WHERE id = ?", (res_id,))
        # Issue loan
        cursor.execute("""
            INSERT INTO book_issues (member_id, book_id, issue_date, due_date, status)
            VALUES (?, ?, ?, ?, 'Issued')
        """, (member_id, book_id, issue_date, due_date))
        # Reduce copy count
        cursor.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,))
        
        conn.commit()
        flash("Reservation fulfilled! Book is now checked out.", "success")
    except sqlite3.Error as e:
        flash(f"Error fulfilling reservation: {e}", "error")
    finally:
        conn.close()
        
    return redirect(url_for('reservations'))

# --- AI RECOMMENDATIONS HUB ---
@app.route('/recommendations')
def recommendations_hub():
    search_query = request.args.get('search', '')
    
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    query = "SELECT * FROM members WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND full_name LIKE ?"
        params.append(f"%{search_query}%")
        
    cursor.execute(query, params)
    member_rows = cursor.fetchall()
    
    member_recs = []
    for row in member_rows:
        recs = recommender.predict_recommendations(row['id'], top_n=3)
        member_recs.append({
            'member': row,
            'recommendations': recs
        })
        
    # Get all books for inventory reference inside recommendations dialogs
    cursor.execute("""
        SELECT b.*, c.name as category_name 
        FROM books b
        LEFT JOIN categories c ON b.category_id = c.id
    """)
    inventory_books = cursor.fetchall()
    
    conn.close()
    return render_template('recommendations.html', member_recs=member_recs, inventory_books=inventory_books, search_query=search_query)

# --- REPORTS MODULE ---
@app.route('/reports')
def reports():
    conn = get_db_connection(app.config['DATABASE'])
    cursor = conn.cursor()
    
    # Preview latest issue logs
    cursor.execute("""
        SELECT i.id, b.isbn, b.title, m.full_name, i.issue_date, i.return_date, i.status
        FROM book_issues i
        JOIN books b ON i.book_id = b.id
        JOIN members m ON i.member_id = m.id
        ORDER BY i.id DESC LIMIT 10
    """)
    preview_data = cursor.fetchall()
    conn.close()
    
    return render_template('reports.html', preview_data=preview_data)

@app.route('/reports/export/<string:report_type>')
def export_report(report_type):
    conn = get_db_connection(app.config['DATABASE'])
    
    filename = f"library_{report_type}_report_{datetime.now().strftime('%Y%m%d%H%M')}.csv"
    
    if report_type == 'books':
        query = """
            SELECT b.id as BookID, b.title as Title, b.author as Author, b.isbn as ISBN, 
                   b.publisher as Publisher, c.name as Category, b.edition as Edition, 
                   b.year as PublishYear, b.total_copies as TotalCopies, 
                   b.available_copies as AvailableCopies, b.shelf_location as ShelfLocation
            FROM books b
            LEFT JOIN categories c ON b.category_id = c.id
        """
    elif report_type == 'members':
        query = """
            SELECT id as MemberID, full_name as FullName, email as Email, phone as Phone, 
                   address as Address, membership_type as MembershipType, 
                   join_date as JoinDate, expiry_date as ExpiryDate, status as Status
            FROM members
        """
    elif report_type == 'loans':
        query = """
            SELECT i.id as LoanID, b.title as BookTitle, b.isbn as ISBN, 
                   m.full_name as MemberName, i.issue_date as IssueDate, 
                   i.due_date as DueDate, i.return_date as ReturnDate, i.status as LoanStatus
            FROM book_issues i
            JOIN books b ON i.book_id = b.id
            JOIN members m ON i.member_id = m.id
        """
    elif report_type == 'fines':
        query = """
            SELECT f.id as FineID, m.full_name as MemberName, b.title as BookTitle, 
                   i.due_date as DueDate, f.amount as FineAmount, f.status as PaymentStatus, 
                   f.paid_date as DatePaid
            FROM fines f
            JOIN book_issues i ON f.issue_id = i.id
            JOIN books b ON i.book_id = b.id
            JOIN members m ON i.member_id = m.id
        """
    else:
        conn.close()
        flash("Invalid report format requested.", "error")
        return redirect(url_for('reports'))
        
    try:
        # Load SQLite result into Pandas DataFrame
        df = pd.read_sql_query(query, conn)
        conn.close()
        
        # Convert DataFrame to CSV string
        csv_data = df.to_csv(index=False)
        
        # Build standard download attachment response
        response = make_response(csv_data)
        response.headers["Content-Disposition"] = f"attachment; filename={filename}"
        response.headers["Content-type"] = "text/csv"
        return response
    except Exception as e:
        conn.close()
        flash(f"Error compiling Pandas report: {e}", "error")
        return redirect(url_for('reports'))

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)
