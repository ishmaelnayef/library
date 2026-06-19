import os
import pickle
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier

def generate_synthetic_data(num_samples=1000):
    np.random.seed(42)
    
    categories = [
        "Programming", "Design", "Marketing", "Language", "Music", 
        "Photography", "Business", "Data Science", "AI/ML", 
        "Web Development", "Mobile Development", "Cyber Security"
    ]
    
    membership_types = ["Student", "Faculty", "Public"]
    
    data = []
    
    for _ in range(num_samples):
        m_type = np.random.choice(membership_types)
        borrow_count = np.random.randint(1, 40)
        avg_duration = np.random.uniform(3.0, 28.0)
        
        # Decide favorite previous category based on membership type (with some variance)
        if m_type == "Student":
            fav_prob = [0.20, 0.05, 0.05, 0.05, 0.05, 0.05, 0.05, 0.15, 0.15, 0.15, 0.05, 0.05]
        elif m_type == "Faculty":
            fav_prob = [0.10, 0.05, 0.05, 0.10, 0.05, 0.05, 0.15, 0.20, 0.15, 0.05, 0.02, 0.08]
        else: # Public
            fav_prob = [0.05, 0.10, 0.10, 0.15, 0.15, 0.15, 0.10, 0.05, 0.02, 0.05, 0.03, 0.08]
            
        fav_prob = np.array(fav_prob)
        fav_prob = fav_prob / fav_prob.sum()
        fav_prev = np.random.choice(categories, p=fav_prob)
        
        # Determine recommended category (target)
        # Students: mostly Web Dev, Programming, AI/ML
        # Faculty: Data Science, AI/ML, Business
        # Public: Music, Photography, Language, Business
        target_prob = list(fav_prob) # start with previous preference
        
        # Give a slight boost to complementary categories
        if fav_prev in ["Programming", "Web Development"]:
            # boost AI/ML and Cyber Security
            target_prob[categories.index("AI/ML")] += 0.15
            target_prob[categories.index("Cyber Security")] += 0.10
        elif fav_prev in ["Design"]:
            # boost Web Development
            target_prob[categories.index("Web Development")] += 0.20
        elif fav_prev in ["Data Science"]:
            # boost AI/ML
            target_prob[categories.index("AI/ML")] += 0.25
        elif fav_prev in ["Business"]:
            # boost Marketing
            target_prob[categories.index("Marketing")] += 0.20
            
        # Normalize probabilities
        target_prob = np.array(target_prob)
        target_prob = target_prob / target_prob.sum()
        
        rec_cat = np.random.choice(categories, p=target_prob)
        
        data.append({
            "membership_type": m_type,
            "borrow_count": borrow_count,
            "avg_duration": avg_duration,
            "favorite_prev_category": fav_prev,
            "recommended_category": rec_cat
        })
        
    return pd.DataFrame(data)

def train_and_save_model(model_path):
    print("Generating synthetic data for training...")
    df = generate_synthetic_data(1200)
    
    X = df[["membership_type", "borrow_count", "avg_duration", "favorite_prev_category"]]
    y = df["recommended_category"]
    
    # Preprocessing
    numerical_features = ["borrow_count", "avg_duration"]
    categorical_features = ["membership_type", "favorite_prev_category"]
    
    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), numerical_features),
            ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features)
        ]
    )
    
    # Model pipeline
    pipeline = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("classifier", RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42))
    ])
    
    # Split & Train
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    pipeline.fit(X_train, y_train)
    
    train_acc = pipeline.score(X_train, y_train)
    test_acc = pipeline.score(X_test, y_test)
    print(f"Model trained successfully. Train Accuracy: {train_acc:.2%}, Test Accuracy: {test_acc:.2%}")
    
    # Create directory if it doesn't exist
    model_dir = os.path.dirname(model_path)
    if not os.path.exists(model_dir):
        os.makedirs(model_dir)
        
    with open(model_path, "wb") as f:
        pickle.dump(pipeline, f)
    print(f"Model saved to {model_path}")

if __name__ == "__main__":
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    model_path = os.path.join(base_dir, "ml", "model.pkl")
    train_and_save_model(model_path)
