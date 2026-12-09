import io
import random
import time
import psycopg2

DB_CONFIG = {
    "host": "localhost",
    "port": 1325,
    "database": "university_db",
    "user": "postgres",
    "password": "1234"  # এখানে তোমার PostgreSQL পাসওয়ার্ড বসাও
}

TARGET_TOTAL_ROWS = 1000_0000  # প্রথম ধাপ: ১ লাখ রো
CHUNK_SIZE = 100_000

TOTAL_STUDENTS = 100_000
TOTAL_COURSES = 500
TOTAL_SEMESTERS = 20

departments = ["CSE", "EEE", "BBA", "English", "Pharmacy", "Civil", "Economics"]
sem_seasons = ["Spring", "Summer", "Fall"]

def get_grade(marks):
    if marks >= 80: return "A+"
    elif marks >= 75: return "A"
    elif marks >= 70: return "A-"
    elif marks >= 65: return "B+"
    elif marks >= 60: return "B"
    elif marks >= 50: return "C"
    elif marks >= 40: return "D"
    else: return "F"

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()
start_time = time.time()

cur.execute("SELECT COUNT(*) FROM students;")
if cur.fetchone()[0] == 0:
    print("Master tables তৈরি হচ্ছে...")
    buf_stu = io.StringIO()
    students_list = []
    for s_id in range(1, TOTAL_STUDENTS + 1):
        name, dept = f"Student_{s_id}", random.choice(departments)
        students_list.append((s_id, name, dept))
        buf_stu.write(f"{s_id}\t{name}\t{dept}\n")
    buf_stu.seek(0)
    cur.copy_from(buf_stu, "students", columns=("student_id", "student_name", "department"))

    buf_crs = io.StringIO()
    courses_list = []
    for c_id in range(1, TOTAL_COURSES + 1):
        dept = departments[c_id % len(departments)]
        code, title, credit = f"{dept}{100 + c_id}", f"Course_Title_{c_id}", random.choice([1.5, 3.0, 4.0])
        courses_list.append((c_id, code, title, credit))
        buf_crs.write(f"{c_id}\t{code}\t{title}\t{credit}\n")
    buf_crs.seek(0)
    cur.copy_from(buf_crs, "courses", columns=("course_id", "course_code", "course_title", "credit"))

    buf_sem = io.StringIO()
    semesters_list = []
    for sem_id in range(1, TOTAL_SEMESTERS + 1):
        sem_name = f"{sem_seasons[(sem_id - 1) % 3]}_{2020 + (sem_id - 1) // 3}"
        semesters_list.append((sem_id, sem_name))
        buf_sem.write(f"{sem_id}\t{sem_name}\n")
    buf_sem.seek(0)
    cur.copy_from(buf_sem, "semesters", columns=("semester_id", "semester_name"))
    conn.commit()
else:
    cur.execute("SELECT student_id, student_name, department FROM students ORDER BY student_id;")
    students_list = cur.fetchall()
    cur.execute("SELECT course_id, course_code, course_title, credit FROM courses ORDER BY course_id;")
    courses_list = cur.fetchall()
    cur.execute("SELECT semester_id, semester_name FROM semesters ORDER BY semester_id;")
    semesters_list = cur.fetchall()

cur.execute("SELECT COALESCE(MAX(result_id), 0) FROM results_3nf;")
current_max_id = cur.fetchone()[0]

if current_max_id >= TARGET_TOTAL_ROWS:
    print(f"টেবিলে ইতিমধ্যেই {current_max_id} রো আছে!")
else:
    print(f"{current_max_id + 1} থেকে {TARGET_TOTAL_ROWS} পর্যন্ত রো লোড শুরু হচ্ছে...")
    for batch_start in range(current_max_id + 1, TARGET_TOTAL_ROWS + 1, CHUNK_SIZE):
        batch_end = min(batch_start + CHUNK_SIZE - 1, TARGET_TOTAL_ROWS)
        buf_3nf, buf_flat = io.StringIO(), io.StringIO()

        for r_id in range(batch_start, batch_end + 1):
            stu = students_list[random.randint(0, TOTAL_STUDENTS - 1)]
            crs = courses_list[random.randint(0, TOTAL_COURSES - 1)]
            sem = semesters_list[random.randint(0, TOTAL_SEMESTERS - 1)]
            marks = round(random.uniform(35.0, 99.5), 2)
            grade = get_grade(marks)

            buf_3nf.write(f"{r_id}\t{stu[0]}\t{crs[0]}\t{sem[0]}\t{marks}\t{grade}\n")
            buf_flat.write(f"{r_id}\t{stu[0]}\t{stu[1]}\t{stu[2]}\t{crs[0]}\t{crs[1]}\t{crs[2]}\t{crs[3]}\t{sem[0]}\t{sem[1]}\t{marks}\t{grade}\n")

        buf_3nf.seek(0)
        cur.copy_from(buf_3nf, "results_3nf", columns=("result_id", "student_id", "course_id", "semester_id", "marks", "grade"))
        buf_flat.seek(0)
        cur.copy_from(buf_flat, "results_flat", columns=("result_id", "student_id", "student_name", "department", "course_id", "course_code", "course_title", "credit", "semester_id", "semester_name", "marks", "grade"))
        conn.commit()
        print(f"-> {batch_end:,} রো লোড সম্পন্ন!")

    conn.autocommit = True
    cur.execute("VACUUM ANALYZE results_3nf;")
    cur.execute("VACUUM ANALYZE results_flat;")

print(f"সব কাজ শেষ! মোট সময় লেগেছে: {round(time.time() - start_time, 2)} সেকেন্ড।")
cur.close()
conn.close()