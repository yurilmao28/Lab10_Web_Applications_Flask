
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import (
    LoginManager, login_user, login_required,
    logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from forms import RegisterForm, LoginForm
from models import db, User, Student

import os
import uuid


# ==========================================
# 1. INITIALIZE FLASK APPLICATION
# ==========================================

app = Flask(__name__, instance_relative_config=True)

app.config['SECRET_KEY'] = 'my-secret-key'

app.config['SQLALCHEMY_DATABASE_URI'] = (
    'sqlite:///' + os.path.join(app.instance_path, 'app.db')
)

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


# Exercise 2: Image Upload Configuration
app.config['UPLOAD_FOLDER'] = os.path.join(
    app.static_folder, 'uploads'
)

app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png'}

ALLOWED_MIME_TYPES = {
    'image/jpeg',
    'image/png'
}


# Initialize database
db.init_app(app)


# ==========================================
# 2. LOGIN MANAGER
# ==========================================

login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ==========================================
# 3. HOME, ABOUT AND CONTACT ROUTES
# ==========================================

@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


# ==========================================
# 4. USER REGISTRATION
# ==========================================

@app.route('/register', methods=['GET', 'POST'])
def register():

    form = RegisterForm()

    if form.validate_on_submit():

        existing_user = User.query.filter_by(
            email=form.email.data
        ).first()

        if existing_user:
            flash("Email already registered.")
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(
            form.password.data
        )

        user = User(
            email=form.email.data,
            password=hashed_pw,
            role='viewer'
        )

        db.session.add(user)
        db.session.commit()

        flash("Registration successful!")
        return redirect(url_for('login'))

    return render_template('register.html', form=form)


# ==========================================
# 5. USER LOGIN
# ==========================================

@app.route('/login', methods=['GET', 'POST'])
def login():

    form = LoginForm()

    if form.validate_on_submit():

        user = User.query.filter_by(
            email=form.email.data
        ).first()

        if user and check_password_hash(
            user.password, form.password.data
        ):

            login_user(user)

            flash("Logged in successfully!")
            return redirect(url_for('students'))

        flash("Invalid email or password.")

    return render_template('login.html', form=form)


# ==========================================
# 6. USER LOGOUT
# ==========================================

@app.route('/logout')
@login_required
def logout():

    logout_user()

    flash("You have been logged out.")

    return redirect(url_for('home'))


# ==========================================
# 7. EXERCISE 2: PROFILE MANAGEMENT
# ==========================================

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():

    if request.method == 'POST':

        display_name = request.form.get(
            'display_name', ''
        ).strip()

        image = request.files.get('profile_image')

        if not display_name:
            flash("Please enter your display name.")
            return redirect(url_for('profile'))

        if len(display_name) > 150:
            flash("Display name must be 150 characters or fewer.")
            return redirect(url_for('profile'))

        current_user.display_name = display_name

        if image and image.filename:

            filename = secure_filename(image.filename)

            if '.' not in filename:
                flash("Invalid image filename.")
                return redirect(url_for('profile'))

            extension = filename.rsplit('.', 1)[1].lower()

            # Check file extension
            if extension not in ALLOWED_EXTENSIONS:
                flash("Only JPG, JPEG, and PNG images are allowed.")
                return redirect(url_for('profile'))

            # Check MIME type
            if image.mimetype not in ALLOWED_MIME_TYPES:
                flash("Invalid image MIME type.")
                return redirect(url_for('profile'))

            # Check actual image file signature
            image_header = image.stream.read(8)
            image.stream.seek(0)

            is_jpeg = image_header.startswith(b'\xff\xd8\xff')
            is_png = image_header.startswith(
                b'\x89PNG\r\n\x1a\n'
            )

            if extension in {'jpg', 'jpeg'} and not is_jpeg:
                flash("Invalid JPEG image.")
                return redirect(url_for('profile'))

            if extension == 'png' and not is_png:
                flash("Invalid PNG image.")
                return redirect(url_for('profile'))

            # Generate unique secure filename
            unique_filename = secure_filename(
                f"user_{current_user.id}_{uuid.uuid4().hex}.{extension}"
            )

            # Create uploads folder if necessary
            os.makedirs(
                app.config['UPLOAD_FOLDER'],
                exist_ok=True
            )

            # Save uploaded image
            image.save(
                os.path.join(
                    app.config['UPLOAD_FOLDER'],
                    unique_filename
                )
            )

            # Store filename in database
            current_user.image_filename = unique_filename

        db.session.commit()

        flash("Profile updated successfully!")

        return redirect(url_for('profile'))

    return render_template(
        'profile.html',
        user=current_user
    )


# ==========================================
# 8. EXERCISE 1: DISPLAY STUDENTS
# ==========================================

@app.route('/students')
@login_required
def students():

    student_list = Student.query.order_by(
        Student.full_name
    ).all()

    return render_template(
        'students.html',
        students=student_list
    )


# ==========================================
# 9. EXERCISE 1: ADD STUDENT (ADMIN ONLY)
# ==========================================

@app.route('/add-student', methods=['POST'])
@login_required
def add_student():

    if current_user.role != 'admin':
        flash("Access denied! Admin privileges required.")
        return redirect(url_for('students'))

    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()

    if not name or not email:
        flash("Please complete all student fields.")
        return redirect(url_for('students'))

    existing_student = Student.query.filter_by(
        email=email
    ).first()

    if existing_student:
        flash("Student email already exists.")
        return redirect(url_for('students'))

    student = Student(
        full_name=name,
        email=email
    )

    db.session.add(student)
    db.session.commit()

    flash("Student added successfully!")

    return redirect(url_for('students'))


# ==========================================
# 10. EXERCISE 1: DELETE STUDENT (ADMIN ONLY)
# ==========================================

@app.route('/delete-student/<int:id>', methods=['POST'])
@login_required
def delete_student(id):

    if current_user.role != 'admin':
        flash("Access denied! Admin privileges required.")
        return redirect(url_for('students'))

    student = Student.query.get_or_404(id)

    db.session.delete(student)
    db.session.commit()

    flash("Student deleted successfully!")

    return redirect(url_for('students'))


# ==========================================
# 11. ERROR HANDLERS
# ==========================================

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(413)
def file_too_large(e):
    flash("Image is too large. Maximum size is 5 MB.")
    return redirect(url_for('profile'))


# ==========================================
# 12. RUN APPLICATION
# ==========================================

if __name__ == '__main__':

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    with app.app_context():
        db.create_all()

    app.run(debug=True)
