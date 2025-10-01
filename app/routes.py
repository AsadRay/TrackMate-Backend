from flask import Blueprint, request, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from .models import db, User, OnboardedPerson, Review, Photo, FieldConfiguration
from .task import (
    create_access_token, 
    token_required, 
    admin_required, 
    agent_required,
    get_current_user,
    get_pagination_params,
    paginate_query
)
import cloudinary.uploader
from dotenv import load_dotenv
import os

load_dotenv()

main = Blueprint('main', __name__)


@main.route('/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(email=data.get('email')).first()
    if not user or not check_password_hash(user.password_hash, data.get('password')):
        return jsonify({'msg': 'Invalid credentials'}), 401

    token = create_access_token(user.id, user.role, user.email)
    
    return jsonify({
        'msg': 'Login successful',
        'token': token,
        'user_id': user.id,
        'role': user.role,
        'email': user.email
    }), 200


@main.route('/admin/login', methods=['POST'])
def admin_login():
    data = request.json
    admin_email = os.getenv('ADMIN_EMAIL')
    admin_password = os.getenv('ADMIN_PASSWORD')
    
    if not admin_email or not admin_password:
        return jsonify({'msg': 'Admin credentials not configured'}), 500
    
    if data.get('email') != admin_email or data.get('password') != admin_password:
        return jsonify({'msg': 'Invalid admin credentials'}), 401
    
    admin_user = User.query.filter_by(email=admin_email).first()
    if not admin_user:
        hashed_password = generate_password_hash(admin_password)
        admin_user = User(email=admin_email, password_hash=hashed_password, role='admin')
        db.session.add(admin_user)
        db.session.commit()
    
    token = create_access_token(admin_user.id, admin_user.role, admin_user.email)
    
    return jsonify({
        'msg': 'Admin login successful',
        'token': token,
        'user_id': admin_user.id,
        'role': admin_user.role,
        'email': admin_user.email
    }), 200


@main.route('/admin/create_agent', methods=['POST'])
@admin_required
def create_agent():
    data = request.json
    if not data.get('email') or not data.get('password'):
        return jsonify({'msg': 'Email and password required'}), 400
    
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'msg': 'Email already exists'}), 409
    
    hashed_password = generate_password_hash(data['password'])
    new_agent = User(email=data['email'], password_hash=hashed_password, role='agent')
    db.session.add(new_agent)
    db.session.commit()
    return jsonify({'msg': 'Agent created successfully', 'agent_id': new_agent.id}), 201


@main.route('/admin/view_agents', methods=['GET'])
@admin_required
def view_agents():
    page, per_page = get_pagination_params()
    
    agents_query = User.query.filter_by(role='agent').order_by(User.id.desc())
    paginated_data = paginate_query(agents_query, page, per_page)
    
    result = []
    for agent in paginated_data['items']:
        people = OnboardedPerson.query.filter_by(agent_id=agent.id).all()
        result.append({
            'agent_id': agent.id,
            'email': agent.email,
            'onboarded_count': len(people),
            'people': [
                {
                    'id': p.id,
                    'name': p.name,
                    'custom_fields': p.custom_fields or {},
                    'total_reviews': Review.query.filter_by(person_id=p.id).count(),
                    'total_photos': Photo.query.filter_by(person_id=p.id).count()
                } for p in people
            ]
        })
    
    return jsonify({
        'agents': result,
        'pagination': paginated_data['pagination']
    }), 200


@main.route('/admin/view_person/<int:person_id>', methods=['GET'])
@admin_required
def view_person(person_id):
    person = OnboardedPerson.query.get_or_404(person_id)
    
    reviews = Review.query.filter_by(person_id=person_id).order_by(Review.timestamp.desc()).all()
    photos = Photo.query.filter_by(person_id=person_id).order_by(Photo.timestamp.desc()).all()
    
    reviews_by_date = {}
    for review in reviews:
        date_str = review.timestamp.date().isoformat()
        if date_str not in reviews_by_date:
            reviews_by_date[date_str] = []
        reviews_by_date[date_str].append({
            'id': review.id,
            'text': review.text,
            'time': review.timestamp.time().isoformat()
        })
    
    return jsonify({
        'person': {
            'id': person.id,
            'name': person.name,
            'custom_fields': person.custom_fields or {},
            'agent_id': person.agent_id
        },
        'reviews': [
            {'id': r.id, 'text': r.text, 'timestamp': r.timestamp.isoformat()}
            for r in reviews
        ],
        'photos': [
            {'id': p.id, 'url': p.url, 'timestamp': p.timestamp.isoformat()}
            for p in photos
        ],
        'stats': {
            'total_reviews': len(reviews),
            'total_photos': len(photos),
            'days_tracked': len(reviews_by_date)
        }
    }), 200



@main.route('/field-configurations', methods=['GET'])
@token_required
def get_field_configurations():
    """Get all active field configurations"""
    fields = FieldConfiguration.query.filter_by(is_active=True).order_by(FieldConfiguration.field_order).all()
    return jsonify([{
        'id': f.id,
        'field_name': f.field_name,
        'field_label': f.field_label,
        'field_type': f.field_type,
        'placeholder': f.placeholder,
        'is_required': f.is_required,
        'field_order': f.field_order
    } for f in fields]), 200


@main.route('/admin/field-configurations', methods=['POST'])
@admin_required
def create_field_configuration():
    """Admin: Create new field configuration"""
    data = request.json
    
    if not data.get('field_name') or not data.get('field_label') or not data.get('field_type'):
        return jsonify({'msg': 'field_name, field_label, and field_type are required'}), 400
    
    import re
    if not re.match(r'^[a-z_]+$', data['field_name']):
        return jsonify({'msg': 'field_name must contain only lowercase letters and underscores'}), 400
    
    existing = FieldConfiguration.query.filter_by(field_name=data['field_name']).first()
    if existing:
        return jsonify({'msg': 'Field name already exists'}), 409
    
    field = FieldConfiguration(
        field_name=data['field_name'],
        field_label=data['field_label'],
        field_type=data['field_type'],
        placeholder=data.get('placeholder', ''),
        is_required=data.get('is_required', False),
        field_order=data.get('field_order', 0)
    )
    
    db.session.add(field)
    db.session.commit()
    
    return jsonify({'success': True, 'id': field.id}), 201


@main.route('/admin/field-configurations/<int:field_id>', methods=['PUT'])
@admin_required
def update_field_configuration(field_id):
    """Admin: Update field configuration"""
    field = FieldConfiguration.query.get_or_404(field_id)
    data = request.json
    
    field.field_label = data.get('field_label', field.field_label)
    field.field_type = data.get('field_type', field.field_type)
    field.placeholder = data.get('placeholder', field.placeholder)
    field.is_required = data.get('is_required', field.is_required)
    field.field_order = data.get('field_order', field.field_order)
    field.is_active = data.get('is_active', field.is_active)
    
    db.session.commit()
    return jsonify({'success': True}), 200


@main.route('/admin/field-configurations/<int:field_id>', methods=['DELETE'])
@admin_required
def delete_field_configuration(field_id):
    """Admin: Soft delete field configuration"""
    field = FieldConfiguration.query.get_or_404(field_id)
    field.is_active = False  # Soft delete
    db.session.commit()
    return jsonify({'success': True}), 200



@main.route('/agent/onboard', methods=['POST'])
@agent_required
def onboard_person():
    current_user = get_current_user()
    agent_id = current_user['user_id']
    
    data = request.json
    
    if not data.get('name'):
        return jsonify({'msg': 'Name is required'}), 400
    
    fields = FieldConfiguration.query.filter_by(is_active=True, is_required=True).all()
    for field in fields:
        if not data.get(field.field_name):
            return jsonify({'msg': f'{field.field_label} is required'}), 400
    
    name = data.pop('name')
    
   
    
    new_person = OnboardedPerson(
        name=name,
        agent_id=agent_id,
        custom_fields=data,  
     
    )
    
    db.session.add(new_person)
    db.session.commit()
    
    return jsonify({'msg': 'Person onboarded', 'id': new_person.id, 'success': True}), 201


@main.route('/agent/dashboard', methods=['GET'])
@agent_required
def agent_dashboard():
    current_user = get_current_user()
    agent_id = current_user['user_id']
    
    page, per_page = get_pagination_params()
    
    people_query = OnboardedPerson.query.filter_by(agent_id=agent_id).order_by(OnboardedPerson.id.desc())
    paginated_data = paginate_query(people_query, page, per_page)
    
    result = []
    for person in paginated_data['items']:
        latest_review = Review.query.filter_by(person_id=person.id).order_by(Review.timestamp.desc()).first()
        latest_photo = Photo.query.filter_by(person_id=person.id).order_by(Photo.timestamp.desc()).first()
        
        result.append({
            'id': person.id,
            'name': person.name,
            'custom_fields': person.custom_fields or {},
            'latest_review': latest_review.text if latest_review else None,
            'latest_photo': latest_photo.url if latest_photo else None,
            'total_reviews': Review.query.filter_by(person_id=person.id).count(),
            'total_photos': Photo.query.filter_by(person_id=person.id).count()
        })
    
    return jsonify({
        'people': result,
        'pagination': paginated_data['pagination']
    }), 200


@main.route('/agent/person/<int:person_id>', methods=['GET'])
@agent_required
def get_person_details(person_id):
    current_user = get_current_user()
    agent_id = current_user['user_id']
    
    person = OnboardedPerson.query.get_or_404(person_id)
    
    if person.agent_id != agent_id:
        return jsonify({'msg': 'Not authorized for this person'}), 403
    
    reviews = Review.query.filter_by(person_id=person_id).order_by(Review.timestamp.desc()).all()
    reviews_by_date = {}
    for review in reviews:
        date_str = review.timestamp.date().isoformat()
        if date_str not in reviews_by_date:
            reviews_by_date[date_str] = []
        reviews_by_date[date_str].append({
            'id': review.id,
            'text': review.text,
            'time': review.timestamp.time().isoformat()
        })
    
    photos = Photo.query.filter_by(person_id=person_id).order_by(Photo.timestamp.desc()).all()
    
    return jsonify({
        'person': {
            'id': person.id,
            'name': person.name,
            'custom_fields': person.custom_fields or {},
        },
        'reviews_by_date': reviews_by_date,
        'photos': [{'url': photo.url, 'timestamp': photo.timestamp.isoformat()} for photo in photos],
        'stats': {
            'total_reviews': len(reviews),
            'total_photos': len(photos),
            'days_tracked': len(reviews_by_date)
        }
    }), 200


@main.route('/agent/add_review/<int:person_id>', methods=['POST'])
@agent_required
def add_review(person_id):
    current_user = get_current_user()
    agent_id = current_user['user_id']
    
    person = OnboardedPerson.query.get_or_404(person_id)
    
    if person.agent_id != agent_id:
        return jsonify({'msg': 'Not authorized for this person'}), 403
    
    data = request.json
    if not data.get('text'):
        return jsonify({'msg': 'Review text required'}), 400
    
    new_review = Review(text=data['text'], person_id=person_id)
    db.session.add(new_review)
    db.session.commit()
    return jsonify({'msg': 'Review added', 'review_id': new_review.id}), 201


@main.route('/agent/upload_photo/<int:person_id>', methods=['POST'])
@agent_required
def upload_photo(person_id):
    current_user = get_current_user()
    agent_id = current_user['user_id']
    
    person = OnboardedPerson.query.get_or_404(person_id)
    
    if person.agent_id != agent_id:
        return jsonify({'msg': 'Not authorized for this person'}), 403
    
    if 'photo' not in request.files:
        return jsonify({'msg': 'No photo provided'}), 400
    
    file = request.files['photo']
    try:
        upload_result = cloudinary.uploader.upload(file, folder=f"onboarded_person_{person_id}")
        new_photo = Photo(url=upload_result['secure_url'], person_id=person_id)
        db.session.add(new_photo)
        db.session.commit()
        return jsonify({'msg': 'Photo uploaded', 'url': new_photo.url, 'photo_id': new_photo.id}), 201
    except Exception as e:
        return jsonify({'msg': f'Upload failed: {str(e)}'}), 500


@main.route('/get_photos/<int:person_id>', methods=['GET'])
@token_required
def get_photos(person_id):
    """Get paginated photos for a person"""
    current_user = get_current_user()
    person = OnboardedPerson.query.get_or_404(person_id)
    
    if current_user['role'] == 'agent' and person.agent_id != current_user['user_id']:
        return jsonify({'msg': 'Not authorized for this person'}), 403
    
    page, per_page = get_pagination_params()
    
    photos_query = Photo.query.filter_by(person_id=person_id).order_by(Photo.timestamp.desc())
    paginated_data = paginate_query(photos_query, page, per_page)
    
    photos_list = [
        {
            'id': p.id,
            'url': p.url,
            'timestamp': p.timestamp.isoformat()
        } for p in paginated_data['items']
    ]
    
    return jsonify({
        'photos': photos_list,
        'pagination': paginated_data['pagination']
    }), 200


@main.route('/get_reviews/<int:person_id>', methods=['GET'])
@token_required
def get_reviews(person_id):
    current_user = get_current_user()
    person = OnboardedPerson.query.get_or_404(person_id)
    
    if current_user['role'] == 'agent' and person.agent_id != current_user['user_id']:
        return jsonify({'msg': 'Not authorized for this person'}), 403
    
    page, per_page = get_pagination_params()
    
    reviews_query = Review.query.filter_by(person_id=person_id).order_by(Review.timestamp.desc())
    paginated_data = paginate_query(reviews_query, page, per_page)
    
    reviews_list = [
        {
            'id': r.id,
            'text': r.text,
            'timestamp': r.timestamp.isoformat(),
            'date': r.timestamp.date().isoformat()
        } for r in paginated_data['items']
    ]
    
    return jsonify({
        'reviews': reviews_list,
        'pagination': paginated_data['pagination']
    }), 200