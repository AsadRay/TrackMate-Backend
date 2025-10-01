from functools import wraps
from flask import request, jsonify
import jwt
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
from .config import Config

JWT_SECRET_KEY = Config.JWT_SECRET_KEY
ALGORITHM = Config.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = Config.ACCESS_TOKEN_EXPIRE_MINUTES

load_dotenv()

 # 24 hours


def create_access_token(user_id, role, email):
    """
    Create a JWT access token for a user
    
    Args:
        user_id: User's database ID
        role: User's role (admin, agent)
        email: User's email
    
    Returns:
        JWT token string
    """
    payload = {
        'user_id': user_id,
        'role': role,
        'email': email,
        'exp': datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        'iat': datetime.utcnow()
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=ALGORITHM)
    return token


def decode_token(token):
    """
    Decode and verify a JWT token
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded payload dict or None if invalid
    """
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_token_from_header():
    """
    Extract JWT token from Authorization header
    
    Returns:
        Token string or None
    """
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith('Bearer '):
        return auth_header.split(' ')[1]
    return None


def verify_token():
    """
    Verify the JWT token from the request header
    
    Returns:
        Tuple of (success: bool, payload: dict or error_msg: str, status_code: int)
    """
    token = get_token_from_header()
    
    if not token:
        return False, 'Missing authorization token', 401
    
    payload = decode_token(token)
    
    if not payload:
        return False, 'Invalid or expired token', 401
    
    return True, payload, 200


def token_required(f):
    """
    Decorator to protect routes with JWT authentication
    Usage: @token_required
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        success, result, status = verify_token()
        
        if not success:
            return jsonify({'msg': result}), status
        
        # Pass the decoded payload to the route function
        request.current_user = result
        return f(*args, **kwargs)
    
    return decorated


def admin_required(f):
    """
    Decorator to protect routes requiring admin role
    Usage: @admin_required
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        success, result, status = verify_token()
        
        if not success:
            return jsonify({'msg': result}), status
        
        if result.get('role') != 'admin':
            return jsonify({'msg': 'Admin access required'}), 403
        
        request.current_user = result
        return f(*args, **kwargs)
    
    return decorated


def agent_required(f):
    """
    Decorator to protect routes requiring agent role
    Usage: @agent_required
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        success, result, status = verify_token()
        
        if not success:
            return jsonify({'msg': result}), status
        
        if result.get('role') != 'agent':
            return jsonify({'msg': 'Agent access required'}), 403
        
        request.current_user = result
        return f(*args, **kwargs)
    
    return decorated


def get_current_user():
    """
    Get the current authenticated user from the request
    
    Returns:
        User payload dict or None
    """
    return getattr(request, 'current_user', None)


def get_pagination_params():
    """
    Extract pagination parameters from request args
    
    Returns:
        Tuple of (page: int, per_page: int)
    """
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 10))
        
        # Validate ranges
        page = max(1, page)
        per_page = min(max(1, per_page), 100)  # Max 100 items per page
        
        return page, per_page
    except (ValueError, TypeError):
        return 1, 10


def paginate_query(query, page, per_page):
    """
    Paginate a SQLAlchemy query
    
    Args:
        query: SQLAlchemy query object
        page: Page number (1-indexed)
        per_page: Items per page
    
    Returns:
        Dict with pagination metadata and items
    """
    paginated = query.paginate(page=page, per_page=per_page, error_out=False)
    
    return {
        'items': paginated.items,
        'pagination': {
            'page': page,
            'per_page': per_page,
            'total_items': paginated.total,
            'total_pages': paginated.pages,
            'has_next': paginated.has_next,
            'has_prev': paginated.has_prev,
            'next_page': page + 1 if paginated.has_next else None,
            'prev_page': page - 1 if paginated.has_prev else None
        }
    }


