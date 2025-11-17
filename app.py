import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.secret_key = 'supersecretkey123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'hospital.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    phone = db.Column(db.String(15))
    dob = db.Column(db.Date)
    appointments = db.relationship('Appointment', backref='patient', lazy=True)

class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Doctor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    availability = db.Column(db.String(200))
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    appointments = db.relationship('Appointment', backref='doctor', lazy=True)

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    doctors = db.relationship('Doctor', backref='department', lazy=True)

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    patient_id = db.Column(db.Integer, db.ForeignKey('patient.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('doctor.id'), nullable=False)

    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)

    status = db.Column(db.String(20), default="Booked")

class Treatment(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'))
    
    diagnosis = db.Column(db.String(200))
    prescription = db.Column(db.String(200))
    notes = db.Column(db.String(300))

    appointment = db.relationship('Appointment', backref='treatment', uselist=False)


@app.route('/')
def index():
    return "Hello, World!"

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        phone = request.form.get('phone')
        dob_str = request.form.get('dob')
        
        if not username or not password or not first_name or not last_name:
            flash('Please fill out all required fields.')
            return redirect(url_for('register'))

        existing_patient = Patient.query.filter_by(username=username).first()
        if existing_patient:
            flash('That username is already taken. Please choose a different one.')
            return redirect(url_for('register'))

        dob = datetime.strptime(dob_str, '%Y-%m-%d') if dob_str else None
        
        new_patient = Patient(
            username=username,
            password=generate_password_hash(password, method='pbkdf2:sha256'),
            first_name=first_name,
            last_name=last_name,
            phone=phone,
            dob=dob
        )
        
        db.session.add(new_patient)
        db.session.commit()
        
        flash('Account created successfully! You can now log in.', 'success')
        return redirect(url_for('login')) 

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        role = request.form.get('role')       # NEW: dropdown choice
        username = request.form.get('username')
        password = request.form.get('password')

        # PATIENT LOGIN
        if role == 'patient':
            user = Patient.query.filter_by(username=username).first()
            if user and check_password_hash(user.password, password):
                session['role'] = 'patient'
                session['user_id'] = user.id
                return redirect(url_for('patient_dashboard'))

        # DOCTOR LOGIN
        elif role == 'doctor':
            user = Doctor.query.filter_by(username=username).first()
            if user and check_password_hash(user.password, password):
                session['role'] = 'doctor'
                session['user_id'] = user.id
                return redirect(url_for('doctor_dashboard'))

        # ADMIN LOGIN
        elif role == 'admin':
            user = Admin.query.filter_by(username=username).first()
            if user and check_password_hash(user.password, password):
                session['role'] = 'admin'
                session['user_id'] = user.id
                return redirect(url_for('admin_dashboard'))

        flash("Invalid username/password or role.", "error")
        return redirect(url_for('login'))

    return render_template('login.html')


@app.route('/patient/dashboard')
def patient_dashboard():
    if session.get('role') != 'patient':
        return "Unauthorized", 403
    return "Welcome Patient!"


@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return "Unauthorized", 403
    return "Welcome Admin! Manage Doctors & Appointments."


@app.route('/doctor/dashboard')
def doctor_dashboard():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403
    return "Welcome Doctor! View your appointments."



if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        if not Admin.query.filter_by(username="admin").first():
            admin = Admin(
                username="admin",
                password=generate_password_hash("admin123", method='pbkdf2:sha256')
            )
            db.session.add(admin)

        db.session.commit()
    app.run(debug=True)
