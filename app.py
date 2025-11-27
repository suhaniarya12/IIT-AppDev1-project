import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from datetime import date, datetime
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
    is_blacklisted = db.Column(db.Boolean, default=False)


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
    specialisation = db.Column(db.String(100))
    is_blacklisted = db.Column(db.Boolean, default=False)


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
    return render_template('index.html')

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
            if user:
                if user.is_blacklisted:
                    flash("Your account is blocked. Contact admin.", "error")
                    return redirect(url_for('login'))
                if check_password_hash(user.password, password):
                    session['role'] = 'patient'
                    session['user_id'] = user.id
                    return redirect(url_for('patient_dashboard'))

        # DOCTOR LOGIN
        elif role == 'doctor':
            user = Doctor.query.filter_by(username=username).first()
            if user:
                if user.is_blacklisted:
                    flash("Your account is blocked. Contact admin.", "error")
                    return redirect(url_for('login'))
                if check_password_hash(user.password, password):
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
        return "Unauthorised", 403

    total_doctors = Doctor.query.count()
    total_patients = Patient.query.count()
    total_appointments = Appointment.query.count()

    return render_template(
        'admin_dashboard.html',
        total_doctors=total_doctors,
        total_patients=total_patients,
        total_appointments=total_appointments
    )

@app.route('/admin/add_doctor', methods=['GET', 'POST'])
def add_doctor():
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    if request.method == 'POST':
        name = request.form.get('name')
        username = request.form.get('username')
        password = request.form.get('password')
        specialisation = request.form.get('specialisation')

        if Doctor.query.filter_by(username=username).first():
            flash("Username already exists")
            return redirect(url_for('add_doctor'))

        doctor = Doctor(
            name=name,
            username=username,
            password=generate_password_hash(password),
            specialisation=specialisation
        )
        db.session.add(doctor)
        db.session.commit()

        flash("Doctor added!")
        return redirect(url_for('admin_dashboard'))

    return render_template('add_doctor.html')

@app.route('/admin/view_doctors')
def view_doctors():
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    doctors = Doctor.query.all()
    return render_template('view_doctors.html', doctors=doctors)

@app.route('/admin/edit_doctor/<int:doctor_id>', methods=['GET', 'POST'])
def edit_doctor(doctor_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    doctor = Doctor.query.get(doctor_id)

    if request.method == 'POST':
        doctor.name = request.form.get('name')
        doctor.specialisation = request.form.get('specialisation')
        db.session.commit()

        flash("Doctor updated!")
        return redirect(url_for('view_doctors'))

    return render_template('edit_doctor.html', doctor=doctor)

@app.route('/admin/edit_patient/<int:patient_id>', methods=['GET', 'POST'])
def edit_patient(patient_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)

    if request.method == 'POST':
        patient.first_name = request.form.get('first_name') or patient.first_name
        patient.last_name = request.form.get('last_name') or patient.last_name
        patient.phone = request.form.get('phone') or patient.phone
        db.session.commit()

        flash("Patient updated!", "success")
        return redirect(url_for('view_patients'))

    return render_template('edit_patient.html', patient=patient)


@app.route('/admin/delete_doctor/<int:doctor_id>')
def delete_doctor(doctor_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    doctor = Doctor.query.get(doctor_id)
    db.session.delete(doctor)
    db.session.commit()

    flash("Doctor deleted!")
    return redirect(url_for('view_doctors'))

@app.route('/admin/view_patients')
def view_patients():
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    patients = Patient.query.all()
    return render_template('view_patients.html', patients=patients)

# DELETE patient
@app.route('/admin/delete_patient/<int:patient_id>')
def delete_patient(patient_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)
    db.session.delete(patient)
    db.session.commit()
    flash("Patient deleted permanently.", "success")
    return redirect(url_for('view_patients'))

# BLACKLIST patient
@app.route('/admin/blacklist_patient/<int:patient_id>')
def blacklist_patient(patient_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)
    patient.is_blacklisted = True
    db.session.commit()
    flash("Patient blacklisted.", "success")
    return redirect(url_for('view_patients'))

# UNBLACKLIST patient
@app.route('/admin/unblacklist_patient/<int:patient_id>')
def unblacklist_patient(patient_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)
    patient.is_blacklisted = False
    db.session.commit()
    flash("Patient un-blacklisted.", "success")
    return redirect(url_for('view_patients'))

# BLACKLIST doctor
@app.route('/admin/blacklist_doctor/<int:doctor_id>')
def blacklist_doctor(doctor_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)
    doctor.is_blacklisted = True
    db.session.commit()
    flash("Doctor blacklisted.", "success")
    return redirect(url_for('view_doctors'))

# UNBLACKLIST doctor
@app.route('/admin/unblacklist_doctor/<int:doctor_id>')
def unblacklist_doctor(doctor_id):
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)
    doctor.is_blacklisted = False
    db.session.commit()
    flash("Doctor un-blacklisted.", "success")
    return redirect(url_for('view_doctors'))


@app.route('/admin/appointments')
def view_appointments():
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    today = datetime.now().date()
    upcoming = Appointment.query.filter(Appointment.date >= today).order_by(Appointment.date, Appointment.time).all()
    past = Appointment.query.filter(Appointment.date < today).order_by(Appointment.date.desc(), Appointment.time.desc()).all()

    return render_template('view_appointments.html', upcoming=upcoming, past=past)


@app.route('/admin/search', methods=['GET', 'POST'])
def admin_search():
    if session.get('role') != 'admin':
        return "Unauthorized", 403

    results = None

    if request.method == 'POST':
        q = request.form.get('query')

        # Search Patients by name, id, or phone
        patients = Patient.query.filter(
            (Patient.first_name.contains(q)) |
            (Patient.last_name.contains(q)) |
            (Patient.phone.contains(q)) |
            (Patient.id == q)
        ).all()

        # Search Doctors by name or specialisation
        doctors = Doctor.query.filter(
            (Doctor.name.contains(q)) |
            (Doctor.specialisation.contains(q))
        ).all()

        results = {
            "patients": patients,
            "doctors": doctors
        }

    return render_template("search.html", results=results)


@app.route('/doctor/dashboard')
def doctor_dashboard():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor_id = session.get('user_id')
    doctor = Doctor.query.get_or_404(doctor_id)

    today = date.today()

    # Today's appointments for this doctor
    todays_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date == today
    ).order_by(Appointment.time).all()

    # Number of upcoming appointments (today or future)
    upcoming_count = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date >= today
    ).count()

    return render_template(
        'doctor_dashboard.html',
        doctor=doctor,
        todays_appointments=todays_appointments,
        upcoming_count=upcoming_count
    )

@app.route('/doctor/appointments')
def doctor_all_appointments():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor_id = session.get('user_id')
    appointments = Appointment.query.filter_by(doctor_id=doctor_id)\
                                    .order_by(Appointment.date, Appointment.time)\
                                    .all()

    return render_template('doctor_appointments.html', appointments=appointments)

@app.route('/doctor/appointment/<int:appointment_id>/complete')
def complete_appointment(appointment_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = "Completed"
    db.session.commit()

    flash("Appointment marked as completed.", "success")
    return redirect(url_for('doctor_all_appointments'))

@app.route('/doctor/appointment/<int:appointment_id>/cancel')
def cancel_appointment(appointment_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)
    appointment.status = "Cancelled"
    db.session.commit()

    flash("Appointment cancelled.", "success")
    return redirect(url_for('doctor_all_appointments'))

@app.route('/doctor/appointments/weekly')
def doctor_weekly_appointments():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor_id = session['user_id']
    today = date.today()
    next_week = today.replace(day=today.day + 7)

    appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor_id,
        Appointment.date >= today,
        Appointment.date <= next_week
    ).order_by(Appointment.date, Appointment.time).all()

    return render_template('doctor_weekly_appointments.html', appointments=appointments)


@app.route('/doctor/treatment/<int:appointment_id>/add', methods=['GET', 'POST'])
def add_treatment(appointment_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)

    if request.method == 'POST':
        diagnosis = request.form.get('diagnosis')
        prescription = request.form.get('prescription')
        notes = request.form.get('notes')

        treatment = Treatment(
            appointment_id=appointment.id,
            diagnosis=diagnosis,
            prescription=prescription,
            notes=notes
        )

        appointment.status = "Completed"

        db.session.add(treatment)
        db.session.commit()

        flash("Treatment added successfully.", "success")
        return redirect(url_for('doctor_all_appointments'))

    return render_template('add_treatment.html', appointment=appointment)

@app.route('/doctor/treatment/<int:appointment_id>/edit', methods=['GET', 'POST'])
def edit_treatment(appointment_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)
    treatment = appointment.treatment

    if request.method == 'POST':
        treatment.diagnosis = request.form.get('diagnosis')
        treatment.prescription = request.form.get('prescription')
        treatment.notes = request.form.get('notes')
        db.session.commit()

        flash("Treatment updated.", "success")
        return redirect(url_for('doctor_all_appointments'))

    return render_template('edit_treatment.html', treatment=treatment, appointment=appointment)

@app.route('/doctor/update_availability', methods=['GET', 'POST'])
def doctor_update_availability():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor = Doctor.query.get(session['user_id'])

    if request.method == 'POST':
        doctor.availability = request.form.get('availability')
        db.session.commit()
        flash("Availability updated!", "success")
        return redirect(url_for('doctor_dashboard'))

    return render_template('doctor_update_availability.html', doctor=doctor)

@app.route('/doctor/patient/<int:patient_id>/history')
def patient_history(patient_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)

    history = Appointment.query.filter_by(patient_id=patient_id)\
        .order_by(Appointment.date.desc()).all()

    return render_template('patient_history.html', patient=patient, history=history)


@app.route('/doctor/edit_profile', methods=['GET', 'POST'])
def doctor_edit_profile():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor = Doctor.query.get(session['user_id'])

    if request.method == 'POST':
        doctor.name = request.form.get('name')
        doctor.username = request.form.get('username')
        doctor.specialisation = request.form.get('specialisation')

        new_password = request.form.get('password')
        if new_password:
            doctor.password = generate_password_hash(new_password)

        db.session.commit()
        flash("Profile updated!", "success")
        return redirect(url_for('doctor_dashboard'))

    return render_template('doctor_edit_profile.html', doctor=doctor)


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
