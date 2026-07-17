import pymysql
from werkzeug.security import generate_password_hash

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='varun09',
    port=3306
)
cur = conn.cursor()

cur.execute("CREATE DATABASE IF NOT EXISTS internship_db")
cur.execute("USE internship_db")

# SAFETY: Comment out DROP lines after first setup
# cur.execute("DROP TABLE IF EXISTS documents")
# cur.execute("DROP TABLE IF EXISTS internship_requests")
# cur.execute("DROP TABLE IF EXISTS intern_profile")
# cur.execute("DROP TABLE IF EXISTS users")
# cur.execute("DROP TABLE IF EXISTS guides")
# cur.execute("DROP TABLE IF EXISTS plants")

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) UNIQUE,
    password VARCHAR(255),
    role ENUM('admin'),
    is_approved BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS guides (
    id INT AUTO_INCREMENT PRIMARY KEY,
    emp_code VARCHAR(20) UNIQUE,
    emp_name VARCHAR(100),
    designation VARCHAR(100),
    func_area VARCHAR(100),
    email_id VARCHAR(100),
    mobile_no VARCHAR(20),
    loc_name VARCHAR(100),
    pa VARCHAR(150)
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS plants (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_code VARCHAR(20) UNIQUE,
    plant_name VARCHAR(150),
    region VARCHAR(20),
    comp_code VARCHAR(20),
    company_name VARCHAR(150),
    plant_type VARCHAR(50),
    plant_status VARCHAR(50)
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS intern_profile (
    id INT AUTO_INCREMENT PRIMARY KEY,
    referrer_emp_code VARCHAR(20),
    name VARCHAR(100),
    phone VARCHAR(15),
    address TEXT,
    email_id VARCHAR(100),
    college VARCHAR(150),
    course VARCHAR(100),
    year VARCHAR(10),
    reference_id VARCHAR(50),
    desired_function VARCHAR(100),
    desired_location VARCHAR(100),
    guide_detail VARCHAR(100),
    emp_code VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)""")

cur.execute("""
CREATE TABLE IF NOT EXISTS documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    profile_id INT,
    aadhar_path VARCHAR(255),
    photo_path VARCHAR(255),
    college_letter_path VARCHAR(255),
    resume_path VARCHAR(255),
    proof_of_completion_path VARCHAR(255),
    eligibility_proof_path VARCHAR(255),
    FOREIGN KEY (profile_id) REFERENCES intern_profile(id)
)""")

# NOTE: preferred_start_date, preferred_end_date, and completion_serial were
# added after the original schema was written, to match what app.py expects.
cur.execute("""
CREATE TABLE IF NOT EXISTS internship_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    profile_id INT,
    referrer_emp_code VARCHAR(20),
    preferred_start_date DATE,
    preferred_end_date DATE,
    actual_start_date DATE,
    actual_end_date DATE,
    completion_serial INT,
    offer_serial INT,
    location_allotted VARCHAR(100),
    guide_allotted VARCHAR(100),
    status ENUM('pending','accepted','returned','rejected') DEFAULT 'pending',
    return_remark TEXT,
    flagged_fields TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (profile_id) REFERENCES intern_profile(id)
)""")

# Create default admin
cur.execute("""
    INSERT IGNORE INTO users (username, password, role, is_approved)
    VALUES (%s, %s, 'admin', TRUE)
""", ('admin', generate_password_hash('admin123')))

conn.commit()
conn.close()
print("Database setup complete!")