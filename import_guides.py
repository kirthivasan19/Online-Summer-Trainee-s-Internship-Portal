import pymysql
import csv

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='varun09',
    db='internship_db',
    port=3306
)
cur = conn.cursor()

count = 0
with open('Sample_data.csv', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        emp_code = row['EMP_CODE'].strip()
        emp_name = row['EMP_NAME'].strip()
        designation = row['DESIGNATION'].strip()
        func_area = row['FUNC_AREA'].strip()
        email_id = row['EMAIL_ID'].strip()
        mobile_no = row['MOBILE_NO'].strip()
        loc_name = row['LOC_NAME'].strip()
        pa = row['PA'].strip()

        try:
            cur.execute("""
                INSERT INTO guides (emp_code, emp_name, designation, func_area, email_id, mobile_no, loc_name, pa)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    emp_name=%s, designation=%s, func_area=%s, email_id=%s, mobile_no=%s, loc_name=%s, pa=%s
            """, (emp_code, emp_name, designation, func_area, email_id, mobile_no, loc_name, pa,
                  emp_name, designation, func_area, email_id, mobile_no, loc_name, pa))
            count += 1
        except Exception as e:
            print(f"Skipped {emp_code}: {e}")

conn.commit()
conn.close()
print(f"Imported {count} guide records successfully!")