from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_jwt_extended import JWTManager
from flask_cors import CORS
import cloudinary
from .config import Config

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Initialize extensions with app
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    # Enable CORS for all routes (for React frontend)
    CORS(app)  # Or CORS(app, origins=["http://localhost:3000"]) for more security

    # Cloudinary config
    cloudinary.config(
        cloud_name=app.config['CLOUDINARY_NAME'],
        api_key=app.config['CLOUDINARY_API_KEY'],
        api_secret=app.config['CLOUDINARY_API_SECRET']
    )

    # Import models AFTER db initialization
    from . import models

    # Register blueprints
    from .routes import main
    app.register_blueprint(main)

    return app