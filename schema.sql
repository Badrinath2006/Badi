-- ============================================================
--  AI-Powered Biometric Secure Prescription Verification System
--  Database Schema
-- ============================================================

CREATE DATABASE IF NOT EXISTS prescription_db;
USE prescription_db;

-- ─── Doctors ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS doctors (
    id        INT AUTO_INCREMENT PRIMARY KEY,
    name      VARCHAR(120)  NOT NULL,
    bio_hash  VARCHAR(256)  NOT NULL COMMENT 'SHA-256 fingerprint hash placeholder',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Patients ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS patients (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    unique_patient_id VARCHAR(20)  NOT NULL UNIQUE,
    name              VARCHAR(120) NOT NULL,
    phone             VARCHAR(15)  NOT NULL,
    bio_hash          VARCHAR(256) NOT NULL COMMENT 'Patient fingerprint hash placeholder',
    created_at        DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- ─── Prescriptions ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS prescriptions (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    presc_id         VARCHAR(20)  NOT NULL UNIQUE,
    doctor_id        INT          NOT NULL,
    patient_id       INT          NOT NULL,
    medicine_details TEXT         NOT NULL,
    qr_path          VARCHAR(255),
    status           ENUM('Pending','Issued') DEFAULT 'Pending',
    otp_code         VARCHAR(10),
    created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (doctor_id)  REFERENCES doctors(id)  ON DELETE CASCADE,
    FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
);

-- ─── Seed: sample doctor ─────────────────────────────────────
-- bio_hash = SHA-256 of "doctor1_fingerprint"
INSERT INTO doctors (name, bio_hash) VALUES
('Dr. Arun Kumar',
 'a665a45920422f9d417e4867efdc4fb8a04a1f3fff1fa07e998e86f7f7a27ae3');
