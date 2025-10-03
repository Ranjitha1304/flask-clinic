from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail, Message
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = "clinic_secret_key"

# Database setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///appointments.db'
db = SQLAlchemy(app)

# Mail setup (Gmail example)
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'ranjitha13cs@gmail.com'  # Replace with real mail
app.config['MAIL_PASSWORD'] = 'iixy zrjl wzbc vqtk'     # Replace with App password
app.config['MAIL_DEFAULT_SENDER'] = 'ranjitha13cs@gmail.com'
mail = Mail(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    role = db.Column(db.String(10))  # patient or doctor
    start_time = db.Column(db.String(5), default="10:00")  # doctor available from
    end_time = db.Column(db.String(5), default="17:00")    # doctor available till

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    date = db.Column(db.String(20))
    time = db.Column(db.String(20))
    status = db.Column(db.String(20), default="Pending")  # Pending, Confirmed, Completed, Cancelled
    reminder_sent = db.Column(db.Boolean, default=False)

# Routes
@app.route('/')
def index():
    return render_template("index.html")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        if User.query.filter_by(email=email).first():
            flash("Email already registered")
            return redirect(url_for('register'))
        user = User(name=name, email=email, password=password, role=role)
        db.session.add(user)
        db.session.commit()
        flash("Registration successful. Please login.")
        return redirect(url_for('login'))
    return render_template("register.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method=='POST':
        email = request.form['email']
        password = request.form['password']
        user = User.query.filter_by(email=email, password=password).first()
        if user:
            session['user_id'] = user.id
            session['role'] = user.role
            session['user_name'] = user.name
            if user.role=='doctor':
                return redirect(url_for('doctor_dashboard'))
            else:
                return redirect(url_for('patient_dashboard'))
        else:
            flash("Invalid credentials")
    return render_template("login.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# Patient dashboard
@app.route('/patient_dashboard')
def patient_dashboard():
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    user_id = session['user_id']
    appointments = Appointment.query.filter_by(patient_id=user_id).all()
    doctors = User.query.filter_by(role='doctor').all()

    appt_list = []
    for appt in appointments:
        doctor = User.query.get(appt.doctor_id)
        appt_list.append({
            "id": appt.id,
            "doctor_name": doctor.name,
            "date": appt.date,
            "time": appt.time,
            "status": appt.status
        })

    return render_template("patient_dashboard.html", appointments=appt_list, doctors=doctors)

# Book appointment
@app.route('/book/<int:doctor_id>', methods=['GET','POST'])
def book_appointment(doctor_id):
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))
    doctor = User.query.get(doctor_id)

    if request.method=='POST':
        date = request.form['date']
        time = request.form['time']

        # Check if time within doctor's working hours
        start = datetime.strptime(doctor.start_time, "%H:%M")
        end = datetime.strptime(doctor.end_time, "%H:%M")
        selected_time = datetime.strptime(time, "%H:%M")
        if selected_time < start or selected_time > end:
            flash(f"Selected time is outside doctor's working hours ({doctor.start_time}-{doctor.end_time})")
            return redirect(url_for('book_appointment', doctor_id=doctor.id))

        appointment = Appointment(patient_id=session['user_id'], doctor_id=doctor.id, date=date, time=time)
        db.session.add(appointment)
        db.session.commit()
        flash("Appointment booked successfully! Status: Pending")

        # Send booking confirmation email
        patient = User.query.get(session['user_id'])
        msg = Message('Appointment Booked', recipients=[patient.email])
        msg.body = f"Hi {patient.name}, your appointment with Dr. {doctor.name} is booked on {date} at {time}. Status: Pending."
        mail.send(msg)
        return redirect(url_for('patient_dashboard'))

    return render_template("book_appointment.html", doctor=doctor)

# Doctor dashboard
@app.route('/doctor_dashboard')
def doctor_dashboard():
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    appointments = Appointment.query.filter_by(doctor_id=session['user_id']).all()
    appt_list = []
    for appt in appointments:
        patient = User.query.get(appt.patient_id)
        appt_list.append({
            "id": appt.id,
            "patient_name": patient.name,
            "date": appt.date,
            "time": appt.time,
            "status": appt.status
        })

    doctor = User.query.get(session['user_id'])
    return render_template("doctor_dashboard.html", appointments=appt_list, doctor=doctor)

# Update appointment status
@app.route('/update_status/<int:appt_id>/<string:action>')
def update_status(appt_id, action):
    appt = Appointment.query.get(appt_id)
    patient = User.query.get(appt.patient_id)
    doctor = User.query.get(appt.doctor_id)

    if action=="confirm":
        appt.status = "Confirmed"
        db.session.commit()
        # Send email to patient
        msg = Message('Appointment Confirmed', recipients=[patient.email])
        msg.body = f"Hi {patient.name}, your appointment with Dr. {doctor.name} on {appt.date} at {appt.time} has been confirmed."
        mail.send(msg)
        flash("Appointment confirmed and email sent to patient.")

    elif action=="complete":
        appt.status = "Completed"
        db.session.commit()
        msg = Message('Appointment Completed', recipients=[patient.email])
        msg.body = f"Hi {patient.name}, your appointment with Dr. {doctor.name} on {appt.date} at {appt.time} has been marked as completed."
        mail.send(msg)
        flash("Appointment marked as completed and email sent to patient.")

    elif action=="cancel":
        appt.status = "Cancelled"
        db.session.commit()
        msg = Message('Appointment Cancelled', recipients=[patient.email])
        msg.body = f"Hi {patient.name}, your appointment with Dr. {doctor.name} on {appt.date} at {appt.time} has been cancelled."
        mail.send(msg)
        flash("Appointment cancelled and email sent to patient.")

    elif action=="reminder":
        msg = Message('Appointment Reminder', recipients=[patient.email])
        msg.body = f"Hi {patient.name}, this is a reminder for your appointment with Dr. {doctor.name} on {appt.date} at {appt.time}."
        mail.send(msg)
        flash("Reminder email sent to patient.")

    return redirect(url_for('doctor_dashboard'))

# Doctor schedule update
@app.route('/update_schedule', methods=['GET','POST'])
def update_schedule():
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    doctor = User.query.get(session['user_id'])
    if request.method=="POST":
        doctor.start_time = request.form['start_time']
        doctor.end_time = request.form['end_time']
        db.session.commit()
        flash(f"Schedule updated: {doctor.start_time} - {doctor.end_time}")
        return redirect(url_for('doctor_dashboard'))
    return render_template("update_schedule.html", doctor=doctor)

if __name__=="__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
