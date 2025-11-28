# Student Portal - Flask (single-file example)
# Features included:
# - Secure registration/login with hashed passwords
# - Admin panel (simple role check)
# - Upload / download notes & assignments
# - Attendance module (mark & view)
# - Marks module
# - Timetable module
# - Basic REST API endpoints
# - SQLite for easy testing (switch to Postgres/MySQL for production)
# - Simple HTML templates returned as strings (replace with Jinja templates in /templates for production)

from flask import Flask, render_template_string, request, redirect, url_for, session, send_from_directory, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'change_this_super_secret'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///college_portal.db'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB upload limit
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc', 'pptx', 'xlsx', 'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


db = SQLAlchemy(app)

# -------------------- Models --------------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='student')  # 'student' or 'admin'

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(200), nullable=False)


class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))


class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(300), nullable=False)
    uploader_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    date = db.Column(db.Date, nullable=False)
    present = db.Column(db.Boolean, default=False)


class Mark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    marks = db.Column(db.Float, nullable=False)


class Timetable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))
    day = db.Column(db.String(20))
    start_time = db.Column(db.String(10))
    end_time = db.Column(db.String(10))
    venue = db.Column(db.String(100))


# -------------------- Utilities --------------------
def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    return User.query.get(uid)


def login_required(fn):
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for('login'))
        return fn(*args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper


def admin_required(fn):
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user.role != 'admin':
            return "Access denied: Admins only", 403
        return fn(*args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper


# -------------------- Simple HTML snippets --------------------
base_nav = """
<nav>
  <a href='/'>Home</a> |
  {% if user %}
    <a href='/dashboard'>Dashboard</a> |
    <a href='/notes'>Notes</a> |
    <a href='/attendance'>Attendance</a> |
    <a href='/marks'>Marks</a> |
    <a href='/timetable'>Timetable</a> |
    {% if user.role == 'admin' %}<a href='/admin'>Admin</a> |{% endif %}
    <a href='/logout'>Logout</a>
  {% else %}
    <a href='/login'>Login</a> |
    <a href='/register'>Register</a>
  {% endif %}
</nav>
<hr>
"""

home_template = """
<!doctype html>
<title>College Student Portal</title>
""" + base_nav + """
<h1>Welcome to College Student Portal</h1>
<p>Simple demo app. Replace these in-code templates with real Jinja templates in /templates for production.</p>
"""

# -------------------- Routes - Auth --------------------
@app.route('/')
def home():
    return render_template_string(home_template, user=current_user())


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(email=email).first():
            flash('Email already registered')
            return redirect(url_for('register'))
        u = User(name=name, email=email)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        session['user_id'] = u.id
        return redirect(url_for('dashboard'))

    form = """
    <h2>Register</h2>
    <form method='post'>
      Name: <input name='name' required><br>
      Email: <input name='email' type='email' required><br>
      Password: <input name='password' type='password' required><br>
      <button>Register</button>
    </form>
    """
    return render_template_string(base_nav + form, user=current_user())


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            return redirect(url_for('dashboard'))
        flash('Invalid credentials')
        return redirect(url_for('login'))

    form = """
    <h2>Login</h2>
    <form method='post'>
      Email: <input name='email' type='email' required><br>
      Password: <input name='password' type='password' required><br>
      <button>Login</button>
    </form>
    """
    return render_template_string(base_nav + form, user=current_user())


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('home'))


# -------------------- Dashboard --------------------
@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    content = f"<h2>Dashboard</h2><p>Welcome {user.name} ({user.email}) - Role: {user.role}</p>"
    return render_template_string(base_nav + content, user=user)


# -------------------- Notes / File Upload --------------------
@app.route('/notes', methods=['GET', 'POST'])
@login_required
def notes():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file part')
            return redirect(url_for('notes'))
        file = request.files['file']
        if file.filename == '':
            flash('No selected file')
            return redirect(url_for('notes'))
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            ts = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            saved_name = ts + '_' + filename
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], saved_name))
            n = Note(filename=saved_name, uploader_id=current_user().id)
            db.session.add(n)
            db.session.commit()
            flash('File uploaded')
            return redirect(url_for('notes'))
        flash('File type not allowed')
        return redirect(url_for('notes'))

    notes = Note.query.order_by(Note.uploaded_at.desc()).all()
    list_html = '<h2>Notes & Assignments</h2>'
    list_html += "<form method='post' enctype='multipart/form-data'>Upload: <input type='file' name='file'> <button>Upload</button></form><br>"
    for n in notes:
        uploader = User.query.get(n.uploader_id)
        list_html += f"<div>{n.filename} - uploaded by {uploader.name} at {n.uploaded_at} - <a href='/uploads/{n.filename}'>Download</a></div>"
    return render_template_string(base_nav + list_html, user=current_user())


@app.route('/uploads/<path:filename>')
@login_required
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)


# -------------------- Attendance --------------------
@app.route('/attendance', methods=['GET', 'POST'])
@login_required
def attendance():
    user = current_user()
    if request.method == 'POST':
        # Only admin or teacher should mark attendance; for demo allow admin only
        if user.role != 'admin':
            flash('Only admin can mark attendance via this form')
            return redirect(url_for('attendance'))
        # expected fields: user_id, course_id, date, present
        uid = int(request.form['user_id'])
        cid = int(request.form['course_id'])
        date = datetime.strptime(request.form['date'], '%Y-%m-%d').date()
        present = request.form.get('present') == 'on'
        att = Attendance(user_id=uid, course_id=cid, date=date, present=present)
        db.session.add(att)
        db.session.commit()
        flash('Attendance recorded')
        return redirect(url_for('attendance'))

    # show user's attendance
    records = Attendance.query.filter_by(user_id=user.id).order_by(Attendance.date.desc()).all()
    content = '<h2>Your Attendance</h2>'
    for r in records:
        course = Course.query.get(r.course_id)
        content += f"<div>{r.date} - {course.title if course else 'Course'} - {'Present' if r.present else 'Absent'}</div>"

    # quick admin form
    if user.role == 'admin':
        users = User.query.all()
        courses = Course.query.all()
        form = "<h3>Admin: Mark Attendance</h3><form method='post'>User: <select name='user_id'>"
        for u in users:
            form += f"<option value='{u.id}'>{u.name} ({u.email})</option>"
        form += "</select>Course: <select name='course_id'>"
        for c in courses:
            form += f"<option value='{c.id}'>{c.title}</option>"
        form += "</select>Date: <input type='date' name='date' required> Present: <input type='checkbox' name='present'><button>Mark</button></form>"
        content += form

    return render_template_string(base_nav + content, user=user)


# -------------------- Marks --------------------
@app.route('/marks', methods=['GET', 'POST'])
@login_required
def marks():
    user = current_user()
    if request.method == 'POST':
        if user.role != 'admin':
            flash('Only admin can add marks')
            return redirect(url_for('marks'))
        uid = int(request.form['user_id'])
        cid = int(request.form['course_id'])
        marks_val = float(request.form['marks'])
        m = Mark(user_id=uid, course_id=cid, marks=marks_val)
        db.session.add(m)
        db.session.commit()
        flash('Marks recorded')
        return redirect(url_for('marks'))

    # show user's marks
    user_marks = Mark.query.filter_by(user_id=user.id).all()
    content = '<h2>Your Marks</h2>'
    for m in user_marks:
        c = Course.query.get(m.course_id)
        content += f"<div>{c.title if c else 'Course'} - {m.marks}</div>"

    if user.role == 'admin':
        users = User.query.all()
        courses = Course.query.all()
        form = "<h3>Admin: Add Marks</h3><form method='post'>User: <select name='user_id'>"
        for u in users:
            form += f"<option value='{u.id}'>{u.name}</option>"
        form += "</select>Course: <select name='course_id'>"
        for c in courses:
            form += f"<option value='{c.id}'>{c.title}</option>"
        form += "</select>Marks: <input name='marks' required type='number' step='0.01'><button>Add</button></form>"
        content += form

    return render_template_string(base_nav + content, user=user)


# -------------------- Timetable --------------------
@app.route('/timetable', methods=['GET', 'POST'])
@login_required
def timetable():
    user = current_user()
    if request.method == 'POST':
        if user.role != 'admin':
            flash('Only admin can add timetable entries')
            return redirect(url_for('timetable'))
        cid = int(request.form['course_id'])
        day = request.form['day']
        start_time = request.form['start_time']
        end_time = request.form['end_time']
        venue = request.form['venue']
        t = Timetable(course_id=cid, day=day, start_time=start_time, end_time=end_time, venue=venue)
        db.session.add(t)
        db.session.commit()
        flash('Timetable entry added')
        return redirect(url_for('timetable'))

    entries = Timetable.query.order_by(Timetable.day).all()
    content = '<h2>Timetable</h2>'
    for e in entries:
        c = Course.query.get(e.course_id)
        content += f"<div>{e.day} {e.start_time}-{e.end_time} | {c.title if c else 'Course'} @ {e.venue}</div>"

    if user.role == 'admin':
        courses = Course.query.all()
        form = "<h3>Admin: Add Timetable</h3><form method='post'>Course: <select name='course_id'>"
        for c in courses:
            form += f"<option value='{c.id}'>{c.title}</option>"
        form += "</select>Day: <input name='day' required> Start: <input name='start_time' required> End: <input name='end_time' required> Venue: <input name='venue' required> <button>Add</button></form>"
        content += form

    return render_template_string(base_nav + content, user=user)


# -------------------- Admin Panel --------------------
@app.route('/admin')
@login_required
@admin_required
def admin_panel():
    users = User.query.all()
    courses = Course.query.all()
    content = '<h2>Admin Panel</h2>'
    content += '<h3>Users</h3>'
    for u in users:
        content += f"<div>{u.id} - {u.name} - {u.email} - {u.role}</div>"
    content += '<h3>Courses</h3>'
    for c in courses:
        content += f"<div>{c.id} - {c.code} - {c.title}</div>"
    # quick form to add course
    content += "<h4>Add Course</h4><form method='post' action='/admin/add_course'>Code: <input name='code' required> Title: <input name='title' required> <button>Add</button></form>"
    return render_template_string(base_nav + content, user=current_user())


@app.route('/admin/add_course', methods=['POST'])
@login_required
@admin_required
def admin_add_course():
    code = request.form['code']
    title = request.form['title']
    c = Course(code=code, title=title)
    db.session.add(c)
    db.session.commit()
    flash('Course added')
    return redirect(url_for('admin_panel'))


# -------------------- REST API (basic) --------------------
@app.route('/api/users', methods=['GET'])
def api_users():
    users = User.query.all()
    return jsonify([{'id':u.id,'name':u.name,'email':u.email,'role':u.role} for u in users])


@app.route('/api/courses', methods=['GET'])
def api_courses():
    courses = Course.query.all()
    return jsonify([{'id':c.id,'code':c.code,'title':c.title} for c in courses])


# -------------------- Init / Run --------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # Create default admin if none exists
        if not User.query.filter_by(email='admin@college.local').first():
            admin = User(name='Admin', email='admin@college.local', role='admin')
            admin.set_password('adminpass')
            db.session.add(admin)
            db.session.commit()
            print('Created default admin: admin@college.local / adminpass')
    app.run(debug=True)

# -------------------- Deployment notes --------------------
# - Replace SECRET_KEY with a secure random value
# - Use PostgreSQL / MySQL in production and put credentials in environment variables
# - Serve static files (uploads) from a secure CDN or behind proper auth
# - Use HTTPS and set secure cookie flags
# - Replace inline HTML templates with Jinja2 templates in a templates/ directory
# - Add role-based access for teachers, students, admins as needed
# - Add unit tests and input validation
# - For file storage in production, consider S3 or other object storage
