import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev_library_system_key_1298471203')
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATABASE = os.path.join(BASE_DIR, 'database', 'library.db')
    MODEL_PATH = os.path.join(BASE_DIR, 'ml', 'model.pkl')
    
    # Session lifetime
    SESSION_PERMANENT = False
