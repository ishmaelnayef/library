import os
import pickle
import pandas as pd
import sqlite3
from datetime import datetime

class BookRecommender:
    def __init__(self, db_path, model_path):
        self.db_path = db_path
        self.model_path = model_path
        self._model = None

    @property
    def model(self):
        if self._model is None:
            if not os.path.exists(self.model_path):
                # Import here to avoid circular dependencies
                from ml.train_model import train_and_save_model
                train_and_save_model(self.model_path)
            
            with open(self.model_path, 'rb') as f:
                self._model = pickle.load(f)
        return self._model

    def get_member_features(self, member_id):
        """Query the SQLite database to extract features for the specified member."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # 1. Get member details
        cursor.execute("SELECT membership_type FROM members WHERE id = ?", (member_id,))
        member = cursor.fetchone()
        if not member:
            conn.close()
            return None

        membership_type = member['membership_type']

        # 2. Get borrow count
        cursor.execute("SELECT COUNT(*) FROM book_issues WHERE member_id = ?", (member_id,))
        borrow_count = cursor.fetchone()[0]

        # 3. Get average duration of borrowing
        cursor.execute("""
            SELECT issue_date, return_date, due_date 
            FROM book_issues 
            WHERE member_id = ?
        """, (member_id,))
        issues = cursor.fetchall()
        
        durations = []
        for issue in issues:
            iss_dt = datetime.strptime(issue['issue_date'], '%Y-%m-%d')
            if issue['return_date']:
                ret_dt = datetime.strptime(issue['return_date'], '%Y-%m-%d')
                durations.append((ret_dt - iss_dt).days)
            else:
                due_dt = datetime.strptime(issue['due_date'], '%Y-%m-%d')
                durations.append((due_dt - iss_dt).days)
        
        avg_duration = sum(durations) / len(durations) if durations else 14.0

        # 4. Get favorite previous category
        cursor.execute("""
            SELECT c.name, COUNT(*) as count 
            FROM book_issues i
            JOIN books b ON i.book_id = b.id
            JOIN categories c ON b.category_id = c.id
            WHERE i.member_id = ?
            GROUP BY c.name
            ORDER BY count DESC
            LIMIT 1
        """, (member_id,))
        fav_row = cursor.fetchone()
        
        if fav_row:
            favorite_prev_category = fav_row['name']
        else:
            # Default favorite category based on membership type if they haven't borrowed anything yet
            if membership_type == "Student":
                favorite_prev_category = "Programming"
            elif membership_type == "Faculty":
                favorite_prev_category = "Data Science"
            else:
                favorite_prev_category = "Language"

        conn.close()

        return {
            "membership_type": membership_type,
            "borrow_count": borrow_count,
            "avg_duration": avg_duration,
            "favorite_prev_category": favorite_prev_category
        }

    def predict_recommendations(self, member_id, top_n=4):
        """Predict recommended book categories for a member."""
        features = self.get_member_features(member_id)
        if not features:
            return []

        # Convert to DataFrame matching expected ML model inputs
        df_features = pd.DataFrame([features])

        # Get prediction probabilities
        try:
            clf = self.model
            classes = clf.classes_
            probs = clf.predict_proba(df_features)[0]
        except Exception as e:
            print(f"Error executing prediction: {e}")
            # Fallback if prediction fails
            classes = ["Programming", "Design", "Marketing", "Data Science"]
            probs = [0.4, 0.3, 0.2, 0.1]

        # Combine classes and probabilities, then sort
        recommendations = []
        for category, prob in zip(classes, probs):
            match_percentage = int(prob * 100)
            
            # Map classification status
            if match_percentage >= 75:
                classification = "Excellent Match"
            elif match_percentage >= 50:
                classification = "Good Match"
            elif match_percentage >= 25:
                classification = "Average Match"
            else:
                classification = "Poor Match"

            recommendations.append({
                "category": category,
                "score": match_percentage,
                "classification": classification
            })

        # Sort by compatibility score in descending order
        recommendations = sorted(recommendations, key=lambda x: x['score'], reverse=True)
        return recommendations[:top_n]
