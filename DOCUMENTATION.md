# AI Library Management System - Technical Documentation

This document describes the database architecture, application layout, and machine learning pipeline design of the AI Library Management System.

---

## 🗄️ Database Architecture (SQLite)

The system manages relationships between books, members, issues, reservations, and payment logs via standard foreign keys:

### 1. `admins`
Stores administrator accounts.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `username` (TEXT UNIQUE) - Admin handle
- `password` (TEXT) - Hashed password (pbkdf2:sha256)

### 2. `categories`
Stores classification genres.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `name` (TEXT UNIQUE)
- `description` (TEXT)

### 3. `books`
Stores physical book titles and availability levels.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `title` (TEXT)
- `author` (TEXT)
- `isbn` (TEXT UNIQUE)
- `publisher` (TEXT)
- `category_id` (INTEGER, FOREIGN KEY -> categories.id)
- `edition` (TEXT)
- `year` (INTEGER)
- `total_copies` (INTEGER)
- `available_copies` (INTEGER)
- `shelf_location` (TEXT)

### 4. `members`
Stores library membership details.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `full_name` (TEXT)
- `email` (TEXT UNIQUE)
- `phone` (TEXT)
- `address` (TEXT)
- `membership_type` (TEXT) - `Student`, `Faculty`, or `Public`
- `join_date` (TEXT) - Registration date (YYYY-MM-DD)
- `expiry_date` (TEXT) - Membership renewal date (YYYY-MM-DD)
- `status` (TEXT) - `Active`, `Expired`, or `Suspended`

### 5. `book_issues`
Circulation ledger tracking checked-out books.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `member_id` (INTEGER, FOREIGN KEY -> members.id)
- `book_id` (INTEGER, FOREIGN KEY -> books.id)
- `issue_date` (TEXT) - YYYY-MM-DD
- `due_date` (TEXT) - YYYY-MM-DD
- `return_date` (TEXT, NULLABLE) - Date checked in
- `status` (TEXT) - `Issued`, `Returned`, or `Renewed`

### 6. `fines`
Surcharges generated for books returned past their due date.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `issue_id` (INTEGER, FOREIGN KEY -> book_issues.id)
- `amount` (REAL) - Settle value
- `status` (TEXT) - `Unpaid` or `Paid`
- `paid_date` (TEXT, NULLABLE) - Settle timestamp

### 7. `reservations`
Queue management for books that are out of stock.
- `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
- `member_id` (INTEGER, FOREIGN KEY -> members.id)
- `book_id` (INTEGER, FOREIGN KEY -> books.id)
- `reservation_date` (TEXT) - YYYY-MM-DD
- `status` (TEXT) - `Pending`, `Fulfilled`, or `Cancelled`

---

## 🤖 Machine Learning Pipeline & Recommendations

The platform utilizes a structured prediction model trained automatically in the background:

### Feature Engineering
1. **`membership_type`**: Encoded using standard one-hot representation. Determines base institutional preferences.
2. **`borrow_count`**: Total historical book count checked out by the member. Measures reading intensity.
3. **`avg_duration`**: Average lending time.
4. **`favorite_prev_category`**: The category of book that the member has checked out most frequently in the past.

### Processing Pipeline (`ColumnTransformer`)
```python
preprocessor = ColumnTransformer(
    transformers=[
        ("num", StandardScaler(), ["borrow_count", "avg_duration"]),
        ("cat", OneHotEncoder(handle_unknown="ignore"), ["membership_type", "favorite_prev_category"])
    ]
)
```

### Classification Model
We train a **Random Forest Classifier** (`n_estimators=100`, `max_depth=10`). 
The classifier outputs target category interest probabilities. Predictions are ranked and categorized into the following buckets:
- **Excellent Match**: Confidence Score $\ge 75\%$
- **Good Match**: Confidence Score $50\% - 74\%$
- **Average Match**: Confidence Score $25\% - 49\%$
- **Poor Match**: Confidence Score $< 25\%$

---

## ⚙️ REST Controllers and System Integration

- **Authentication Module**: Validates sessions against the `admins` table. Hashes and checks credentials safely.
- **Reporting Module (Pandas)**: Leverages `pandas.read_sql_query` to query raw SQL rows. Constructs high-performance DataFrames, converts them using `.to_csv()`, and dispatches them via WSGI response handlers.
- **Auto-Retrain Daemon**: The model is automatically retrained on startup and whenever changes are introduced to membership rosters or checkout tables. This ensures the model learns dynamically.
