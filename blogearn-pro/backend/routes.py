from flask import render_template, request, jsonify, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from .models import User, Blog, Earning, Comment, db
from .monetization import MonetizationEngine

def init_routes(app):
    monetization = MonetizationEngine()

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
            import bleach
            
            # Configure bleach with allowed tags and attributes
            allowed_tags = [
                'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
                'ul', 'ol', 'li', 'blockquote', 'code', 'pre', 'hr', 'a', 'img'
            ]
            allowed_attributes = {
                'a': ['href', 'title', 'target'],
                'img': ['src', 'alt', 'title', 'width', 'height']
            }
            
            title = bleach.clean(request.form['title'], tags=[], strip=True)
            content = bleach.clean(
                request.form['content'],
                tags=allowed_tags,
                attributes=allowed_attributes,
                strip=True
            )
            excerpt = bleach.clean(request.form['excerpt'], tags=[], strip=True)
            tags = bleach.clean(request.form['tags'], tags=[], strip=True)
            
            new_blog = Blog(
                title=title,
                content=content,
                excerpt=excerpt,
                tags=tags,
                user_id=session['user_id']
            )
            
            if 'featured_image' in request.files:
                file = request.files['featured_image']
                if file:
                    filename = secure_filename(file.filename)
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                    new_blog.featured_image = filename
            
            db.session.add(new_blog)
            db.session.commit()
            
            flash('Blog post created successfully!', 'success')
            return redirect(url_for('dashboard'))
        
        return render_template('create_blog.html')

    @app.route('/blog/<int:blog_id>')
    def blog_post(blog_id):
        blog = Blog.query.get_or_404(blog_id)
        blog.views += 1
        db.session.commit()
        
        comments = Comment.query.filter_by(blog_id=blog_id, parent_id=None).all()
        
        # Calculate earnings if viewer is not the author
        if blog.user_id != session.get('user_id'):
            earning = monetization.process_view_earning(blog)
            if earning:
                db.session.add(earning)
                db.session.commit()
        
        return render_template('blog_post.html', blog=blog, comments=comments)

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            username = request.form['username']
            email = request.form['email']
            password = generate_password_hash(request.form['password'])
            
            if User.query.filter_by(email=email).first():
                flash('Email already registered', 'error')
                return redirect(url_for('register'))
            
            new_user = User(username=username, email=email, password=password)
            db.session.add(new_user)
            db.session.commit()
            
            session['user_id'] = new_user.id
            flash('Registration successful!', 'success')
            return redirect(url_for('dashboard'))
        
        return render_template('register.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            email = request.form['email']
            password = request.form['password']
            
            user = User.query.filter_by(email=email).first()
            if user and check_password_hash(user.password, password):
                session['user_id'] = user.id
                flash('Logged in successfully!', 'success')
                return redirect(url_for('dashboard'))
            
            flash('Invalid email or password', 'error')
        
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        session.pop('user_id', None)
        flash('Logged out successfully!', 'success')
        return redirect(url_for('index'))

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
            'date': e.created_at.strftime('%Y-%m-%d'),
            'status': e.status
        } for e in earnings]
        
        return jsonify(earnings_data)

    @app.route('/comment/<int:blog_id>', methods=['POST'])
    def add_comment(blog_id):
        if 'user_id' not in session:
            return jsonify({'error': 'Not authenticated'}), 401
        
        content = request.form.get('content')
        parent_id = request.form.get('parent_id')
        
        comment = Comment(
            content=content,
            user_id=session['user_id'],
            blog_id=blog_id,
            parent_id=parent_id
        )
        
        db.session.add(comment)
        db.session.commit()
        
        return jsonify({
            'id': comment.id,
            'content': comment.content,
            'created_at': comment.created_at.strftime('%Y-%m-%d %H:%M:%S')
        })