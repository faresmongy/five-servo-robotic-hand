import pyodbc
from faker import Faker
import random
import os

# ---------- إعداد ----------
fake = Faker("ar_EG")

# مسار قاعدة البيانات
db_path = os.path.join(os.getcwd(), "مدرسة.accdb")

# إنشاء قاعدة بيانات Access جديدة
if os.path.exists(db_path):
    os.remove(db_path)

# تحتاج مكتبة accdb driver: "Microsoft Access Driver (*.mdb, *.accdb)"
conn_str = f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={db_path};"
conn = pyodbc.connect(conn_str, autocommit=True)
cursor = conn.cursor()

# ---------- إنشاء الجداول ----------
cursor.execute("""
CREATE TABLE الطلاب (
    رقم_الطالب AUTOINCREMENT PRIMARY KEY,
    الاسم_كامل TEXT(100),
    النوع TEXT(10),
    تاريخ_الميلاد DATE,
    الهاتف TEXT(20),
    العنوان TEXT(200),
    الفصل INTEGER,
    ملاحظات TEXT(200)
)
""")

cursor.execute("""
CREATE TABLE المعلمين (
    رقم_المعلم AUTOINCREMENT PRIMARY KEY,
    الاسم_كامل TEXT(100),
    تاريخ_الميلاد DATE,
    الهاتف TEXT(20),
    العنوان TEXT(200),
    رقم_المادة INTEGER,
    الراتب CURRENCY,
    تاريخ_التوظيف DATE
)
""")

cursor.execute("""
CREATE TABLE الفصول (
    رقم_الفصل AUTOINCREMENT PRIMARY KEY,
    اسم_الفصل TEXT(50),
    الصف INTEGER,
    رقم_الغرفة TEXT(20),
    السعة INTEGER,
    المشرف INTEGER,
    الجدول TEXT(50),
    ملاحظات TEXT(200)
)
""")

cursor.execute("""
CREATE TABLE المواد (
    رقم_المادة AUTOINCREMENT PRIMARY KEY,
    اسم_المادة TEXT(50),
    أقصى_درجة INTEGER,
    أدنى_درجة INTEGER,
    المعلم INTEGER,
    ساعات_أسبوعية INTEGER,
    الفصل INTEGER,
    ملاحظات TEXT(200)
)
""")

cursor.execute("""
CREATE TABLE التسجيلات (
    رقم_التسجيل AUTOINCREMENT PRIMARY KEY,
    رقم_الطالب INTEGER,
    رقم_المادة INTEGER,
    تاريخ_التسجيل DATE,
    الامتحان_النصفى INTEGER,
    الامتحان_النهائى INTEGER,
    المجموع INTEGER,
    ملاحظات TEXT(200)
)
""")

# ---------- إضافة البيانات ----------
subject_names = ["رياضيات","عربي","علوم","دراسات اجتماعية","إنجليزي","حاسب آلي","دين","تربية رياضية"]

# الطلاب
for _ in range(50):
    cursor.execute("""
        INSERT INTO الطلاب (الاسم_كامل, النوع, تاريخ_الميلاد, الهاتف, العنوان, الفصل, ملاحظات)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        fake.name(),
        random.choice(["ذكر","أنثى"]),
        fake.date_of_birth(minimum_age=6, maximum_age=18),
        fake.phone_number(),
        fake.address(),
        random.randint(1,5),
        fake.sentence(nb_words=6)
    ))

# المعلمين
for _ in range(50):
    cursor.execute("""
        INSERT INTO المعلمين (الاسم_كامل, تاريخ_الميلاد, الهاتف, العنوان, رقم_المادة, الراتب, تاريخ_التوظيف)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        fake.name(),
        fake.date_of_birth(minimum_age=25, maximum_age=60),
        fake.phone_number(),
        fake.address(),
        random.randint(1,50),
        random.randint(4000,9000),
        fake.date_between(start_date='-10y', end_date='today')
    ))

# الفصول
for _ in range(50):
    cursor.execute("""
        INSERT INTO الفصول (اسم_الفصل, الصف, رقم_الغرفة, السعة, المشرف, الجدول, ملاحظات)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        f"الفصل {random.randint(1,12)}",
        random.randint(1,12),
        f"غرفة {random.randint(1,20)}",
        random.randint(20,40),
        random.randint(1,50),
        f"الحصة {random.randint(1,7)}",
        fake.sentence(nb_words=6)
    ))

# المواد
for _ in range(50):
    cursor.execute("""
        INSERT INTO المواد (اسم_المادة, أقصى_درجة, أدنى_درجة, المعلم, ساعات_أسبوعية, الفصل, ملاحظات)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        random.choice(subject_names),
        100,
        50,
        random.randint(1,50),
        random.randint(2,5),
        random.randint(1,50),
        fake.sentence(nb_words=6)
    ))

# التسجيلات
for _ in range(50):
    mid = random.randint(10,40)
    final = random.randint(20,60)
    cursor.execute("""
        INSERT INTO التسجيلات (رقم_الطالب, رقم_المادة, تاريخ_التسجيل, الامتحان_النصفى, الامتحان_النهائى, المجموع, ملاحظات)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        random.randint(1,50),
        random.randint(1,50),
        fake.date_between(start_date='-1y', end_date='today'),
        mid,
        final,
        mid+final,
        fake.sentence(nb_words=5)
    ))

# ---------- إنشاء العلاقات ----------
# Access لا يسمح بإنشاء Foreign Key بسهولة عبر pyodbc، لكن بعد فتح قاعدة البيانات:
# Database Tools -> Relationships -> اربط الجداول التالية:
# الطلاب ↔ التسجيلات (رقم_الطالب)
# المواد ↔ التسجيلات (رقم_المادة)
# المعلمين ↔ المواد (رقم_المعلم)
# الفصول ↔ الطلاب (رقم_الفصل)
# الفصول ↔ المواد (رقم_الفصل)
# المعلمين ↔ الفصول (المشرف)

conn.close()
print("تم إنشاء قاعدة بيانات المدرسة كاملة بالعربي بنجاح!")
