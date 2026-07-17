import csv
import pymysql
from config import Config

conn = pymysql.connect(
    host=Config.MYSQL_HOST,
    user=Config.MYSQL_USER,
    password=Config.MYSQL_PASSWORD,
    db=Config.MYSQL_DB
)
cur = conn.cursor()

# ---------- Import Plant.csv -> plants table ----------
with open('Plant.csv', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    count = 0
    for row in reader:
        cur.execute("""
            INSERT IGNORE INTO plants
            (plant_code, plant_name, region, comp_code, company_name, plant_type, plant_status)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            row['PLANT_CODE'].strip(),
            row['PLANT_NAME'].strip(),
            row['REGION'].strip(),
            row['COMP_CODE'].strip(),
            row['COMPANY_NAME'].strip(),
            row['PLANT_TYPE'].strip(),
            row['PLANT_STATUS'].strip(),
        ))
        count += 1
    print(f"Plants processed: {count}")

# ---------- Import test.csv -> guides table ----------
with open('test.csv', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    count = 0
    for row in reader:
        cur.execute("""
            INSERT IGNORE INTO guides
            (emp_code, emp_name, designation, func_area, email_id, mobile_no, loc_name, pa, loc_code)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            row['EMP_CODE'].strip(),
            row['EMP_NAME'].strip(),
            row['DESIGNATION'].strip(),
            row['FUNC_AREA'].strip(),
            row['EMAIL_ID'].strip(),
            row['MOBILE_NO'].strip(),
            row['LOC_NAME'].strip(),
            row['PA'].strip(),
            row['LOC_CODE'].strip(),
        ))
        count += 1
    print(f"Guides processed: {count}")

conn.commit()
conn.close()
print("Import complete!")