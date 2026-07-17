from flask import Flask, render_template, redirect, url_for, request, session, flash, send_file
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import pymysql, os
from config import Config
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from datetime import datetime
from datetime import date
from reportlab.lib.colors import HexColor
import re
import io
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config.from_object(Config)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'pdf'}

DEPARTMENT_TO_FUNC_AREA = {
    'Information Systems (IS)': ['Internal audit', 'Engineering', 'Information Systems', 'Info. Systems'],
    'Operations': ['Operations', 'Maintenance & Inspection', 'Projects'],
    'Finance': ['Finance', 'Internal audit'],
    'Lubes': ['Lubes', 'Lube Operations'],
    'HR': ['HR', 'Employee relations', 'Hindi Implementation', 'Training  & Development', 'Training & Development'],
    'LPG': ['LPG', 'LPG Engineering', 'LPG Operations', 'LPG S & D', 'LPG Sales'],
    'Retail Sales': ['Retail sales', 'Retail transformation', 'Fleet Marketing', 'Marketing'],
    'Law': ['Vigilance', 'Secretary'],
    'Quality Control': ['Quality Control'],
    'Inst. Bus': ['Inst. Bus.', 'Inst. Bus'],
    'S&D': ['S & D', 'S&D', 'S & EP', 'Supplies', 'Materials'],
    'Gas': ['A&W', 'Aviation'],
}

def get_db():
    return pymysql.connect(
        host=app.config['MYSQL_HOST'],
        user=app.config['MYSQL_USER'],
        password=app.config['MYSQL_PASSWORD'],
        db=app.config['MYSQL_DB'],
        cursorclass=pymysql.cursors.DictCursor
    )

def get_db_connection():
    return get_db()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ─── AUTH ─────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('landing.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT * FROM users WHERE username=%s AND role='admin'", (username,))
        user = cur.fetchone()
        db.close()
        if user and check_password_hash(user['password'], password):
            if not user['is_approved']:
                flash('Your admin account is not approved yet.', 'danger')
                return redirect(url_for('admin_login'))
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['username'] = user['username']
            return redirect(url_for('admin_dashboard'))
        flash('Invalid admin username or password.', 'danger')
    return render_template('admin_login.html')

@app.route('/reference/login', methods=['GET', 'POST'])
def reference_login():
    if request.method == 'POST':
        emp_code = request.form['emp_code'].strip()
        db = get_db()
        cur = db.cursor()
        cur.execute("SELECT * FROM guides WHERE emp_code=%s", (emp_code,))
        employee = cur.fetchone()
        db.close()
        if employee:
            session['role'] = 'referrer'
            session['emp_code'] = employee['emp_code']
            session['emp_name'] = employee['emp_name']
            return redirect(url_for('reference_dashboard'))
        flash('Employee Code not found. Please check and try again.', 'danger')
    return render_template('reference_login.html')

@app.route('/debug/edit/<int:req_id>')
def debug_edit(req_id):
    if session.get('role') != 'referrer':
        return redirect(url_for('reference_login'))
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT ir.id AS req_id, ir.status, ir.return_remark, ir.flagged_fields,
               ir.actual_start_date, ir.actual_end_date,
               ip.id AS profile_id,
               ip.name, ip.phone, ip.email_id, ip.address,
               ip.college, ip.course, ip.year,
               ip.desired_function, ip.desired_location,
               ip.emp_code, ip.guide_detail
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        WHERE ir.id=%s AND ir.referrer_emp_code=%s
    """, (req_id, session['emp_code']))
    row = cur.fetchone()
    db.close()
    return str(dict(row)) if row else "NOT FOUND"

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ─── REFERENCE (REFERRING EMPLOYEE) ────────────────────

@app.route('/reference/dashboard')
def reference_dashboard():
    if session.get('role') != 'referrer':
        return redirect(url_for('reference_login'))
    db = get_db()
    cur = db.cursor()

    cur.execute("SELECT * FROM guides WHERE emp_code=%s", (session['emp_code'],))
    referrer = cur.fetchone()

    cur.execute("""
        SELECT ir.*, ip.name, ip.desired_function, ip.college
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        WHERE ir.referrer_emp_code=%s
        ORDER BY ir.created_at DESC
    """, (session['emp_code'],))
    applications = cur.fetchall()

    db.close()
    return render_template('reference/dashboard.html', referrer=referrer, applications=applications)

@app.route('/reference/apply', methods=['GET', 'POST'])
def reference_apply():
    if session.get('role') != 'referrer':
        return redirect(url_for('reference_login'))

    if request.method == 'POST':
        db = get_db()
        cur = db.cursor()

        phone = request.form['phone'].strip()
        if not phone.isdigit() or len(phone) != 10:
            flash('Phone number must be exactly 10 digits.', 'danger')
            db.close()
            return redirect(url_for('reference_apply'))
        
        email = request.form['email_id'].strip()
        if not re.match(r'^[^\s@]+@[a-zA-Z0-9]([a-zA-Z0-9.\-]*[a-zA-Z0-9])?\.[a-zA-Z]{2,}$', email):
            flash('Please enter a valid email address.', 'danger')
            db.close()
            return redirect(url_for('reference_apply'))

        cur.execute("""
            INSERT INTO intern_profile
            (referrer_emp_code, name, phone, address, email_id, college, course, year,
             desired_function, desired_location, guide_detail, emp_code)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            session['emp_code'],
            request.form['name'], request.form['phone'],
            request.form['address'], request.form['email_id'],
            request.form['college'], request.form['course'],
            request.form['year'],
            request.form['desired_function'], request.form['desired_location'],
            request.form.get('guide_detail', ''),
            request.form.get('emp_code', '')
        ))

        profile_id = cur.lastrowid

        upload_folder = app.config['UPLOAD_FOLDER']
        files = {}
        size_error = False
        for field in ['aadhar', 'photo', 'college_letter', 'resume', 'proof', 'eligibility_proof']:
            f = request.files.get(field)
            if f and allowed_file(f.filename):
                f.seek(0, os.SEEK_END)
                size_mb = f.tell() / (1024 * 1024)
                f.seek(0)
                max_size = 1 if field == 'photo' else 2
                if size_mb > max_size:
                    flash(f'{field.replace("_"," ").title()} exceeds maximum size of {max_size}MB.', 'danger')
                    size_error = True
                    break
                fname = secure_filename(f"{profile_id}_{field}_{f.filename}")
                f.save(os.path.join(upload_folder, fname))
                files[field] = fname
            else:
                files[field] = ''

        if size_error:
            db.rollback()
            db.close()
            return redirect(url_for('reference_apply'))

        cur.execute("""
            INSERT INTO documents
            (profile_id, aadhar_path, photo_path, college_letter_path, resume_path, proof_of_completion_path, eligibility_proof_path)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (profile_id, files['aadhar'], files['photo'],
            files['college_letter'], files['resume'], files['proof'], files['eligibility_proof']))

        cur.execute("""
            INSERT INTO internship_requests (profile_id, referrer_emp_code, preferred_start_date, preferred_end_date, status)
            VALUES (%s,%s,%s,%s,'pending')
        """,(profile_id, session['emp_code'], 
            request.form['preferred_start_date'], 
            request.form['preferred_end_date']))
    
        db.commit()
        db.close()
        flash('Application submitted successfully!', 'success')
        return redirect(url_for('reference_dashboard'))

    return render_template('reference/apply.html', profile=None, req=None)

@app.route('/reference/edit/<int:req_id>', methods=['GET', 'POST'])
def reference_edit(req_id):
    if session.get('role') != 'referrer':
        return redirect(url_for('reference_login'))

    db = get_db()
    cur = db.cursor()

    cur.execute("""
        SELECT ir.id, ir.status, ir.return_remark, ir.flagged_fields,
            ir.actual_start_date, ir.actual_end_date, ir.referrer_emp_code,
            ir.preferred_start_date, ir.preferred_end_date,
            ip.id AS profile_id,
            ip.name, ip.phone, ip.email_id, ip.address,
            ip.college, ip.course, ip.year,
            ip.desired_function, ip.desired_location,
            ip.emp_code, ip.guide_detail
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        WHERE ir.id=%s AND ir.referrer_emp_code=%s
    """, (req_id, session['emp_code']))
    req = cur.fetchone()

    if not req or req['status'] != 'returned':
        flash('This application cannot be edited.', 'danger')
        db.close()
        return redirect(url_for('reference_dashboard'))

    flagged = req['flagged_fields'].split(',') if req['flagged_fields'] else []

    if request.method == 'POST':
        profile_field_cols = {
            'name': 'name', 'phone': 'phone', 'email_id': 'email_id', 'address': 'address',
            'college': 'college', 'course': 'course', 'year': 'year',
            'desired_function': 'desired_function', 'desired_location': 'desired_location',
            'emp_code': 'emp_code', 'guide_detail': 'guide_detail'
        }
        update_cols = []
        update_vals = []
        for field, col in profile_field_cols.items():
            if field in request.form:
                update_cols.append(f"{col}=%s")
                update_vals.append(request.form[field])
        if update_cols:
            update_vals.append(req['profile_id'])
            cur.execute(f"UPDATE intern_profile SET {', '.join(update_cols)} WHERE id=%s", update_vals)

        # Handle re-uploaded documents (only flagged ones will have a file input present)
        upload_folder = app.config['UPLOAD_FOLDER']
        size_error = False
        doc_updates = {}
        field_to_col = {
            'aadhar': 'aadhar_path', 'photo': 'photo_path',
            'college_letter': 'college_letter_path', 'resume': 'resume_path',
            'proof': 'proof_of_completion_path', 'eligibility_proof': 'eligibility_proof_path'
        }

        for field, col in field_to_col.items():
            f = request.files.get(field)
            if f and f.filename and allowed_file(f.filename):
                f.seek(0, os.SEEK_END)
                size_mb = f.tell() / (1024 * 1024)
                f.seek(0)
                max_size = 1 if field == 'photo' else 2
                if size_mb > max_size:
                    flash(f'{field.replace("_"," ").title()} exceeds maximum size of {max_size}MB.', 'danger')
                    size_error = True
                    break
                fname = secure_filename(f"{req['profile_id']}_{field}_{f.filename}")
                f.save(os.path.join(upload_folder, fname))
                doc_updates[col] = fname

        if size_error:
            db.close()
            return redirect(url_for('reference_edit', req_id=req_id))

        if doc_updates:
            set_clause = ', '.join([f"{col}=%s" for col in doc_updates])
            values = list(doc_updates.values()) + [req['profile_id']]
            cur.execute(f"UPDATE documents SET {set_clause} WHERE profile_id=%s", values)

        # Start/End date
        update_request_sql = "UPDATE internship_requests SET status='pending', return_remark=NULL, flagged_fields=NULL"
        params = []
        if request.form.get('preferred_start_date'):
            update_request_sql += ", preferred_start_date=%s"
            params.append(request.form['preferred_start_date'])
        if request.form.get('preferred_end_date'):
            update_request_sql += ", preferred_end_date=%s"
            params.append(request.form['preferred_end_date'])
        update_request_sql += " WHERE id=%s"
        params.append(req_id)
        cur.execute(update_request_sql, params)

        db.commit()
        db.close()
        flash('Application resubmitted successfully!', 'success')
        return redirect(url_for('reference_dashboard'))

    db.close()
    if not req:
        flash('Application not found.', 'danger')
        return redirect(url_for('reference_dashboard'))
    return render_template('reference/apply.html', profile=req, req=req, is_edit=True, req_id=req_id)

@app.route('/guide_lookup_student/<code>')
def guide_lookup_student(code):
    if session.get('role') not in ['referrer', 'admin']:
        return {'error': 'unauthorized'}, 403
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM guides WHERE emp_code=%s", (code,))
    guide = cur.fetchone()
    db.close()
    if guide:
        return {
            'found': True,
            'name': guide['emp_name'],
            'department': guide['func_area'],
            'designation': guide['designation']
        }
    return {'found': False}

# ─── ADMIN ────────────────────────────────────────────

@app.route('/admin/dashboard')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    db = get_db()
    cur = db.cursor()

    view = request.args.get('view', 'admin')

    cur.execute("""
        SELECT ir.*, ip.name, ip.college, ip.course,
               ip.desired_function, ip.desired_location, ip.phone, ip.email_id,
               g.emp_name AS referrer_name
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        LEFT JOIN guides g ON ir.referrer_emp_code = g.emp_code
        ORDER BY ir.created_at DESC
    """)
    all_applications = cur.fetchall()
    db.close()

    if view == 'new':
        applications = [a for a in all_applications if a['status'] == 'pending']
    else:
        applications = all_applications

    return render_template('admin/dashboard.html', applications=applications,
                        all_applications=all_applications, view=view, now=datetime.now())

@app.route('/admin/report')
def admin_report():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    from_date = request.args.get('from_date', '').strip()
    to_date = request.args.get('to_date', '').strip()

    rows = []
    # ONLY execute database fetch if BOTH filter dates have been chosen and submitted
    if from_date and to_date:
        query = """
            SELECT ip.name, ip.course, ip.college,
                   gref.emp_name AS referrer_name, ir.referrer_emp_code,
                   gguide.emp_name AS guide_name, ir.guide_allotted,
                   ip.desired_function,
                   ir.location_allotted,
                   ir.actual_start_date, ir.actual_end_date,
                   ir.offer_serial, ir.completion_serial,
                   ir.status, ir.return_remark
            FROM internship_requests ir
            JOIN intern_profile ip ON ir.profile_id = ip.id
            LEFT JOIN guides gref ON ir.referrer_emp_code = gref.emp_code
            LEFT JOIN guides gguide ON ir.guide_allotted = gguide.emp_code
            WHERE ir.actual_start_date >= %s AND ir.actual_end_date <= %s
            ORDER BY ir.created_at DESC
        """
        db = get_db()
        cur = db.cursor()
        cur.execute(query, (from_date, to_date))
        rows = cur.fetchall()
        db.close()

    return render_template('admin/report.html', rows=rows, from_date=from_date, to_date=to_date)


@app.route('/admin/report/export')
def admin_report_export():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    from_date = request.args.get('from_date', '').strip()
    to_date = request.args.get('to_date', '').strip()

    # Guard clause: stop manual URL entry without active filter dates
    if not from_date or not to_date:
        flash('Please select both From and To dates before exporting.', 'danger')
        return redirect(url_for('admin_report'))

    query = """
        SELECT ip.name, ip.course, ip.college,
               gref.emp_name AS referrer_name, ir.referrer_emp_code,
               gguide.emp_name AS guide_name, ir.guide_allotted,
               ip.desired_function,
               ir.location_allotted,
               ir.actual_start_date, ir.actual_end_date,
               ir.offer_serial, ir.completion_serial,
               ir.status, ir.return_remark
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        LEFT JOIN guides gref ON ir.referrer_emp_code = gref.emp_code
        LEFT JOIN guides gguide ON ir.guide_allotted = gguide.emp_code
        WHERE ir.actual_start_date >= %s AND ir.actual_end_date <= %s
        ORDER BY ir.created_at DESC
    """
    db = get_db()
    cur = db.cursor()
    cur.execute(query, (from_date, to_date))
    rows = cur.fetchall()
    db.close()

    wb = Workbook()
    ws = wb.active
    ws.title = "Internship Report"

    headers = [
        "Name", "Degree", "College", "Reference (Name & EC No.)",
        "Internal Guide Name", "Internal Guide (EC No.)", "Department",
        "Location", "From Date", "To Date", "Joining Issued",
        "Completion Issued", "Status of Request", "Remarks"
    ]
    ws.append(headers)
    
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill(start_color="1A1A1A", end_color="1A1A1A", fill_type="solid")

    for r in rows:
        from_dt = r['actual_start_date'].strftime('%d-%m-%Y') if r['actual_start_date'] else '-'
        to_dt = r['actual_end_date'].strftime('%d-%m-%Y') if r['actual_end_date'] else '-'

        ws.append([
            r['name'], r['course'], r['college'],
            f"{r['referrer_name']} ({r['referrer_emp_code']})" if r['referrer_name'] else '-',
            r['guide_name'] or '-', r['guide_allotted'] or '-',
            r['desired_function'], r['location_allotted'] or '-',
            from_dt, to_dt,
            "Yes" if r['offer_serial'] else "No",
            "Yes" if r['completion_serial'] else "No",
            r['status'].upper() if r['status'] else '-',
            r['return_remark'] or '-'
        ])

    for col in ws.columns:
        max_len = max((len(str(cell.value)) for cell in col if cell.value), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 3, 40)

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f'internship_report_{from_date}_to_{to_date}.xlsx'
    )
        
@app.route('/admin/guide_lookup/<code>/<desired_function>')
def guide_lookup(code, desired_function):
    if session.get('role') != 'admin':
        return {'error': 'unauthorized'}, 403
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM guides WHERE emp_code=%s", (code,))
    guide = cur.fetchone()
    db.close()

    if not guide:
        return {'found': False, 'reason': 'not_found'}

    allowed_areas = DEPARTMENT_TO_FUNC_AREA.get(desired_function, [])
    allowed_normalized = [a.replace(' ', '').lower() for a in allowed_areas]
    if guide['func_area'].replace(' ', '').lower() not in allowed_normalized:
        return {
            'found': False,
            'reason': 'department_mismatch',
            'guide_department': guide['func_area']
        }

    return {
        'found': True,
        'name': guide['emp_name'],
        'department': guide['func_area'],
        'designation': guide['designation'],
        'email': guide['email_id'],
        'phone': guide['mobile_no'],
        'location': guide['loc_name']
    }

@app.route('/admin/plant_lookup/<code>')
def plant_lookup(code):
    if session.get('role') != 'admin':
        return {'error': 'unauthorized'}, 403
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM plants WHERE plant_code=%s", (code,))
    plant = cur.fetchone()
    db.close()
    if plant:
        return {
            'found': True,
            'name': plant['plant_name'],
            'region': plant['region'],
            'company': plant['company_name'],
            'type': plant['plant_type'],
            'status': plant['plant_status']
        }
    return {'found': False}

@app.route('/admin/plant_search')
def plant_search():
    if session.get('role') != 'admin':
        return {'error': 'unauthorized'}, 403
    search_type = request.args.get('type')
    query = request.args.get('q', '').strip()
    db = get_db()
    cur = db.cursor()
    if search_type == 'code':
        cur.execute("SELECT * FROM plants WHERE plant_code=%s", (query,))
        plant = cur.fetchone()
        db.close()
        if plant:
            return {'found': True, 'results': [{
                'name': plant['plant_name'], 'code': plant['plant_code'],
                'region': plant['region'], 'company': plant['company_name'],
                'type': plant['plant_type'], 'status': plant['plant_status']
            }]}
        return {'found': False}
    elif search_type == 'name':
        cur.execute("SELECT * FROM plants WHERE plant_name LIKE %s LIMIT 10", (f'%{query}%',))
    elif search_type == 'location':
        cur.execute("SELECT * FROM plants WHERE region LIKE %s LIMIT 10", (f'%{query}%',))
    results = cur.fetchall()
    db.close()
    if results:
        return {'found': True, 'results': [{
            'name': r['plant_name'], 'code': r['plant_code'],
            'region': r['region'], 'company': r['company_name'],
            'type': r['plant_type'], 'status': r['plant_status']
        } for r in results]}
    return {'found': False}


@app.route('/admin/guide_search')
def guide_search():
    if session.get('role') != 'admin':
        return {'error': 'unauthorized'}, 403
    search_type = request.args.get('type')
    query = request.args.get('q', '').strip()
    plant_code = request.args.get('plant_code', '').strip()
    db = get_db()
    cur = db.cursor()

    if search_type == 'code':
        cur.execute("SELECT * FROM guides WHERE emp_code=%s", (query,))
        guide = cur.fetchone()
        db.close()
        if not guide:
            return {'found': False, 'reason': 'not_found'}
        print("DEBUG guide dict keys:", list(guide.keys()))
        if str(guide['loc_code']) != str(plant_code):
            return {'found': False, 'reason': 'location_mismatch', 'guide_location': guide['loc_name']}
        return {'found': True, 'results': [{
            'name': guide['emp_name'], 'code': guide['emp_code'],
            'designation': guide['designation'], 'department': guide['func_area'],
            'email': guide['email_id'], 'phone': guide['mobile_no'], 'location': guide['loc_name']
        }]}
    elif search_type == 'name':
        cur.execute("SELECT * FROM guides WHERE emp_name LIKE %s LIMIT 10", (f'%{query}%',))
    elif search_type == 'function':
        cur.execute("SELECT * FROM guides WHERE func_area LIKE %s LIMIT 10", (f'%{query}%',))
    results = cur.fetchall()
    db.close()
    filtered = [r for r in results if str(r['loc_code']) == str(plant_code)]
    if filtered:
        return {'found': True, 'results': [{
            'name': r['emp_name'], 'code': r['emp_code'],
            'designation': r['designation'], 'department': r['func_area'],
            'email': r['email_id'], 'phone': r['mobile_no'], 'location': r['loc_name']
        } for r in filtered]}
    return {'found': False, 'reason': 'not_found'}

@app.route('/admin/view/<int:req_id>', methods=['GET', 'POST'])
def admin_view(req_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    db = get_db()
    cur = db.cursor()

    if request.method == 'POST':
        action = request.form['action']

        if action == 'accept':
            location = request.form.get('location', '').strip()
            guide = request.form.get('guide', '').strip()
            actual_start_date = request.form.get('actual_start_date', '').strip()
            actual_end_date = request.form.get('actual_end_date', '').strip()

            if not all([location, guide, actual_start_date, actual_end_date]):
                flash('Please fill Location, Guide, Start Date and End Date before accepting.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            cur.execute("""
                SELECT ip.desired_function FROM intern_profile ip
                JOIN internship_requests ir ON ip.id = ir.profile_id
                WHERE ir.id=%s
            """, (req_id,))
            profile_row = cur.fetchone()
            desired_function = profile_row['desired_function'] if profile_row else None

            cur.execute("SELECT * FROM guides WHERE emp_code=%s", (guide,))
            guide_row = cur.fetchone()

            if not guide_row:
                auto_remark = (f'Application could not be processed: the Guide Employee Code '
                                f'"{guide}" entered does not exist in our records. '
                                f'Please verify the correct guide employee code and resubmit.')
                cur.execute("SELECT profile_id FROM internship_requests WHERE id=%s", (req_id,))
                pid = cur.fetchone()['profile_id']
                cur.execute("UPDATE intern_profile SET emp_code=NULL WHERE id=%s", (pid,))
                cur.execute("""
                    UPDATE internship_requests
                    SET status='returned', return_remark=%s, flagged_fields='emp_code'
                    WHERE id=%s
                """, (auto_remark, req_id))
                db.commit()
                db.close()
                flash('Guide code was invalid — application automatically returned to referrer with a remark.', 'warning')
                return redirect(url_for('admin_dashboard'))

            cur.execute("SELECT * FROM plants WHERE plant_name=%s", (location,))
            plant_row = cur.fetchone()
            if not plant_row:
                flash(f'Location "{location}" does not match a valid Plant Code. '
                      f'Please use the Plant Code lookup field correctly.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            if str(guide_row['loc_code']) != str(plant_row['plant_code']):
                auto_remark = (f'Application could not be processed: the Guide Employee Code '
                               f'"{guide}" is located at "{guide_row["loc_name"]}" (Code: {guide_row["loc_code"]}), '
                               f'which does not match the allotted plant "{location}" (Code: {plant_row["plant_code"]}). '
                               f'Please provide a guide employee code from that plant and resubmit.')
                cur.execute("SELECT profile_id FROM internship_requests WHERE id=%s", (req_id,))
                pid = cur.fetchone()['profile_id']
                cur.execute("UPDATE intern_profile SET emp_code=NULL WHERE id=%s", (pid,))
                cur.execute("""
                    UPDATE internship_requests
                    SET status='returned', return_remark=%s, flagged_fields='emp_code'
                    WHERE id=%s
                """, (auto_remark, req_id))
                db.commit()
                db.close()
                flash('Guide location mismatch — application automatically returned to referrer with a remark.', 'warning')
                return redirect(url_for('admin_dashboard'))

            cur.execute("SELECT * FROM plants WHERE plant_name=%s", (location,))
            plant_row = cur.fetchone()
            if not plant_row:
                flash(f'Location "{location}" does not match a valid Plant Code. '
                      f'Please use the Plant Code lookup field correctly.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            cur.execute("SELECT * FROM plants WHERE plant_name=%s", (location,))
            plant_row = cur.fetchone()
            if not plant_row:
                flash(f'Location "{location}" does not match a valid Plant Code. '
                      f'Please use the Plant Code lookup field correctly.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            cur.execute("""
               UPDATE internship_requests
               SET status='accepted', location_allotted=%s,
               guide_allotted=%s, actual_start_date=%s, actual_end_date=%s
               WHERE id=%s
               """, (location, guide, actual_start_date, actual_end_date, req_id))
            db.commit()

            cur.execute("""
               SELECT ip.name, ip.college, ip.course, ip.year
               FROM intern_profile ip
               JOIN internship_requests ir ON ip.id = ir.profile_id
               WHERE ir.id=%s
               """, (req_id,))
            intern = cur.fetchone()

            cur.execute("SELECT emp_name, designation FROM guides WHERE emp_code=%s", (guide,))
            guide_row2 = cur.fetchone()
            guide_name = guide_row2['emp_name'] if guide_row2 else guide
            guide_designation = guide_row2['designation'] if guide_row2 else ''

            start_fmt = datetime.strptime(actual_start_date, '%Y-%m-%d').strftime('%d-%m-%Y')
            end_fmt = datetime.strptime(actual_end_date, '%Y-%m-%d').strftime('%d-%m-%Y')

            # Reference number: SR/IC/<FY>/<running serial>, assigned at the moment
            # of acceptance, using the current financial year (Apr-Mar).
            today = date.today()
            fy_start_year = today.year if today.month >= 4 else today.year - 1
            fy = f"{fy_start_year}-{str(fy_start_year + 1)[2:]}"

            cur.execute("""
              SELECT COUNT(*) as cnt FROM internship_requests
              WHERE offer_serial IS NOT NULL
              AND (
                (MONTH(updated_at) >= 4 AND YEAR(updated_at) = %s)
                OR
                (MONTH(updated_at) < 4 AND YEAR(updated_at) = %s + 1)
            )
            """, (fy_start_year, fy_start_year))
            count_row = cur.fetchone()
            serial = (count_row['cnt'] or 0) + 1
            ref_number = f"SR/IC/{fy}/{serial}"

            cur.execute("UPDATE internship_requests SET offer_serial=%s WHERE id=%s", (serial, req_id))
            db.commit()

            generate_letter(
                intern['name'] if intern else 'Intern',
                intern['college'] if intern else '',
                intern['course'] if intern else '',
                intern['year'] if intern else '',
                location, guide_name, guide_designation, start_fmt, end_fmt, req_id,
                ref_number
            )
            flash('Application accepted! Offer letter generated.', 'success')
    
        elif action == 'return':
            remark = request.form.get('remark', '').strip()
            flagged_fields_raw = request.form.get('flagged_fields', '').strip()

            if not remark:
                flash('Please provide a remark before returning the application.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            if not flagged_fields_raw:
                flash('Please select at least one field that needs correction.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            flagged_fields = flagged_fields_raw.split(',')

            cur.execute("SELECT profile_id FROM internship_requests WHERE id=%s", (req_id,))
            pid = cur.fetchone()['profile_id']

            # Map of profile fields that can be flagged
            profile_field_cols = {
                'name': 'name', 'phone': 'phone', 'email_id': 'email_id', 'address': 'address',
                'college': 'college', 'course': 'course', 'year': 'year',
                'desired_function': 'desired_function', 'desired_location': 'desired_location',
                'emp_code': 'emp_code'
            }
            doc_field_cols = {
                'aadhar': 'aadhar_path', 'photo': 'photo_path',
                'college_letter': 'college_letter_path', 'resume': 'resume_path',
                'proof': 'proof_of_completion_path', 'eligibility_proof': 'eligibility_proof_path'
            }
            profile_clears = [profile_field_cols[f] for f in flagged_fields if f in profile_field_cols]
            doc_clears = [doc_field_cols[f] for f in flagged_fields if f in doc_field_cols]

            if profile_clears:
                set_clause = ', '.join([f"{col}=NULL" for col in profile_clears])
                cur.execute(f"UPDATE intern_profile SET {set_clause} WHERE id=%s", (pid,))

            if doc_clears:
                set_clause = ', '.join([f"{col}=NULL" for col in doc_clears])
                cur.execute(f"UPDATE documents SET {set_clause} WHERE profile_id=%s", (pid,))

            update_request_sql = "UPDATE internship_requests SET status='returned', return_remark=%s, flagged_fields=%s"
            params = [remark, flagged_fields_raw]
            if 'start_date' in flagged_fields:
                update_request_sql += ", start_date=NULL"
            if 'end_date' in flagged_fields:
                update_request_sql += ", end_date=NULL"
            update_request_sql += " WHERE id=%s"
            params.append(req_id)
            cur.execute(update_request_sql, params)

            db.commit()
            flash('Application returned to referrer with remark.', 'warning')

        elif action == 'reject':
            remark = request.form.get('remark', '').strip()
            if not remark:
                flash('Please provide a reason before rejecting the application.', 'danger')
                db.close()
                return redirect(url_for('admin_view', req_id=req_id))

            cur.execute("""
                UPDATE internship_requests
                SET status='rejected', return_remark=%s WHERE id=%s
            """, (remark, req_id))
            db.commit()
            flash('Application rejected.', 'danger')

        db.close()
        return redirect(url_for('admin_dashboard'))

    # GET - load full details
    cur.execute("""
        SELECT ir.*, ip.*, g.emp_name AS referrer_name, g.designation AS referrer_designation,
               g.pa AS referrer_pa
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        LEFT JOIN guides g ON ir.referrer_emp_code = g.emp_code
        WHERE ir.id=%s
    """, (req_id,))
    application = cur.fetchone()

    cur.execute("SELECT * FROM documents WHERE profile_id=%s", (application['profile_id'],))
    docs = cur.fetchone()

    accepted_guide_info = None
    if application['status'] == 'accepted' and application.get('guide_allotted'):
        cur.execute("SELECT * FROM guides WHERE emp_code=%s", (application['guide_allotted'],))
        accepted_guide_info = cur.fetchone()

    db.close()
    return render_template('admin/view.html', application=application, docs=docs, accepted_guide_info=accepted_guide_info, now=datetime.now())

@app.route('/admin/reallot/<int:req_id>')
def reallot(req_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    db = get_db()
    cur = db.cursor()
    cur.execute("UPDATE internship_requests SET status='pending' WHERE id=%s", (req_id,))
    db.commit()
    db.close()
    flash('You can now re-enter the allotment details.', 'warning')
    return redirect(url_for('admin_view', req_id=req_id))

@app.route('/admin/download_letter/<int:req_id>')
def download_letter(req_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))
    path = f"static/letters/letter_{req_id}.pdf"
    return send_file(path, as_attachment=True)

@app.route('/admin/completion_letter/<int:req_id>')
def completion_letter(req_id):
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    project_title = request.args.get('project', '').strip()
    if not project_title:
        flash('Project title is required.', 'danger')
        return redirect(url_for('admin_view', req_id=req_id))

    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT ir.*, ip.name, ip.college, ip.course, ip.year,
               ir.actual_start_date, ir.actual_end_date,
               ir.location_allotted, ir.guide_allotted
        FROM internship_requests ir
        JOIN intern_profile ip ON ir.profile_id = ip.id
        WHERE ir.id=%s
    """, (req_id,))
    row = cur.fetchone()

    if not row:
        flash('Application not found.', 'danger')
        return redirect(url_for('admin_dashboard'))

    if row['actual_end_date'] and date.today() < row['actual_end_date']:
        flash('Completion letter can only be generated after the internship end date.', 'danger')
        return redirect(url_for('admin_view', req_id=req_id))

    cur.execute("SELECT emp_name, designation, func_area, loc_name FROM guides WHERE emp_code=%s", (row['guide_allotted'],))
    guide = cur.fetchone()
    db.close()

    start_fmt = row['actual_start_date'].strftime('%d-%m-%Y') if row['actual_start_date'] else '-'
    end_fmt = row['actual_end_date'].strftime('%d-%m-%Y') if row['actual_end_date'] else '-'

    # Calculate financial year
    today = date.today()
    if today.month >= 4:
        fy = f"{today.year}-{str(today.year + 1)[2:]}"
    else:
        fy = f"{today.year - 1}-{str(today.year)[2:]}"

    # Get running serial for this FY
    cur2 = db.cursor() if not db.open else db.cursor()
    db2 = get_db()
    cur2 = db2.cursor()
    cur2.execute("""
            SELECT COUNT(*) as cnt FROM internship_requests 
            WHERE completion_serial IS NOT NULL
            AND YEAR(actual_end_date) = %s
    """, (today.year if today.month >= 4 else today.year - 1,))
    count_row = cur2.fetchone()
    serial = (count_row['cnt'] or 0) + 1
    ref_number = f"SR/CC/{fy}/{serial}"

    # Save serial
    cur2.execute("UPDATE internship_requests SET completion_serial=%s WHERE id=%s", (serial, req_id))
    db2.commit()
    db2.close()

    generate_completion_letter(
        row['name'], row['college'], row['course'], row['year'],
        row['location_allotted'],
        guide['emp_name'] if guide else '',
        guide['designation'] if guide else '',
        guide['func_area'] if guide else '',
        guide['loc_name'] if guide else '',
        start_fmt, end_fmt,
        project_title, req_id, ref_number
    )
    path = f"static/letters/completion_{req_id}.pdf"
    return send_file(path, as_attachment=True)


def generate_completion_letter(name, college, course, year, location, guide_name, guide_designation, guide_dept, guide_loc, actual_start_date, actual_end_date, project_title, req_id, ref_number):
    path = f"static/letters/completion_{req_id}.pdf"
    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4

    # ── HEADER (same as intern letter) ──
    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, height - 48, "Indian Oil Corporation Limited")
    c.setFont("Helvetica", 9.5)
    c.drawString(40, height - 63, "Marketing Division, Southern Region,")
    c.drawString(40, height - 76, '"Indian Oil Bhavan"')
    c.drawString(40, height - 89, "139, Uthamar Gandhi Road, (Nungabakkam High Road)")
    c.drawString(40, height - 102, "Chennai - 600 034.")

    logo_path = os.path.join(BASE_DIR, "static", "indianoil_logo.png")
    if os.path.exists(logo_path):
        c.drawImage(logo_path, width - 96, height - 77,
                    width=58, height=69, mask='auto', preserveAspectRatio=True)

    c.setLineWidth(1)
    c.line(40, height - 114, width - 40, height - 114)

    # ── REF AND DATE ──
    c.setFont("Helvetica", 10)
    c.drawString(40, height - 132, ref_number)
    c.drawRightString(width - 40, height - 132,
        f"Date: {datetime.today().strftime('%d.%m.%Y')}")

    # ── TO WHOMSOEVER ──
    y = height - 165
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width / 2, y, "TO WHOMSOEVER IT MAY CONCERN")
    y -= 18

    # ── TITLE with underline ──
    title = "Internship Completion Certificate"
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width / 2, y, title)
    title_width = c.stringWidth(title, "Helvetica-Bold", 11)
    c.setLineWidth(0.8)
    c.line((width / 2) - (title_width / 2), y - 3,
           (width / 2) + (title_width / 2), y - 3)
    y -= 30

    # ── PARAGRAPH 1 ──
    c.setFont("Helvetica", 10)
    para1 = (f"This is to certify that {name}, {course} student of {college} has successfully "
             f"done his/her Internship at {guide_dept}, Indian Oil Corporation Limited, "
             f"{location} from {actual_start_date} to {actual_end_date}.")
    words = para1.split(' ')
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        if c.stringWidth(test, "Helvetica", 10) > (width - 80):
            c.drawString(40, y, line)
            y -= 16
            line = word
        else:
            line = test
    c.drawString(40, y, line)
    y -= 24

    # ── PARAGRAPH 2 ──
    para2 = (f"He/She has attended the internship program under the guidance of our internal guide "
             f"{guide_name}, {guide_designation}, {guide_dept}, "
             f"Indian Oil Corporation Limited, {guide_loc}.")
    words = para2.split(' ')
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        if c.stringWidth(test, "Helvetica", 10) > (width - 80):
            c.drawString(40, y, line)
            y -= 16
            line = word
        else:
            line = test
    c.drawString(40, y, line)
    y -= 24

    # ── PARAGRAPH 3 ──
    para3 = (f"{name} has submitted his/her project report titled "
             f"\"{project_title}\" and the report has been found to be in accordance "
             f"with the requirements of the internship program and project completion.")
    words = para3.split(' ')
    line = ""
    for word in words:
        test = (line + " " + word).strip()
        if c.stringWidth(test, "Helvetica", 10) > (width - 80):
            c.drawString(40, y, line)
            y -= 16
            line = word
        else:
            line = test
    c.drawString(40, y, line)
    y -= 24

    # ── PARAGRAPH 4 ──
    c.drawString(40, y, f"Indian Oil wishes {name} a successful career in his/her professional pursuit.")
    y -= 50

    # ── SIGNATURE ──
    c.setFont("Helvetica-Bold", 10.5)
    c.drawRightString(width - 40, y, "For Indian Oil Corporation Limited,")
    y -= 55
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(width - 40, y, "CGM (L&D), SR")
    
    # ── FOOTER ──
    footer_y = 48
    c.setLineWidth(0.5)
    c.line(40, footer_y, width - 40, footer_y)
    c.setFont("Helvetica", 7)
    c.drawCentredString(width / 2, footer_y - 12,
        "Regd Office G-9, Ali Yavar Jung Marg, Bandra (East), Mumbai - 400 051. (India)")

    c.save()

@app.route('/uploads/<filename>')
def view_upload(filename):
    if 'role' not in session:
        return redirect(url_for('index'))
    return send_file(os.path.join(app.config['UPLOAD_FOLDER'], filename))

# ─── PDF LETTER ───────────────────────────────────────

def generate_letter(name, college, course, year, location, guide_name, guide_designation, start_date, end_date, req_id, reference_id):
    path = f"static/letters/letter_{req_id}.pdf"
    c = canvas.Canvas(path, pagesize=A4)
    width, height = A4

    c.setFillColorRGB(1, 1, 1)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setFillColorRGB(0, 0, 0)

    def wrap_mixed(text_parts, x, y, max_width, font_normal="Helvetica", font_bold="Helvetica-Bold", size=10, leading=14):
        cur_x = x
        for text, is_bold in text_parts:
            font = font_bold if is_bold else font_normal
            words = text.split(' ')
            for word in words:
                w = c.stringWidth(word + ' ', font, size)
                if cur_x + w > x + max_width:
                    y -= leading
                    cur_x = x
                c.setFont(font, size)
                c.drawString(cur_x, y, word + ' ')
                cur_x += w
        return y - leading

    c.setFont("Helvetica-Bold", 14)
    c.drawString(40, height - 48, "Indian Oil Corporation Limited")
    c.setFont("Helvetica", 9.5)
    c.drawString(40, height - 63, "Marketing Division, Southern Region,")
    c.drawString(40, height - 76, '"Indian Oil Bhavan"')
    c.drawString(40, height - 89, "139, Uthamar Gandhi Road, (Nungabakkam High Road)")
    c.drawString(40, height - 102, "Chennai - 600 034.")

    logo_path = os.path.join(BASE_DIR, "static", "indianoil_logo.png")
    if os.path.exists(logo_path):
        logo_w = 58
        logo_h = 69
        c.drawImage(logo_path, width - 38 - logo_w, height - 8 - logo_h,
                    width=logo_w, height=logo_h, mask='auto', preserveAspectRatio=True)

    c.setLineWidth(1)
    c.line(40, height - 114, width - 40, height - 114)

    c.setFont("Helvetica", 10)
    c.drawString(40, height - 132, f"{reference_id}")
    c.drawRightString(width - 40, height - 132,
        f"Date: {datetime.today().strftime('%d.%m.%Y')}")

    c.setFont("Helvetica", 10)
    c.drawString(40, height - 168, "To,")
    c.drawString(40, height - 182, "The Principal / Head of Department,")
    c.drawString(40, height - 196, f"{college},")

    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(40, height - 212, "Sub:  Internship Training")
    c.line(40, height - 215, 162, height - 215)

    c.setFont("Helvetica", 10)
    y = height - 236
    c.drawString(40, y, "Sir/Madam,")
    y -= 18

    y = wrap_mixed([(f"This has reference to your letter seeking Internship for {name}, {course}", False)], 40, y, width - 80)
    y = wrap_mixed([("student of your college.", False)], 40, y, width - 80)
    y -= 4
    y = wrap_mixed([
        ("We are glad to inform you that the above student may undergo Internship Training at ", False),
        (f"{location}", True),
        (" from ", False),
        (f"{start_date} to {end_date}", True),
        (" subject to the following conditions.", False),
    ], 40, y, width - 80)

    y -= 4
    c.setFont("Helvetica", 9.5)
    conditions = [
        "During the training period, no stipend or remuneration will be paid.",
        "The student will have to make their own arrangements for accommodation and local transport.",
        "The student will have to bear the travel expenses for joining the training and any expenses related to preparation of Project Report.",
        "The Corporation will not be responsible for injury, if any caused during the training. The student is advised to ensure their personal safety during the training period and necessary safety & other precautions be adhered to as per the protocol.",
        "The student is advised to maintain confidentiality of the project work done.",
        "The student will be required to use own laptop during their internship period.",
        "The student will have to abide by the rules and regulations of our Corporation.",
    ]
    for i, condition in enumerate(conditions, 1):
        c.setFont("Helvetica", 9.5)
        c.drawString(50, y, f"{i}.")
        words = condition.split(' ')
        line = ""
        for word in words:
            test_line = (line + " " + word).strip()
            if c.stringWidth(test_line, "Helvetica", 9.5) > (width - 128):
                c.drawString(65, y, line)
                y -= 13
                line = word
            else:
                line = test_line
        c.drawString(65, y, line)
        y -= 16

    y -= 6
    c.setFont("Helvetica", 10)
    y = wrap_mixed([
        ("The student should report to ", False),
        (f"{guide_name} ({guide_designation})", True),
        (f" at {location} for his/her training.", False),
    ], 40, y, width - 80)

    y -= 10
    y = wrap_mixed([("Certificate will be issued to the student by the Learning & Development Department, "
                      "SR, on receipt of the report (both hard & soft copy) and based on the certification "
                      "received from the internal guide on the Final Report.", False)], 40, y, width - 80)

    y -= 25
    c.setFont("Helvetica-Bold", 10.5)
    c.drawRightString(width - 40, y, "For INDIAN OIL CORPORATION LIMITED")

    y -= 50
    c.setFont("Helvetica-Bold", 10)
    c.drawRightString(width - 40, y, "CGM (L&D), SR")

    y -= 35
    y -= 35
    c.setFont("Helvetica", 9.5)
    cc_text = (f"Cc: {guide_name}, {guide_designation}: - With a request to render assistance "
               f"and allocate a suitable assignment / project work to the student under your "
               f"guidance during the period of the training.")
    words = cc_text.split(' ')
    line = ""
    for word in words:
        test_line = (line + " " + word).strip()
        if c.stringWidth(test_line, "Helvetica", 9.5) > (width - 80):
            c.drawString(40, y, line)
            y -= 13
            line = word
        else:
            line = test_line
    c.drawString(40, y, line)

    footer_y = 48
    c.setLineWidth(0.5)
    c.line(40, footer_y, width - 40, footer_y)
    c.setFont("Helvetica", 7)
    c.drawCentredString(width / 2, footer_y - 12,
        "Regd Office G-9, Ali Yavar Jung Marg, Bandra (East), Mumbai - 400 051. (India)")

    c.save()

@app.route('/admin/referrer_search')
def referrer_search():
    if session.get('role') != 'admin':
        return {'error': 'unauthorized'}, 403
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return {'found': False}
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT emp_code, emp_name, designation, pa, func_area
        FROM guides
        WHERE emp_name LIKE %s OR emp_code LIKE %s
        LIMIT 10
    """, (f'%{query}%', f'%{query}%'))
    results = cur.fetchall()
    db.close()
    if results:
        return {'found': True, 'results': results}
    return {'found': False}


@app.route('/admin/new_application', methods=['GET', 'POST'])
def admin_new_application():
    if session.get('role') != 'admin':
        return redirect(url_for('admin_login'))

    if request.method == 'POST':
        referrer_emp_code = request.form.get('referrer_emp_code', '').strip()
        if not referrer_emp_code:
            flash('Please select a referrer before submitting.', 'danger')
            return redirect(url_for('admin_new_application'))

        db = get_db()
        cur = db.cursor()

        phone = request.form['phone'].strip()
        if not phone.isdigit() or len(phone) != 10:
            flash('Phone number must be exactly 10 digits.', 'danger')
            db.close()
            return redirect(url_for('admin_new_application'))

        email = request.form['email_id'].strip()
        if not re.match(r'^[^\s@]+@[a-zA-Z0-9]([a-zA-Z0-9.\-]*[a-zA-Z0-9])?\.[a-zA-Z]{2,}$', email):
            flash('Please enter a valid email address.', 'danger')
            db.close()
            return redirect(url_for('admin_new_application'))

        cur.execute("""
            INSERT INTO intern_profile
            (referrer_emp_code, name, phone, address, email_id, college, course, year,
             desired_function, desired_location, guide_detail, emp_code)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            referrer_emp_code,
            request.form['name'], request.form['phone'],
            request.form['address'], request.form['email_id'],
            request.form['college'], request.form['course'],
            request.form['year'],
            request.form['desired_function'], request.form['desired_location'],
            request.form.get('guide_detail', ''),
            request.form.get('emp_code', '')
        ))

        profile_id = cur.lastrowid

        upload_folder = app.config['UPLOAD_FOLDER']
        files = {}
        size_error = False
        for field in ['aadhar', 'photo', 'college_letter', 'resume', 'proof', 'eligibility_proof']:
            f = request.files.get(field)
            if f and allowed_file(f.filename):
                f.seek(0, os.SEEK_END)
                size_mb = f.tell() / (1024 * 1024)
                f.seek(0)
                max_size = 1 if field == 'photo' else 2
                if size_mb > max_size:
                    flash(f'{field.replace("_"," ").title()} exceeds maximum size of {max_size}MB.', 'danger')
                    size_error = True
                    break
                fname = secure_filename(f"{profile_id}_{field}_{f.filename}")
                f.save(os.path.join(upload_folder, fname))
                files[field] = fname
            else:
                files[field] = ''

        if size_error:
            db.rollback()
            db.close()
            return redirect(url_for('admin_new_application'))

        cur.execute("""
            INSERT INTO documents
            (profile_id, aadhar_path, photo_path, college_letter_path, resume_path, proof_of_completion_path, eligibility_proof_path)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            """, (profile_id, files['aadhar'], files['photo'],
            files['college_letter'], files['resume'], files['proof'], files['eligibility_proof']))

        preferred_start = request.form.get('preferred_start_date') or None
        preferred_end = request.form.get('preferred_end_date') or None

        cur.execute("""
            INSERT INTO internship_requests (profile_id, referrer_emp_code, preferred_start_date, preferred_end_date, status)
            VALUES (%s,%s,%s,%s,'pending')
        """, (profile_id, referrer_emp_code, preferred_start, preferred_end))

        db.commit()
        db.close()
        flash('Application submitted successfully on behalf of the referrer!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('admin/new_application.html')

if __name__ == '__main__':
    app.run(debug=True)