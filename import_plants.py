import pymysql
import csv

conn = pymysql.connect(
    host='localhost',
    user='root',
    password='varun09',  # your MySQL password
    db='internship_db',
    port=3306
)
cur = conn.cursor()

count = 0
with open('Plant.csv', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        plant_code = row['PLANT_CODE'].strip()
        plant_name = row['PLANT_NAME'].strip()
        region = row['REGION'].strip()
        comp_code = row['COMP_CODE'].strip()
        company_name = row['COMPANY_NAME'].strip()
        plant_type = row['PLANT_TYPE'].strip()
        plant_status = row['PLANT_STATUS'].strip()

        try:
            cur.execute("""
                INSERT INTO plants (plant_code, plant_name, region, comp_code, company_name, plant_type, plant_status)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    plant_name=%s, region=%s, comp_code=%s, company_name=%s, plant_type=%s, plant_status=%s
            """, (plant_code, plant_name, region, comp_code, company_name, plant_type, plant_status,
                  plant_name, region, comp_code, company_name, plant_type, plant_status))
            count += 1
        except Exception as e:
            print(f"Skipped {plant_code}: {e}")

conn.commit()
conn.close()
print(f"Imported {count} plant records successfully!")