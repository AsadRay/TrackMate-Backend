from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from . import db

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin' or 'agent'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship to onboarded people
    onboarded_people = db.relationship('OnboardedPerson', backref='agent', lazy=True)


class FieldConfiguration(db.Model):
    """Dynamic field configuration for onboarding forms"""
    __tablename__ = 'field_configurations'
    id = db.Column(db.Integer, primary_key=True)
    field_name = db.Column(db.String(100), nullable=False, unique=True)
    field_label = db.Column(db.String(100), nullable=False)
    field_type = db.Column(db.String(50), nullable=False)  # text, number, email, tel, date
    placeholder = db.Column(db.String(200))
    is_required = db.Column(db.Boolean, default=False)
    field_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class OnboardedPerson(db.Model):
    __tablename__ = 'onboarded_people'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    agent_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    
    custom_fields = db.Column(db.JSON, default={})
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    reviews = db.relationship('Review', backref='person', lazy=True, cascade='all, delete-orphan')
    photos = db.relationship('Photo', backref='person', lazy=True, cascade='all, delete-orphan')


class Review(db.Model):
    __tablename__ = 'reviews'
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.Text, nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey('onboarded_people.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class Photo(db.Model):
    __tablename__ = 'photos'
    id = db.Column(db.Integer, primary_key=True)
    url = db.Column(db.String(500), nullable=False)
    person_id = db.Column(db.Integer, db.ForeignKey('onboarded_people.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)