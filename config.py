import os

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'devsecret')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', 'sqlite:///pwaste.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
