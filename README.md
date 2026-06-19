# AI-Powered Library Management System

An internship-project quality, professional library management dashboard featuring a dark glassmorphic UI, SQLite persistence, and a Scikit-Learn recommendation engine predicting reader category interests.

## 🚀 Key Features

1. **Authentication System**:
   - Secure Admin login session with password hashing protection.
   - Credentials: `admin` / `admin123`.
2. **Dashboard**:
   - Aggregate statistics (Total Books, Members, Active Loans, Overdue Books).
   - High-fidelity interactive visualizations powered by Chart.js.
3. **Book Management**:
   - Add, edit, search, and delete books with tracking of copies available vs. total, and shelf location.
4. **Member Management & AI Profiles**:
   - Member listings with inline profiles showing detailed history and AI recommendations.
5. **AI Recommendation Predictor**:
   - Built on a Scikit-Learn Pipeline (`StandardScaler` + `OneHotEncoder` + `RandomForestClassifier`).
   - Automatically predicts category interest matching scores (Excellent, Good, Average, Poor Match) based on membership profiles and borrowing behaviors.
   - Automatically trains on startup or when member records are added/edited/issues returned.
6. **Issues, Returns & Renewals**:
   - Track checkouts, renew loan terms by 14 days, and process returns.
7. **Overdue Fines Engine**:
   - Automatically calculates fines ($0.50/day) on overdue book returns.
8. **Reservations**:
   - Hold books and satisfy reservations automatically when copies become available.
9. **Pandas System Reports**:
   - Generate and download custom Excel/CSV logs for Books, Members, Loans, and Fines with one click.

---

## 🛠️ Technology Stack

- **Backend**: Python 3, Flask
- **Machine Learning**: Pandas, NumPy, Scikit-Learn, Pickle
- **Database**: SQLite3
- **Frontend**: HTML5, CSS3 (Vanilla Glassmorphism), JavaScript (Bootstrap 5, Chart.js, FontAwesome)

---

## 💻 Quick Start & Deployment

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the Server
On startup, the system will automatically:
1. Create `database/library.db` if it does not exist.
2. Initialize tables and seed realistic sample books, members, issues, and reservations.
3. Synthesize demographic logs and train the Scikit-Learn model, exporting it to `ml/model.pkl`.
4. Launch the local web server at `http://127.0.0.1:5000`.

```bash
python app.py
```

---

## 🤖 AI Recommendation Engine

The system uses a Scikit-Learn `RandomForestClassifier` pipeline. The inputs are:
- Member's membership type (Student, Faculty, Public)
- Total borrowing frequency
- Average borrow duration in days
- Previously most-borrowed category (historical bias)

The output calculates matching probabilities for each available category. In member profile popups and the AI Recommendations Hub, these scores are displayed as progress metrics indicating recommended genres.
