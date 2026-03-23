"""
AI-Powered Biometric Secure Prescription Verification System
Flask Application — app.py
"""

import os
import random
import hashlib
import string
import qrcode
from datetime import datetime
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, send_from_directory, jsonify
)
from flask_mysqldb import MySQL

# ─────────────────────────────────────────────────────────────
#  App Configuration
# ─────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = "biometric_rx_secret_2024"          # Change in production

# MySQL Configuration — update credentials as needed
app.config["MYSQL_HOST"]   = "localhost"
app.config["MYSQL_USER"]   = "root"
app.config["MYSQL_PASSWORD"] = ""                    # Your MySQL password
app.config["MYSQL_DB"]     = "prescription_db"
app.config["MYSQL_CURSORCLASS"] = "DictCursor"

mysql = MySQL(app)

# QR code storage folder
QR_FOLDER = os.path.join("static", "qrcodes")
os.makedirs(QR_FOLDER, exist_ok=True)


# ─────────────────────────────────────────────────────────────
#  Helper Functions
# ─────────────────────────────────────────────────────────────
def sha256(text: str) -> str:
    """Return hex-encoded SHA-256 hash."""
    return hashlib.sha256(text.encode()).hexdigest()


def generate_uid(prefix: str, length: int = 8) -> str:
    """Generate a random alphanumeric ID like PT-A3F7B2D1."""
    chars = string.ascii_uppercase + string.digits
    return f"{prefix}-{''.join(random.choices(chars, k=length))}"


def generate_otp(length: int = 6) -> str:
    """Return a numeric OTP string."""
    return "".join(random.choices(string.digits, k=length))


def make_qr(data: str, filename: str) -> str:
    """Generate a QR code image and return its relative path."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    path = os.path.join(QR_FOLDER, filename)
    img.save(path)
    return path  # e.g.  static/qrcodes/RX-XXXX.png


# ─────────────────────────────────────────────────────────────
#  Root
# ─────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return redirect(url_for("doctor_login"))


# ═════════════════════════════════════════════════════════════
#  MODULE 1 — DOCTOR
# ═════════════════════════════════════════════════════════════

@app.route("/doctor/login", methods=["GET", "POST"])
def doctor_login():
    """Biometric (fingerprint hash) login for doctors."""
    if request.method == "POST":
        name     = request.form.get("name", "").strip()
        bio_hash = sha256(request.form.get("bio_input", "").strip())

        cur = mysql.connection.cursor()
        cur.execute(
            "SELECT * FROM doctors WHERE name = %s AND bio_hash = %s",
            (name, bio_hash)
        )
        doctor = cur.fetchone()
        cur.close()

        if doctor:
            session["doctor_id"]   = doctor["id"]
            session["doctor_name"] = doctor["name"]
            flash("Welcome, Dr. " + doctor["name"], "success")
            return redirect(url_for("doctor_dashboard"))
        else:
            flash("Invalid credentials or biometric mismatch.", "danger")

    return render_template("doctor_login.html")


@app.route("/doctor/dashboard")
def doctor_dashboard():
    if "doctor_id" not in session:
        return redirect(url_for("doctor_login"))

    cur = mysql.connection.cursor()
    cur.execute(
        """SELECT p.presc_id, pt.name AS patient_name, p.medicine_details,
                  p.status, p.created_at
           FROM prescriptions p
           JOIN patients pt ON p.patient_id = pt.id
           WHERE p.doctor_id = %s
           ORDER BY p.created_at DESC""",
        (session["doctor_id"],)
    )
    prescriptions = cur.fetchall()
    cur.close()
    return render_template(
        "doctor_dashboard.html",
        prescriptions=prescriptions,
        doctor_name=session["doctor_name"]
    )


@app.route("/doctor/logout")
def doctor_logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("doctor_login"))


# ═════════════════════════════════════════════════════════════
#  MODULE 2 — PATIENT REGISTRATION
# ═════════════════════════════════════════════════════════════

@app.route("/patient/register", methods=["GET", "POST"])
def patient_register():
    if "doctor_id" not in session:
        return redirect(url_for("doctor_login"))

    new_uid = None
    if request.method == "POST":
        name      = request.form.get("name", "").strip()
        phone     = request.form.get("phone", "").strip()
        bio_input = request.form.get("bio_input", "").strip()

        if not (name and phone and bio_input):
            flash("All fields are required.", "warning")
            return render_template("patient_register.html")

        unique_patient_id = generate_uid("PT")
        bio_hash          = sha256(bio_input)

        cur = mysql.connection.cursor()
        try:
            cur.execute(
                """INSERT INTO patients (unique_patient_id, name, phone, bio_hash)
                   VALUES (%s, %s, %s, %s)""",
                (unique_patient_id, name, phone, bio_hash)
            )
            mysql.connection.commit()
            new_uid = unique_patient_id
            flash(f"Patient registered! Unique ID: {new_uid}", "success")
        except Exception as e:
            mysql.connection.rollback()
            flash(f"Registration failed: {e}", "danger")
        finally:
            cur.close()

    return render_template("patient_register.html", new_uid=new_uid)


# ═════════════════════════════════════════════════════════════
#  MODULE 3 — PRESCRIPTION CREATION + QR GENERATION
# ═════════════════════════════════════════════════════════════

@app.route("/prescription/create", methods=["GET", "POST"])
def create_prescription():
    if "doctor_id" not in session:
        return redirect(url_for("doctor_login"))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id, unique_patient_id, name FROM patients ORDER BY name")
    patients = cur.fetchall()

    if request.method == "POST":
        patient_id       = request.form.get("patient_id")
        medicine_details = request.form.get("medicine_details", "").strip()

        if not (patient_id and medicine_details):
            flash("All fields are required.", "warning")
            return render_template(
                "create_prescription.html", patients=patients
            )

        # Fetch patient info for QR payload
        cur.execute(
            "SELECT * FROM patients WHERE id = %s", (patient_id,)
        )
        patient    = cur.fetchone()
        presc_id   = generate_uid("RX")
        otp_code   = generate_otp()
        timestamp  = datetime.now().strftime("%Y-%m-%d %H:%M")

        qr_data = (
            f"PRESC_ID:{presc_id}\n"
            f"PATIENT:{patient['name']}\n"
            f"PT_ID:{patient['unique_patient_id']}\n"
            f"DOCTOR:{session['doctor_name']}\n"
            f"MEDICINES:{medicine_details}\n"
            f"DATE:{timestamp}"
        )

        qr_filename = f"{presc_id}.png"
        qr_path     = make_qr(qr_data, qr_filename)

        try:
            cur.execute(
                """INSERT INTO prescriptions
                   (presc_id, doctor_id, patient_id, medicine_details,
                    qr_path, status, otp_code)
                   VALUES (%s, %s, %s, %s, %s, 'Pending', %s)""",
                (
                    presc_id,
                    session["doctor_id"],
                    patient_id,
                    medicine_details,
                    qr_path,
                    otp_code,
                )
            )
            mysql.connection.commit()
            flash(f"Prescription {presc_id} created successfully!", "success")
            return redirect(
                url_for("prescription_detail", presc_id=presc_id)
            )
        except Exception as e:
            mysql.connection.rollback()
            flash(f"Error creating prescription: {e}", "danger")
        finally:
            cur.close()

    else:
        cur.close()

    return render_template("create_prescription.html", patients=patients)


@app.route("/prescription/<presc_id>")
def prescription_detail(presc_id):
    if "doctor_id" not in session:
        return redirect(url_for("doctor_login"))

    cur = mysql.connection.cursor()
    cur.execute(
        """SELECT p.*, pt.name AS patient_name, pt.unique_patient_id,
                  pt.phone, d.name AS doctor_name
           FROM prescriptions p
           JOIN patients pt ON p.patient_id = pt.id
           JOIN doctors  d  ON p.doctor_id  = d.id
           WHERE p.presc_id = %s""",
        (presc_id,)
    )
    presc = cur.fetchone()
    cur.close()

    if not presc:
        flash("Prescription not found.", "danger")
        return redirect(url_for("doctor_dashboard"))

    return render_template("prescription_detail.html", presc=presc)


# QR code download endpoint
@app.route("/qr/<filename>")
def serve_qr(filename):
    return send_from_directory(QR_FOLDER, filename)


# ═════════════════════════════════════════════════════════════
#  MODULE 4 — PHARMACY  (Lookup)
# ═════════════════════════════════════════════════════════════

@app.route("/pharmacy", methods=["GET", "POST"])
def pharmacy():
    presc = None
    if request.method == "POST":
        presc_id = request.form.get("presc_id", "").strip().upper()
        if presc_id:
            cur = mysql.connection.cursor()
            cur.execute(
                """SELECT p.*, pt.name AS patient_name,
                          pt.unique_patient_id, pt.phone,
                          d.name AS doctor_name
                   FROM prescriptions p
                   JOIN patients pt ON p.patient_id = pt.id
                   JOIN doctors  d  ON p.doctor_id  = d.id
                   WHERE p.presc_id = %s""",
                (presc_id,)
            )
            presc = cur.fetchone()
            cur.close()
            if not presc:
                flash("Prescription ID not found.", "danger")
        else:
            flash("Please enter a Prescription ID.", "warning")

    return render_template("pharmacy.html", presc=presc)


# ═════════════════════════════════════════════════════════════
#  MODULE 5 — VERIFICATION  (Fingerprint / Unique ID / OTP)
# ═════════════════════════════════════════════════════════════

@app.route("/verify/<presc_id>", methods=["GET", "POST"])
def verify(presc_id):
    cur = mysql.connection.cursor()
    cur.execute(
        """SELECT p.*, pt.name AS patient_name,
                  pt.unique_patient_id, pt.phone, pt.bio_hash,
                  d.name AS doctor_name
           FROM prescriptions p
           JOIN patients pt ON p.patient_id = pt.id
           JOIN doctors  d  ON p.doctor_id  = d.id
           WHERE p.presc_id = %s""",
        (presc_id,)
    )
    presc = cur.fetchone()

    if not presc:
        cur.close()
        flash("Prescription not found.", "danger")
        return redirect(url_for("pharmacy"))

    if presc["status"] == "Issued":
        cur.close()
        flash("This prescription has already been issued.", "warning")
        return redirect(url_for("pharmacy"))

    if request.method == "POST":
        method = request.form.get("method")  # fingerprint | unique_id | otp
        verified = False

        if method == "fingerprint":
            bio_input    = request.form.get("bio_input", "").strip()
            entered_hash = sha256(bio_input)
            if entered_hash == presc["bio_hash"]:
                verified = True
            else:
                flash("Fingerprint mismatch. Verification failed.", "danger")

        elif method == "unique_id":
            entered_uid = request.form.get("unique_id", "").strip().upper()
            if entered_uid == presc["unique_patient_id"]:
                verified = True
            else:
                flash("Unique Patient ID mismatch.", "danger")

        elif method == "otp":
            entered_otp = request.form.get("otp", "").strip()
            if entered_otp == presc["otp_code"]:
                verified = True
            else:
                flash("Invalid OTP.", "danger")

        else:
            flash("Please select a verification method.", "warning")

        # ── MODULE 6 — MEDICINE ISSUE ──────────────────────────
        if verified:
            cur.execute(
                "UPDATE prescriptions SET status = 'Issued' WHERE presc_id = %s",
                (presc_id,)
            )
            mysql.connection.commit()
            cur.close()
            flash(
                f"✅ Verification successful! Prescription {presc_id} marked as Issued.",
                "success"
            )
            return redirect(url_for("issued", presc_id=presc_id))

    cur.close()
    return render_template("verify.html", presc=presc)


# OTP reveal endpoint for demo purposes (remove in production)
@app.route("/otp/<presc_id>")
def reveal_otp(presc_id):
    cur = mysql.connection.cursor()
    cur.execute(
        "SELECT otp_code FROM prescriptions WHERE presc_id = %s", (presc_id,)
    )
    row = cur.fetchone()
    cur.close()
    if row:
        return jsonify({"presc_id": presc_id, "otp": row["otp_code"]})
    return jsonify({"error": "Not found"}), 404


# ═════════════════════════════════════════════════════════════
#  MODULE 6 — ISSUED CONFIRMATION
# ═════════════════════════════════════════════════════════════

@app.route("/issued/<presc_id>")
def issued(presc_id):
    cur = mysql.connection.cursor()
    cur.execute(
        """SELECT p.*, pt.name AS patient_name,
                  pt.unique_patient_id, pt.phone,
                  d.name AS doctor_name
           FROM prescriptions p
           JOIN patients pt ON p.patient_id = pt.id
           JOIN doctors  d  ON p.doctor_id  = d.id
           WHERE p.presc_id = %s""",
        (presc_id,)
    )
    presc = cur.fetchone()
    cur.close()
    return render_template("issued.html", presc=presc)


# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
