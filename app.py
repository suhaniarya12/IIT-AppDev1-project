import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Text
import json
from datetime import date, datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

def generate_realtime_availability(doctor, offset=0):

    start_date = datetime.now().date() + timedelta(days=offset * 7)
    time_slots = ["08:00 - 12:00 am", "04:00 - 09:00 pm"]

    saved = json.loads(doctor.availability or "[]")
    availability_map = {entry["date"]: entry["slots"] for entry in saved}

    result = []

    for i in range(7):
        date_obj = start_date + timedelta(days=i)
        date_str = date_obj.strftime("%d/%m/%Y")

        result.append({
            "date": date_str,
            "slot1": time_slots[0],
            "slot1_available": time_slots[0] in availability_map.get(date_str, []),
            "slot2": time_slots[1],
            "slot2_available": time_slots[1] in availability_map.get(date_str, []),
        })

    return result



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
    appointments = db.relationship('Appointment', backref='patient', cascade= "all, delete-orphan", lazy=True)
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
    availability = db.Column(Text, default='[]')
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    appointments = db.relationship('Appointment', backref='doctor', cascade= "all, delete-orphan", lazy=True)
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
    treatment= db.relationship('Treatment', backref='appointment', uselist=False)

class Treatment(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    appointment_id = db.Column(db.Integer, db.ForeignKey('appointment.id'))
    
    diagnosis = db.Column(db.String(200))
    prescription = db.Column(db.String(200))
    notes = db.Column(db.String(300))

    #appointment = db.relationship('Appointment', backref='treatment', uselist=False)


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

    patient_id = session.get('user_id')

    # Count upcoming appointments
    today = date.today()
    upcoming_count = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.date >= today
    ).count()

    # Count past appointments
    past_count = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.date < today
    ).count()

    patient = Patient.query.get_or_404(patient_id)

    return render_template(
        'patient_dashboard.html',
        patient=patient,
        upcoming_count=upcoming_count,
        past_count=past_count
    )

@app.route('/patient/profile')
def patient_profile():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(session['user_id'])
    return render_template('patient_profile.html', patient=patient)


@app.route('/patient/doctors')
def patient_doctors():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    doctors = Doctor.query.filter_by(is_blacklisted=False).all()
    return render_template('patient_doctors.html', doctors=doctors)

@app.route('/patient/search_doctors', methods=['GET', 'POST'])
def search_doctors():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    results = []

    if request.method == 'POST':
        q = request.form.get('query')
        results = Doctor.query.filter(
            (Doctor.name.contains(q)) |
            (Doctor.specialisation.contains(q))
        ).filter_by(is_blacklisted=False).all()

    return render_template('search_doctors.html', results=results)

@app.route('/patient/book/<int:doctor_id>')
def book_page(doctor_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)

    week = int(request.args.get("week", 0))

    availability_data = generate_realtime_availability(doctor, offset=week)

    return render_template(
        'book_appointment.html',
        doctor=doctor,
        availability_data=availability_data,
        week=week
    )


@app.route('/patient/book/<int:doctor_id>', methods=['POST'])
def book_appointment(doctor_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)

    # Blacklist check
    if doctor.is_blacklisted:
        flash("This doctor is currently unavailable.", "error")
        return redirect(url_for('patient_doctors'))

    patient_id = session['user_id']

    # Slot comes as text like: "08:00 - 12:00 am"
    date_str = request.form.get('date')
    slot_text = request.form.get('time')

    # Convert "08:00 - 12:00 am" → "08:00"
    appt_time_str = slot_text.split(" - ")[0]

    # Convert to real Python date/time
    appt_date = datetime.strptime(date_str, "%d/%m/%Y").date()
    appt_time = datetime.strptime(appt_time_str, "%H:%M").time()

    # Block past dates
    if appt_date < date.today():
        flash("Cannot book past dates.", "error")
        return redirect(url_for('book_page', doctor_id=doctor_id))

    # Prevent double booking
    existing = Appointment.query.filter_by(
        doctor_id=doctor_id,
        date=appt_date,
        time=appt_time
    ).first()

    if existing:
        flash("This time slot is already booked. Choose another slot.", "error")
        return redirect(url_for('book_page', doctor_id=doctor_id))

    # Create appointment
    new_appt = Appointment(
        patient_id=patient_id,
        doctor_id=doctor_id,
        date=appt_date,
        time=appt_time
    )

    db.session.add(new_appt)
    db.session.commit()

    flash("Appointment booked successfully!", "success")
    return redirect(url_for('patient_dashboard'))

@app.route('/patient/book/<int:doctor_id>/choose-time')
def choose_time(doctor_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)

    # Read slot details
    date_str = request.args.get("date")
    slot_text = request.args.get("slot")

    # Determine start/end time from slot text
    # Example: "08:00 - 12:00 am"
    start_str = slot_text.split(" - ")[0]   # "08:00"
    end_str   = slot_text.split(" - ")[1]   # "12:00 am"

    start_time = datetime.strptime(start_str, "%H:%M").time()
    end_clean = end_str.replace("am","").replace("pm","").strip()
    end_time = datetime.strptime(end_clean, "%H:%M").time()

    # Generate 30-min intervals
    times = []
    current = datetime.combine(date.today(), start_time)

    end_dt = datetime.combine(date.today(), end_time)

    while current <= end_dt:
        times.append(current.strftime("%H:%M"))
        current += timedelta(minutes=30)

    return render_template(
        "choose_time.html",
        doctor=doctor,
        date=date_str,
        slot=slot_text,
        times=times
    )

@app.route('/patient/book/<int:doctor_id>/confirm', methods=['POST'])
def confirm_booking(doctor_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    doctor = Doctor.query.get_or_404(doctor_id)

    date_str = request.form.get("date")
    time_str = request.form.get("time")

    appt_date = datetime.strptime(date_str, "%d/%m/%Y").date()
    appt_time = datetime.strptime(time_str, "%H:%M").time()

    # Double-booking check
    exists = Appointment.query.filter_by(
        doctor_id=doctor_id,
        date=appt_date,
        time=appt_time
    ).first()

    if exists:
        flash("This time is already booked!", "error")
        return redirect(url_for('book_page', doctor_id=doctor_id))

    new = Appointment(
        patient_id=session['user_id'],
        doctor_id=doctor_id,
        date=appt_date,
        time=appt_time
    )

    db.session.add(new)
    db.session.commit()

    flash("Appointment booked!", "success")
    return redirect(url_for('patient_dashboard'))

@app.route('/patient/appointments/upcoming')
def patient_upcoming():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    patient_id = session['user_id']
    today = date.today()

    appts = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.date >= today
    ).order_by(Appointment.date, Appointment.time).all()

    return render_template("patient_upcoming.html", appts=appts)

@app.route('/patient/appointment/<int:appointment_id>/cancel')
def cancel_patient_appointment(appointment_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)

    # Security: patient can only cancel THEIR appointment
    if appointment.patient_id != session['user_id']:
        return "Unauthorized", 403

    appointment.status = "Cancelled"
    db.session.commit()

    flash("Appointment cancelled.", "success")
    return redirect(url_for('patient_upcoming'))

# STEP 1 → Choose date + slot
@app.route('/patient/appointment/<int:appointment_id>/reschedule')
def reschedule_step1(appointment_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)

    if appointment.patient_id != session['user_id']:
        return "Unauthorized", 403

    doctor = appointment.doctor
    week = int(request.args.get("week", 0))

    availability_data = generate_realtime_availability(doctor, offset=week)

    return render_template(
        "reschedule_step1.html",
        appointment=appointment,
        doctor=doctor,
        availability_data=availability_data,
        week=week
    )


# STEP 2 → Choose time within selected slot
@app.route('/patient/appointment/<int:appointment_id>/reschedule/select_time')
def reschedule_step2(appointment_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)

    selected_date = request.args.get("date")
    selected_slot = request.args.get("slot")

    # Parse "08:00 - 12:00 am"
    start_str = selected_slot.split(" - ")[0]
    end_str = selected_slot.split(" - ")[1].replace("am", "").replace("pm", "").strip()

    start_time = datetime.strptime(start_str, "%H:%M").time()
    end_time = datetime.strptime(end_str, "%H:%M").time()

    # Generate 30-min interval times
    times = []
    dt = datetime.combine(date.today(), start_time)

    while dt.time() < end_time:
        times.append(dt.time().strftime("%H:%M"))
        dt += timedelta(minutes=30)

    return render_template(
        "reschedule_time.html",
        appointment=appointment,
        selected_date=selected_date,
        selected_slot=selected_slot,
        times=times
    )



# STEP 3 → Confirm reschedule
@app.route('/patient/appointment/<int:appointment_id>/reschedule/confirm', methods=['POST'])
def reschedule_confirm(appointment_id):
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    appointment = Appointment.query.get_or_404(appointment_id)

    new_date = datetime.strptime(request.form.get("date"), "%d/%m/%Y").date()
    new_time = datetime.strptime(request.form.get("time"), "%H:%M").time()

    # Prevent conflicts
    conflict = Appointment.query.filter_by(
        doctor_id=appointment.doctor_id,
        date=new_date,
        time=new_time
    ).first()

    if conflict:
        flash("This time slot is already booked.", "error")
        return redirect(url_for('reschedule_step1', appointment_id=appointment_id))

    appointment.date = new_date
    appointment.time = new_time
    db.session.commit()

    flash("Appointment rescheduled!", "success")
    return redirect(url_for('patient_upcoming'))


@app.route('/patient/appointments/past')
def patient_past():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    patient_id = session['user_id']
    today = date.today()

    appts = Appointment.query.filter(
        Appointment.patient_id == patient_id,
        Appointment.date < today
    ).order_by(Appointment.date.desc()).all()

    return render_template("patient_past.html", appts=appts)

@app.route('/patient/edit_profile', methods=['GET', 'POST'])
def patient_edit_profile():
    if session.get('role') != 'patient':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(session['user_id'])

    if request.method == 'POST':
        # Update simple fields
        patient.first_name = request.form.get('first_name') or patient.first_name
        patient.last_name = request.form.get('last_name') or patient.last_name
        patient.phone = request.form.get('phone') or patient.phone

        dob_str = request.form.get('dob')
        if dob_str:
            patient.dob = datetime.strptime(dob_str, "%Y-%m-%d").date()

        # Update password only if user entered a new one
        new_pass = request.form.get('password')
        if new_pass:
            patient.password = generate_password_hash(new_pass)

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for('patient_dashboard'))

    return render_template("patient_edit_profile.html", patient=patient)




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
    print("doctor", doctor)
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
    appointments = Appointment.query.filter_by(doctor_id=doctor_id).order_by(Appointment.date, Appointment.time).all()

    return render_template('doctor_appointments.html', appointments=appointments)

@app.route('/doctor/patient/<int:patient_id>/history')
def patient_history(patient_id):
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    patient = Patient.query.get_or_404(patient_id)

    history = Appointment.query.filter_by(patient_id=patient_id) \
                              .order_by(Appointment.date.desc()) \
                              .all()

    return render_template('patient_history.html', patient=patient, history=history)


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

    # READ week offset from URL (default = 0)
    week = int(request.args.get("week", 0))

    if request.method == 'POST':
        selected_date = request.form.get("selected_date")
        selected_slot = request.form.get("selected_slot")
        remove_slot = request.form.get("remove_slot")  # NEW: remove slot

        saved = json.loads(doctor.availability or "[]")
        availability_map = {entry["date"]: entry["slots"] for entry in saved}

        # REMOVE SLOT
        if remove_slot:
            if selected_date in availability_map and remove_slot in availability_map[selected_date]:
                availability_map[selected_date].remove(remove_slot)
            # Save back
            doctor.availability = json.dumps([
                {"date": d, "slots": s} for d, s in availability_map.items()
            ])
            db.session.commit()
            flash("Availability removed!", "success")
            return redirect(url_for('doctor_update_availability', week=week))

        # ADD SLOT
        if selected_date not in availability_map:
            availability_map[selected_date] = []

        if selected_slot not in availability_map[selected_date]:
            availability_map[selected_date].append(selected_slot)

        doctor.availability = json.dumps([
            {"date": d, "slots": s} for d, s in availability_map.items()
        ])
        db.session.commit()

        flash("Availability updated!", "success")
        return redirect(url_for('doctor_update_availability', week=week))

    availability_data = generate_realtime_availability(doctor, week)

    return render_template(
        'doctor_update_availability.html',
        doctor=doctor,
        availability_data=availability_data,
        week=week
    )

@app.route('/doctor/update_availability/remove', methods=['POST'])
def doctor_remove_slot():
    if session.get('role') != 'doctor':
        return "Unauthorized", 403

    doctor = Doctor.query.get(session['user_id'])

    selected_date = request.form.get("selected_date")
    selected_slot = request.form.get("selected_slot")

    saved = json.loads(doctor.availability or "[]")
    availability_map = {entry["date"]: entry["slots"] for entry in saved}

    if selected_date in availability_map:
        if selected_slot in availability_map[selected_date]:
            availability_map[selected_date].remove(selected_slot)

        # If doctor removes both slots → day becomes fully unavailable
        if len(availability_map[selected_date]) == 0:
            availability_map[selected_date] = []  # keep empty list to mark "no availability"

    doctor.availability = json.dumps([
        {"date": d, "slots": s} for d, s in availability_map.items()
    ])

    db.session.commit()
    flash("Slot removed!", "success")
    return redirect(url_for('doctor_update_availability'))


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
