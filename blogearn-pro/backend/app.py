from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import datetime
import os

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), '..', 'templates'))
app.config['SECRET_KEY'] = os.environ.get('BLOGEARN_SECRET', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///../database/blogearn.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Ensure database folder exists
os.makedirs(os.path.join(os.path.dirname(__file__), '..', 'database'), exist_ok=True)

db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    blogs = db.relationship('Blog', backref='author', lazy=True)
    earnings = db.relationship('Earning', backref='user', lazy=True)

class Blog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    excerpt = db.Column(db.String(300))
    featured_image = db.Column(db.String(200))
    tags = db.Column(db.String(200))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    views = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='published')

class Earning(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    source = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, default=0.0)
    description = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# Routes
@app.route('/')
def index():
    blogs = Blog.query.filter_by(status='published').order_by(Blog.created_at.desc()).limit(6).all()
    return render_template('index.html', blogs=blogs)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    user_blogs = Blog.query.filter_by(user_id=user.id).all()
    total_earnings = db.session.query(db.func.sum(Earning.amount)).filter_by(user_id=user.id).scalar() or 0
    
    return render_template('dashboard.html', 
                         user=user, 
                         blogs=user_blogs, 
                         earnings=total_earnings)

@app.route('/create-blog', methods=['GET', 'POST'])
def create_blog():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        excerpt = request.form.get('excerpt')
        tags = request.form.get('tags')
        
        if not title or not content:
            flash('Title and content are required', 'danger')
            return redirect(url_for('create_blog'))
        
        new_blog = Blog(
            title=title,
            content=content,
            excerpt=excerpt,
            tags=tags,
            user_id=session['user_id']
        )
        
        db.session.add(new_blog)
        db.session.commit()
        
        return redirect(url_for('dashboard'))
    
    return render_template('create_blog.html')

@app.route('/blog/<int:blog_id>')
def blog_post(blog_id):
    blog = Blog.query.get_or_404(blog_id)
    blog.views += 1
    db.session.commit()
    
    # Simulate earning from view
    if blog.user_id != session.get('user_id'):
        earning = Earning(
            user_id=blog.user_id,
            source='blog_view',
            amount=0.01,
            description=f'Earning from blog: {blog.title}'
        )
        db.session.add(earning)
        db.session.commit()
    
    return render_template('blog_post.html', blog=blog)

# Authentication Routes
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        if not username or not email or not password:
            flash('All fields are required', 'danger')
            return redirect(url_for('register'))
        
        hashed = generate_password_hash(password)
        new_user = User(username=username, email=email, password=hashed)
        db.session.add(new_user)
        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash('Error creating user: likely duplicate username/email', 'danger')
            return redirect(url_for('register'))
        
        session['user_id'] = new_user.id
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('index'))

# API Routes
@app.route('/api/earnings')
def api_earnings():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    earnings = Earning.query.filter_by(user_id=session['user_id']).all()
    earnings_data = [{
        'id': e.id,
        'source': e.source,
        'amount': e.amount,
        'description': e.description,
        'date': e.created_at.strftime('%Y-%m-%d')
    } for e in earnings]
    
    return jsonify(earnings_data)

if __name__ == '__main__':
    # Create DB tables if needed
    with app.app_context():
        db.create_all()

    # Determine debug mode from environment – default to False in production
    # Recommended: run with a production WSGI server (gunicorn/uwsgi) and
    # set FLASK_ENV=production or ensure environment variable FLASK_DEBUG is not set to '1'.
    flask_debug = os.environ.get('FLASK_DEBUG')
    flask_env = os.environ.get('FLASK_ENV')
    debug = False
    if flask_debug is not None:
        debug = flask_debug.lower() in ('1', 'true', 'yes')
    elif flask_env is not None:
        debug = flask_env.lower() != 'production'

    app.run(debug=debug)