import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL',"postgresql://postgres:123@localhost/taskproject")  
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    CLOUDINARY_NAME = os.getenv('CLOUDINARY_NAME')
    CLOUDINARY_API_KEY = os.getenv('CLOUDINARY_API_KEY')
    CLOUDINARY_API_SECRET = os.getenv('CLOUDINARY_API_SECRET')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY')
    ACCESS_TOKEN_EXPIRE_MINUTES = 60*24 # 1 hour in minutes
    ALGORITHM = os.getenv('ALGORITHM')
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
