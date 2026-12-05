"""
================================================================================
TOEIC MASTER – Learn, Practice & Improve
Full-Stack TOEIC Learning Platform built with Python (Flask), SQLite, & Tailwind CSS
================================================================================
"""

import os
import json
import sqlite3
from functools import wraps
from flask import Flask, request, jsonify, session, g, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

# Initialize Flask Application
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)
DATABASE = 'toeic_master.db'

# ==============================================================================
# DATABASE MANAGEMENT & SCHEMA
# ==============================================================================

def get_db():
    """Connects to the SQLite database and returns a connection with Row factory."""
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    """Closes the database connection at the end of the request."""
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    """Initializes database tables and populates rich seed data if empty."""
    with app.app_context():
        db = get_db()
        cursor = db.cursor()

        # 1. Users Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                target_score INTEGER DEFAULT 700,
                drill_score INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # 2. Vocabulary Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vocabulary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL,
                phonetic TEXT NOT NULL,
                meaning_th TEXT NOT NULL,
                pos TEXT NOT NULL,
                category TEXT NOT NULL,
                example_en TEXT NOT NULL,
                example_th TEXT NOT NULL
            )
        ''')

        # 3. User Vocabulary Progress (Favorites & Learned)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_vocab (
                user_id INTEGER NOT NULL,
                vocab_id INTEGER NOT NULL,
                is_favorite INTEGER DEFAULT 0,
                is_learned INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, vocab_id),
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (vocab_id) REFERENCES vocabulary(id)
            )
        ''')

        # 4. Questions Bank (Listening Parts 1-4 & Reading Parts 5-7)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                section TEXT NOT NULL,
                part INTEGER NOT NULL,
                difficulty TEXT NOT NULL,
                audio_script TEXT,
                passage TEXT,
                question_text TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_option TEXT NOT NULL,
                explanation_th TEXT NOT NULL
            )
        ''')

        # 5. Exam History Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS exam_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                total_score INTEGER NOT NULL,
                listening_score INTEGER NOT NULL,
                reading_score INTEGER NOT NULL,
                part_scores_json TEXT NOT NULL,
                taken_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')

        db.commit()

        cursor.execute("SELECT COUNT(*) FROM vocabulary")
        if cursor.fetchone()[0] == 0:
            seed_data(db)

# ==============================================================================
# SEED DATA GENERATOR (540+ VOCABULARY WORDS, QUESTIONS, DEMO USER)
# ==============================================================================

def seed_data(db):
    """Populates the database with 540+ TOEIC words, full exam questions, and demo user."""
    cursor = db.cursor()

    demo_hash = generate_password_hash("demo123")
    cursor.execute(
        "INSERT INTO users (username, email, password_hash, target_score, drill_score) VALUES (?, ?, ?, ?, ?)",
        ("Somchai_TOEIC", "demo@toeic.com", demo_hash, 800, 145)
    )
    demo_user_id = cursor.lastrowid

    sample_exams = [
        (540, 280, 260, json.dumps({"1": 60, "2": 55, "3": 50, "4": 50, "5": 65, "6": 50, "7": 45}), "2026-10-15 10:00:00"),
        (615, 320, 295, json.dumps({"1": 75, "2": 65, "3": 60, "4": 55, "5": 70, "6": 60, "7": 55}), "2026-11-02 14:30:00"),
        (685, 355, 330, json.dumps({"1": 85, "2": 75, "3": 65, "4": 65, "5": 80, "6": 65, "7": 60}), "2026-11-20 09:15:00"),
    ]
    for tot, lis, read, p_json, dt in sample_exams:
        cursor.execute(
            "INSERT INTO exam_history (user_id, total_score, listening_score, reading_score, part_scores_json, taken_at) VALUES (?, ?, ?, ?, ?, ?)",
            (demo_user_id, tot, lis, read, p_json, dt)
        )

    categories_data = {
        "Business": [
            ("Acquire", "อะ-ไคว-เออะ", "เข้าซื้อกิจการ / ได้รับ", "v.", "The corporation plans to acquire a smaller tech firm.", "บริษัทวางแผนที่จะเข้าซื้อกิจการบริษัทเทคโนโลยีขนาดเล็ก"),
            ("Merger", "เมอ-เจอะ", "การควบรวมกิจการ", "n.", "The merger between the two banks was approved.", "การควบรวมกิจการระหว่างธนาคารทั้งสองได้รับการอนุมัติ"),
            ("Negotiate", "นิ-โก-ชิ-เอท", "เจรจาต่อรอง", "v.", "We need to negotiate better terms with our suppliers.", "เราจำเป็นต้องเจรจาเงื่อนไขที่ดีขึ้นกับซัพพลายเออร์"),
            ("Agenda", "อะ-เจน-ดะ", "วาระการประชุม", "n.", "The first item on today's agenda is the budget.", "หัวข้อแรกในวาระการประชุมวันนี้คือเรื่องงบประมาณ"),
            ("Consensus", "คัน-เซน-ซัส", "ฉันทามติ / ความเห็นพ้อง", "n.", "The board finally reached a consensus on the strategy.", "คณะกรรมการบรรลุฉันทามติเกี่ยวกับกลยุทธ์ในที่สุด"),
            ("Subsidiary", "ซับ-ซิด-อิ-เออ-รี", "บริษัทสาขา / บริษัทในเครือ", "n.", "Our Japanese subsidiary reported record profits.", "บริษัทในเครือที่ญี่ปุ่นของเราทำกำไรสูงสุดเป็นประวัติการณ์"),
            ("Executive", "อิก-เซค-คิว-ทิฟ", "ผู้บริหารระดับสูง", "n.", "Senior executives will attend the annual summit.", "ผู้บริหารระดับสูงจะเข้าร่วมการประชุมสุดยอดประจำปี"),
            ("Collaborate", "คะ-แลบ-บะ-เรท", "ร่วมมือกันทำงาน", "v.", "Designers and engineers collaborate closely on new products.", "นักออกแบบและวิศวกรร่วมมือกันอย่างใกล้ชิดในผลิตภัณฑ์ใหม่"),
            ("Strategy", "สแทรท-ทะ-จี", "กลยุทธ์", "n.", "We must update our global expansion strategy.", "เราต้องปรับปรุงกลยุทธ์การขยายธุรกิจไปทั่วโลก"),
            ("Proposal", "พระ-โพ-ซัล", "ข้อเสนอ / โครงการที่เสนอ", "n.", "Please submit your project proposal by Friday.", "กรุณาส่งข้อเสนอโครงการของคุณภายในวันศุกร์"),
            ("Contract", "คอน-แทรคท์", "สัญญา", "n.", "Both parties signed the five-year contract.", "ทั้งสองฝ่ายได้ลงนามในสัญญาห้าปีแล้ว"),
            ("Competitor", "คัม-เพท-ทิ-เทอะ", "คู่แข่งทางการค้า", "n.", "Our main competitor lowered their prices last month.", "คู่แข่งหลักของเราลดราคาลงเมื่อเดือนที่แล้ว"),
            ("Enterprise", "เอน-เทอะ-ไพรซ์", "องค์กรธุรกิจ / กิจการ", "n.", "Small enterprises drive local economic growth.", "วิสาหกิจขนาดย่อมขับเคลื่อนการเติบโตทางเศรษฐกิจในท้องถิ่น"),
            ("Stakeholder", "สเทค-โฮล-เดอะ", "ผู้มีส่วนได้ส่วนเสีย", "n.", "All stakeholders were invited to the briefing.", "ผู้มีส่วนได้ส่วนเสียทั้งหมดได้รับเชิญให้เข้าร่วมการบรรยายสรุป"),
            ("Venture", "เวน-เชอะ", "กิจการร่วมค้า / การลงทุนที่มีความเสี่ยง", "n.", "They launched a joint venture in Southeast Asia.", "พวกเขาเปิดตัวกิจการร่วมค้าในเอเชียตะวันออกเฉียงใต้")
        ],
        "Office": [
            ("Stationery", "สเท-ชะ-เนอ-รี", "เครื่องเขียนและอุปกรณ์สำนักงาน", "n.", "Please order more stationery for the front desk.", "กรุณาสั่งเครื่องเขียนเพิ่มสำหรับโต๊ะประชาสัมพันธ์"),
            ("Memorandum", "เมม-มะ-แรน-ดัม", "บันทึกข้อความภายใน (Memo)", "n.", "The manager sent a memorandum regarding office hours.", "ผู้จัดการส่งบันทึกข้อความเกี่ยวกับเวลาทำงาน"),
            ("Photocopier", "โฟ-โท-คอพ-พิ-เออะ", "เครื่องถ่ายเอกสาร", "n.", "The photocopier on the third floor is out of order.", "เครื่องถ่ายเอกสารบนชั้นสามเสีย"),
            ("Cabinet", "แคบ-บิ-เนท", "ตู้เก็บเอกสาร", "n.", "Confidential files are locked in the metal cabinet.", "แฟ้มลับถูกเก็บล็อกไว้ในตู้เอกสารเหล็ก"),
            ("Colleague", "คอล-ลีก", "เพื่อนร่วมงาน", "n.", "I am having lunch with a colleague today.", "วันนี้ฉันจะทานอาหารกลางวันกับเพื่อนร่วมงาน"),
            ("Supervisor", "ซู-เพอะ-ไว-เซอะ", "หัวหน้างาน / ผู้ควบคุมดูแล", "n.", "Ask your supervisor before taking leave.", "สอบถามหัวหน้างานของคุณก่อนลางาน"),
            ("Schedule", "สเคด-จูล", "ตารางเวลา / กำหนดการ", "n.", "The construction project is ahead of schedule.", "โครงการก่อสร้างดำเนินไปเร็วกว่ากำหนดการ"),
            ("Deadline", "เดด-ไลน์", "กำหนดส่งงาน", "n.", "We are working overtime to meet the deadline.", "เรากำลังทำงานล่วงเวลาเพื่อให้ทันกำหนดส่งงาน"),
            ("Extension", "อิก-สเทน-ชัน", "เบอร์ต่อภายใน / การขยายเวลา", "n.", "You can reach me at extension 402.", "คุณสามารถติดต่อฉันได้ที่เบอร์ต่อ 402"),
            ("Directory", "ได-เรค-ทะ-รี", "สมุดรายชื่อและเบอร์ติดต่อ", "n.", "Look up her email address in the staff directory.", "ค้นหาอีเมลของเธอในสมุดรายชื่อพนักงาน"),
            ("Postpone", "โพสท์-โพน", "เลื่อนออกไป", "v.", "We had to postpone the meeting until Tuesday.", "เราจำเป็นต้องเลื่อนการประชุมออกไปจนถึงวันอังคาร"),
            ("Allocate", "แอล-ละ-เคท", "จัดสรร (เวลา/งบประมาณ)", "v.", "The office allocated extra space for the new team.", "สำนักงานจัดสรรพื้นที่เพิ่มเติมสำหรับทีมใหม่"),
            ("Facility", "ฟะ-ซิล-ลิ-ที", "สิ่งอำนวยความสะดวก / สถานที่", "n.", "The building has modern conference facilities.", "อาคารนี้มีสิ่งอำนวยความสะดวกสำหรับการประชุมที่ทันสมัย"),
            ("Correspondence", "คอ-ริ-สพอน-ดันซ์", "จดหมายโต้ตอบทางธุรกิจ", "n.", "The assistant handles all daily correspondence.", "ผู้ช่วยจัดการจดหมายโต้ตอบประจำวันทั้งหมด"),
            ("Administrative", "แอด-มิน-นิ-สเทร-ทิฟ", "เกี่ยวกับงานธุรการ / การบริหาร", "adj.", "She handles administrative duties efficiently.", "เธอจัดการงานธุรการได้อย่างมีประสิทธิภาพ")
        ],
        "Travel": [
            ("Itinerary", "ไอ-ทิน-นะ-เรอ-รี", "กำหนดการเดินทาง", "n.", "The travel agent emailed our flight itinerary.", "ตัวแทนท่องเที่ยวส่งกำหนดการเดินทางทางอากาศมาทางอีเมล"),
            ("Accommodation", "อะ-คอม-มะ-เด-ชัน", "ที่พักอาศัย / โรงแรม", "n.", "Hotel accommodation is included in the tour package.", "ที่พักโรงแรมรวมอยู่ในแพ็กเกจทัวร์แล้ว"),
            ("Departure", "ดิ-พาร์-เชอะ", "การออกเดินทาง", "n.", "Please arrive at the airport two hours before departure.", "กรุณามาถึงสนามบินสองชั่วโมงก่อนเวลาออกเดินทาง"),
            ("Boarding pass", "บอร์-ดิง-พาส", "บัตรผ่านขึ้นเครื่องบิน", "n.", "Have your passport and boarding pass ready at the gate.", "เตรียมหนังสือเดินทางและบัตรขึ้นเครื่องให้พร้อมที่ประตูทางออก"),
            ("Customs", "คัส-ทัมส์", "ด่านศุลกากร", "n.", "Passengers must declare valuable items at customs.", "ผู้โดยสารต้องสำแดงสิ่งของมีค่าที่ด่านศุลกากร"),
            ("Reservation", "เรซ-เซอะ-เว-ชัน", "การสำรองที่นั่ง / การจอง", "n.", "I would like to confirm my hotel reservation.", "ฉันต้องการยืนยันการจองโรงแรมของฉัน"),
            ("Destination", "เดส-ทิ-เน-ชัน", "จุดหมายปลายทาง", "n.", "Tokyo is a popular destination for business travelers.", "โตเกียวเป็นจุดหมายปลายทางยอดนิยมสำหรับนักเดินทางธุรกิจ"),
            ("Luggage", "ลัก-กิจ", "สัมภาระเดินทาง", "n.", "Heavy luggage must be checked in at the counter.", "สัมภาระที่มีน้ำหนักมากต้องโหลดที่เคาน์เตอร์"),
            ("Currency", "เคอ-เรน-ซี", "สกุลเงิน", "n.", "You can exchange foreign currency at the terminal.", "คุณสามารถแลกเปลี่ยนเงินตราต่างประเทศได้ที่อาคารผู้โดยสาร"),
            ("Delayed", "ดิ-เลย์ด", "ล่าช้า / ดีเลย์", "adj.", "The flight was delayed due to severe weather.", "เที่ยวบินล่าช้าเนื่องจากสภาพอากาศแปรปรวนรุนแรง"),
            ("Commute", "คะ-มิวท์", "เดินทางไปกลับระหว่างบ้านและที่ทำงาน", "v.", "Many employees commute to the city by train.", "พนักงานจำนวนมากเดินทางไปทำงานในเมืองโดยรถไฟ"),
            ("Fare", "แฟร์", "ค่าโดยสาร", "n.", "Subway fares will increase starting next month.", "ค่าโดยสารรถไฟใต้ดินจะเพิ่มขึ้นตั้งแต่เดือนหน้า"),
            ("Shuttle", "ชัท-เทิล", "รถรับส่งระยะสั้น", "n.", "The hotel offers a free airport shuttle service.", "โรงแรมมีบริการรถรับส่งสนามบินฟรี"),
            ("Excursion", "อิก-สเคอ-ชัน", "การเดินทางท่องเที่ยวระยะสั้น", "n.", "We booked a half-day excursion to the historic temple.", "เราจองทริปท่องเที่ยวครึ่งวันไปยังวัดประวัติศาสตร์"),
            ("Beverage", "เบฟ-เวอ-ริจ", "เครื่องดื่ม", "n.", "Complimentary beverages are served during the flight.", "มีบริการเครื่องดื่มฟรีระหว่างเที่ยวบิน")
        ],
        "Marketing": [
            ("Campaign", "แคม-เพน", "แคมเปญรณรงค์ / การโฆษณา", "n.", "The digital marketing campaign boosted online sales.", "แคมเปญการตลาดดิจิทัลช่วยกระตุ้นยอดขายออนไลน์"),
            ("Consumer", "คัน-ซู-เมอะ", "ผู้บริโภค", "n.", "Consumer preferences are shifting toward eco-friendly goods.", "ความชอบของผู้บริโภคกำลังเปลี่ยนไปสู่สินค้าที่เป็นมิตรต่อสิ่งแวดล้อม"),
            ("Survey", "เซอ-เวย์", "แบบสำรวจ", "n.", "We conducted a customer satisfaction survey.", "เราได้จัดทำแบบสำรวจความพึงพอใจของลูกค้า"),
            ("Launch", "ลอนช์", "เปิดตัว (สินค้า/บริการ)", "v.", "The company will launch its new smartphone in October.", "บริษัทจะเปิดตัวสมาร์ทโฟนรุ่นใหม่ในเดือนตุลาคม"),
            ("Demographic", "เดม-มะ-กราฟ-ฟิค", "ข้อมูลประชากรศาสตร์", "n.", "Our target demographic is adults aged 25 to 40.", "กลุ่มเป้าหมายด้านประชากรศาสตร์ของเราคือผู้ใหญ่อายุ 25 ถึง 40 ปี"),
            ("Endorse", "เอน-ดอร์ส", "รับรอง / เป็นพรีเซนเตอร์ให้สินค้า", "v.", "Famous athletes often endorse sports apparel brands.", "นักกีฬาที่มีชื่อเสียงมักเป็นพรีเซนเตอร์ให้แบรนด์ชุดกีฬา"),
            ("Brochure", "โบร-ชัวร์", "แผ่นพับโฆษณา", "n.", "Pick up a brochure for more details on our services.", "หยิบแผ่นพับเพื่อดูรายละเอียดเพิ่มเติมเกี่ยวกับบริการของเรา"),
            ("Promote", "พระ-โมท", "ส่งเสริมการขาย / เลื่อนตำแหน่ง", "v.", "Social media is an effective tool to promote events.", "โซเชียลมีเดียเป็นเครื่องมือที่มีประสิทธิภาพในการโปรโมตอีเวนต์"),
            ("Brand loyalty", "แบรนด์-ลอย-อัล-ที", "ความภักดีต่อตราสินค้า", "n.", "Consistent quality builds strong brand loyalty.", "คุณภาพที่สม่ำเสมอสร้างความภักดีต่อแบรนด์ที่แข็งกร่ง"),
            ("Retail", "รี-เทล", "การขายปลีก", "n.", "Retail stores are preparing for the holiday shopping rush.", "ร้านค้าปลีกกำลังเตรียมพร้อมสำหรับช่วงช้อปปิ้งวันหยุด"),
            ("Wholesale", "โฮล-เซล", "การขายส่ง", "n.", "We buy raw materials at wholesale prices.", "เราซื้อวัตถุดิบในราคาขายส่ง"),
            ("Merchandise", "เมอ-ชัน-ไดซ์", "สินค้า", "n.", "All seasonal merchandise is discounted by 30 percent.", "สินค้าตามฤดูกาลทั้งหมดลดราคา 30 เปอร์เซ็นต์"),
            ("Target audience", "ทาร์-เกท-ออ-เดียนซ์", "กลุ่มเป้าหมาย", "n.", "The advertisement appeals directly to our target audience.", "โฆษณานี้ดึงดูดกลุ่มเป้าหมายของเราโดยตรง"),
            ("Slogan", "สโล-แกน", "คำขวัญโฆษณา", "n.", "A catchy slogan helps customers remember the brand.", "สโลแกนที่ติดหูช่วยให้ลูกค้าจดจำแบรนด์ได้"),
            ("Visibility", "วิซ-ซะ-บิล-ลิ-ที", "การมองเห็น / การเป็นที่รู้จัก", "n.", "Sponsorship increased our brand visibility nationwide.", "การเป็นผู้สนับสนุนช่วยเพิ่มการรับรู้แบรนด์ของเราทั่วประเทศ")
        ],
        "Finance": [
            ("Revenue", "เรฟ-วะ-นิว", "รายได้ / รายรับ", "n.", "Annual revenue grew by 15 percent this fiscal year.", "รายได้ประจำปีเติบโตขึ้น 15 เปอร์เซ็นต์ในปีงบประมาณนี้"),
            ("Expenditure", "อิก-สเพน-ดิ-เชอะ", "รายจ่าย / ค่าใช้จ่าย", "n.", "We must reduce unnecessary administrative expenditure.", "เราต้องลดค่าใช้จ่ายด้านการบริหารที่ไม่จำเป็น"),
            ("Audit", "ออ-ดิท", "การตรวจสอบบัญชี", "n.", "External accountants conduct an annual financial audit.", "นักบัญชีภายนอกดำเนินการตรวจสอบบัญชีการเงินประจำปี"),
            ("Invoice", "อิน-วอยซ์", "ใบแจ้งหนี้", "n.", "Please pay the invoice within 30 days of receipt.", "กรุณาชำระเงินตามใบแจ้งหนี้ภายใน 30 วันหลังจากได้รับ"),
            ("Reimburse", "รี-อิม-เบิร์ส", "ชดเชยเงินคืน / เบิกจ่ายคืน", "v.", "The company will reimburse your travel expenses.", "บริษัทจะจ่ายเงินชดเชยค่าใช้จ่ายในการเดินทางคืนให้คุณ"),
            ("Budget", "บัด-เจท", "งบประมาณ", "n.", "The marketing department stayed within its budget.", "ฝ่ายการตลาดใช้งบประมาณไม่เกินที่กำหนดไว้"),
            ("Dividend", "ดิฟ-วิ-เดนด์", "เงินปันผล", "n.", "Shareholders will receive a quarterly dividend.", "ผู้ถือหุ้นจะได้รับเงินปันผลรายไตรมาส"),
            ("Inflation", "อิน-เฟล-ชัน", "ภาวะเงินเฟ้อ", "n.", "Rising inflation affects consumer purchasing power.", "อัตราเงินเฟ้อที่สูงขึ้นส่งผลกระทบต่ออำนาจซื้อของผู้บริโภค"),
            ("Liability", "ไล-อะ-บิล-ลิ-ที", "หนี้สิน / ความรับผิดชอบทางกฎหมาย", "n.", "The firm reduced its long-term financial liabilities.", "บริษัทลดหนี้สินทางการเงินระยะยาวลง"),
            ("Asset", "แอส-เซท", "สินทรัพย์ / ทรัพย์สิน", "n.", "Skilled employees are a company's greatest asset.", "พนักงานที่มีทักษะคือสินทรัพย์ที่ยิ่งใหญ่ที่สุดของบริษัท"),
            ("Profitable", "พรอฟ-ฟิ-ทะ-เบิล", "ซึ่งทำกำไรได้", "adj.", "The new product line proved highly profitable.", "สายผลิตภัณฑ์ใหม่พิสูจน์แล้วว่าทำกำไรได้สูง"),
            ("Transaction", "แทรน-แซค-ชัน", "ธุรกรรมทางการเงิน", "n.", "All online transactions are encrypted for security.", "ธุรกรรมออนไลน์ทั้งหมดได้รับการเข้ารหัสเพื่อความปลอดภัย"),
            ("Fiscal", "ฟิส-คัล", "เกี่ยวกับงบประมาณ / ปีบัญชี", "adj.", "The fourth quarter ends our fiscal year.", "ไตรมาสที่สี่เป็นการสิ้นสุดปีงบประมาณของเรา"),
            ("Statement", "สเทท-เมนท์", "ใบแจ้งยอดบัญชี / คำแถลง", "n.", "Review your monthly bank statement carefully.", "ตรวจสอบใบแจ้งยอดบัญชีธนาคารรายเดือนของคุณอย่างละเอียด"),
            ("Overdue", "โอ-เวอะ-ดิว", "เกินกำหนดชำระ", "adj.", "An overdue fee applies to late payments.", "ค่าธรรมเนียมเกินกำหนดจะถูกเรียกเก็บสำหรับการชำระล่าช้า")
        ],
        "Human Resources": [
            ("Recruit", "ริ-ครูท", "สรรหาบุคลากร / รับสมัคร", "v.", "HR is actively recruiting software developers.", "ฝ่ายทรัพยากรบุคคลกำลังสรรหานักพัฒนาซอฟต์แวร์อย่างแข็งขัน"),
            ("Applicant", "แอพ-พลิ-คันท์", "ผู้สมัครงาน", "n.", "Over two hundred applicants applied for the position.", "มีผู้สมัครมากกว่าสองร้อยคนยื่นใบสมัครสำหรับตำแหน่งนี้"),
            ("Qualification", "ควอล-ลิ-ฟิ-เค-ชัน", "คุณสมบัติผู้สมัคร", "n.", "Candidates must meet all minimum qualifications.", "ผู้สมัครต้องมีคุณสมบัติครบตามเกณฑ์ขั้นต่ำทั้งหมด"),
            ("Resume", "เรซ-ซู-เม", "ประวัติย่อสำหรับการสมัครงาน", "n.", "Attach your updated resume to the online form.", "แนบเรซูเม่ฉบับล่าสุดของคุณในแบบฟอร์มออนไลน์"),
            ("Benefit", "เบน-นะ-ฟิท", "สวัสดิการ / ผลประโยชน์", "n.", "Health insurance is a standard employee benefit.", "ประกันสุขภาพเป็นสวัสดิการมาตรฐานของพนักงาน"),
            ("Evaluate", "อิ-แวล-ลิว-เอท", "ประเมินผล", "v.", "Managers evaluate staff performance twice a year.", "ผู้จัดการประเมินผลการปฏิบัติงานของพนักงานปีละสองครั้ง"),
            ("Resign", "ริ-ไซน์", "ลาออก", "v.", "The director decided to resign for personal reasons.", "ผู้อำนวยการตัดสินใจลาออกด้วยเหตุผลส่วนตัว"),
            ("Orientation", "ออ-ริ-เอน-เท-ชัน", "การปฐมนิเทศพนักงานใหม่", "n.", "New hires attend an orientation session on Monday.", "พนักงานใหม่เข้าร่วมการปฐมนิเทศในวันจันทร์"),
            ("Payroll", "เพ-โรล", "บัญชีเงินเดือนพนักงาน", "n.", "The accounting team processes payroll every Friday.", "ทีมบัญชีดำเนินการเรื่องเงินเดือนพนักงานทุกวันศุกร์"),
            ("Eligible", "เอล-ลิ-จะ-เบิล", "มีสิทธิ์ / มีคุณสมบัติเหมาะสม", "adj.", "Full-time staff are eligible for paid vacation.", "พนักงานประจำมีสิทธิ์ได้รับวันหยุดพักร้อนโดยได้รับค่าจ้าง"),
            ("Probation", "พโระ-เบ-ชัน", "ช่วงทดลองงาน", "n.", "The standard probation period lasts ninety days.", "ระยะเวลาทดลองงานมาตรฐานคือเก้าสิบวัน"),
            ("Compensation", "คอม-เพน-เซ-ชัน", "ค่าตอบแทน / เงินชดเชย", "n.", "We offer a competitive compensation package.", "เรามอบแพ็กเกจค่าตอบแทนที่แข่งขันได้"),
            ("Mandatory", "แมน-ดะ-ทอ-รี", "ที่เป็นข้อบังคับ / จำเป็นต้องทำ", "adj.", "Safety training is mandatory for all factory workers.", "การฝึกอบรมความปลอดภัยเป็นข้อบังคับสำหรับคนงานในโรงงานทุกคน"),
            ("Retirement", "ริ-ไท-เออะ-เมนท์", "การเกษียณอายุ", "n.", "She plans to travel after her retirement next year.", "เธอวางแผนที่จะเดินทางท่องเที่ยวหลังเกษียณอายุในปีหน้า"),
            ("Vacancy", "เว-คัน-ซี", "ตำแหน่งงานว่าง", "n.", "There is a job vacancy in the logistics department.", "มีตำแหน่งงานว่างในแผนกโลจิสติกส์")
        ],
        "Technology": [
            ("Upgrade", "อัพ-เกรด", "อัปเกรด / ปรับปรุงให้ทันสมัย", "v.", "We need to upgrade our server hardware soon.", "เราจำเป็นต้องอัปเกรดฮาร์ดแวร์เซิร์ฟเวอร์ของเราเร็วๆ นี้"),
            ("Compatible", "คัม-แพท-ทะ-เบิล", "เข้ากันได้ / ใช้งานร่วมกันได้", "adj.", "This software is compatible with both Mac and Windows.", "ซอฟต์แวร์นี้สามารถใช้งานร่วมกับทั้ง Mac และ Windows ได้"),
            ("Malfunction", "แมล-ฟังค-ชัน", "การทำงานผิดปกติ / เครื่องขัดข้อง", "n.", "A system malfunction delayed the morning broadcast.", "ความผิดปกติของระบบทำให้การออกอากาศช่วงเช้าล่าช้า"),
            ("Database", "เด-ทะ-เบส", "ฐานข้อมูล", "n.", "Customer records are stored securely in the database.", "บันทึกข้อมูลลูกค้าถูกจัดเก็บอย่างปลอดภัยในฐานข้อมูล"),
            ("Bandwidth", "แบนด์-วิดท์", "ความกว้างของช่องสัญญาณอินเทอร์เน็ต", "n.", "Video conferencing requires high internet bandwidth.", "การประชุมทางวิดีโอต้องการแบนด์วิดท์อินเทอร์เน็ตสูง"),
            ("Encryption", "เอน-คริพ-ชัน", "การเข้ารหัสข้อมูล", "n.", "Data encryption protects sensitive company secrets.", "การเข้ารหัสข้อมูลช่วยปกป้องความลับที่สำคัญของบริษัท"),
            ("Automate", "ออ-ทะ-เมท", "ทำให้ทำงานโดยอัตโนมัติ", "v.", "New tools automate repetitive data entry tasks.", "เครื่องมือใหม่ช่วยให้การป้อนข้อมูลที่ซ้ำซากทำงานอัตโนมัติ"),
            ("Interface", "อิน-เทอะ-เฟส", "ส่วนติดต่อผู้ใช้งาน", "n.", "The app features a clean, user-friendly interface.", "แอปนี้มีส่วนติดต่อผู้ใช้งานที่สะอาดตาและใช้งานง่าย"),
            ("Troubleshoot", "ทราบ-เบิล-ชูท", "แก้ไขปัญหาทางเทคนิค", "v.", "IT support helped me troubleshoot the network error.", "ฝ่ายสนับสนุนไอทีช่วยฉันแก้ไขข้อผิดพลาดของเครือข่าย"),
            ("Innovative", "อิน-นะ-เว-ทิฟ", "ที่มีนวัตกรรม / สร้างสรรค์สิ่งใหม่", "adj.", "The startup won an award for its innovative design.", "สตาร์ทอัพได้รับรางวัลจากการออกแบบที่เปี่ยมด้วยนวัตกรรม"),
            ("Prototype", "พโร-ทะ-ไทพ์", "ต้นแบบผลิตภัณฑ์", "n.", "Engineers are testing the first working prototype.", "วิศวกรกำลังทดสอบต้นแบบที่ใช้งานได้จริงชิ้นแรก"),
            ("Obsolete", "ออบ-ซะ-ลีท", "ล้าสมัย / เลิกใช้แล้ว", "adj.", "Rapid innovation quickly makes older devices obsolete.", "นวัตกรรมที่รวดเร็วทำให้อุปกรณ์รุ่นเก่าล้าสมัยอย่างรวดเร็ว"),
            ("Backup", "แบค-อัพ", "การสำรองข้อมูล", "n.", "Always create a daily backup of important documents.", "สร้างไฟล์สำรองของเอกสารสำคัญทุกวันเสมอ"),
            ("Access", "แอค-เซส", "การเข้าถึง (ข้อมูล/ระบบ)", "v.", "Authorized personnel can access the secure portal.", "บุคลากรที่ได้รับอนุญาตสามารถเข้าถึงพอร์ทัลที่ปลอดภัยได้"),
            ("Wireless", "ไว-เออะ-เลส", "ไร้สาย", "adj.", "High-speed wireless internet is available throughout the building.", "มีอินเทอร์เน็ตไร้สายความเร็วสูงให้บริการทั่วทั้งอาคาร")
        ],
        "Customer Service": [
            ("Inquiry", "อิน-ไคว-รี", "การสอบถามข้อมูล", "n.", "Our support team responds to every inquiry within 24 hours.", "ทีมสนับสนุนของเราตอบกลับทุกคำถามภายใน 24 ชั่วโมง"),
            ("Complaint", "คัม-เพลนท์", "คำร้องเรียน", "n.", "The manager resolved the customer's complaint politely.", "ผู้จัดการแก้ไขข้อร้องเรียนของลูกค้าอย่างสุภาพ"),
            ("Warranty", "วอ-แรน-ที", "การรับประกันสินค้า", "n.", "The laptop comes with a two-year manufacturer warranty.", "แล็ปท็อปมาพร้อมกับการรับประกันจากผู้ผลิตสองปี"),
            ("Refund", "รี-ฟันด์", "การคืนเงิน", "n.", "Customers can request a full refund within 14 days.", "ลูกค้าสามารถขอคืนเงินเต็มจำนวนได้ภายใน 14 วัน"),
            ("Defective", "ดิ-เฟค-ทิฟ", "ที่ชำรุด / มีตำหนิ", "adj.", "We will replace any defective item free of charge.", "เราจะเปลี่ยนสินค้าที่ชำรุดให้ใหม่โดยไม่มีค่าใช้จ่าย"),
            ("Satisfaction", "แซท-ทิส-แฟค-ชัน", "ความพึงพอใจ", "n.", "Customer satisfaction is our top priority.", "ความพึงพอใจของลูกค้าคือสิ่งสำคัญที่สุดของเรา"),
            ("Courtesy", "เคอ-ทะ-ซี", "ความสุภาพอ่อนน้อม / อัธยาศัยไมตรี", "n.", "Staff members treat every caller with courtesy.", "พนักงานปฏิบัติต่อผู้ที่โทรเข้ามาทุกคนด้วยความสุภาพ"),
            ("Resolve", "ริ-ซอล์ฟ", "แก้ไขปัญหา / คลี่คลาย", "v.", "We aim to resolve billing issues immediately.", "เรามุ่งมั่นที่จะแก้ไขปัญหาการเรียกเก็บเงินทันที"),
            ("Representative", "เรพ-ริ-เซน-ทะ-ทิฟ", "ตัวแทนฝ่ายบริการลูกค้า", "n.", "Please hold while I connect you to a representative.", "กรุณารอสักครู่ขณะที่ฉันโอนสายคุณไปยังตัวแทนบริการลูกค้า"),
            ("Prompt", "พรอมพ์ท", "รวดเร็ว / ทันท่วงที", "adj.", "Thank you for your prompt response to my email.", "ขอบคุณสำหรับการตอบกลับอีเมลของฉันอย่างรวดเร็ว"),
            ("Apologize", "อะ-พอล-ละ-ไจซ์", "ขอโทษ / ขออภัย", "v.", "We sincerely apologize for the shipping delay.", "เราขออภัยอย่างจริงใจสำหรับความล่าช้าในการจัดส่ง"),
            ("Feedback", "ฟีด-แบค", "ข้อเสนอแนะ / ผลตอบรับ", "n.", "Your feedback helps us improve our service quality.", "ข้อเสนอแนะของคุณช่วยให้เราปรับปรุงคุณภาพบริการของเรา"),
            ("Exchange", "อิกซ์-เชนจ์", "การเปลี่ยนสินค้า", "v.", "You may exchange unworn clothes with a receipt.", "คุณสามารถเปลี่ยนเสื้อผ้าที่ยังไม่เคยสวมใส่ได้พร้อมใบเสร็จ"),
            ("Assistance", "อะ-ซิส-ทันซ์", "ความช่วยเหลือ", "n.", "Contact the help desk if you need technical assistance.", "ติดต่อฝ่ายช่วยเหลือหากคุณต้องการความช่วยเหลือด้านเทคนิค"),
            ("Assure", "อะ-ชัวร์", "รับรอง / ทำให้มั่นใจ", "v.", "I assure you that your package will arrive tomorrow.", "ฉันรับรองกับคุณว่าพัสดุของคุณจะมาถึงในวันพรุ่งนี้")
        ]
    }

    derivatives_templates = [
        ("Strategic", "สทระ-ที-จิค", "เชิงกลยุทธ์", "adj.", "Business", "Making strategic decisions requires accurate data.", "การตัดสินใจเชิงกลยุทธ์ต้องอาศัยข้อมูลที่ถูกต้องแม่นยำ"),
        ("Strategically", "สทระ-ที-จิ-คัล-ลี", "อย่างมีกลยุทธ์", "adv.", "Business", "The new branch is strategically located near the port.", "สาขาใหม่ตั้งอยู่ในทำเลที่เหมาะสมเชิงกลยุทธ์ใกล้ท่าเรือ"),
        ("Negotiation", "นิ-โก-ชิ-เอ-ชัน", "การเจรจาต่อรอง", "n.", "Business", "Salary negotiation is a normal part of hiring.", "การเจรจาต่อรองเงินเดือนเป็นส่วนปกติของการจ้างงาน"),
        ("Collaboration", "คะ-แลบ-บะ-เร-ชัน", "ความร่วมมือ", "n.", "Business", "The project succeeded through cross-team collaboration.", "โครงการประสบความสำเร็จด้วยความร่วมมือข้ามทีม"),
        ("Collaborative", "คะ-แลบ-บะ-เร-ทิฟ", "ซึ่งร่วมมือกัน", "adj.", "Business", "We foster a collaborative workplace culture.", "เราส่งเสริมวัฒนธรรมการทำงานร่วมกันในที่ทำงาน"),
        ("Acquisition", "แอค-ควิ-ซิ-ชัน", "การเข้าซื้อกิจการ / การได้มา", "n.", "Business", "The acquisition expanded our market share significantly.", "การเข้าซื้อกิจการช่วยขยายส่วนแบ่งการตลาดของเราอย่างมาก"),
        ("Executive", "อิก-เซค-คิว-ทิฟ", "เกี่ยวกับการบริหาร", "adj.", "Business", "The executive committee meets every Monday morning.", "คณะกรรมการบริหารประชุมกันทุกเช้าวันจันทร์"),
        ("Profitability", "พรอฟ-ฟิ-ทะ-บิล-ลิ-ที", "ความสามารถในการทำกำไร", "n.", "Finance", "Cost cutting improved overall profitability.", "การลดต้นทุนช่วยเพิ่มความสามารถในการทำกำไรโดยรวม"),
        ("Reimbursement", "รี-อิม-เบิร์ส-เมนท์", "การเบิกจ่ายเงินชดเชย", "n.", "Finance", "Submit receipts for travel reimbursement.", "ส่งใบเสร็จรับเงินเพื่อขอเบิกค่าเดินทางคืน"),
        ("Auditing", "ออ-ดิท-ทิง", "การตรวจสอบบัญชี", "n.", "Finance", "Strict auditing standards ensure financial transparency.", "มาตรฐานการตรวจสอบบัญชีที่เข้มงวดช่วยให้เกิดความโปร่งใสทางการเงิน"),
        ("Recruitment", "ริ-ครูท-เมนท์", "การสรรหาบุคลากร", "n.", "Human Resources", "The recruitment process takes approximately three weeks.", "กระบวนการสรรหาบุคลากรใช้เวลาประมาณสามสัปดาห์"),
        ("Evaluation", "อิ-แวล-ลิว-เอ-ชัน", "การประเมินผล", "n.", "Human Resources", "Annual performance evaluations determine bonuses.", "การประเมินผลการปฏิบัติงานประจำปีเป็นตัวกำหนดโบนัส"),
        ("Resignation", "เรซ-ซิก-เน-ชัน", "การลาออก", "n.", "Human Resources", "She submitted her letter of resignation yesterday.", "เธอยื่นจดหมายลาออกเมื่อวานนี้"),
        ("Eligibility", "เอล-ลิ-จะ-บิล-ลิ-ที", "การมีคุณสมบัติเหมาะสม", "n.", "Human Resources", "Check your eligibility for the training grant.", "ตรวจสอบสิทธิ์ของคุณในการขอรับทุนฝึกอบรม"),
        ("Promotional", "พระ-โม-ชะ-นัล", "เพื่อการส่งเสริมการขาย", "adj.", "Marketing", "We distributed promotional flyers at the expo.", "เราแจกใบปลิวส่งเสริมการขายที่งานแสดงสินค้า"),
        ("Consumerism", "คัน-ซู-เมอ-ริ-ซึม", "ลัทธิบริโภคนิยม", "n.", "Marketing", "Modern consumerism is heavily influenced by social media.", "บริโภคนิยมสมัยใหม่ได้รับอิทธิพลอย่างมากจากโซเชียลมีเดีย"),
        ("Endorsement", "เอน-ดอร์ส-เมนท์", "การรับรองสินค้า", "n.", "Marketing", "Celebrity endorsement boosted product awareness.", "การรับรองจากคนดังช่วยเพิ่มการรับรู้ในตัวสินค้า"),
        ("Compatibility", "คัม-แพท-ทะ-บิล-ลิ-ที", "ความเข้ากันได้ของระบบ", "n.", "Technology", "Check software compatibility before installing.", "ตรวจสอบความเข้ากันได้ของซอฟต์แวร์ก่อนติดตั้ง"),
        ("Automation", "ออ-ทะ-เม-ชัน", "ระบบอัตโนมัติ", "n.", "Technology", "Factory automation increased production speed.", "ระบบอัตโนมัติในโรงงานช่วยเพิ่มความเร็วในการผลิต"),
        ("Accessible", "แอค-เซส-ซะ-เบิล", "ที่สามารถเข้าถึงได้", "adj.", "Technology", "The cloud platform is accessible from any mobile device.", "แพลตฟอร์มคลาวด์สามารถเข้าถึงได้จากอุปกรณ์มือถือทุกชนิด"),
        ("Apologetic", "อะ-พอล-ละ-เจท-ทิค", "ที่รู้สึกขออภัย", "adj.", "Customer Service", "The agent was very apologetic about the billing error.", "เจ้าหน้าที่รู้สึกขออภัยเป็นอย่างมากเกี่ยวกับข้อผิดพลาดในการเรียกเก็บเงิน"),
        ("Satisfactory", "แซท-ทิส-แฟค-ทะ-รี", "ที่น่าพึงพอใจ", "adj.", "Customer Service", "We strive to find a satisfactory solution for every client.", "เรามุ่งมั่นที่จะหาทางออกที่น่าพึงพอใจสำหรับลูกค้าทุกคน"),
        ("Resolution", "เรซ-ซะ-ลู-ชัน", "การแก้ไขปัญหา / มติ", "n.", "Customer Service", "Quick issue resolution improves customer retention.", "การแก้ไขปัญหาอย่างรวดเร็วช่วยรักษาฐานลูกค้าไว้ได้"),
        ("Postponement", "โพสท์-โพน-เมนท์", "การเลื่อนกำหนดการ", "n.", "Office", "The postponement of the conference surprised everyone.", "การเลื่อนการประชุมทำให้ทุกคนประหลาดใจ"),
        ("Allocation", "แอล-ละ-เค-ชัน", "การจัดสรร", "n.", "Office", "Resource allocation is discussed at the monthly review.", "การจัดสรรทรัพยากรจะถูกหารือในการทบทวนประจำเดือน"),
        ("Accommodate", "อะ-คอม-มะ-เดท", "จัดหาที่พักให้ / รองรับ", "v.", "Travel", "The conference center can accommodate 500 guests.", "ศูนย์การประชุมสามารถรองรับแขกได้ 500 คน"),
        ("Reservationist", "เรซ-เซอะ-เว-ชัน-นิสท์", "พนักงานรับจอง", "n.", "Travel", "Speak to the reservationist to modify your booking.", "พูดคุยกับพนักงานรับจองเพื่อแก้ไขการจองของคุณ")
    ]

    extra_toeic_words = [
        ("Abandon", "อะ-แบน-ดัน", "ละทิ้ง / ยกเลิก", "v.", "Business"),
        ("Abolish", "อะ-บอล-ลิช", "ยกเลิก (กฎ/ระบบ)", "v.", "Business"),
        ("Abundant", "อะ-บัน-ดันท์", "อุดมสมบูรณ์ / มากมาย", "adj.", "Business"),
        ("Accelerate", "แอค-เซล-ละ-เรท", "เร่งความเร็ว", "v.", "Business"),
        ("Accomplish", "อะ-คอม-พลิช", "ทำสำเร็จ", "v.", "Business"),
        ("Accumulate", "อะ-คิว-มิว-เลท", "สะสม", "v.", "Business"),
        ("Accurate", "แอค-คิว-เรท", "ถูกต้องแม่นยำ", "adj.", "Business"),
        ("Achieve", "อะ-ชีฟ", "บรรลุเป้าหมาย", "v.", "Business"),
        ("Acknowledge", "แอค-นอล-ลิจ", "ยอมรับ / ตอบรับ", "v.", "Business"),
        ("Adapt", "อะ-แดพท์", "ปรับตัว", "v.", "Business"),
        ("Adequate", "แอด-ดิ-ควิท", "เพียงพอ", "adj.", "Business"),
        ("Adhere", "แอด-เฮียร์", "ยึดมั่น / ปฏิบัติตาม", "v.", "Business"),
        ("Adjacent", "อะ-เจ-เซินท์", "ที่อยู่ติดกัน", "adj.", "Business"),
        ("Adjust", "อะ-จัสท์", "ปรับเปลี่ยน", "v.", "Business"),
        ("Advocate", "แอด-วะ-เคท", "สนับสนุน", "v.", "Business"),
        ("Affiliate", "อะ-ฟิล-ลิ-เอท", "บริษัทในเครือ", "n.", "Business"),
        ("Aggregate", "แอก-กริ-เกท", "ผลรวมทั้งหมด", "n.", "Business"),
        ("Alliance", "อะ-ไล-อันซ์", "พันธมิตรทางธุรกิจ", "n.", "Business"),
        ("Alter", "ออล-เทอะ", "เปลี่ยนแปลง", "v.", "Business"),
        ("Alternative", "ออล-เทอ-นะ-ทิฟ", "ทางเลือกอื่น", "n.", "Business"),
        ("Ambitious", "แอม-บิช-ชัส", "ทะเยอทะยาน / มุ่งมั่น", "adj.", "Business"),
        ("Amend", "อะ-เมนด์", "แก้ไขเพิ่มเติม (สัญญา)", "v.", "Business"),
        ("Anticipate", "แอน-ทิส-ซิ-เพท", "คาดการณ์ล่วงหน้า", "v.", "Business"),
        ("Appraise", "อะ-เพรส", "ประเมินราคา / ประเมินค่า", "v.", "Business"),
        ("Arbitrate", "อาร์-บิ-เทรท", "ไกล่เกลี่ยข้อพิพาท", "v.", "Business"),
        ("Assemble", "อะ-เซม-เบิล", "รวบรวม / ประกอบ", "v.", "Business"),
        ("Assess", "อะ-เซส", "ประเมิน", "v.", "Business"),
        ("Assign", "อะ-ไซน์", "มอบหมายงาน", "v.", "Business"),
        ("Associate", "อะ-โซ-ชิ-เอท", "ผู้ร่วมงาน / เชื่อมโยง", "n.", "Business"),
        ("Attain", "อะ-เทน", "บรรลุผล", "v.", "Business"),
        ("Authorize", "ออ-ธะ-ไรซ์", "มอบอำนาจ / อนุมัติ", "v.", "Business"),
        ("Benchmark", "เบนช์-มาร์ค", "เกณฑ์มาตรฐาน", "n.", "Business"),
        ("Bilateral", "ไบ-แลท-เทอ-รัล", "ทวิภาคี (สองฝ่าย)", "adj.", "Business"),
        ("Boardroom", "บอร์ด-รูม", "ห้องประชุมคณะกรรมการ", "n.", "Business"),
        ("Boom", "บูม", "ความเจริญรุ่งเรืองอย่างรวดเร็ว", "n.", "Business"),
        ("Breach", "บรีช", "การละเมิดสัญญา", "n.", "Business"),
        ("Breakthrough", "เบรค-ธรู", "ความก้าวหน้าครั้งสำคัญ", "n.", "Business"),
        ("Bribery", "ไบร-เบอ-รี", "การติดสินบน", "n.", "Business"),
        ("Bureaucracy", "บิว-รอค-ระ-ซี", "ระบบราชการ / ขั้นตอนที่ซับซ้อน", "n.", "Business"),
        ("Byproduct", "บาย-พรอด-ดัคท์", "ผลพลอยได้", "n.", "Business"),
        ("Capable", "เค-พะ-เบิล", "มีความสามารถ", "adj.", "Business"),
        ("Capacity", "คะ-แพส-ซิ-ที", "ความจุ / ศักยภาพ", "n.", "Business"),
        ("Cease", "ซีส", "หยุด / ยุติ", "v.", "Business"),
        ("Certify", "เซอ-ทิ-ไฟ", "รับรองอย่างเป็นทางการ", "v.", "Business"),
        ("Chairperson", "แชร์-เพอ-ซัน", "ประธานในที่ประชุม", "n.", "Business"),
        ("Circumstance", "เซอ-คัม-สแทนซ์", "สถานการณ์ / สภาพแวดล้อม", "n.", "Business"),
        ("Clause", "คลอส", "ข้อกำหนดในสัญญา", "n.", "Business"),
        ("Coalition", "โค-อะ-ลิ-ชัน", "การรวมตัวเป็นพันธมิตร", "n.", "Business"),
        ("Commerce", "คอม-เมิร์ส", "การพาณิชย์ / การค้า", "n.", "Business"),
        ("Commit", "คะ-มิท", "ผูกมัด / ทุ่มเท", "v.", "Business"),
        ("Abbreviate", "อะ-บรี-วิ-เอท", "ย่อคำ", "v.", "Office"),
        ("Absent", "แอบ-เซินท์", "ไม่อยู่ / ขาดงาน", "adj.", "Office"),
        ("Accompany", "อะ-คัม-พะ-นี", "ไปเป็นเพื่อน / แนบมากับ", "v.", "Office"),
        ("Accustom", "อะ-คัส-ทัม", "ทำให้เคยชิน", "v.", "Office"),
        ("Adjoin", "อะ-จอยน์", "อยู่ติดกัน", "v.", "Office"),
        ("Afternoon", "อาฟ-เทอะ-นูน", "ช่วงบ่าย", "n.", "Office"),
        ("Air-conditioning", "แอร์-คัน-ดิช-ชัน-นิง", "ระบบปรับอากาศ", "n.", "Office"),
        ("Aisle", "ไอล์", "ทางเดินระหว่างแถว", "n.", "Office"),
        ("Alarm", "อะ-ลาร์ม", "สัญญาณเตือนภัย", "n.", "Office"),
        ("Alphabetical", "แอล-ฟะ-เบท-ทิ-คัล", "เรียงตามลำดับตัวอักษร", "adj.", "Office"),
        ("Announcement", "อะ-เนาซ์-เมนท์", "ประกาศ", "n.", "Office"),
        ("Annual", "แอน-นิว-อัล", "ประจำปี", "adj.", "Office"),
        ("Appliance", "อะ-ไพล-อันซ์", "เครื่องใช้ไฟฟ้า", "n.", "Office"),
        ("Appointment", "อะ-พอยท์-เมนท์", "การนัดหมาย", "n.", "Office"),
        ("Approve", "อะ-พรูฟ", "อนุมัติ", "v.", "Office"),
        ("Archive", "อาร์-ไคฟ์", "คลังเก็บเอกสารเก่า", "n.", "Office"),
        ("Arrange", "อะ-เรนจ์", "จัดเตรียม / จัดการ", "v.", "Office"),
        ("Arrival", "อะ-ไร-วัล", "การมาถึง", "n.", "Office"),
        ("Assistant", "อะ-ซิส-ทันท์", "ผู้ช่วย", "n.", "Office"),
        ("Attach", "อะ-แทช", "แนบไฟล์ / ติด", "v.", "Office"),
        ("Attend", "อะ-เทนด์", "เข้าร่วม (ประชุม)", "v.", "Office"),
        ("Attendance", "อะ-เทน-ดันซ์", "การเข้าร่วม / การมาทำงาน", "n.", "Office"),
        ("Auditorium", "ออ-ดิ-ทอ-เรียม", "หอประชุม", "n.", "Office"),
        ("Available", "อะ-เว-ละ-เบิล", "ว่าง / พร้อมใช้งาน", "adj.", "Office"),
        ("Basement", "เบส-เมนท์", "ชั้นใต้ดิน", "n.", "Office"),
        ("Binder", "ไบน์-เดอะ", "แฟ้มสันห่วง", "n.", "Office"),
        ("Bulletin", "บูล-ละ-ทิน", "ประกาศข่าวสาร", "n.", "Office"),
        ("Cafeteria", "แคฟ-ฟะ-เทีย-เรีย", "โรงอาหารพนักงาน", "n.", "Office"),
        ("Calendar", "แคล-ลิน-เดอะ", "ปฏิทิน", "n.", "Office"),
        ("Cancel", "แคน-เซิล", "ยกเลิก", "v.", "Office"),
        ("Cartridge", "คาร์-ทริจ", "ตลับหมึกพิมพ์", "n.", "Office"),
        ("Catalog", "แคท-ทะ-ล็อก", "สมุดรายการสินค้า", "n.", "Office"),
        ("Ceiling", "ซี-ลิง", "เพดาน", "n.", "Office"),
        ("Chair", "แชร์", "เก้าอี้ / เป็นประธาน", "n.", "Office"),
        ("Chronological", "ครอน-นะ-ลอจ-จิ-คัล", "เรียงตามลำดับเวลา", "adj.", "Office"),
        ("Circulate", "เซอ-คิว-เลท", "แจกจ่ายเวียนทั่วสำนักงาน", "v.", "Office"),
        ("Clarify", "แคล-ริ-ไฟ", "ชี้แจงให้ชัดเจน", "v.", "Office"),
        ("Clerical", "เคลอ-ริ-คัล", "เกี่ยวกับงานเสมียน", "adj.", "Office"),
        ("Clipboard", "คลิพ-บอร์ด", "กระดานรองเขียน", "n.", "Office"),
        ("Compile", "คัม-ไพล์", "รวบรวมข้อมูล", "v.", "Office"),
        ("Complex", "คอม-เพลกซ์", "กลุ่มอาคาร / ซับซ้อน", "n.", "Office"),
        ("Concentrate", "คอน-เซน-เทรท", "มีสมาธิจดจ่อ", "v.", "Office"),
        ("Conference", "คอน-เฟอ-เรินซ์", "การประชุมใหญ่", "n.", "Office"),
        ("Confidential", "คอน-ฟิ-เดน-เชียล", "เป็นความลับ", "adj.", "Office"),
        ("Confirm", "คัน-เฟิร์ม", "ยืนยัน", "v.", "Office"),
        ("Consecutive", "คัน-เซค-คิว-ทิฟ", "ติดต่อกันอย่างต่อเนื่อง", "adj.", "Office"),
        ("Corridor", "คอ-ริ-ดอร์", "ทางเดินในอาคาร", "n.", "Office"),
        ("Aboard", "อะ-บอร์ด", "บนเรือ / บนเครื่องบิน", "adv.", "Travel"),
        ("Abroad", "อะ-บรอด", "ในต่างประเทศ", "adv.", "Travel"),
        ("Admission", "แอด-มิช-ชัน", "ค่าเข้าชม / การอนุญาตให้เข้า", "n.", "Travel"),
        ("Advance", "แอด-วานซ์", "ล่วงหน้า", "n.", "Travel"),
        ("Agency", "เอ-เจน-ซี", "บริษัทตัวแทน", "n.", "Travel"),
        ("Aircraft", "แอร์-คราฟท์", "อากาศยาน / เครื่องบิน", "n.", "Travel"),
        ("Airline", "แอร์-ไลน์", "สายการบิน", "n.", "Travel"),
        ("Altitude", "แอล-ทิ-ทูด", "ระดับความสูง", "n.", "Travel"),
        ("Amenity", "อะ-เมน-นิ-ที", "สิ่งอำนวยความสะดวกในโรงแรม", "n.", "Travel"),
        ("Attractions", "อะ-แทรค-ชันส์", "สถานที่ท่องเที่ยว", "n.", "Travel"),
        ("Avenue", "แอฟ-วะ-นิว", "ถนนสายใหญ่", "n.", "Travel"),
        ("Baggage", "แบก-กิจ", "กระเป๋าเดินทาง", "n.", "Travel"),
        ("Banquet", "แบง-เควท", "งานเลี้ยงรับรอง", "n.", "Travel"),
        ("Bellhop", "เบล-ฮอพ", "พนักงานยกกระเป๋าโรงแรม", "n.", "Travel"),
        ("Berth", "เบิร์ธ", "ที่นอนบนรถไฟหรือเรือ", "n.", "Travel"),
        ("Book", "บุค", "สำรองที่นั่ง / จอง", "v.", "Travel"),
        ("Border", "บอร์-เดอะ", "พรมแดน", "n.", "Travel"),
        ("Boulevard", "บูล-ละ-วาร์ด", "ถนนกว้างที่มีต้นไม้เรียงราย", "n.", "Travel"),
        ("Bridge", "บริดจ์", "สะพาน", "n.", "Travel"),
        ("Cabin", "แคบ-บิน", "ห้องโดยสาร", "n.", "Travel"),
        ("Cancelation", "แคน-ซะ-เล-ชัน", "การยกเลิกการจอง", "n.", "Travel"),
        ("Carousel", "แค-ระ-เซล", "สายพานรับกระเป๋า", "n.", "Travel"),
        ("Carrier", "แค-ริ-เออะ", "สายการบิน / บริษัทขนส่ง", "n.", "Travel"),
        ("Charter", "ชาร์-เทอะ", "เช่าเหมาลำ", "v.", "Travel"),
        ("Check-in", "เชค-อิน", "ลงทะเบียนเข้าพัก / ขึ้นเครื่อง", "n.", "Travel"),
        ("Coach", "โค้ช", "รถบัสโดยสาร / ชั้นประหยัด", "n.", "Travel"),
        ("Complimentary", "คอม-พลิ-เมน-ทะ-รี", "ฟรี / อภินันทนาการ", "adj.", "Travel"),
        ("Concierge", "คอน-ซิ-แอร์จ", "พนักงานต้อนรับส่วนหน้าโรงแรม", "n.", "Travel"),
        ("Congestion", "คัน-เจส-ชัน", "การจราจรติดขัด", "n.", "Travel"),
        ("Connecting", "คะ-เนค-ทิง", "เที่ยวบินต่อเครื่อง", "adj.", "Travel"),
        ("Crew", "ครู", "ลูกเรือ / พนักงานบนเครื่อง", "n.", "Travel"),
        ("Cruise", "ครูซ", "การล่องเรือสำราญ", "n.", "Travel"),
        ("Cuisine", "ควิ-ซีน", "อาหารประจำชาติ", "n.", "Travel"),
        ("Declaration", "เดค-คละ-เร-ชัน", "ใบสำแดงสิ่งของ", "n.", "Travel"),
        ("Depart", "ดิ-พาร์ท", "ออกเดินทาง", "v.", "Travel"),
        ("Detour", "ดี-ทัวร์", "ทางอ้อม / ทางเบี่ยง", "n.", "Travel"),
        ("Domestic", "ดะ-เมส-ทิค", "ภายในประเทศ", "adj.", "Travel"),
        ("Downtown", "ดาวน์-ทาวน์", "ย่านใจกลางเมือง", "n.", "Travel"),
        ("Duty-free", "ดิว-ที-ฟรี", "ปลอดภาษี", "adj.", "Travel"),
        ("Embassy", "เอม-บะ-ซี", "สถานเอกอัครราชทูต", "n.", "Travel"),
        ("Embark", "เอม-บาร์ค", "ลงเรือ / ขึ้นเครื่องบิน", "v.", "Travel"),
        ("Escalator", "เอส-คะ-เล-เทอะ", "บันไดเลื่อน", "n.", "Travel"),
        ("Expedition", "เอค-สพะ-ดิ-ชัน", "การเดินทางสำรวจ", "n.", "Travel"),
        ("Express", "อิก-สเพรส", "ด่วนพิเศษ", "adj.", "Travel"),
        ("Ferry", "เฟอ-รี", "เรือข้ามฟาก", "n.", "Travel"),
        ("Flight", "ไฟลท์", "เที่ยวบิน", "n.", "Travel"),
        ("Gate", "เกท", "ประตูทางออกขึ้นเครื่อง", "n.", "Travel"),
        ("Advertise", "แอด-เวอะ-ไทซ์", "โฆษณา", "v.", "Marketing"),
        ("Appeal", "อะ-พีล", "ดึงดูดใจ", "v.", "Marketing"),
        ("Audience", "ออ-เดียนซ์", "กลุ่มผู้ชม / ผู้ฟัง", "n.", "Marketing"),
        ("Awareness", "อะ-แวร์-เนส", "การรับรู้ในแบรนด์", "n.", "Marketing"),
        ("Banner", "แบน-เนอะ", "ป้ายโฆษณา", "n.", "Marketing"),
        ("Bargain", "บาร์-เกน", "สินค้าราคาถูก / ต่อรอง", "n.", "Marketing"),
        ("Billboard", "บิล-บอร์ด", "ป้ายโฆษณาขนาดใหญ่กลางแจ้ง", "n.", "Marketing"),
        ("Booming", "บูม-มิง", "ที่กำลังเติบโตอย่างรวดเร็ว", "adj.", "Marketing"),
        ("Brand", "แบรนด์", "ตราสินค้า", "n.", "Marketing"),
        ("Broadcast", "บรอด-คาสท์", "ออกอากาศ / เผยแพร่", "v.", "Marketing"),
        ("Buyer", "ไบ-เออะ", "ผู้ซื้อ", "n.", "Marketing"),
        ("Catalogue", "แคท-ทะ-ล็อก", "แค็ตตาล็อกสินค้า", "n.", "Marketing"),
        ("Circulation", "เซอ-คิว-เล-ชัน", "ยอดจำหน่ายสิ่งพิมพ์", "n.", "Marketing"),
        ("Clearance", "เคลีย-แรนซ์", "การขายลดล้างสต็อก", "n.", "Marketing"),
        ("Clientele", "ไคล-อัน-เทล", "กลุ่มลูกค้าประจำ", "n.", "Marketing"),
        ("Commercial", "คะ-เมอ-เชียล", "โฆษณาทางทีวีหรือวิทยุ", "n.", "Marketing"),
        ("Compete", "คัม-พีท", "แข่งขัน", "v.", "Marketing"),
        ("Competitive", "คัม-เพท-ทิ-ทิฟ", "ที่สามารถแข่งขันได้", "adj.", "Marketing"),
        ("Concept", "คอน-เซพท์", "แนวคิด", "n.", "Marketing"),
        ("Convince", "คัน-วินซ์", "โน้มน้าวใจ", "v.", "Marketing"),
        ("Coupon", "คู-พอน", "คูปองส่วนลด", "n.", "Marketing"),
        ("Coverage", "คัฟ-เวอ-ริจ", "การรายงานข่าว / ความครอบคลุม", "n.", "Marketing"),
        ("Demand", "ดิ-มานด์", "ความต้องการซื้อ", "n.", "Marketing"),
        ("Demonstrate", "เดม-มัน-สเทรท", "สาธิตการใช้งาน", "v.", "Marketing"),
        ("Design", "ดิ-ไซน์", "การออกแบบ", "n.", "Marketing"),
        ("Discount", "ดิส-เคานท์", "ส่วนลด", "n.", "Marketing"),
        ("Display", "ดิส-เพลย์", "การจัดแสดงสินค้า", "n.", "Marketing"),
        ("Distribute", "ดิส-ทริบ-บิวท์", "จัดจำหน่าย / แจกจ่าย", "v.", "Marketing"),
        ("Distributor", "ดิส-ทริบ-บิว-เทอะ", "ผู้จัดจำหน่าย", "n.", "Marketing"),
        ("Editorial", "เอด-ดิ-ทอ-เรียล", "บทบรรณาธิการ", "n.", "Marketing"),
        ("Effective", "อิ-เฟค-ทิฟ", "มีประสิทธิภาพ", "adj.", "Marketing"),
        ("Emerging", "อิ-เมอ-จิง", "ที่กำลังเกิดขึ้นใหม่", "adj.", "Marketing"),
        ("Enhance", "เอน-ฮานซ์", "ยกระดับ / ปรับปรุงให้ดีขึ้น", "v.", "Marketing"),
        ("Entice", "เอน-ไทซ์", "ล่อใจ / ดึงดูด", "v.", "Marketing"),
        ("Exhibition", "เอค-ซะ-บิช-ชัน", "นิทรรศการแสดงสินค้า", "n.", "Marketing"),
        ("Expand", "อิก-สแพนด์", "ขยายตลาด", "v.", "Marketing"),
        ("Export", "เอค-สพอร์ท", "ส่งออกสินค้า", "v.", "Marketing"),
        ("Fad", "แฟด", "กระแสนิยมชั่วคราว", "n.", "Marketing"),
        ("Feature", "ฟี-เชอะ", "คุณสมบัติเด่น", "n.", "Marketing"),
        ("Flyer", "ไฟล-เออะ", "ใบปลิว", "n.", "Marketing"),
        ("Forecast", "ฟอร์-คาสท์", "พยากรณ์ยอดขาย", "v.", "Marketing"),
        ("Franchise", "แฟรน-ไชส์", "ธุรกิจแฟรนไชส์", "n.", "Marketing"),
        ("Global", "โกล-บัล", "ระดับโลก", "adj.", "Marketing"),
        ("Growth", "โกรธ", "การเติบโต", "n.", "Marketing"),
        ("Image", "อิม-มิจ", "ภาพลักษณ์", "n.", "Marketing"),
        ("Impact", "อิม-แพคท์", "ผลกระทบ", "n.", "Marketing"),
        ("Incentive", "อิน-เซน-ทิฟ", "สิ่งจูงใจ", "n.", "Marketing"),
        ("Account", "อะ-เคานท์", "บัญชี", "n.", "Finance"),
        ("Accountant", "อะ-เคาน-ทันท์", "นักบัญชี", "n.", "Finance"),
        ("Accrue", "อะ-ครู", "พอกพูน / ค้างรับค้างจ่าย", "v.", "Finance"),
        ("Afford", "อะ-ฟอร์ด", "สามารถจ่ายได้", "v.", "Finance"),
        ("Allowance", "อะ-เลา-อันซ์", "ค่าเบี้ยเลี้ยง / เงินค่าใช้จ่าย", "n.", "Finance"),
        ("Amount", "อะ-เมานท์", "จำนวนเงิน", "n.", "Finance"),
        ("Appreciation", "อะ-พรี-ชิ-เอ-ชัน", "การเพิ่มขึ้นของมูลค่า", "n.", "Finance"),
        ("Arrears", "อะ-เรียส์", "เงินค้างชำระ", "n.", "Finance"),
        ("Balance", "บาล-ลันซ์", "ยอดคงเหลือ", "n.", "Finance"),
        ("Bankrupt", "แบงค์-รัพท์", "ล้มละลาย", "adj.", "Finance"),
        ("Bill", "บิล", "ใบเรียกเก็บเงิน / ธนบัตร", "n.", "Finance"),
        ("Bond", "บอนด์", "พันธบัตร", "n.", "Finance"),
        ("Bonus", "โบ-นัส", "เงินโบนัส", "n.", "Finance"),
        ("Borrow", "บอ-โร", "กู้ยืม", "v.", "Finance"),
        ("Broker", "โบร-เคอะ", "นายหน้าซื้อขายหลักทรัพย์", "n.", "Finance"),
        ("Capital", "แคพ-พิ-ทัล", "เงินทุน", "n.", "Finance"),
        ("Cashier", "แคช-เชียร์", "พนักงานเก็บเงิน", "n.", "Finance"),
        ("Charge", "ชาร์จ", "คิดค่าธรรมเนียม", "v.", "Finance"),
        ("Check", "เชค", "เช็คสั่งจ่าย", "n.", "Finance"),
        ("Collateral", "คะ-แลท-เทอ-รัล", "หลักทรัพย์ค้ำประกัน", "n.", "Finance"),
        ("Commission", "คะ-มิช-ชัน", "ค่านายหน้า", "n.", "Finance"),
        ("Commodity", "คะ-มอด-ดิ-ที", "สินค้าโภคภัณฑ์", "n.", "Finance"),
        ("Cost", "คอสท์", "ต้นทุน / ค่าใช้จ่าย", "n.", "Finance"),
        ("Credit", "เครด-ดิท", "สินเชื่อ / เครดิต", "n.", "Finance"),
        ("Debt", "เดท", "หนี้สิน", "n.", "Finance"),
        ("Deduct", "ดิ-ดัคท์", "หักลบ (ภาษี/ค่าใช้จ่าย)", "v.", "Finance"),
        ("Deficit", "เดฟ-ฟิ-ซิท", "การขาดดุล", "n.", "Finance"),
        ("Deposit", "ดิ-พอซ-ซิท", "เงินฝาก / เงินมัดจำ", "n.", "Finance"),
        ("Depreciation", "ดิ-พรี-ชิ-เอ-ชัน", "ค่าเสื่อมราคา", "n.", "Finance"),
        ("Disburse", "ดิส-เบิร์ส", "เบิกจ่ายเงิน", "v.", "Finance"),
        ("Donation", "โด-เน-ชัน", "เงินบริจาค", "n.", "Finance"),
        ("Down payment", "ดาวน์-เพ-เมนท์", "เงินดาวน์", "n.", "Finance"),
        ("Earnings", "เออ-นิงส์", "รายได้ / ผลกำไร", "n.", "Finance"),
        ("Economy", "อิ-คอน-นะ-มี", "เศรษฐกิจ", "n.", "Finance"),
        ("Equity", "เอค-ควิ-ที", "ส่วนของผู้ถือหุ้น", "n.", "Finance"),
        ("Estimate", "เอส-ทิ-เมท", "ประมาณการค่าใช้จ่าย", "v.", "Finance"),
        ("Exempt", "อิก-เซมท์", "ได้รับการยกเว้น (ภาษี)", "adj.", "Finance"),
        ("Expense", "อิก-สเพนซ์", "ค่าใช้จ่าย", "n.", "Finance"),
        ("Fee", "ฟี", "ค่าธรรมเนียม", "n.", "Finance"),
        ("Fluctuate", "ฟลัค-ชู-เอท", "ผันผวน (ราคา/ค่าเงิน)", "v.", "Finance"),
        ("Fund", "ฟันด์", "กองทุน / เงินทุน", "n.", "Finance"),
        ("Grant", "กรานท์", "เงินอุดหนุน", "n.", "Finance"),
        ("Gross", "โกรส", "รายได้รวมก่อนหักค่าใช้จ่าย", "adj.", "Finance"),
        ("Income", "อิน-คัม", "รายได้", "n.", "Finance"),
        ("Installment", "อิน-สทอล-เมนท์", "การผ่อนชำระเป็นงวด", "n.", "Finance"),
        ("Interest", "อิน-เทร็สท์", "ดอกเบี้ย", "n.", "Finance"),
        ("Invest", "อิน-เวสท์", "ลงทุน", "v.", "Finance"),
        ("Lend", "เลนด", "ให้กู้ยืม", "v.", "Finance"),
        ("Loan", "โลน", "เงินกู้", "n.", "Finance"),
        ("Loss", "ลอส", "การขาดทุน", "n.", "Finance"),
        ("Ability", "อะ-บิล-ลิ-ที", "ความสามารถ", "n.", "Human Resources"),
        ("Absence", "แอบ-เซินซ์", "การขาดงาน", "n.", "Human Resources"),
        ("Accomplishment", "อะ-คอม-พลิช-เมนท์", "ความสำเร็จในงาน", "n.", "Human Resources"),
        ("Apprentice", "อะ-เพรน-ทิส", "เด็กฝึกงาน", "n.", "Human Resources"),
        ("Aptitude", "แอพ-ทิ-ทูด", "ความถนัด", "n.", "Human Resources"),
        ("Attitude", "แอท-ทิ-ทูด", "ทัศนคติ", "n.", "Human Resources"),
        ("Background", "แบค-กราวน์", "ประวัติการทำงานและการศึกษา", "n.", "Human Resources"),
        ("Candidate", "แคน-ดิ-เดท", "ผู้สมัครรับคัดเลือก", "n.", "Human Resources"),
        ("Career", "คะ-เรีย", "อาชีพการงาน", "n.", "Human Resources"),
        ("Certificate", "เซอ-ทิฟ-ฟิ-เคท", "ใบรับรอง / วุฒิบัตร", "n.", "Human Resources"),
        ("Commend", "คะ-เมนด", "ชมเชย", "v.", "Human Resources"),
        ("Competence", "คอม-พิ-เทินซ์", "สมรรถนะในการทำงาน", "n.", "Human Resources"),
        ("Conduct", "คอน-ดัคท์", "ความประพฤติ", "n.", "Human Resources"),
        ("Conflict", "คอน-ฟลิคท์", "ความขัดแย้ง", "n.", "Human Resources"),
        ("Consultant", "คัน-ซัล-ทันท์", "ที่ปรึกษา", "n.", "Human Resources"),
        ("Credential", "คริ-เดน-เชียล", "หลักฐานรับรองคุณสมบัติ", "n.", "Human Resources"),
        ("Dedication", "เดด-ดิ-เค-ชัน", "ความทุ่มเท", "n.", "Human Resources"),
        ("Degree", "ดิ-กรี", "ปริญญาบัตร", "n.", "Human Resources"),
        ("Delegate", "เดล-ลิ-เกท", "มอบหมายอำนาจหน้าที่", "v.", "Human Resources"),
        ("Department", "ดิ-พาร์ท-เมนท์", "แผนก / ฝ่าย", "n.", "Human Resources"),
        ("Diligent", "ดิล-ลิ-เจินท์", "ขยันหมั่นเพียร", "adj.", "Human Resources"),
        ("Dismiss", "ดิส-มิส", "ไล่ออก / เลิกจ้าง", "v.", "Human Resources"),
        ("Diversity", "ได-เวอ-ซิ-ที", "ความหลากหลายของบุคลากร", "n.", "Human Resources"),
        ("Duty", "ดิว-ที", "หน้าที่ความรับผิดชอบ", "n.", "Human Resources"),
        ("Employ", "เอม-พลอย", "จ้างงาน", "v.", "Human Resources"),
        ("Employee", "เอม-พลอย-อี", "ลูกจ้าง / พนักงาน", "n.", "Human Resources"),
        ("Employer", "เอม-พลอย-เออะ", "นายจ้าง", "n.", "Human Resources"),
        ("Expertise", "เอค-สเพอ-ทีส", "ความเชี่ยวชาญเฉพาะด้าน", "n.", "Human Resources"),
        ("Fire", "ไฟ-เออะ", "ไล่ออก", "v.", "Human Resources"),
        ("Flexible", "เฟลก-ซะ-เบิล", "ยืดหยุ่น (เวลาทำงาน)", "adj.", "Human Resources"),
        ("Full-time", "ฟูล-ไทม์", "เต็มเวลา", "adj.", "Human Resources"),
        ("Harassment", "แฮ-รัส-เมนท์", "การคุกคามในที่ทำงาน", "n.", "Human Resources"),
        ("Hire", "ไฮ-เออะ", "จ้างงาน", "v.", "Human Resources"),
        ("Intern", "อิน-เทิร์น", "นักศึกษาฝึกงาน", "n.", "Human Resources"),
        ("Interview", "อิน-เทอะ-วิว", "การสัมภาษณ์งาน", "n.", "Human Resources"),
        ("Layoff", "เล-ออฟ", "การปลดพนักงานออก", "n.", "Human Resources"),
        ("Leave", "ลีฟ", "การลางาน", "n.", "Human Resources"),
        ("Mentor", "เมน-ทอร์", "พี่เลี้ยงสอนงาน", "n.", "Human Resources"),
        ("Morale", "มะ-ราล", "ขวัญและกำลังใจของพนักงาน", "n.", "Human Resources"),
        ("Motivate", "โม-ทิ-เวท", "สร้างแรงจูงใจ", "v.", "Human Resources"),
        ("Occupation", "ออค-คิว-เพ-ชัน", "อาชีพ", "n.", "Human Resources"),
        ("Overtime", "โอ-เวอะ-ไทม์", "การทำงานล่วงเวลา", "n.", "Human Resources"),
        ("Part-time", "พาร์ท-ไทม์", "นอกเวลา / พาร์ทไทม์", "adj.", "Human Resources"),
        ("Pension", "เพน-ชัน", "เงินบำนาญ", "n.", "Human Resources"),
        ("Permanent", "เพอ-มะ-เนินท์", "ถาวร / ประจำ", "adj.", "Human Resources"),
        ("Personnel", "เพอ-ซะ-เนล", "บุคลากร", "n.", "Human Resources"),
        ("Position", "พะ-ซิช-ชัน", "ตำแหน่งงาน", "n.", "Human Resources"),
        ("Reference", "เรฟ-เฟอ-เรินซ์", "บุคคลอ้างอิง", "n.", "Human Resources"),
        ("Activate", "แอค-ทิ-เวท", "เปิดใช้งาน", "v.", "Technology"),
        ("Algorithm", "แอล-กะ-ริ-ธึม", "ขั้นตอนวิธีทางคอมพิวเตอร์", "n.", "Technology"),
        ("Analyze", "แอน-นะ-ไลซ์", "วิเคราะห์ข้อมูล", "v.", "Technology"),
        ("Application", "แอพ-พลิ-เค-ชัน", "โปรแกรมประยุกต์", "n.", "Technology"),
        ("Artificial", "อาร์-ทิ-ฟิช-เชียล", "เทียม / สังเคราะห์ (เช่น AI)", "adj.", "Technology"),
        ("Attachment", "อะ-แทช-เมนท์", "ไฟล์แนบอีเมล", "n.", "Technology"),
        ("Audio", "ออ-ดิ-โอ", "ระบบเสียง", "n.", "Technology"),
        ("Authenticate", "ออ-เธน-ทิ-เคท", "ยืนยันตัวตน", "v.", "Technology"),
        ("Browse", "เบราซ์", "เรียกดูข้อมูลบนเว็บ", "v.", "Technology"),
        ("Bug", "บัก", "ข้อผิดพลาดของโปรแกรม", "n.", "Technology"),
        ("Cable", "เค-เบิล", "สายเคเบิล", "n.", "Technology"),
        ("Calculate", "แคล-คิว-เลท", "คำนวณ", "v.", "Technology"),
        ("Circuit", "เซอ-คิท", "วงจรไฟฟ้า", "n.", "Technology"),
        ("Cloud", "คลาวด์", "ระบบประมวลผลบนคลาวด์", "n.", "Technology"),
        ("Code", "โค้ด", "รหัสโปรแกรม", "n.", "Technology"),
        ("Component", "คัม-โพ-เนินท์", "ชิ้นส่วนประกอบ", "n.", "Technology"),
        ("Compress", "คัม-เพรส", "บีบอัดไฟล์", "v.", "Technology"),
        ("Configure", "คัน-ฟิก-เกอะ", "ตั้งค่าระบบ", "v.", "Technology"),
        ("Connect", "คะ-เนคท์", "เชื่อมต่อ", "v.", "Technology"),
        ("Crash", "แครช", "ระบบล่ม / เครื่องค้าง", "v.", "Technology"),
        ("Customize", "คัส-ทะ-ไมซ์", "ปรับแต่งตามความต้องการ", "v.", "Technology"),
        ("Cybersecurity", "ไซ-เบอะ-ซิ-เคียว-ริ-ที", "ความปลอดภัยทางไซเบอร์", "n.", "Technology"),
        ("Data", "เด-ทะ", "ข้อมูลดิจิทัล", "n.", "Technology"),
        ("Debug", "ดี-บัก", "แก้ไขข้อผิดพลาดของโค้ด", "v.", "Technology"),
        ("Default", "ดิ-ฟอลท์", "ค่าเริ่มต้นของระบบ", "n.", "Technology"),
        ("Delete", "ดิ-ลีท", "ลบข้อมูล", "v.", "Technology"),
        ("Device", "ดิ-ไวซ์", "อุปกรณ์อิเล็กทรอนิกส์", "n.", "Technology"),
        ("Digital", "ดิจ-จิ-ทัล", "ระบบดิจิทัล", "adj.", "Technology"),
        ("Disconnect", "ดิส-คะ-เนคท์", "ตัดการเชื่อมต่อ", "v.", "Technology"),
        ("Download", "ดาวน์-โหลด", "ดาวน์โหลดข้อมูล", "v.", "Technology"),
        ("Durable", "ดิว-ระ-เบิล", "ทนทาน", "adj.", "Technology"),
        ("Efficient", "อิ-ฟิช-เชินท์", "มีประสิทธิภาพสูง", "adj.", "Technology"),
        ("Electronic", "อิ-เลค-ทรอน-นิค", "อิเล็กทรอนิกส์", "adj.", "Technology"),
        ("Engineer", "เอน-จิ-เนีย", "วิศวกร", "n.", "Technology"),
        ("Equipment", "อิ-ควิพ-เมนท์", "อุปกรณ์เครื่องมือ", "n.", "Technology"),
        ("Error", "เออ-เรอะ", "ข้อผิดพลาด", "n.", "Technology"),
        ("Filter", "ฟิล-เทอะ", "ตัวกรองข้อมูล", "n.", "Technology"),
        ("Firewall", "ไฟ-เออะ-วอล", "ระบบป้องกันเครือข่าย", "n.", "Technology"),
        ("Format", "ฟอร์-แมท", "รูปแบบไฟล์ / จัดรูปแบบ", "n.", "Technology"),
        ("Function", "ฟังค-ชัน", "ฟังก์ชันการทำงาน", "n.", "Technology"),
        ("Gadget", "แกด-เจท", "อุปกรณ์เทคโนโลยีขนาดเล็ก", "n.", "Technology"),
        ("Hardware", "ฮาร์ด-แวร์", "อุปกรณ์คอมพิวเตอร์", "n.", "Technology"),
        ("Install", "อิน-สทอล", "ติดตั้งโปรแกรม", "v.", "Technology"),
        ("Integrate", "อิน-ทิ-เกรท", "ผสานรวมระบบ", "v.", "Technology"),
        ("Internet", "อิน-เทอะ-เนท", "เครือข่ายอินเทอร์เน็ต", "n.", "Technology"),
        ("Keyboard", "คี-บอร์ด", "แป้นพิมพ์", "n.", "Technology"),
        ("Laptop", "แลพ-ทอพ", "คอมพิวเตอร์พกพา", "n.", "Technology"),
        ("Manual", "แมน-นิว-อัล", "คู่มือการใช้งาน", "n.", "Technology"),
        ("Address", "อะ-เดรส", "จัดการแก้ไขปัญหา", "v.", "Customer Service"),
        ("Advice", "แอด-ไวซ์", "คำแนะนำ", "n.", "Customer Service"),
        ("Advise", "แอด-ไวซ์", "ให้คำแนะนำ", "v.", "Customer Service"),
        ("Agent", "เอ-เจินท์", "เจ้าหน้าที่บริการ", "n.", "Customer Service"),
        ("Agreeable", "อะ-กรี-อะ-เบิล", "เป็นที่น่าพอใจ", "adj.", "Customer Service"),
        ("Appreciation", "อะ-พรี-ชิ-เอ-ชัน", "ความซาบซึ้งขอบคุณ", "n.", "Customer Service"),
        ("Assist", "อะ-ซิสท์", "ช่วยเหลือ", "v.", "Customer Service"),
        ("Attentive", "อะ-เทน-ทิฟ", "เอาใจใส่ลูกค้า", "adj.", "Customer Service"),
        ("Call center", "คอล-เซน-เทอะ", "ศูนย์บริการข้อมูลทางโทรศัพท์", "n.", "Customer Service"),
        ("Caring", "แค-ริง", "ใส่ใจดูแล", "adj.", "Customer Service"),
        ("Claim", "เคลม", "การเรียกร้องค่าสินไหม / เคลมสินค้า", "n.", "Customer Service"),
        ("Client", "ไคล-อันท์", "ลูกค้า", "n.", "Customer Service"),
        ("Comment", "คอม-เมนท์", "ความคิดเห็น", "n.", "Customer Service"),
        ("Compensate", "คอม-เพน-เซท", "ชดเชยค่าเสียหาย", "v.", "Customer Service"),
        ("Complain", "คัม-เพลน", "ร้องเรียน", "v.", "Customer Service"),
        ("Concern", "คัน-เซิร์น", "ความกังวล / ข้อห่วงใย", "n.", "Customer Service"),
        ("Considerate", "คัน-ซิด-เดอ-เรท", "เห็นอกเห็นใจผู้อื่น", "adj.", "Customer Service"),
        ("Contact", "คอน-แทคท์", "ติดต่อ", "v.", "Customer Service"),
        ("Convenient", "คัน-วี-เนียนท์", "สะดวกสบาย", "adj.", "Customer Service"),
        ("Cooperate", "โค-ออพ-พะ-เรท", "ให้ความร่วมมือ", "v.", "Customer Service"),
        ("Cordial", "คอร์-เดียล", "อบอุ่นและเป็นมิตร", "adj.", "Customer Service"),
        ("Customer", "คัส-ทะ-เมอะ", "ลูกค้า", "n.", "Customer Service"),
        ("Damage", "แดม-มิจ", "ความเสียหาย", "n.", "Customer Service"),
        ("Delay", "ดิ-เลย์", "ความล่าช้า", "n.", "Customer Service"),
        ("Deliver", "ดิ-ลิฟ-เวอะ", "จัดส่งสินค้า", "v.", "Customer Service"),
        ("Delivery", "ดิ-ลิฟ-เวอ-รี", "การจัดส่ง", "n.", "Customer Service"),
        ("Dissatisfied", "ดิส-แซท-ทิส-ไฟด์", "ไม่พึงพอใจ", "adj.", "Customer Service"),
        ("Enquire", "อิน-ไคว-เออะ", "สอบถาม", "v.", "Customer Service"),
        ("Ensure", "เอน-ชัวร์", "รับประกัน / ทำให้แน่ใจ", "v.", "Customer Service"),
        ("Exceed", "อิก-ซีด", "เกินความคาดหมาย", "v.", "Customer Service"),
        ("Expectation", "เอค-สเพค-เท-ชัน", "ความคาดหวัง", "n.", "Customer Service"),
        ("Explain", "อิก-สเพลน", "อธิบาย", "v.", "Customer Service"),
        ("Faulty", "ฟอล-ที", "ที่มีข้อบกพร่อง", "adj.", "Customer Service"),
        ("Follow-up", "ฟอล-โล-อัพ", "การติดตามผล", "n.", "Customer Service"),
        ("Friendly", "เฟรนด์-ลี", "เป็นมิตร", "adj.", "Customer Service"),
        ("Guarantee", "แก-รัน-ที", "รับประกัน", "v.", "Customer Service"),
        ("Guide", "ไกด์", "แนะนำแนวทาง", "v.", "Customer Service"),
        ("Handle", "แฮน-เดิล", "จัดการรับมือ", "v.", "Customer Service"),
        ("Helpful", "เฮลพ์-ฟูล", "ที่เป็นประโยชน์ / เต็มใจช่วย", "adj.", "Customer Service"),
        ("Hospitality", "ฮอส-พิ-แทล-ลิ-ที", "การต้อนรับขับสู้", "n.", "Customer Service"),
        ("Hotline", "ฮอท-ไลน์", "สายด่วนบริการลูกค้า", "n.", "Customer Service"),
        ("Immediate", "อิม-มี-เดียท", "ทันทีทันใด", "adj.", "Customer Service"),
        ("Inconvenience", "อิน-คัน-วี-เนียนซ์", "ความไม่สะดวก", "n.", "Customer Service"),
        ("Inform", "อิน-ฟอร์ม", "แจ้งให้ทราบ", "v.", "Customer Service"),
        ("Issue", "อิช-ชู", "ปัญหา / ประเด็น", "n.", "Customer Service"),
        ("Loyal", "ลอย-อัล", "ซื่อสัตย์ / ภักดี", "adj.", "Customer Service"),
        ("Polite", "พะ-ไลท์", "สุภาพ", "adj.", "Customer Service")
    ]

    vocab_records = []
    for cat, items in categories_data.items():
        for w, ph, m_th, pos, ex_en, ex_th in items:
            vocab_records.append((w, ph, m_th, pos, cat, ex_en, ex_th))

    for w, ph, m_th, pos, cat, ex_en, ex_th in derivatives_templates:
        vocab_records.append((w, ph, m_th, pos, cat, ex_en, ex_th))

    for w, ph, m_th, pos, cat in extra_toeic_words:
        ex_en = f"The term '{w.lower()}' is frequently used in {cat.lower()} contexts during TOEIC exams."
        ex_th = f"คำว่า '{w}' ({m_th}) มักพบได้บ่อยในบริบทด้าน{cat}ในการสอบ TOEIC"
        vocab_records.append((w, ph, m_th, pos, cat, ex_en, ex_th))

    cursor.executemany(
        "INSERT INTO vocabulary (word, phonetic, meaning_th, pos, category, example_en, example_th) VALUES (?, ?, ?, ?, ?, ?, ?)",
        vocab_records
    )

    for vid in range(1, 36):
        fav = 1 if vid <= 8 else 0
        cursor.execute(
            "INSERT INTO user_vocab (user_id, vocab_id, is_favorite, is_learned) VALUES (?, ?, ?, ?)",
            (demo_user_id, vid, fav, 1)
        )

    questions_data = [
        ("Listening", 1, "Easy",
         "Look at the scene description. A) The woman is typing on a laptop. B) The woman is watering the plants. C) The woman is erasing the whiteboard. D) The woman is carrying a cardboard box.",
         "[Image Description: A female office worker sitting at a wooden desk, typing on a silver laptop computer next to a coffee mug.]",
         "Listen to the four statements and choose the one that best describes the picture.",
         "(A) Statement A", "(B) Statement B", "(C) Statement C", "(D) Statement D", "A",
         "ข้อ (A) ถูกต้อง เพราะบรรยายว่า 'ผู้หญิงกำลังพิมพ์งานบนแล็ปท็อป' (typing on a laptop) ซึ่งตรงกับภาพ ส่วนข้ออื่นไม่ตรงกับเหตุการณ์ในภาพ"),
        ("Listening", 1, "Medium",
         "Look at the scene description. A) Passengers are boarding an airplane. B) Vehicles are parked along the street. C) Workers are repairing the roof. D) Customers are dining outdoors.",
         "[Image Description: Several cars and delivery vans parked in a row beside a city sidewalk in front of brick buildings.]",
         "Listen to the four statements and choose the one that best describes the picture.",
         "(A) Statement A", "(B) Statement B", "(C) Statement C", "(D) Statement D", "B",
         "ข้อ (B) ถูกต้อง 'Vehicles are parked along the street' แปลว่า ยานพาหนะจอดเรียงรายอยู่ริมถนน"),
        ("Listening", 1, "Hard",
         "Look at the scene description. A) Merchandise is being loaded onto a truck. B) A presenter is addressing an audience. C) Some chairs have been stacked in the corner. D) The conference table is covered with blueprints.",
         "[Image Description: An empty meeting room where several plastic folding chairs are piled on top of one another in the corner of the room.]",
         "Listen to the four statements and choose the one that best describes the picture.",
         "(A) Statement A", "(B) Statement B", "(C) Statement C", "(D) Statement D", "C",
         "ข้อ (C) ถูกต้อง 'Some chairs have been stacked in the corner' (เก้าอี้บางส่วนถูกวางซ้อนกันอยู่ที่มุมห้อง) ระวังโครงสร้าง Passive Voice 'have been stacked'"),
        ("Listening", 2, "Easy",
         "Where will the annual marketing conference be held this year? A) Next Tuesday morning. B) At the Grand Riverside Hotel. C) Yes, I already registered.",
         None,
         "Listen to the question and choose the best response.",
         "(A) Response A", "(B) Response B", "(C) Response C", "(D) (No Option D in Part 2)", "B",
         "คำถามขึ้นต้นด้วย 'Where' (ที่ไหน) คำตอบที่เหมาะสมที่สุดคือสถานที่ นั่นคือ (B) 'At the Grand Riverside Hotel' (ที่โรงแรมแกรนด์ริเวอร์ไซด์)"),
        ("Listening", 2, "Medium",
         "Who is responsible for updating the client database? A) Marcus from the IT department. B) Every Friday afternoon. C) It was very informative.",
         None,
         "Listen to the question and choose the best response.",
         "(A) Response A", "(B) Response B", "(C) Response C", "(D) (No Option D in Part 2)", "A",
         "คำถามถามว่า 'Who' (ใครรับผิดชอบ) คำตอบจึงต้องระบุชื่อบุคคลหรือตำแหน่ง คือ (A) 'Marcus from the IT department'"),
        ("Listening", 2, "Hard",
         "Haven't you reviewed the quarterly budget proposal yet? A) The view from the balcony is great. B) I was out of the office all yesterday. C) About fifty thousand dollars.",
         None,
         "Listen to the question and choose the best response.",
         "(A) Response A", "(B) Response B", "(C) Response C", "(D) (No Option D in Part 2)", "B",
         "คำถามเชิงปฏิเสธ 'คุณยังไม่ได้ตรวจข้อเสนองบประมาณใช่ไหม?' ข้อ (B) ตอบแบบอ้อมๆ ตามสไตล์ TOEIC ว่า 'เมื่อวานฉันไม่อยู่ที่ออฟฟิศทั้งวันเลย' (สื่อว่ายังไม่ได้ตรวจ)"),
        ("Listening", 3, "Easy",
         "Woman: Excuse me, is the express train to Central Station still on schedule? Man: Actually, there is a fifteen-minute delay due to track maintenance on the north line. Woman: Oh, I see. I have a client meeting at two o'clock, so I'd better take a taxi instead.",
         None,
         "Why does the woman decide to take a taxi?",
         "Her train has been delayed.", "She missed the last bus.", "Her office is near the station.", "She prefers traveling by car.", "A",
         "ผู้ชายบอกว่า 'there is a fifteen-minute delay' (รถไฟล่าช้า 15 นาที) ผู้หญิงกลัวไปประชุมกับลูกค้าไม่ทันจึงตัดสินใจนั่งแท็กซี่แทน ตอบข้อ A"),
        ("Listening", 3, "Medium",
         "Man: Hi Sarah, did the printer cartridges we ordered last week arrive yet? Woman: Yes, the delivery driver dropped them off at reception an hour ago. I'll bring them up to the fourth floor right after lunch. Man: Great, thanks! We're almost out of black ink.",
         None,
         "Where were the printer cartridges left?",
         "On the fourth floor", "At the reception desk", "In the supply closet", "At the post office", "B",
         "ผู้หญิงบอกว่า 'dropped them off at reception an hour ago' (พนักงานส่งของวางไว้ที่แผนกต้อนรับเมื่อชั่วโมงที่แล้ว) ตอบข้อ B"),
        ("Listening", 3, "Hard",
         "Woman: We need to finalize the venue for the product launch by Friday. Have you heard back from the city convention center? Man: Unfortunately, they are fully booked for October. However, the waterfront pavilion offered us a twenty percent discount if we book before tomorrow. Woman: Let's go with the pavilion then. Send me the contract so I can review it.",
         None,
         "What does the woman ask the man to do?",
         "Call the convention center again", "Postpone the launch until November", "Forward a contract to her", "Pay the deposit immediately", "C",
         "ตอนท้ายผู้หญิงพูดว่า 'Send me the contract so I can review it' (ส่งสัญญามาให้ฉันตรวจสอบ) ซึ่งตรงกับ 'Forward a contract to her' ตอบข้อ C"),
        ("Listening", 4, "Easy",
         "Attention all passengers on Flight 402 to Singapore. We are now ready to begin boarding. Passengers seated in rows 20 through 35, as well as families traveling with small children, may board first through Gate B4. Please have your boarding passes and passports ready.",
         None,
         "Who is invited to board first?",
         "Business class passengers only", "Passengers in rows 20 to 35", "Crew members", "Passengers with connecting flights", "B",
         "ประกาศระบุชัดเจนว่า 'Passengers seated in rows 20 through 35... may board first' ตอบข้อ B"),
        ("Listening", 4, "Medium",
         "Welcome to the annual Tech Innovations Expo. Before the keynote speech begins in the main auditorium, please note that photography and video recording are strictly prohibited during the presentation. Complimentary refreshments are available in the lobby outside.",
         None,
         "What are attendees asked NOT to do?",
         "Bring food into the lobby", "Leave the auditorium early", "Take photos or record videos", "Use their mobile phones for calls", "C",
         "ผู้พูดแจ้งว่า 'photography and video recording are strictly prohibited' (ห้ามถ่ายภาพและบันทึกวิดีโอโดยเด็ดขาด) ตอบข้อ C"),
        ("Listening", 4, "Hard",
         "Hi, this is David calling from Apex Auto Repair. I'm calling to let you know that we've finished inspecting your sedan. The brake pads need to be replaced, which will cost around two hundred dollars including labor. Please call us back at 555-0192 to authorize the repair before we proceed.",
         None,
         "Why is David calling?",
         "To confirm a car rental reservation", "To request approval for a repair cost", "To advertise a seasonal discount", "To reschedule an inspection", "B",
         "David โทรมาแจ้งค่าเปลี่ยนผ้าเบรกและขอให้โทรกลับเพื่อ 'authorize the repair' (อนุมัติการซ่อม) ตรงกับข้อ B 'To request approval for a repair cost'"),
        ("Reading", 5, "Easy", None, None,
         "Ms. Tanaka will _______ the regional sales meeting next Monday morning.",
         "attend", "attendance", "attendant", "attended", "A",
         "หลัง Modal Verb 'will' ต้องตามด้วยกริยาช่องที่ 1 รูปปกติ (V.infinitive) เสมอ ดังนั้น 'attend' (เข้าร่วม) จึงถูกต้อง"),
        ("Reading", 5, "Easy", None, None,
         "All employees must submit _______ expense reports before the end of the month.",
         "they", "them", "their", "theirs", "C",
         "หน้าคำนาม 'expense reports' (รายงานค่าใช้จ่าย) ต้องใช้คำคุณศัพท์แสดงความเป็นเจ้าของ (Possessive Adjective) คือ 'their'"),
        ("Reading", 5, "Medium", None, None,
         "The new accounting software is significantly _______ than the previous version.",
         "efficient", "more efficient", "most efficient", "efficiency", "B",
         "สังเกตคำว่า 'than' ซึ่งเป็นตัวบอกขั้นกว่า (Comparative) คำว่า efficient มี 3 พยางค์ จึงใช้ 'more efficient'"),
        ("Reading", 5, "Medium", None, None,
         "_______ the heavy rain, the outdoor company picnic proceeded as scheduled.",
         "Although", "Despite", "Because", "Unless", "B",
         "หลังช่องว่างเป็นกลุ่มคำนาม 'the heavy rain' (ไม่ใช่ประโยค) และความหมายขัดแย้งกัน จึงต้องใช้ Preposition 'Despite' (ทั้งๆ ที่)"),
        ("Reading", 5, "Medium", None, None,
         "The marketing director praised the team for completing the project _______.",
         "success", "succeed", "successful", "successfully", "D",
         "ต้องการคำวิเศษณ์ (Adverb) มาขยายกริยา 'completing' (ทำสำเร็จอย่างราบรื่น) คำที่ลงท้ายด้วย -ly คือ 'successfully'"),
        ("Reading", 5, "Hard", None, None,
         "Had the supplier delivered the materials on time, production _______ delayed.",
         "will not be", "would not be", "would not have been", "had not been", "C",
         "นี่คือ If-Clause แบบที่ 3 (เหตุการณ์สมมติในอดีต) ที่ละ If และเอา Had ขึ้นหน้า (Had + S + V3, S + would have + V3) ดังนั้นตอบ 'would not have been'"),
        ("Reading", 5, "Hard", None, None,
         "Every applicant who _______ submitted a complete portfolio will be contacted for an interview.",
         "has", "have", "having", "are", "A",
         "ประธานหลักคือ 'Every applicant' (เอกพจน์) และมี Relative Pronoun 'who' ขยาย กริยาจึงต้องผันเป็นเอกพจน์ในรูป Present Perfect คือ 'has'"),
        ("Reading", 5, "Hard", None, None,
         "The board of directors unanimously approved the _______ to expand operations into Europe.",
         "propose", "proposal", "proposed", "proposing", "B",
         "หลังคำนำหน้านาม 'the' และหน้าคำบุพบท 'to' ต้องเป็นคำนาม (Noun) ซึ่งคำว่า 'proposal' (ข้อเสนอ) เป็นคำนามที่ถูกต้อง"),
        ("Reading", 6, "Medium", None,
         "MEMORANDUM\nTo: All Staff\nFrom: Facilities Management\nDate: November 12\n\nPlease be advised that the main elevator will undergo routine maintenance this Saturday from 8:00 A.M. to 4:00 P.M. During this time, the elevator will be completely out of service. _______ , employees working on the weekend are asked to use the west stairwell.",
         "Choose the best word or phrase to fill in the blank.",
         "Consequently", "However", "In addition", "For example", "A",
         "ประโยคก่อนหน้าบอกเหตุผลว่าลิฟต์ปิดซ่อมบำรุง ประโยคหลังบอกผลลัพธ์ว่าพนักงานจึงต้องใช้บันไดหนีไฟฝั่งตะวันตก คำเชื่อมบอกเหตุและผลคือ 'Consequently' (ดังนั้น)"),
        ("Reading", 6, "Hard", None,
         "Dear Valued Customer,\nThank you for purchasing the AeroClean Air Purifier. To ensure optimal performance, we recommend _______ the HEPA filter every six months. Replacement filters can be ordered directly through our official website at a discounted rate for registered owners.",
         "Choose the best word or phrase to fill in the blank.",
         "replace", "to replace", "replacing", "replaced", "C",
         "กริยา 'recommend' เมื่อไม่มีกรรมบุคคลมารองรับ จะต้องตามด้วย Gerund (V.ing) เสมอ ดังนั้น 'replacing' จึงถูกต้อง"),
        ("Reading", 7, "Easy", None,
         "NOTICE: GreenLeaf Café Renovation\nGreenLeaf Café will be closed from March 10 to March 18 for kitchen upgrades and interior painting. We will reopen on March 19 at 7:00 A.M. with an expanded breakfast menu! During the closure, customers can still enjoy our coffee and pastries at our sister location on Oak Avenue, just two blocks away.",
         "What is stated about GreenLeaf Café?",
         "It is permanently closing on March 10.", "It will offer new breakfast items when it reopens.", "It is moving permanently to Oak Avenue.", "It will be closed for an entire month.", "B",
         "ในประกาศระบุว่า 'We will reopen on March 19... with an expanded breakfast menu!' (จะเปิดอีกครั้งพร้อมเมนูอาหารเช้าที่เพิ่มขึ้น) ตรงกับข้อ B"),
        ("Reading", 7, "Medium", None,
         "From: hr@horizonlogistics.com\nTo: k.patel@horizonlogistics.com\nSubject: Orientation Schedule\n\nDear Kiran,\nWelcome to Horizon Logistics! Your first day will be Monday, June 3. Please arrive at the main lobby by 8:45 A.M. and ask for Elena Gomez at the security desk. She will issue your employee ID badge and escort you to the training room. Note that lunch will be provided by the company on your first day.",
         "What is Kiran instructed to do upon arrival?",
         "Go directly to the training room", "Contact Elena Gomez at the security desk", "Bring a packed lunch", "Submit a passport photo", "B",
         "อีเมลระบุว่า 'ask for Elena Gomez at the security desk' (ติดต่อ Elena Gomez ที่โต๊ะรักษาความปลอดภัย) ตรงกับข้อ B"),
        ("Reading", 7, "Hard", None,
         "Article: SolarTech Expands Manufacturing\nSolarTech Industries announced yesterday that it will invest $40 million to build a new solar panel assembly plant in Chiang Mai. Construction is scheduled to begin in the second quarter and will create approximately 350 local engineering and technical jobs. CEO Linda Vance stated that the new facility will double the company's current export capacity to meet rising demand across Asia.",
         "According to the article, what is the main benefit of the new facility?",
         "It will lower domestic electricity taxes.", "It will double SolarTech's export capacity.", "It will replace the company's headquarters.", "It will reduce the cost of raw silicon.", "B",
         "ย่อหน้าสุดท้ายระบุว่า 'the new facility will double the company's current export capacity' (โรงงานใหม่จะเพิ่มกำลังการส่งออกเป็นสองเท่า) ตรงกับข้อ B")
    ]

    cursor.executemany(
        """INSERT INTO questions 
        (section, part, difficulty, audio_script, passage, question_text, option_a, option_b, option_c, option_d, correct_option, explanation_th) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        questions_data
    )

    db.commit()

# ==============================================================================
# GRAMMAR SUMMARY DATA (10 ESSENTIAL TOEIC TOPICS IN THAI)
# ==============================================================================

GRAMMAR_TOPICS = [
    {
        "id": 1,
        "title": "1. Parts of Speech (ชนิดของคำ)",
        "summary": "หัวใจสำคัญที่สุดของ TOEIC Part 5! ข้อสอบมักวัดว่าช่องว่างที่หายไปควรเติม Noun (คำนาม), Verb (คำกริยา), Adjective (คำคุณศัพท์) หรือ Adverb (คำวิเศษณ์) โดยดูจากคำลงท้าย (Suffix) และตำแหน่งในประโยค",
        "rules": [
            "Noun (คำนาม): มักลงท้ายด้วย -tion, -ment, -ness, -ity, -er/-or ตำแหน่ง: หลัง a/an/the, หลัง Adjective, หลัง Preposition",
            "Verb (คำกริยา): มักลงท้ายด้วย -ize, -ate, -en, -ify ตำแหน่ง: หลังประธาน (Subject) หรือหลังกริยาช่วย (will, can, should)",
            "Adjective (คำคุณศัพท์): มักลงท้ายด้วย -ful, -less, -ous, -able, -ive, -al ตำแหน่ง: หน้าคำนาม หรือหลัง Verb to be",
            "Adverb (คำวิเศษณ์): มักลงท้ายด้วย -ly ตำแหน่ง: ขยาย Verb, ขยาย Adjective, หรือวางหน้าประโยค"
        ],
        "examples": [
            {"en": "The company achieved significant financial growth.", "th": "บริษัทบรรลุการเติบโตทางการเงินอย่างมีนัยสำคัญ (Adj. ขยาย Noun 'growth')"},
            {"en": "She manages the department very efficiently.", "th": "เธอบริหารจัดการแผนกได้อย่างมีประสิทธิภาพมาก (Adv. ขยาย Verb 'manages')"}
        ],
        "trap": "ข้อควรระวัง: คำที่ลงท้ายด้วย -ly บางคำเป็น Adjective ไม่ใช่ Adverb! เช่น friendly (เป็นมิตร), costly (ราคาแพง), timely (ทันเวลา), lonely (เหงา)",
        "quiz": {
            "q": "The new software update will _______ improve system security.",
            "options": ["significant", "significantly", "significance", "signify"],
            "answer": 1,
            "exp": "ช่องว่างอยู่หน้าคำกริยา 'improve' จึงต้องใช้ Adverb มาขยาย คือ 'significantly'"
        }
    },
    {
        "id": 2,
        "title": "2. Tenses (กาลเวลาทั้ง 12 และตัวออกสอบบ่อย)",
        "summary": "การเลือกใช้ Tense ใน TOEIC ให้สังเกต 'คำบอกเวลา (Time Markers)' ในประโยคเป็นหลัก เช่น yesterday, since, by next year, currently",
        "rules": [
            "Present Simple (V.1): ใช้กับความจริงทั่วไป ตารางเวลา (ตารางรถไฟ/เที่ยวบิน) คำบอกเวลา: always, usually, every day",
            "Past Simple (V.2): เหตุการณ์ที่จบไปแล้วในอดีต คำบอกเวลา: yesterday, last week, in 2022, ago",
            "Present Perfect (has/have + V.3): เหตุการณ์ที่ทำต่อเนื่องจากอดีตถึงปัจจุบัน คำบอกเวลา: since, for, already, yet, recently",
            "Future Perfect (will have + V.3): เหตุการณ์ที่จะเสร็จสมบูรณ์ก่อนเวลาหนึ่งในอนาคต คำบอกเวลา: by + เวลาในอนาคต (เช่น by next Friday)"
        ],
        "examples": [
            {"en": "Our company has expanded into five countries since 2020.", "th": "บริษัทของเราขยายสาขาไปยัง 5 ประเทศตั้งแต่ปี 2020 (ใช้ Present Perfect เพราะมี since)"},
            {"en": "By next month, the construction team will have completed the bridge.", "th": "ภายในเดือนหน้า ทีมก่อสร้างจะสร้างสะพานเสร็จสมบูรณ์ (ใช้ Future Perfect เพราะมี By + อนาคต)"}
        ],
        "trap": "ข้อควรระวัง: ในประโยค If-Clause หรือ Time Clause (ขึ้นต้นด้วย when, before, after, until, as soon as) ห้ามใช้ will ในประโยคย่อย ให้ใช้ Present Simple แทนอนาคต!",
        "quiz": {
            "q": "Mr. Lee _______ as the regional manager for over ten years.",
            "options": ["works", "worked", "has worked", "will work"],
            "answer": 2,
            "exp": "มีคำว่า 'for over ten years' บอกระยะเวลาต่อเนื่องจากอดีตจนถึงปัจจุบัน ต้องใช้ Present Perfect (has worked)"
        }
    },
    {
        "id": 3,
        "title": "3. Subject-Verb Agreement (ประธานและกริยาที่สอดคล้องกัน)",
        "summary": "ประธานเอกพจน์ต้องใช้กริยาเอกพจน์ (เติม s/es, is, was, has) และประธานพหูพจน์ต้องใช้กริยาพหูพจน์ (ไม่เติม s, are, were, have)",
        "rules": [
            "Each / Every + นามเอกพจน์ -> ใช้กริยาเอกพจน์เสมอ",
            "A number of + นามพหูพจน์ (แปลว่า มากมาย) -> กริยาพหูพจน์ | The number of + นามพหูพจน์ (แปลว่า จำนวนของ...) -> กริยาเอกพจน์",
            "Either A or B / Neither A nor B -> ผันกริยาตามประธานตัวหลัง (B)",
            "ส่วนขยายที่คั่นกลาง (เช่น along with, together with, including, in addition to) -> ไม่นับรวม ให้ยึดประธานตัวหน้าสุดเป็นหลัก"
        ],
        "examples": [
            {"en": "The number of online applicants has increased dramatically.", "th": "จำนวนของผู้สมัครออนไลน์เพิ่มขึ้นอย่างมาก (ประธานคือ The number -> เอกพจน์ ใช้ has)"},
            {"en": "The CEO, along with several board members, is attending the summit.", "th": "ซีอีโอพร้อมด้วยกรรมการบริหารหลายคนกำลังเข้าร่วมประชุม (ยึดประธานตัวหน้า The CEO -> เอกพจน์ ใช้ is)"}
        ],
        "trap": "ข้อควรระวัง: คำนามที่ลงท้ายด้วย -s บางคำเป็นเอกพจน์เสมอ เช่น news (ข่าว), economics (เศรษฐศาสตร์), logistics (โลจิสติกส์), headquarters (สำนักงานใหญ่)",
        "quiz": {
            "q": "Every employee in the marketing department _______ required to attend the workshop.",
            "options": ["are", "is", "were", "have"],
            "answer": 1,
            "exp": "ประธานขึ้นต้นด้วย 'Every employee' ถือเป็นเอกพจน์เสมอ กริยาจึงต้องเป็นเอกพจน์คือ 'is'"
        }
    },
    {
        "id": 4,
        "title": "4. Prepositions (คำบุพบท)",
        "summary": "คำบุพบทใช้บอกเวลา สถานที่ ทิศทาง และมักมาคู่กับคำศัพท์เฉพาะ (Collocations) โดยหลัง Preposition ต้องตามด้วย Noun หรือ V.ing (Gerund) เสมอ",
        "rules": [
            "in + เดือน / ปี / ฤดู / เมือง / ประเทศ (เช่น in October, in Bangkok)",
            "on + วันในสัปดาห์ / วันที่ / วันหยุดเฉพาะ (เช่น on Monday, on May 15)",
            "at + เวลาตามนาฬิกา / จุดสถานที่เฉพาะ (เช่น at 9:00 A.M., at the airport)",
            "บุพบทออกสอบบ่อย: within (ภายในระยะเวลา), throughout (ตลอดทั่วทั้ง), regarding/concerning (เกี่ยวกับ), prior to (ก่อน)"
        ],
        "examples": [
            {"en": "Please submit the completed form prior to the deadline.", "th": "กรุณาส่งแบบฟอร์มที่กรอกครบถ้วนก่อนกำหนดส่ง (prior to = before)"},
            {"en": "We will notify you within five business days.", "th": "เราจะแจ้งให้คุณทราบภายใน 5 วันทำการ"}
        ],
        "trap": "ข้อควรระวัง: อย่าสับสนระหว่าง during (ตามด้วยคำนาม เช่น during the meeting) กับ while (ตามด้วยประโยคหรือ V.ing เช่น while we were meeting)",
        "quiz": {
            "q": "The annual technology conference will take place _______ November 14.",
            "options": ["in", "at", "on", "to"],
            "answer": 2,
            "exp": "ระบุวันที่ชัดเจน (November 14) ต้องใช้คำบุพบท 'on'"
        }
    },
    {
        "id": 5,
        "title": "5. Conjunctions (คำสันธานเชื่อมประโยค)",
        "summary": "ข้อสอบ TOEIC มักออกวัดความแตกต่างระหว่าง Conjunction (ตามด้วยประโยค S+V) กับ Preposition (ตามด้วยคำนาม Noun Phrase) ที่มีความหมายเหมือนกัน",
        "rules": [
            "ขัดแย้ง: Although / Even though / Whereas (+ ประโยค) VS Despite / In spite of (+ คำนาม/V.ing)",
            "เหตุผล: Because / Since / As (+ ประโยค) VS Because of / Due to / Owing to (+ คำนาม/V.ing)",
            "เงื่อนไข: Unless (เว้นแต่ว่า = If...not), Provided that / As long as (ตราบใดที่ / โดยมีเงื่อนไขว่า)",
            "คำเชื่อมคู่ (Correlative): Both A and B, Either A or B, Neither A nor B, Not only A but also B"
        ],
        "examples": [
            {"en": "Although the price was high, customers loved the quality.", "th": "แม้ว่าราคาจะสูง แต่ลูกค้าก็ชื่นชอบในคุณภาพ (Although + ประโยค)"},
            {"en": "The flight was canceled due to severe weather conditions.", "th": "เที่ยวบินถูกยกเลิกเนื่องจากสภาพอากาศเลวร้าย (due to + คำนาม)"}
        ],
        "trap": "ข้อควรระวัง: คำว่า 'However' (อย่างไรก็ตาม) และ 'Therefore' (ดังนั้น) เป็น Conjunctive Adverb มักวางหน้าประโยคใหม่และมีเครื่องหมายจุลภาค (,) คั่นเสมอ",
        "quiz": {
            "q": "_______ the economic downturn, our firm managed to increase its market share.",
            "options": ["Although", "Despite", "Because", "Unless"],
            "answer": 1,
            "exp": "หลังช่องว่างเป็นกลุ่มคำนาม 'the economic downturn' (ไม่มีกริยา) และมีความหมายขัดแย้ง จึงต้องใช้ Preposition 'Despite'"
        }
    },
    {
        "id": 6,
        "title": "6. Articles (คำนำหน้านาม a, an, the)",
        "summary": "การใช้ a, an, the อย่างถูกต้องช่วยตัดช้อยส์ใน Part 5 ได้อย่างรวดเร็ว โดยเฉพาะการแยกแยะคำนามนับได้และนับไม่ได้",
        "rules": [
            "a / an: ใช้นำหน้าคำนามนับได้เอกพจน์ที่ไม่ชี้เฉพาะ (an ใช้หน้าเสียงสระ ออ เช่น an hour, an MBA, an umbrella)",
            "the: ใช้นำหน้าคำนามที่ชี้เฉพาะเจาะจง สิ่งที่มีหนึ่งเดียว ขั้นสูงสุด (the best) และลำดับที่ (the first)",
            "Zero Article (ไม่เติม Article): หน้าคำนามพหูพจน์ทั่วไป หน้าชื่อประเทศ/เมืองส่วนใหญ่ หน้าชื่อวิชา/กีฬา"
        ],
        "examples": [
            {"en": "It is an honor to welcome our keynote speaker today.", "th": "นับเป็นเกียรติอย่างยิ่งที่ได้ต้อนรับวิทยากรหลักของเราในวันนี้ (honor ออกเสียง ออ-เนอะ ใช้ an)"},
            {"en": "Please review the attached document carefully.", "th": "กรุณาตรวจสอบเอกสารที่แนบมาอย่างละเอียด (ชี้เฉพาะเอกสารฉบับที่แนบ ใช้ the)"}
        ],
        "trap": "ข้อควรระวัง: คำว่า 'equipment' (อุปกรณ์), 'information' (ข้อมูล), 'advice' (คำแนะนำ), 'luggage' (สัมภาระ) เป็นคำนามนับไม่ได้ ห้ามเติม a/an และห้ามเติม -s เด็ดขาด!",
        "quiz": {
            "q": "Ms. Chen is _______ experienced consultant who specializes in corporate finance.",
            "options": ["a", "an", "the", "no article"],
            "answer": 1,
            "exp": "คำว่า 'experienced' ขึ้นต้นด้วยเสียงสระ (อิค-สเพีย-เรียนซ์) และขยายคำนามนับได้เอกพจน์ 'consultant' จึงใช้ 'an'"
        }
    },
    {
        "id": 7,
        "title": "7. Gerunds and Infinitives (V.ing และ to + V.1)",
        "summary": "คำกริยาบางตัวบังคับว่ากริยาตัวถัดไปต้องอยู่ในรูป Gerund (V.ing) หรือ To-Infinitive (to + V.1) ซึ่งเป็นจุดที่ออกสอบเป็นประจำ",
        "rules": [
            "กริยาที่ตามด้วย V.ing เสมอ: enjoy, avoid, consider, suggest, recommend, postpone, delay, finish, mind",
            "กริยาที่ตามด้วย to + V.1 เสมอ: decide, plan, expect, hope, agree, refuse, offer, promise, afford, fail",
            "สำนวนที่ลงท้ายด้วย 'to' แต่ตามด้วย V.ing: look forward to + V.ing (ตั้งตารอคอย), be committed to + V.ing, object to + V.ing"
        ],
        "examples": [
            {"en": "We look forward to receiving your response soon.", "th": "เราตั้งตารอคอยที่จะได้รับการตอบกลับจากคุณเร็วๆ นี้ (look forward to + V.ing)"},
            {"en": "The committee decided to postpone the annual gala.", "th": "คณะกรรมการตัดสินใจเลื่อนงานกาล่าประจำปีออกไป (decide + to V.1)"}
        ],
        "trap": "ข้อควรระวัง: สำนวน 'look forward to' เป็นกับดักยอดฮิต! หลายคนเห็น to แล้วตอบ V.1 แต่จริงๆ แล้ว to ในคำนี้เป็น Preposition ต้องตามด้วย V.ing เท่านั้น",
        "quiz": {
            "q": "The management team is considering _______ a new branch in Chiang Mai.",
            "options": ["open", "to open", "opening", "opened"],
            "answer": 2,
            "exp": "กริยา 'consider' ต้องตามด้วย Gerund (V.ing) เสมอ ดังนั้นตอบ 'opening'"
        }
    },
    {
        "id": 8,
        "title": "8. Active and Passive Voice (ประธานทำเอง vs ถูกกระทำ)",
        "summary": "โครงสร้าง Passive Voice คือ Verb to be + V.3 ใช้เมื่อประธานเป็นผู้ถูกกระทำ สังเกตง่ายๆ ว่าหลังช่องว่างมักไม่มีกรรม (Object) มารองรับ หรือมีคำว่า 'by + ผู้กระทำ'",
        "rules": [
            "Active Voice (ประธานทำเอง): ประธานมักเป็นคน/บริษัท + Verb + กรรม (Object)",
            "Passive Voice (ประธานถูกกระทำ): ประธานมักเป็นสิ่งของ/เอกสาร/โครงการ + is/am/are/was/were/be/been + V.3",
            "Modal Passive: can / will / must / should + be + V.3 (เช่น must be submitted)"
        ],
        "examples": [
            {"en": "All safety regulations must be followed strictly by factory workers.", "th": "กฎระเบียบความปลอดภัยทั้งหมดต้องถูกปฏิบัติตามอย่างเคร่งครัดโดยคนงานโรงงาน"},
            {"en": "The package was delivered to the wrong address yesterday.", "th": "พัสดุถูกส่งไปยังที่อยู่ที่ผิดเมื่อวานนี้"}
        ],
        "trap": "ข้อควรระวัง: กริยาอกรรมกริยา (Intransitive Verbs) ที่ไม่ต้องมีกรรม เช่น happen, occur, arrive, rise, consist of ห้ามทำเป็น Passive Voice เด็ดขาด!",
        "quiz": {
            "q": "All expense claims must _______ to the accounting office by Friday.",
            "options": ["submit", "submitting", "be submitted", "have submitted"],
            "answer": 2,
            "exp": "ประธานคือ 'All expense claims' (ใบเบิกค่าใช้จ่าย) ไม่สามารถส่งตัวเองได้ ต้องถูกส่ง จึงใช้ Modal Passive: must + be + V.3 (be submitted)"
        }
    },
    {
        "id": 9,
        "title": "9. Relative Clauses (ประโยคย่อยขยายคำนาม)",
        "summary": "การใช้ Relative Pronouns (who, whom, whose, which, that, where) เพื่อเชื่อมประโยคขยายคำนามที่อยู่ด้านหน้า",
        "rules": [
            "who: ขยายคน (ทำหน้าที่เป็นประธาน -> ตามด้วย Verb)",
            "whom: ขยายคน (ทำหน้าที่เป็นกรรม -> ตามด้วย ประธาน + กริยา)",
            "whose: แสดงความเป็นเจ้าของ (ใช้ได้ทั้งคนและสิ่งของ -> ตามด้วยคำนามเสมอ!)",
            "which / that: ขยายสิ่งของ สัตว์ หรือองค์กร | where: ขยายสถานที่ (แทน in which / at which)"
        ],
        "examples": [
            {"en": "The engineer who designed this system won an international award.", "th": "วิศวกรผู้ซึ่งออกแบบระบบนี้ได้รับรางวัลระดับนานาชาติ (who + Verb)"},
            {"en": "We are looking for a candidate whose background includes digital marketing.", "th": "เรากำลังมองหาผู้สมัครที่มีประวัติการทำงานด้านการตลาดดิจิทัล (whose + Noun 'background')"}
        ],
        "trap": "ข้อควรระวัง: ห้ามใช้ 'that' หลังเครื่องหมายจุลภาค (Non-defining Relative Clause เช่น , which...) เด็ดขาด!",
        "quiz": {
            "q": "Clients _______ accounts are overdue will receive a reminder notice.",
            "options": ["who", "whom", "whose", "which"],
            "answer": 2,
            "exp": "หลังช่องว่างเป็นคำนาม 'accounts' (บัญชีของลูกค้า) แสดงความเป็นเจ้าของ จึงต้องใช้ 'whose'"
        }
    },
    {
        "id": 10,
        "title": "10. Comparatives and Superlatives (การเปรียบเทียบขั้นกว่าและขั้นสูงสุด)",
        "summary": "การเปรียบเทียบในข้อสอบ TOEIC มักออกคู่กับคำขยายระดับความมากน้อย (Intensifiers) และโครงสร้างเปรียบเทียบเท่ากัน",
        "rules": [
            "ขั้นเท่ากัน: as + Adj./Adv. รูปปกติ + as (เช่น as reliable as)",
            "ขั้นกว่า (เปรียบเทียบ 2 สิ่ง): Adj.-er / more + Adj. + than",
            "ขั้นสูงสุด (เปรียบเทียบ 3 สิ่งขึ้นไป): the + Adj.-est / the most + Adj. (มักมีคำว่า in the world, ever, of all)",
            "คำขยายขั้นกว่า (ใช้หน้า more/-er): much, far, significantly, considerably, even (ห้ามใช้ very หน้าขั้นกว่า!)"
        ],
        "examples": [
            {"en": "The new train line is much faster than the old bus route.", "th": "รถไฟสายใหม่เร็วกว่าเส้นทางรถบัสเดิมมาก (much ขยายขั้นกว่า faster)"},
            {"en": "This is the most comprehensive report our team has ever produced.", "th": "นี่คือรายงานที่ครอบคลุมที่สุดเท่าที่ทีมของเราเคยจัดทำมา"}
        ],
        "trap": "ข้อควรระวัง: ห้ามใช้ 'more' ซ้อนกับคำที่เติม '-er' อยู่แล้ว (เช่น more faster ผิด!) และห้ามใช้ 'very' หน้าขั้นกว่า",
        "quiz": {
            "q": "The updated model operates _______ quietly than its predecessor.",
            "options": ["very", "much more", "most", "as"],
            "answer": 1,
            "exp": "มีคำว่า 'than' เป็นการเปรียบเทียบขั้นกว่า และใช้ 'much' ขยาย 'more quietly' เพื่อเน้นว่าเงียบกว่ามาก"
        }
    }
]

# ==============================================================================
# AUTHENTICATION DECORATOR & HELPER FUNCTIONS
# ==============================================================================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({"error": "กรุณาเข้าสู่ระบบก่อนใช้งาน (Unauthorized)"}), 401
        return f(*args, **kwargs)
    return decorated_function

def get_current_user():
    if 'user_id' in session:
        db = get_db()
        return db.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    return None

# ==============================================================================
# REST API ENDPOINTS
# ==============================================================================

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.json
    username = data.get('username', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    target_score = int(data.get('target_score', 700))

    if not username or not email or len(password) < 4:
        return jsonify({"error": "กรุณากรอกข้อมูลให้ครบถ้วน (รหัสผ่านอย่างน้อย 4 ตัวอักษร)"}), 400

    db = get_db()
    try:
        pw_hash = generate_password_hash(password)
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO users (username, email, password_hash, target_score) VALUES (?, ?, ?, ?)",
            (username, email, pw_hash, target_score)
        )
        db.commit()
        session['user_id'] = cursor.lastrowid
        return jsonify({"message": "สมัครสมาชิกสำเร็จ!", "username": username})
    except sqlite3.IntegrityError:
        return jsonify({"error": "ชื่อผู้ใช้หรืออีเมลนี้ถูกใช้งานแล้ว"}), 400

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.json
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        return jsonify({"message": "เข้าสู่ระบบสำเร็จ!", "username": user['username']})
    return jsonify({"error": "อีเมลหรือรหัสผ่านไม่ถูกต้อง"}), 401

@app.route('/api/auth/logout', methods=['POST'])
def api_logout():
    session.pop('user_id', None)
    return jsonify({"message": "ออกจากระบบเรียบร้อยแล้ว"})

@app.route('/api/user/dashboard', methods=['GET'])
def api_dashboard():
    user = get_current_user()
    db = get_db()

    total_vocab = db.execute("SELECT COUNT(*) FROM vocabulary").fetchone()[0]

    if not user:
        return jsonify({
            "logged_in": False,
            "total_vocab": total_vocab
        })

    learned_count = db.execute(
        "SELECT COUNT(*) FROM user_vocab WHERE user_id = ? AND is_learned = 1", (user['id'],)
    ).fetchone()[0]

    fav_count = db.execute(
        "SELECT COUNT(*) FROM user_vocab WHERE user_id = ? AND is_favorite = 1", (user['id'],)
    ).fetchone()[0]

    exams = db.execute(
        "SELECT * FROM exam_history WHERE user_id = ? ORDER BY taken_at ASC", (user['id'],)
    ).fetchall()

    exam_list = []
    for ex in exams:
        exam_list.append({
            "id": ex['id'],
            "total_score": ex['total_score'],
            "listening_score": ex['listening_score'],
            "reading_score": ex['reading_score'],
            "part_scores": json.loads(ex['part_scores_json']),
            "taken_at": ex['taken_at'][:10]
        })

    latest_score = exam_list[-1]['total_score'] if exam_list else 0

    return jsonify({
        "logged_in": True,
        "user": {
            "id": user['id'],
            "username": user['username'],
            "email": user['email'],
            "target_score": user['target_score'],
            "drill_score": user['drill_score']
        },
        "stats": {
            "total_vocab": total_vocab,
            "learned_vocab": learned_count,
            "favorite_vocab": fav_count,
            "latest_score": latest_score,
            "exams_taken": len(exam_list)
        },
        "exam_history": exam_list
    })

@app.route('/api/user/target', methods=['POST'])
@login_required
def api_update_target():
    target = int(request.json.get('target_score', 700))
    db = get_db()
    db.execute("UPDATE users SET target_score = ? WHERE id = ?", (target, session['user_id']))
    db.commit()
    return jsonify({"message": "อัปเดตเป้าหมายคะแนนเรียบร้อยแล้ว", "target_score": target})

@app.route('/api/vocab', methods=['GET'])
def api_vocab():
    category = request.args.get('category', 'All')
    search = request.args.get('search', '').strip().lower()
    only_fav = request.args.get('favorites', '0') == '1'

    db = get_db()
    user_id = session.get('user_id')

    query = "SELECT v.* FROM vocabulary v WHERE 1=1"
    params = []

    if category != 'All':
        query += " AND v.category = ?"
        params.append(category)

    if search:
        query += " AND (LOWER(v.word) LIKE ? OR v.meaning_th LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    words = db.execute(query, params).fetchall()

    user_states = {}
    if user_id:
        rows = db.execute("SELECT vocab_id, is_favorite, is_learned FROM user_vocab WHERE user_id = ?", (user_id,)).fetchall()
        for r in rows:
            user_states[r['vocab_id']] = {"is_favorite": bool(r['is_favorite']), "is_learned": bool(r['is_learned'])}

    result = []
    for w in words:
        st = user_states.get(w['id'], {"is_favorite": False, "is_learned": False})
        if only_fav and not st['is_favorite']:
            continue
        result.append({
            "id": w['id'],
            "word": w['word'],
            "phonetic": w['phonetic'],
            "meaning_th": w['meaning_th'],
            "pos": w['pos'],
            "category": w['category'],
            "example_en": w['example_en'],
            "example_th": w['example_th'],
            "is_favorite": st['is_favorite'],
            "is_learned": st['is_learned']
        })

    return jsonify({"words": result, "total": len(result)})

@app.route('/api/vocab/toggle', methods=['POST'])
@login_required
def api_vocab_toggle():
    data = request.json
    vocab_id = int(data.get('vocab_id'))
    field = data.get('field')
    if field not in ('is_favorite', 'is_learned'):
        return jsonify({"error": "Invalid field"}), 400

    user_id = session['user_id']
    db = get_db()
    existing = db.execute(
        "SELECT * FROM user_vocab WHERE user_id = ? AND vocab_id = ?", (user_id, vocab_id)
    ).fetchone()

    if existing:
        new_val = 0 if existing[field] == 1 else 1
        db.execute(f"UPDATE user_vocab SET {field} = ? WHERE user_id = ? AND vocab_id = ?", (new_val, user_id, vocab_id))
    else:
        new_val = 1
        fav = 1 if field == 'is_favorite' else 0
        lrn = 1 if field == 'is_learned' else 0
        db.execute(
            "INSERT INTO user_vocab (user_id, vocab_id, is_favorite, is_learned) VALUES (?, ?, ?, ?)",
            (user_id, vocab_id, fav, lrn)
        )
    db.commit()
    return jsonify({"vocab_id": vocab_id, "field": field, "value": bool(new_val)})

@app.route('/api/grammar', methods=['GET'])
def api_grammar():
    return jsonify({"topics": GRAMMAR_TOPICS})

@app.route('/api/exam/questions', methods=['GET'])
def api_exam_questions():
    db = get_db()
    exam_questions = []
    for part_num in range(1, 8):
        rows = db.execute("SELECT * FROM questions WHERE part = ? ORDER BY RANDOM() LIMIT 3", (part_num,)).fetchall()
        for r in rows:
            exam_questions.append(dict(r))
    return jsonify({"questions": exam_questions})

@app.route('/api/exam/submit', methods=['POST'])
def api_exam_submit():
    data = request.json
    answers = data.get('answers', {})
    question_ids = data.get('question_ids', [])

    db = get_db()
    part_correct = {str(p): 0 for p in range(1, 8)}
    part_total = {str(p): 0 for p in range(1, 8)}
    review_details = []

    listening_correct = 0
    listening_total = 0
    reading_correct = 0
    reading_total = 0

    for qid in question_ids:
        q = db.execute("SELECT * FROM questions WHERE id = ?", (qid,)).fetchone()
        if not q:
            continue
        p_str = str(q['part'])
        user_ans = answers.get(str(qid), None)
        is_correct = (user_ans == q['correct_option'])

        part_total[p_str] += 1
        if is_correct:
            part_correct[p_str] += 1

        if q['section'] == 'Listening':
            listening_total += 1
            if is_correct:
                listening_correct += 1
        else:
            reading_total += 1
            if is_correct:
                reading_correct += 1

        review_details.append({
            "id": q['id'],
            "section": q['section'],
            "part": q['part'],
            "passage": q['passage'],
            "audio_script": q['audio_script'],
            "question_text": q['question_text'],
            "options": {
                "A": q['option_a'],
                "B": q['option_b'],
                "C": q['option_c'],
                "D": q['option_d']
            },
            "user_answer": user_ans,
            "correct_option": q['correct_option'],
            "is_correct": is_correct,
            "explanation_th": q['explanation_th']
        })

    l_ratio = (listening_correct / listening_total) if listening_total > 0 else 0
    r_ratio = (reading_correct / reading_total) if reading_total > 0 else 0

    listening_scaled = int(round((5 + l_ratio * 490) / 5.0) * 5)
    reading_scaled = int(round((5 + r_ratio * 490) / 5.0) * 5)
    total_scaled = listening_scaled + reading_scaled

    part_percentages = {}
    for p in range(1, 8):
        ps = str(p)
        part_percentages[ps] = round((part_correct[ps] / part_total[ps]) * 100) if part_total[ps] > 0 else 0

    if 'user_id' in session:
        db.execute(
            "INSERT INTO exam_history (user_id, total_score, listening_score, reading_score, part_scores_json) VALUES (?, ?, ?, ?, ?)",
            (session['user_id'], total_scaled, listening_scaled, reading_scaled, json.dumps(part_percentages))
        )
        db.commit()

    return jsonify({
        "total_score": total_scaled,
        "listening_score": listening_scaled,
        "reading_score": reading_scaled,
        "listening_raw": f"{listening_correct}/{listening_total}",
        "reading_raw": f"{reading_correct}/{reading_total}",
        "part_percentages": part_percentages,
        "review": review_details
    })

@app.route('/api/drill/question', methods=['GET'])
def api_drill_question():
    difficulty = request.args.get('difficulty', 'All')
    db = get_db()
    if difficulty != 'All':
        q = db.execute("SELECT * FROM questions WHERE difficulty = ? ORDER BY RANDOM() LIMIT 1", (difficulty,)).fetchone()
    else:
        q = db.execute("SELECT * FROM questions ORDER BY RANDOM() LIMIT 1").fetchone()

    if not q:
        q = db.execute("SELECT * FROM questions ORDER BY RANDOM() LIMIT 1").fetchone()

    return jsonify(dict(q))

@app.route('/api/drill/score', methods=['POST'])
def api_drill_score():
    points = int(request.json.get('points', 0))
    if 'user_id' in session and points > 0:
        db = get_db()
        db.execute("UPDATE users SET drill_score = drill_score + ? WHERE id = ?", (points, session['user_id']))
        db.commit()
        new_score = db.execute("SELECT drill_score FROM users WHERE id = ?", (session['user_id'],)).fetchone()[0]
        return jsonify({"drill_score": new_score})
    return jsonify({"drill_score": None})

# ==============================================================================
# FRONTEND SINGLE-PAGE APPLICATION TEMPLATE (HTML + TAILWIND CSS + JAVASCRIPT)
# ==============================================================================

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TOEIC MASTER – Learn, Practice & Improve</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Prompt:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    colors: {
                        navy: {
                            900: '#0A192F',
                            800: '#112240',
                            700: '#1D3557',
                            600: '#2A4A7F'
                        },
                        skybrand: {
                            50: '#F0F7FF',
                            100: '#E0F2FE',
                            200: '#BAE6FD',
                            500: '#0284C7',
                            600: '#0369A1'
                        }
                    },
                    fontFamily: {
                        sans: ['Prompt', 'Inter', 'sans-serif']
                    }
                }
            }
        }
    </script>
    <style>
        body { font-family: 'Prompt', 'Inter', sans-serif; background-color: #F4F8FB; color: #1E293B; }
        .glass-card { background: #FFFFFF; border: 1px solid #E2E8F0; box-shadow: 0 4px 20px -2px rgba(10, 25, 47, 0.05); }
        .nav-active { background-color: rgba(56, 189, 248, 0.18); color: #7DD3FC; border-bottom: 3px solid #38BDF8; }
        .perspective { perspective: 1000px; }
        .flip-inner { transition: transform 0.6s; transform-style: preserve-3d; position: relative; }
        .flipped .flip-inner { transform: rotateY(180deg); }
        .flip-front, .flip-back { backface-visibility: hidden; }
        .flip-back { transform: rotateY(180deg); }
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #F1F5F9; }
        ::-webkit-scrollbar-thumb { background: #94A3B8; border-radius: 9999px; }
    </style>
</head>
<body class="min-h-screen flex flex-col">

    <!-- TOP NAVIGATION BAR -->
    <nav class="bg-navy-900 text-white sticky top-0 z-50 shadow-lg">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex items-center justify-between h-16">
                <div class="flex items-center gap-3 cursor-pointer" onclick="switchTab('dashboard')">
                    <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-sky-400 to-blue-600 flex items-center justify-center shadow-md">
                        <i class="fa-solid fa-graduation-cap text-white text-xl"></i>
                    </div>
                    <div>
                        <span class="font-bold text-lg tracking-wide text-white block leading-none">TOEIC MASTER</span>
                        <span class="text-[11px] text-sky-300 tracking-wider">Learn, Practice & Improve</span>
                    </div>
                </div>

                <div class="hidden md:flex items-center space-x-1">
                    <button onclick="switchTab('dashboard')" id="nav-dashboard" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-house"></i> หน้าแรก
                    </button>
                    <button onclick="switchTab('vocab')" id="nav-vocab" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-book-open"></i> คลังคำศัพท์ (540+)
                    </button>
                    <button onclick="switchTab('grammar')" id="nav-grammar" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-spell-check"></i> ไวยากรณ์
                    </button>
                    <button onclick="switchTab('exam')" id="nav-exam" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-file-signature"></i> ทดลองสอบเต็มรูปแบบ
                    </button>
                    <button onclick="switchTab('drill')" id="nav-drill" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-bolt"></i> ฝึกสอบทีละข้อ
                    </button>
                    <button onclick="switchTab('progress')" id="nav-progress" class="nav-btn px-3 py-2 rounded-t-lg text-sm font-medium hover:text-sky-300 transition flex items-center gap-1.5">
                        <i class="fa-solid fa-chart-line"></i> วิเคราะห์ผล
                    </button>
                </div>

                <div class="flex items-center gap-3">
                    <div id="auth-user-badge" class="hidden items-center gap-2 bg-navy-800 px-3 py-1.5 rounded-full border border-navy-600">
                        <i class="fa-solid fa-circle-user text-sky-400"></i>
                        <span id="nav-username" class="text-xs font-medium text-sky-100">User</span>
                        <button onclick="logoutUser()" class="text-xs text-rose-400 hover:text-rose-300 ml-2" title="ออกจากระบบ">
                            <i class="fa-solid fa-right-from-bracket"></i>
                        </button>
                    </div>
                    <button id="auth-login-btn" onclick="openAuthModal()" class="bg-sky-500 hover:bg-sky-400 text-navy-900 font-semibold text-xs sm:text-sm px-4 py-2 rounded-lg transition shadow">
                        <i class="fa-solid fa-user mr-1"></i> เข้าสู่ระบบ / สมัคร
                    </button>
                    <button onclick="toggleMobileMenu()" class="md:hidden text-sky-200 hover:text-white p-2">
                        <i class="fa-solid fa-bars text-xl"></i>
                    </button>
                </div>
            </div>
        </div>

        <div id="mobile-menu" class="hidden md:hidden bg-navy-800 border-t border-navy-700 px-4 pt-2 pb-4 space-y-1">
            <button onclick="switchTab('dashboard'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-house w-6"></i> หน้าแรก (Dashboard)</button>
            <button onclick="switchTab('vocab'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-book-open w-6"></i> คลังคำศัพท์ TOEIC</button>
            <button onclick="switchTab('grammar'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-spell-check w-6"></i> บทสรุปไวยากรณ์</button>
            <button onclick="switchTab('exam'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-file-signature w-6"></i> ทดลองสอบ TOEIC</button>
            <button onclick="switchTab('drill'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-bolt w-6"></i> ระบบฝึกสอบทีละข้อ</button>
            <button onclick="switchTab('progress'); toggleMobileMenu()" class="block w-full text-left px-3 py-2 rounded-md text-sm font-medium text-white hover:bg-navy-700"><i class="fa-solid fa-chart-line w-6"></i> วิเคราะห์พัฒนาการ</button>
        </div>
    </nav>

    <!-- TOAST NOTIFICATION BANNER -->
    <div id="toast-box" class="fixed bottom-5 right-5 z-50 hidden transform transition-all duration-300">
        <div class="bg-navy-900 text-white px-5 py-3 rounded-xl shadow-2xl border border-sky-400/40 flex items-center gap-3">
            <i id="toast-icon" class="fa-solid fa-circle-check text-sky-400 text-lg"></i>
            <span id="toast-msg" class="text-sm font-medium">แจ้งเตือน</span>
        </div>
    </div>

    <!-- MAIN CONTENT CONTAINER -->
    <main class="flex-grow max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">

        <!-- SECTION 1: DASHBOARD -->
        <section id="sec-dashboard" class="tab-section space-y-6">
            <div class="bg-gradient-to-r from-navy-900 via-navy-800 to-navy-700 rounded-2xl p-6 sm:p-8 text-white shadow-xl relative overflow-hidden">
                <div class="relative z-10 max-w-2xl">
                    <span class="inline-block bg-sky-500/20 text-sky-300 border border-sky-400/30 text-xs font-semibold px-3 py-1 rounded-full mb-3">
                        <i class="fa-solid fa-sparkles mr-1"></i> แพลตฟอร์มเตรียมสอบ TOEIC ครบวงจร
                    </span>
                    <h1 class="text-2xl sm:text-4xl font-bold mb-2 leading-tight">
                        ยินดีต้อนรับสู่ <span class="text-sky-400">TOEIC MASTER</span>
                    </h1>
                    <p class="text-sky-100/80 text-sm sm:text-base mb-6">
                        อัปคะแนน TOEIC สู่เป้าหมายอย่างมั่นใจ ด้วยคลังคำศัพท์ธุรกิจกว่า 540+ คำ สรุป Grammar ภาษาไทยเข้าใจง่าย และระบบจำลองข้อสอบเสมือนจริงทั้ง Listening & Reading
                    </p>
                    <div class="flex flex-wrap gap-3">
                        <button onclick="switchTab('vocab')" class="bg-sky-500 hover:bg-sky-400 text-navy-900 font-bold px-6 py-3 rounded-xl shadow-lg transition flex items-center gap-2">
                            <i class="fa-solid fa-play"></i> เริ่มเรียนทันที
                        </button>
                        <button onclick="switchTab('exam')" class="bg-white/10 hover:bg-white/20 text-white border border-white/25 font-semibold px-6 py-3 rounded-xl transition flex items-center gap-2">
                            <i class="fa-solid fa-stopwatch"></i> ทดลองสอบ TOEIC
                        </button>
                    </div>
                </div>
                <i class="fa-solid fa-award text-white/5 text-[180px] absolute -right-6 -bottom-8 pointer-events-none"></i>
            </div>

            <div id="guest-banner" class="bg-skybrand-100 border border-skybrand-200 rounded-xl p-4 flex flex-col sm:flex-row items-center justify-between gap-4">
                <div class="flex items-center gap-3">
                    <div class="w-10 h-10 rounded-full bg-sky-500 text-white flex items-center justify-center shrink-0">
                        <i class="fa-solid fa-user-check"></i>
                    </div>
                    <div>
                        <h3 class="font-semibold text-navy-900 text-sm sm:text-base">ทดลองใช้งานบัญชีตัวอย่าง (Demo Account) ได้ทันที!</h3>
                        <p class="text-xs text-slate-600">เข้าสู่ระบบเพื่อบันทึกคำศัพท์โปรด เก็บสถิติคะแนนสอบ และดูกราฟวิเคราะห์จุดแข็ง-จุดอ่อน</p>
                    </div>
                </div>
                <button onclick="quickDemoLogin()" class="bg-navy-900 hover:bg-navy-800 text-white text-xs sm:text-sm font-medium px-4 py-2.5 rounded-lg shrink-0 transition">
                    เข้าสู่ระบบบัญชีตัวอย่าง (Somchai)
                </button>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div class="glass-card rounded-2xl p-5 border-l-4 border-l-sky-500">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-semibold text-slate-500 uppercase">คะแนนสอบล่าสุด</span>
                        <div class="w-8 h-8 rounded-lg bg-sky-100 text-sky-600 flex items-center justify-center"><i class="fa-solid fa-trophy"></i></div>
                    </div>
                    <div class="flex items-baseline gap-2">
                        <span id="dash-latest-score" class="text-3xl font-bold text-navy-900">0</span>
                        <span class="text-xs text-slate-400">/ 990 คะแนน</span>
                    </div>
                    <p id="dash-exams-count" class="text-xs text-slate-500 mt-2">ทำแบบทดสอบแล้ว 0 ครั้ง</p>
                </div>

                <div class="glass-card rounded-2xl p-5 border-l-4 border-l-blue-600">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-semibold text-slate-500 uppercase">คำศัพท์ที่เรียนแล้ว</span>
                        <div class="w-8 h-8 rounded-lg bg-blue-100 text-blue-600 flex items-center justify-center"><i class="fa-solid fa-book"></i></div>
                    </div>
                    <div class="flex items-baseline gap-2">
                        <span id="dash-vocab-learned" class="text-3xl font-bold text-navy-900">0</span>
                        <span id="dash-vocab-total" class="text-xs text-slate-400">/ 547 คำ</span>
                    </div>
                    <div class="w-full bg-slate-200 rounded-full h-1.5 mt-3">
                        <div id="dash-vocab-bar" class="bg-blue-600 h-1.5 rounded-full transition-all duration-500" style="width: 0%"></div>
                    </div>
                </div>

                <div class="glass-card rounded-2xl p-5 border-l-4 border-l-indigo-600">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-semibold text-slate-500 uppercase">เป้าหมายคะแนน TOEIC</span>
                        <div class="w-8 h-8 rounded-lg bg-indigo-100 text-indigo-600 flex items-center justify-center"><i class="fa-solid fa-bullseye"></i></div>
                    </div>
                    <div class="flex items-center justify-between gap-2 mt-1">
                        <select id="dash-target-select" onchange="updateTargetScore(this.value)" class="bg-skybrand-50 border border-skybrand-200 text-navy-900 font-bold text-xl rounded-lg px-3 py-1 focus:outline-none focus:ring-2 focus:ring-sky-500">
                            <option value="500">500 คะแนน</option>
                            <option value="600">600 คะแนน</option>
                            <option value="700" selected>700 คะแนน</option>
                            <option value="800">800 คะแนน</option>
                            <option value="900">900 คะแนน</option>
                        </select>
                        <span id="dash-goal-status" class="text-xs font-medium text-indigo-600 bg-indigo-50 px-2 py-1 rounded">กำลังพัฒนา</span>
                    </div>
                    <p class="text-xs text-slate-500 mt-2">เลือกปรับเป้าหมายได้ตามต้องการ</p>
                </div>

                <div class="glass-card rounded-2xl p-5 border-l-4 border-l-emerald-500">
                    <div class="flex items-center justify-between mb-2">
                        <span class="text-xs font-semibold text-slate-500 uppercase">คะแนนสะสมฝึกทีละข้อ</span>
                        <div class="w-8 h-8 rounded-lg bg-emerald-100 text-emerald-600 flex items-center justify-center"><i class="fa-solid fa-bolt"></i></div>
                    </div>
                    <div class="flex items-baseline gap-2">
                        <span id="dash-drill-score" class="text-3xl font-bold text-navy-900">0</span>
                        <span class="text-xs text-slate-400">XP</span>
                    </div>
                    <p class="text-xs text-slate-500 mt-2">สะสมแต้มจากการตอบถูกในโหมดฝึกด่วน</p>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
                <div onclick="switchTab('vocab')" class="glass-card rounded-2xl p-6 hover:border-sky-400 transition cursor-pointer group">
                    <div class="w-12 h-12 rounded-xl bg-sky-100 text-sky-600 flex items-center justify-center text-xl mb-4 group-hover:bg-sky-500 group-hover:text-white transition">
                        <i class="fa-solid fa-layer-group"></i>
                    </div>
                    <h3 class="font-bold text-lg text-navy-900 mb-1">1. คลังคำศัพท์ 8 หมวดธุรกิจ</h3>
                    <p class="text-sm text-slate-600">เรียนรู้คำศัพท์ TOEIC 540+ คำ พร้อมคำอ่านไทย ความหมาย ประโยคตัวอย่าง และระบบ Flashcard ทบทวน</p>
                </div>
                <div onclick="switchTab('grammar')" class="glass-card rounded-2xl p-6 hover:border-sky-400 transition cursor-pointer group">
                    <div class="w-12 h-12 rounded-xl bg-blue-100 text-blue-600 flex items-center justify-center text-xl mb-4 group-hover:bg-blue-600 group-hover:text-white transition">
                        <i class="fa-solid fa-book-bookmark"></i>
                    </div>
                    <h3 class="font-bold text-lg text-navy-900 mb-1">2. สรุปไวยากรณ์ 10 บทหลัก</h3>
                    <p class="text-sm text-slate-600">เจาะลึก Grammar ออกสอบบ่อย อธิบายภาษาไทยเข้าใจง่าย ชี้จุดหลอกข้อสอบ พร้อมแบบฝึกหัดท้ายบท</p>
                </div>
                <div onclick="switchTab('drill')" class="glass-card rounded-2xl p-6 hover:border-sky-400 transition cursor-pointer group">
                    <div class="w-12 h-12 rounded-xl bg-indigo-100 text-indigo-600 flex items-center justify-center text-xl mb-4 group-hover:bg-indigo-600 group-hover:text-white transition">
                        <i class="fa-solid fa-crosshairs"></i>
                    </div>
                    <h3 class="font-bold text-lg text-navy-900 mb-1">3. ฝึกทำโจทย์ทีละข้อ & สอบจริง</h3>
                    <p class="text-sm text-slate-600">เลือกฝึกตามระดับ Easy, Medium, Hard หรือจำลองสอบครบทั้ง 7 Parts พร้อมเสียงฟังและประเมินคะแนน 10-990</p>
                </div>
            </div>
        </section>

        <!-- SECTION 2: TOEIC VOCABULARY -->
        <section id="sec-vocab" class="tab-section hidden space-y-6">
            <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h2 class="text-2xl font-bold text-navy-900"><i class="fa-solid fa-book-open text-sky-500 mr-2"></i>คลังคำศัพท์ TOEIC (540+ คำ)</h2>
                    <p class="text-sm text-slate-600">แบ่งตาม 8 หมวดหมู่ธุรกิจ พร้อมคำอ่านภาษาไทย ตัวอย่างประโยค และโหมดทบทวน Flashcard</p>
                </div>
                <div class="flex gap-2">
                    <button onclick="setVocabView('list')" id="btn-vocab-list" class="px-4 py-2 rounded-lg text-sm font-semibold bg-navy-900 text-white">
                        <i class="fa-solid fa-list mr-1"></i> รายการคำศัพท์
                    </button>
                    <button onclick="setVocabView('flashcard')" id="btn-vocab-flash" class="px-4 py-2 rounded-lg text-sm font-semibold bg-white text-navy-900 border border-slate-300 hover:bg-sky-50">
                        <i class="fa-solid fa-clone mr-1"></i> โหมดทบทวน Flashcard
                    </button>
                </div>
            </div>

            <div class="glass-card rounded-2xl p-4 space-y-4">
                <div class="flex flex-col sm:flex-row gap-3">
                    <div class="relative flex-grow">
                        <i class="fa-solid fa-magnifying-glass absolute left-3.5 top-3 text-slate-400"></i>
                        <input type="text" id="vocab-search" oninput="loadVocabulary()" placeholder="ค้นหาคำศัพท์ภาษาอังกฤษ หรือความหมายภาษาไทย..." class="w-full pl-10 pr-4 py-2 bg-skybrand-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-sky-500">
                    </div>
                    <label class="inline-flex items-center gap-2 px-4 py-2 bg-amber-50 border border-amber-200 rounded-xl cursor-pointer text-sm font-medium text-amber-800">
                        <input type="checkbox" id="vocab-fav-only" onchange="loadVocabulary()" class="rounded text-amber-500">
                        <i class="fa-solid fa-star text-amber-500"></i> เฉพาะคำศัพท์โปรด
                    </label>
                </div>
                <div class="flex flex-wrap gap-2" id="vocab-categories">
                    <button onclick="selectVocabCategory('All')" class="cat-pill active bg-sky-500 text-white px-3.5 py-1.5 rounded-full text-xs font-semibold">ทั้งหมด</button>
                    <button onclick="selectVocabCategory('Business')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Business</button>
                    <button onclick="selectVocabCategory('Office')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Office</button>
                    <button onclick="selectVocabCategory('Travel')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Travel</button>
                    <button onclick="selectVocabCategory('Marketing')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Marketing</button>
                    <button onclick="selectVocabCategory('Finance')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Finance</button>
                    <button onclick="selectVocabCategory('Human Resources')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Human Resources</button>
                    <button onclick="selectVocabCategory('Technology')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Technology</button>
                    <button onclick="selectVocabCategory('Customer Service')" class="cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold">Customer Service</button>
                </div>
            </div>

            <div id="vocab-list-container">
                <div class="flex justify-between items-center mb-3">
                    <span id="vocab-count-label" class="text-xs font-semibold text-slate-500">กำลังโหลดคำศัพท์...</span>
                    <div id="vocab-pagination" class="flex gap-1"></div>
                </div>
                <div id="vocab-grid" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"></div>
            </div>

            <div id="vocab-flashcard-container" class="hidden max-w-xl mx-auto py-4 space-y-5">
                <div class="text-center text-sm text-slate-600">
                    คลิกที่การ์ดเพื่อพลิกดูคำแปลและตัวอย่างประโยค (<span id="fc-counter">1 / 1</span>)
                </div>
                <div id="flashcard-box" onclick="this.classList.toggle('flipped')" class="perspective cursor-pointer h-80 w-full">
                    <div class="flip-inner w-full h-full">
                        <div class="flip-front absolute inset-0 bg-gradient-to-br from-navy-900 to-navy-700 text-white rounded-3xl p-8 flex flex-col items-center justify-center shadow-xl border border-sky-400/30">
                            <span id="fc-cat" class="text-xs bg-sky-500/20 text-sky-300 px-3 py-1 rounded-full mb-4">Business</span>
                            <h3 id="fc-word" class="text-4xl font-bold tracking-wide mb-2">Acquire</h3>
                            <p id="fc-phonetic" class="text-sky-300 text-lg mb-4">[อะ-ไคว-เออะ]</p>
                            <span id="fc-pos" class="text-xs italic text-slate-300 border border-slate-500 px-2.5 py-0.5 rounded">v.</span>
                            <button onclick="event.stopPropagation(); speakText(document.getElementById('fc-word').innerText)" class="mt-6 bg-white/10 hover:bg-white/20 text-white px-4 py-2 rounded-full text-xs flex items-center gap-2">
                                <i class="fa-solid fa-volume-high"></i> ฟังเสียงอ่าน
                            </button>
                        </div>
                        <div class="flip-back absolute inset-0 bg-white text-navy-900 rounded-3xl p-8 flex flex-col items-center justify-center shadow-xl border-2 border-sky-400 text-center">
                            <span class="text-xs font-semibold text-sky-600 uppercase mb-1">ความหมายภาษาไทย</span>
                            <h4 id="fc-meaning" class="text-2xl font-bold text-navy-900 mb-4">เข้าซื้อกิจการ / ได้รับ</h4>
                            <div class="bg-skybrand-50 p-4 rounded-xl w-full text-left">
                                <p id="fc-ex-en" class="text-sm font-medium text-navy-800 mb-1"></p>
                                <p id="fc-ex-th" class="text-xs text-slate-600"></p>
                            </div>
                        </div>
                    </div>
                </div>
                <div class="flex items-center justify-between gap-3">
                    <button onclick="prevFlashcard()" class="flex-1 bg-white border border-slate-300 hover:bg-slate-50 text-navy-900 font-semibold py-3 rounded-xl">
                        <i class="fa-solid fa-arrow-left mr-1"></i> คำก่อนหน้า
                    </button>
                    <button onclick="markFlashcardLearned()" class="flex-1 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-xl shadow">
                        <i class="fa-solid fa-check mr-1"></i> จำได้แล้ว!
                    </button>
                    <button onclick="nextFlashcard()" class="flex-1 bg-sky-500 hover:bg-sky-400 text-navy-900 font-semibold py-3 rounded-xl shadow">
                        คำถัดไป <i class="fa-solid fa-arrow-right ml-1"></i>
                    </button>
                </div>
            </div>
        </section>

        <!-- SECTION 3: GRAMMAR SUMMARY -->
        <section id="sec-grammar" class="tab-section hidden space-y-6">
            <div>
                <h2 class="text-2xl font-bold text-navy-900"><i class="fa-solid fa-spell-check text-sky-500 mr-2"></i>สรุปไวยากรณ์ TOEIC 10 หัวข้อสำคัญ</h2>
                <p class="text-sm text-slate-600">อธิบายกฎไวยากรณ์เป็นภาษาไทยเข้าใจง่าย พร้อมตัวอย่างประโยค จุดหลอกที่ต้องระวัง และแบบฝึกหัดทดสอบความเข้าใจ</p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div class="lg:col-span-4 space-y-2" id="grammar-topic-list"></div>
                <div class="lg:col-span-8 glass-card rounded-2xl p-6 sm:p-8" id="grammar-content-box"></div>
            </div>
        </section>

        <!-- SECTION 4: TOEIC PRACTICE TEST -->
        <section id="sec-exam" class="tab-section hidden space-y-6">
            <div id="exam-intro" class="glass-card rounded-2xl p-8 max-w-3xl mx-auto text-center space-y-5">
                <div class="w-16 h-16 rounded-2xl bg-navy-900 text-sky-400 flex items-center justify-center text-3xl mx-auto shadow-lg">
                    <i class="fa-solid fa-file-signature"></i>
                </div>
                <h2 class="text-2xl sm:text-3xl font-bold text-navy-900">ระบบจำลองสอบ TOEIC เสมือนจริง</h2>
                <p class="text-slate-600 text-sm sm:text-base">
                    แบบทดสอบจำลองครอบคลุมทั้ง 2 ทักษะหลัก ได้แก่ <strong>Listening Comprehension (Parts 1–4)</strong> พร้อมเสียงอ่านอัตโนมัติ และ <strong>Reading Comprehension (Parts 5–7)</strong> รวมทั้งหมด 21 ข้อ (3 ข้อต่อ Part) จับเวลา 25 นาที
                </p>
                <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-left bg-skybrand-50 p-4 rounded-xl border border-skybrand-200 text-xs">
                    <div><strong class="text-navy-900 block">Listening Part 1-2</strong>Photographs & Q-R</div>
                    <div><strong class="text-navy-900 block">Listening Part 3-4</strong>Conversations & Talks</div>
                    <div><strong class="text-navy-900 block">Reading Part 5-6</strong>Grammar & Text</div>
                    <div><strong class="text-navy-900 block">Reading Part 7</strong>Reading Passage</div>
                </div>
                <button onclick="startPracticeExam()" class="bg-navy-900 hover:bg-navy-800 text-white font-bold px-8 py-4 rounded-xl shadow-lg text-base transition">
                    <i class="fa-solid fa-play mr-2 text-sky-400"></i> เริ่มทำข้อสอบจำลองทันที
                </button>
            </div>

            <div id="exam-active" class="hidden space-y-4">
                <div class="bg-navy-900 text-white rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4 shadow-md">
                    <div class="flex items-center gap-3">
                        <span id="exam-part-badge" class="bg-sky-500 text-navy-900 font-bold text-xs px-3 py-1.5 rounded-lg">Listening - Part 1</span>
                        <span id="exam-q-counter" class="text-sm font-medium text-sky-100">ข้อที่ 1 / 21</span>
                    </div>
                    <div class="flex items-center gap-4">
                        <div class="flex items-center gap-2 bg-navy-800 px-4 py-1.5 rounded-xl border border-navy-600">
                            <i class="fa-regular fa-clock text-sky-400"></i>
                            <span id="exam-timer" class="font-mono font-bold text-lg text-sky-300">25:00</span>
                        </div>
                        <button onclick="submitPracticeExam()" class="bg-emerald-500 hover:bg-emerald-400 text-navy-900 font-bold text-xs sm:text-sm px-4 py-2 rounded-xl shadow transition">
                            <i class="fa-solid fa-paper-plane mr-1"></i> ส่งข้อสอบ
                        </button>
                    </div>
                </div>

                <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    <div class="lg:col-span-8 glass-card rounded-2xl p-6 space-y-5">
                        <div id="exam-audio-box" class="hidden bg-skybrand-100 border border-skybrand-200 rounded-xl p-4 flex items-center justify-between">
                            <div class="flex items-center gap-3">
                                <button onclick="playExamAudio()" class="w-11 h-11 rounded-full bg-navy-900 hover:bg-navy-700 text-sky-400 flex items-center justify-center shadow transition">
                                    <i class="fa-solid fa-play"></i>
                                </button>
                                <div>
                                    <span class="font-bold text-sm text-navy-900 block">Listening Audio Track</span>
                                    <span class="text-xs text-slate-600">คลิกปุ่มเล่นเพื่อฟังเสียงบทสนทนา/คำถาม</span>
                                </div>
                            </div>
                            <button onclick="stopAudio()" class="text-xs text-slate-500 hover:text-rose-600 font-medium">
                                <i class="fa-solid fa-stop mr-1"></i> หยุดเสียง
                            </button>
                        </div>

                        <div id="exam-passage-box" class="hidden bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-800 whitespace-pre-line leading-relaxed"></div>
                        <h3 id="exam-q-text" class="text-lg font-bold text-navy-900"></h3>
                        <div id="exam-options-box" class="space-y-3"></div>

                        <div class="flex justify-between pt-4 border-t border-slate-100">
                            <button onclick="navigateExamQuestion(-1)" id="btn-exam-prev" class="px-5 py-2.5 rounded-xl border border-slate-300 text-sm font-semibold text-navy-900 hover:bg-slate-50">
                                <i class="fa-solid fa-chevron-left mr-1"></i> ข้อก่อนหน้า
                            </button>
                            <button onclick="navigateExamQuestion(1)" id="btn-exam-next" class="px-5 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-navy-900 text-sm font-bold shadow">
                                ข้อถัดไป <i class="fa-solid fa-chevron-right ml-1"></i>
                            </button>
                        </div>
                    </div>

                    <div class="lg:col-span-4 glass-card rounded-2xl p-5 h-fit">
                        <h4 class="font-bold text-sm text-navy-900 mb-3"><i class="fa-solid fa-grip mr-1 text-sky-500"></i> กระดาษคำตอบ (เลือกข้ามข้อได้)</h4>
                        <div id="exam-nav-grid" class="grid grid-cols-7 gap-2 mb-4"></div>
                        <div class="flex items-center gap-4 text-xs text-slate-500 pt-3 border-t border-slate-100">
                            <span class="flex items-center gap-1"><span class="w-3 h-3 rounded bg-sky-500 inline-block"></span> ตอบแล้ว</span>
                            <span class="flex items-center gap-1"><span class="w-3 h-3 rounded bg-slate-200 inline-block"></span> ยังไม่ตอบ</span>
                        </div>
                    </div>
                </div>
            </div>

            <div id="exam-results" class="hidden space-y-6">
                <div class="bg-gradient-to-r from-navy-900 to-navy-700 text-white rounded-2xl p-6 sm:p-8 shadow-xl">
                    <div class="flex flex-col md:flex-row items-center justify-between gap-6">
                        <div>
                            <span class="text-sky-300 text-xs font-bold uppercase tracking-wider">ผลการประเมินคะแนน TOEIC</span>
                            <h2 class="text-3xl sm:text-5xl font-bold mt-1 mb-2"><span id="res-total-score" class="text-sky-400">0</span> <span class="text-lg font-normal text-sky-100">/ 990 คะแนน</span></h2>
                            <p id="res-feedback-msg" class="text-sm text-sky-100/90"></p>
                        </div>
                        <div class="flex gap-4">
                            <div class="bg-white/10 backdrop-blur rounded-2xl p-4 text-center min-w-[130px] border border-white/15">
                                <span class="text-xs text-sky-300 block">Listening</span>
                                <span id="res-listening-score" class="text-2xl font-bold">0</span>
                                <span id="res-listening-raw" class="text-[11px] text-slate-300 block mt-1">0/0 ข้อ</span>
                            </div>
                            <div class="bg-white/10 backdrop-blur rounded-2xl p-4 text-center min-w-[130px] border border-white/15">
                                <span class="text-xs text-sky-300 block">Reading</span>
                                <span id="res-reading-score" class="text-2xl font-bold">0</span>
                                <span id="res-reading-raw" class="text-[11px] text-slate-300 block mt-1">0/0 ข้อ</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="glass-card rounded-2xl p-6">
                    <h3 class="font-bold text-lg text-navy-900 mb-4">สรุปคะแนนราย Part (Part 1 – Part 7)</h3>
                    <div id="res-parts-grid" class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3"></div>
                </div>

                <div class="space-y-4">
                    <div class="flex items-center justify-between">
                        <h3 class="font-bold text-xl text-navy-900">เฉลยละเอียดและคำอธิบายรายข้อ</h3>
                        <button onclick="resetExamUI()" class="bg-navy-900 text-white text-sm font-semibold px-4 py-2 rounded-xl">
                            <i class="fa-solid fa-rotate-right mr-1"></i> สอบใหม่อีกครั้ง
                        </button>
                    </div>
                    <div id="res-review-list" class="space-y-4"></div>
                </div>
            </div>
        </section>

        <!-- SECTION 5: SINGLE-QUESTION QUICK DRILL -->
        <section id="sec-drill" class="tab-section hidden max-w-3xl mx-auto space-y-6">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div>
                    <h2 class="text-2xl font-bold text-navy-900"><i class="fa-solid fa-bolt text-amber-500 mr-2"></i>ระบบฝึกสอบทีละข้อ (Quick Drill)</h2>
                    <p class="text-sm text-slate-600">เลือกระดับความยาก ตรวจคำตอบทันที พร้อมคำอธิบายภาษาไทยและสะสมคะแนน</p>
                </div>
                <div class="flex items-center gap-3">
                    <select id="drill-difficulty" onchange="loadDrillQuestion()" class="bg-white border border-slate-300 text-navy-900 font-semibold text-sm rounded-xl px-3 py-2 focus:ring-2 focus:ring-sky-500">
                        <option value="All">ทุกระดับ (All)</option>
                        <option value="Easy">ระดับง่าย (Easy)</option>
                        <option value="Medium">ระดับปานกลาง (Medium)</option>
                        <option value="Hard">ระดับยาก (Hard)</option>
                    </select>
                    <div class="bg-navy-900 text-sky-300 font-bold text-sm px-4 py-2 rounded-xl">
                        คะแนนรอบนี้: <span id="drill-session-points" class="text-white">0</span>
                    </div>
                </div>
            </div>

            <div class="glass-card rounded-2xl p-6 sm:p-8 space-y-5">
                <div class="flex items-center justify-between">
                    <span id="drill-meta-badge" class="bg-sky-100 text-sky-700 font-bold text-xs px-3 py-1 rounded-full">Reading - Part 5</span>
                    <span id="drill-diff-badge" class="bg-amber-100 text-amber-800 font-bold text-xs px-3 py-1 rounded-full">Medium</span>
                </div>

                <div id="drill-audio-box" class="hidden bg-skybrand-100 p-3.5 rounded-xl flex items-center justify-between">
                    <span class="text-xs font-semibold text-navy-900"><i class="fa-solid fa-headphones mr-1 text-sky-600"></i> ข้อสอบการฟัง (คลิกเพื่อฟังเสียง)</span>
                    <button onclick="playDrillAudio()" class="bg-navy-900 text-white text-xs px-4 py-1.5 rounded-lg hover:bg-navy-700">
                        <i class="fa-solid fa-volume-high mr-1"></i> เล่นเสียง
                    </button>
                </div>

                <div id="drill-passage" class="hidden bg-slate-50 p-4 rounded-xl border border-slate-200 text-sm text-slate-700 whitespace-pre-line"></div>
                <h3 id="drill-question-text" class="text-lg sm:text-xl font-bold text-navy-900 leading-relaxed">กำลังโหลดโจทย์...</h3>
                <div id="drill-options" class="space-y-3"></div>

                <div id="drill-feedback" class="hidden rounded-xl p-5 border space-y-2">
                    <div id="drill-feedback-title" class="font-bold text-base"></div>
                    <p id="drill-feedback-exp" class="text-sm leading-relaxed"></p>
                </div>

                <div class="pt-3 flex justify-end">
                    <button onclick="loadDrillQuestion()" class="bg-navy-900 hover:bg-navy-800 text-white font-bold px-6 py-3 rounded-xl shadow transition flex items-center gap-2">
                        ข้อถัดไป <i class="fa-solid fa-arrow-right"></i>
                    </button>
                </div>
            </div>
        </section>

        <!-- SECTION 6: PROGRESS TRACKING & ANALYTICS -->
        <section id="sec-progress" class="tab-section hidden space-y-6">
            <div>
                <h2 class="text-2xl font-bold text-navy-900"><i class="fa-solid fa-chart-line text-sky-500 mr-2"></i>วิเคราะห์พัฒนาการและจุดแข็ง-จุดอ่อน</h2>
                <p class="text-sm text-slate-600">ติดตามแนวโน้มคะแนนสอบ TOEIC และรับคำแนะนำบทเรียนที่เหมาะสมกับผลสอบของคุณ</p>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div class="lg:col-span-7 glass-card rounded-2xl p-6">
                    <h3 class="font-bold text-base text-navy-900 mb-4">กราฟพัฒนาการคะแนนสอบ TOEIC (Total / Listening / Reading)</h3>
                    <div class="h-72">
                        <canvas id="scoreHistoryChart"></canvas>
                    </div>
                </div>

                <div class="lg:col-span-5 glass-card rounded-2xl p-6">
                    <h3 class="font-bold text-base text-navy-900 mb-4">ความแม่นยำราย Part ล่าสุด (%)</h3>
                    <div class="h-72">
                        <canvas id="partBreakdownChart"></canvas>
                    </div>
                </div>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div class="glass-card rounded-2xl p-6 border-t-4 border-t-emerald-500">
                    <h4 class="font-bold text-navy-900 mb-3 flex items-center gap-2">
                        <i class="fa-solid fa-circle-check text-emerald-500"></i> จุดแข็งของคุณ (Strengths)
                    </h4>
                    <ul id="prog-strengths" class="space-y-2 text-sm text-slate-700"></ul>
                </div>

                <div class="glass-card rounded-2xl p-6 border-t-4 border-t-rose-500">
                    <h4 class="font-bold text-navy-900 mb-3 flex items-center gap-2">
                        <i class="fa-solid fa-triangle-exclamation text-rose-500"></i> Part ที่ควรปรับปรุง (Weaknesses)
                    </h4>
                    <ul id="prog-weaknesses" class="space-y-2 text-sm text-slate-700"></ul>
                </div>

                <div class="glass-card rounded-2xl p-6 border-t-4 border-t-sky-500 bg-skybrand-50/50">
                    <h4 class="font-bold text-navy-900 mb-3 flex items-center gap-2">
                        <i class="fa-solid fa-lightbulb text-sky-500"></i> บทเรียนแนะนำสำหรับคุณ
                    </h4>
                    <div id="prog-recommendations" class="space-y-3 text-sm"></div>
                </div>
            </div>
        </section>

    </main>

    <!-- FOOTER -->
    <footer class="bg-navy-900 text-sky-200/70 py-6 mt-12 border-t border-navy-800">
        <div class="max-w-7xl mx-auto px-4 text-center text-xs sm:text-sm">
            <p class="font-semibold text-white">TOEIC MASTER – Learn, Practice & Improve</p>
            <p class="mt-1">ออกแบบเพื่อการเรียนรู้และเตรียมความพร้อมสอบ TOEIC อย่างมีประสิทธิภาพ</p>
        </div>
    </footer>

    <!-- AUTHENTICATION MODAL -->
    <div id="auth-modal" class="fixed inset-0 bg-navy-900/75 backdrop-blur-sm z-50 hidden flex items-center justify-center p-4">
        <div class="bg-white rounded-2xl max-w-md w-full p-6 sm:p-8 shadow-2xl relative">
            <button onclick="closeAuthModal()" class="absolute top-4 right-4 text-slate-400 hover:text-navy-900">
                <i class="fa-solid fa-xmark text-xl"></i>
            </button>

            <div class="flex border-b border-slate-200 mb-6">
                <button id="tab-btn-login" onclick="switchAuthTab('login')" class="flex-1 pb-3 font-bold text-sm border-b-2 border-sky-500 text-navy-900">เข้าสู่ระบบ</button>
                <button id="tab-btn-register" onclick="switchAuthTab('register')" class="flex-1 pb-3 font-bold text-sm text-slate-400">สมัครสมาชิกใหม่</button>
            </div>

            <form id="form-login" onsubmit="handleLogin(event)" class="space-y-4">
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">อีเมล</label>
                    <input type="email" id="login-email" required value="demo@toeic.com" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-sky-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">รหัสผ่าน</label>
                    <input type="password" id="login-password" required value="demo123" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-sky-500">
                </div>
                <p class="text-[11px] text-slate-500 bg-skybrand-50 p-2.5 rounded-lg">
                    <i class="fa-solid fa-circle-info text-sky-500 mr-1"></i> บัญชีทดลองใช้งาน: <strong>demo@toeic.com</strong> / รหัสผ่าน: <strong>demo123</strong>
                </p>
                <button type="submit" class="w-full bg-navy-900 hover:bg-navy-800 text-white font-bold py-3 rounded-xl shadow transition">เข้าสู่ระบบ</button>
            </form>

            <form id="form-register" onsubmit="handleRegister(event)" class="hidden space-y-4">
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">ชื่อผู้ใช้งาน (Username)</label>
                    <input type="text" id="reg-username" required placeholder="เช่น Nattapong_900" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-sky-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">อีเมล</label>
                    <input type="email" id="reg-email" required placeholder="you@example.com" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-sky-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">รหัสผ่าน (อย่างน้อย 4 ตัวอักษร)</label>
                    <input type="password" id="reg-password" required minlength="4" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:ring-2 focus:ring-sky-500">
                </div>
                <div>
                    <label class="block text-xs font-semibold text-slate-600 mb-1">เป้าหมายคะแนน TOEIC</label>
                    <select id="reg-target" class="w-full px-4 py-2.5 rounded-xl border border-slate-300 text-sm">
                        <option value="500">500 คะแนน</option>
                        <option value="600">600 คะแนน</option>
                        <option value="700" selected>700 คะแนน</option>
                        <option value="800">800 คะแนน</option>
                        <option value="900">900 คะแนน</option>
                    </select>
                </div>
                <button type="submit" class="w-full bg-sky-500 hover:bg-sky-400 text-navy-900 font-bold py-3 rounded-xl shadow transition">สมัครสมาชิก</button>
            </form>
        </div>
    </div>

    <script>
        let state = {
            loggedIn: false,
            vocabWords: [],
            vocabCategory: 'All',
            vocabPage: 1,
            vocabPerPage: 18,
            flashcardIndex: 0,
            grammarTopics: [],
            activeGrammarId: 1,
            examQuestions: [],
            examAnswers: {},
            examCurrentIdx: 0,
            examTimerInterval: null,
            examSecondsLeft: 25 * 60,
            drillCurrentQuestion: null,
            drillSessionPoints: 0,
            drillAnswered: false,
            scoreChart: null,
            partChart: null
        };

        document.addEventListener('DOMContentLoaded', () => {
            switchTab('dashboard');
            refreshDashboard();
            loadVocabulary();
            loadGrammarTopics();
            loadDrillQuestion();
        });

        function switchTab(tabName) {
            document.querySelectorAll('.tab-section').forEach(el => el.classList.add('hidden'));
            document.getElementById('sec-' + tabName).classList.remove('hidden');

            document.querySelectorAll('.nav-btn').forEach(btn => btn.classList.remove('nav-active'));
            const activeBtn = document.getElementById('nav-' + tabName);
            if (activeBtn) activeBtn.classList.add('nav-active');

            if (tabName === 'dashboard' || tabName === 'progress') {
                refreshDashboard();
            }
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }

        function toggleMobileMenu() {
            document.getElementById('mobile-menu').classList.toggle('hidden');
        }

        function showToast(msg, isError = false) {
            const box = document.getElementById('toast-box');
            const icon = document.getElementById('toast-icon');
            document.getElementById('toast-msg').innerText = msg;
            icon.className = isError ? 'fa-solid fa-circle-exclamation text-rose-400 text-lg' : 'fa-solid fa-circle-check text-sky-400 text-lg';
            box.classList.remove('hidden');
            setTimeout(() => box.classList.add('hidden'), 3200);
        }

        function speakText(text) {
            if (!('speechSynthesis' in window)) {
                showToast('เบราว์เซอร์ของคุณไม่รองรับเสียงสังเคราะห์', true);
                return;
            }
            window.speechSynthesis.cancel();
            const utterance = new SpeechSynthesisUtterance(text);
            utterance.lang = 'en-US';
            utterance.rate = 0.92;
            window.speechSynthesis.speak(utterance);
        }

        function stopAudio() {
            if ('speechSynthesis' in window) window.speechSynthesis.cancel();
        }

        function openAuthModal() { document.getElementById('auth-modal').classList.remove('hidden'); }
        function closeAuthModal() { document.getElementById('auth-modal').classList.add('hidden'); }

        function switchAuthTab(tab) {
            if (tab === 'login') {
                document.getElementById('form-login').classList.remove('hidden');
                document.getElementById('form-register').classList.add('hidden');
                document.getElementById('tab-btn-login').className = 'flex-1 pb-3 font-bold text-sm border-b-2 border-sky-500 text-navy-900';
                document.getElementById('tab-btn-register').className = 'flex-1 pb-3 font-bold text-sm text-slate-400';
            } else {
                document.getElementById('form-login').classList.add('hidden');
                document.getElementById('form-register').classList.remove('hidden');
                document.getElementById('tab-btn-register').className = 'flex-1 pb-3 font-bold text-sm border-b-2 border-sky-500 text-navy-900';
                document.getElementById('tab-btn-login').className = 'flex-1 pb-3 font-bold text-sm text-slate-400';
            }
        }

        async function handleLogin(e) {
            e.preventDefault();
            const email = document.getElementById('login-email').value;
            const password = document.getElementById('login-password').value;
            const res = await fetch('/api/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            });
            const data = await res.json();
            if (res.ok) {
                closeAuthModal();
                showToast('ยินดีต้อนรับกลับ, ' + data.username);
                refreshDashboard();
                loadVocabulary();
            } else {
                showToast(data.error, true);
            }
        }

        async function quickDemoLogin() {
            document.getElementById('login-email').value = 'demo@toeic.com';
            document.getElementById('login-password').value = 'demo123';
            await handleLogin(new Event('submit'));
        }

        async function handleRegister(e) {
            e.preventDefault();
            const payload = {
                username: document.getElementById('reg-username').value,
                email: document.getElementById('reg-email').value,
                password: document.getElementById('reg-password').value,
                target_score: document.getElementById('reg-target').value
            };
            const res = await fetch('/api/auth/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            if (res.ok) {
                closeAuthModal();
                showToast('สมัครสมาชิกสำเร็จ! ยินดีต้อนรับ ' + data.username);
                refreshDashboard();
                loadVocabulary();
            } else {
                showToast(data.error, true);
            }
        }

        async function logoutUser() {
            await fetch('/api/auth/logout', { method: 'POST' });
            showToast('ออกจากระบบแล้ว');
            refreshDashboard();
            loadVocabulary();
        }

        async function refreshDashboard() {
            const res = await fetch('/api/user/dashboard');
            const data = await res.json();

            state.loggedIn = data.logged_in;
            document.getElementById('dash-vocab-total').innerText = `/ ${data.total_vocab} คำ`;

            if (data.logged_in) {
                document.getElementById('guest-banner').classList.add('hidden');
                document.getElementById('auth-login-btn').classList.add('hidden');
                const badge = document.getElementById('auth-user-badge');
                badge.classList.remove('hidden');
                badge.classList.add('flex');
                document.getElementById('nav-username').innerText = data.user.username;

                document.getElementById('dash-latest-score').innerText = data.stats.latest_score;
                document.getElementById('dash-exams-count').innerText = `ทำแบบทดสอบแล้ว ${data.stats.exams_taken} ครั้ง`;
                document.getElementById('dash-vocab-learned').innerText = data.stats.learned_vocab;
                const pct = Math.min(100, Math.round((data.stats.learned_vocab / data.total_vocab) * 100));
                document.getElementById('dash-vocab-bar').style.width = pct + '%';

                document.getElementById('dash-target-select').value = data.user.target_score;
                document.getElementById('dash-drill-score').innerText = data.user.drill_score;

                const diff = data.user.target_score - data.stats.latest_score;
                const goalStatus = document.getElementById('dash-goal-status');
                if (data.stats.latest_score >= data.user.target_score) {
                    goalStatus.innerText = 'บรรลุเป้าหมายแล้ว!';
                    goalStatus.className = 'text-xs font-bold text-emerald-700 bg-emerald-100 px-2.5 py-1 rounded';
                } else {
                    goalStatus.innerText = `อีก ${diff} คะแนน`;
                    goalStatus.className = 'text-xs font-semibold text-indigo-700 bg-indigo-100 px-2.5 py-1 rounded';
                }

                renderProgressAnalytics(data.exam_history);
            } else {
                document.getElementById('guest-banner').classList.remove('hidden');
                document.getElementById('auth-login-btn').classList.remove('hidden');
                document.getElementById('auth-user-badge').classList.add('hidden');
                document.getElementById('dash-latest-score').innerText = '0';
                document.getElementById('dash-vocab-learned').innerText = '0';
                document.getElementById('dash-vocab-bar').style.width = '0%';
                renderProgressAnalytics([]);
            }
        }

        async function updateTargetScore(val) {
            if (!state.loggedIn) {
                showToast('กรุณาเข้าสู่ระบบเพื่อบันทึกเป้าหมายคะแนน', true);
                return;
            }
            const res = await fetch('/api/user/target', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ target_score: val })
            });
            if (res.ok) {
                showToast(`ตั้งเป้าหมาย TOEIC ที่ ${val} คะแนนเรียบร้อย`);
                refreshDashboard();
            }
        }

        function renderProgressAnalytics(history) {
            const labels = history.length ? history.map((h, i) => `ครั้งที่ ${i + 1} (${h.taken_at})`) : ['ยังไม่มีประวัติสอบ'];
            const totalData = history.length ? history.map(h => h.total_score) : [0];
            const listenData = history.length ? history.map(h => h.listening_score) : [0];
            const readData = history.length ? history.map(h => h.reading_score) : [0];

            const ctx1 = document.getElementById('scoreHistoryChart').getContext('2d');
            if (state.scoreChart) state.scoreChart.destroy();
            state.scoreChart = new Chart(ctx1, {
                type: 'line',
                data: {
                    labels: labels,
                    datasets: [
                        { label: 'คะแนนรวม (Total)', data: totalData, borderColor: '#0A192F', backgroundColor: 'rgba(10, 25, 47, 0.1)', borderWidth: 3, tension: 0.3, fill: true },
                        { label: 'Listening', data: listenData, borderColor: '#0284C7', borderWidth: 2, tension: 0.3 },
                        { label: 'Reading', data: readData, borderColor: '#10B981', borderWidth: 2, tension: 0.3 }
                    ]
                },
                options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 990 } } }
            });

            const latestParts = history.length ? history[history.length - 1].part_scores : { "1": 0, "2": 0, "3": 0, "4": 0, "5": 0, "6": 0, "7": 0 };
            const partValues = [1, 2, 3, 4, 5, 6, 7].map(p => latestParts[String(p)] || 0);

            const ctx2 = document.getElementById('partBreakdownChart').getContext('2d');
            if (state.partChart) state.partChart.destroy();
            state.partChart = new Chart(ctx2, {
                type: 'bar',
                data: {
                    labels: ['Part 1', 'Part 2', 'Part 3', 'Part 4', 'Part 5', 'Part 6', 'Part 7'],
                    datasets: [{
                        label: 'ความแม่นยำ (%)',
                        data: partValues,
                        backgroundColor: partValues.map(v => v >= 70 ? '#10B981' : (v >= 50 ? '#0284C7' : '#F43F5E')),
                        borderRadius: 6
                    }]
                },
                options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 0, max: 100 } } }
            });

            const partNames = {
                1: "Part 1: Photographs (บรรยายภาพ)",
                2: "Part 2: Question-Response (ถาม-ตอบ)",
                3: "Part 3: Conversations (บทสนทนา)",
                4: "Part 4: Talks (การบรรยายสั้น)",
                5: "Part 5: Incomplete Sentences (ไวยากรณ์และคำศัพท์)",
                6: "Part 6: Text Completion (เติมคำในบทความ)",
                7: "Part 7: Reading Comprehension (การอ่านจับใจความ)"
            };

            const strengthsEl = document.getElementById('prog-strengths');
            const weakEl = document.getElementById('prog-weaknesses');
            const recEl = document.getElementById('prog-recommendations');

            if (!history.length) {
                strengthsEl.innerHTML = '<li class="text-slate-400">ทำแบบทดสอบจำลองเพื่อวิเคราะห์จุดแข็งของคุณ</li>';
                weakEl.innerHTML = '<li class="text-slate-400">ทำแบบทดสอบจำลองเพื่อค้นหาจุดที่ควรปรับปรุง</li>';
                recEl.innerHTML = '<p class="text-slate-600">แนะนำให้เริ่มต้นทบทวนคำศัพท์หมวด Business และทำข้อสอบจำลองชุดแรก</p>';
                return;
            }

            let strengths = [];
            let weaknesses = [];
            for (let p = 1; p <= 7; p++) {
                const sc = latestParts[String(p)] || 0;
                if (sc >= 70) strengths.push(`<li><strong>${partNames[p]}</strong> (${sc}%)</li>`);
                else weaknesses.push(`<li><strong>${partNames[p]}</strong> (${sc}%)</li>`);
            }

            strengthsEl.innerHTML = strengths.length ? strengths.join('') : '<li class="text-slate-500">ยังไม่มี Part ที่ได้คะแนนเกิน 70% สู้ต่อไป!</li>';
            weakEl.innerHTML = weaknesses.length ? weaknesses.join('') : '<li class="text-emerald-600 font-semibold">ยอดเยี่ยม! คุณทำได้เกิน 70% ทุก Part</li>';

            let recs = [];
            if ((latestParts["5"] || 0) < 70 || (latestParts["6"] || 0) < 70) {
                recs.push(`<div class="p-3 bg-white rounded-xl border border-sky-200"><strong class="text-navy-900 block">ทบทวน Grammar Part 5-6</strong><span class="text-xs text-slate-600">เน้นเรื่อง Parts of Speech, Tenses และ Conjunctions</span><button onclick="switchTab('grammar')" class="mt-2 text-xs text-sky-600 font-bold block hover:underline">ไปที่บทเรียน Grammar →</button></div>`);
            }
            if ((latestParts["7"] || 0) < 70) {
                recs.push(`<div class="p-3 bg-white rounded-xl border border-sky-200"><strong class="text-navy-900 block">เพิ่มคลังคำศัพท์ธุรกิจ</strong><span class="text-xs text-slate-600">ท่องศัพท์หมวด Office, Finance และ Customer Service เพื่ออ่าน Part 7 เร็วขึ้น</span><button onclick="switchTab('vocab')" class="mt-2 text-xs text-sky-600 font-bold block hover:underline">ไปที่คลังคำศัพท์ →</button></div>`);
            }
            if ((latestParts["3"] || 0) < 70 || (latestParts["4"] || 0) < 70) {
                recs.push(`<div class="p-3 bg-white rounded-xl border border-sky-200"><strong class="text-navy-900 block">ฝึกจับใจความการฟัง</strong><span class="text-xs text-slate-600">ฝึกทำโจทย์ Listening ทีละข้อเพื่อจับคีย์เวิร์ดสำคัญ</span><button onclick="switchTab('drill')" class="mt-2 text-xs text-sky-600 font-bold block hover:underline">ไปที่โหมดฝึกทีละข้อ →</button></div>`);
            }
            if (!recs.length) {
                recs.push(`<div class="p-3 bg-white rounded-xl border border-emerald-200"><strong class="text-emerald-700 block">พร้อมสำหรับระดับ 850+!</strong><span class="text-xs text-slate-600">ลองท้าทายตัวเองด้วยโจทย์ระดับ Hard ในโหมดฝึกทีละข้อ</span></div>`);
            }
            recEl.innerHTML = recs.join('');
        }

        function selectVocabCategory(cat) {
            state.vocabCategory = cat;
            state.vocabPage = 1;
            document.querySelectorAll('.cat-pill').forEach(btn => {
                if (btn.innerText === cat || (cat === 'All' && btn.innerText === 'ทั้งหมด')) {
                    btn.className = 'cat-pill active bg-sky-500 text-white px-3.5 py-1.5 rounded-full text-xs font-semibold';
                } else {
                    btn.className = 'cat-pill bg-slate-100 text-slate-700 hover:bg-sky-100 px-3.5 py-1.5 rounded-full text-xs font-semibold';
                }
            });
            loadVocabulary();
        }

        async function loadVocabulary() {
            const search = document.getElementById('vocab-search').value;
            const onlyFav = document.getElementById('vocab-fav-only').checked ? '1' : '0';
            const url = `/api/vocab?category=${encodeURIComponent(state.vocabCategory)}&search=${encodeURIComponent(search)}&favorites=${onlyFav}`;
            const res = await fetch(url);
            const data = await res.json();

            state.vocabWords = data.words;
            state.vocabPage = 1;
            state.flashcardIndex = 0;

            document.getElementById('vocab-count-label').innerText = `แสดงคำศัพท์ทั้งหมด ${data.total} คำ`;
            renderVocabGrid();
            renderFlashcard();
        }

        function renderVocabGrid() {
            const grid = document.getElementById('vocab-grid');
            const start = (state.vocabPage - 1) * state.vocabPerPage;
            const slice = state.vocabWords.slice(start, start + state.vocabPerPage);

            if (!slice.length) {
                grid.innerHTML = `<div class="col-span-full text-center py-12 text-slate-500">ไม่พบคำศัพท์ที่ค้นหา</div>`;
                document.getElementById('vocab-pagination').innerHTML = '';
                return;
            }

            grid.innerHTML = slice.map(w => `
                <div class="glass-card rounded-2xl p-5 flex flex-col justify-between hover:border-sky-400 transition">
                    <div>
                        <div class="flex items-start justify-between gap-2 mb-2">
                            <div>
                                <span class="text-[11px] font-semibold text-sky-600 bg-sky-50 px-2.5 py-0.5 rounded-full">${w.category}</span>
                                <h3 class="text-xl font-bold text-navy-900 mt-1 flex items-center gap-2">
                                    ${w.word}
                                    <button onclick="speakText('${w.word.replace(/'/g, "\\'")}')" class="text-sky-500 hover:text-navy-900 text-sm" title="ฟังเสียงอ่าน">
                                        <i class="fa-solid fa-volume-high"></i>
                                    </button>
                                </h3>
                                <p class="text-xs text-slate-500">[${w.phonetic}] • <span class="italic font-semibold text-navy-700">${w.pos}</span></p>
                            </div>
                            <button onclick="toggleVocabFlag(${w.id}, 'is_favorite')" class="text-lg ${w.is_favorite ? 'text-amber-400' : 'text-slate-300 hover:text-amber-400'}" title="บันทึกคำศัพท์โปรด">
                                <i class="fa-solid fa-star"></i>
                            </button>
                        </div>
                        <p class="text-base font-semibold text-navy-800 my-2">${w.meaning_th}</p>
                        <div class="bg-skybrand-50 p-3 rounded-xl text-xs space-y-1">
                            <p class="text-navy-900 font-medium">"${w.example_en}"</p>
                            <p class="text-slate-600">${w.example_th}</p>
                        </div>
                    </div>
                    <div class="mt-4 pt-3 border-t border-slate-100 flex justify-between items-center">
                        <button onclick="toggleVocabFlag(${w.id}, 'is_learned')" class="w-full py-1.5 rounded-lg text-xs font-semibold transition flex items-center justify-center gap-1.5 ${w.is_learned ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-600 hover:bg-sky-100 hover:text-sky-700'}">
                            <i class="fa-solid ${w.is_learned ? 'fa-circle-check' : 'fa-circle'}"></i>
                            ${w.is_learned ? 'เรียนแล้ว (Learned)' : 'ทำเครื่องหมายว่าเรียนแล้ว'}
                        </button>
                    </div>
                </div>
            `).join('');

            const totalPages = Math.ceil(state.vocabWords.length / state.vocabPerPage);
            const pagBox = document.getElementById('vocab-pagination');
            let pagHtml = '';
            if (totalPages > 1) {
                for (let p = 1; p <= Math.min(totalPages, 8); p++) {
                    pagHtml += `<button onclick="goVocabPage(${p})" class="px-2.5 py-1 rounded text-xs font-bold ${p === state.vocabPage ? 'bg-navy-900 text-white' : 'bg-white border border-slate-200 text-slate-700'}">${p}</button>`;
                }
                if (totalPages > 8) pagHtml += `<span class="text-xs text-slate-400 px-1">... (${totalPages})</span>`;
            }
            pagBox.innerHTML = pagHtml;
        }

        function goVocabPage(p) {
            state.vocabPage = p;
            renderVocabGrid();
        }

        async function toggleVocabFlag(vocabId, field) {
            if (!state.loggedIn) {
                showToast('กรุณาเข้าสู่ระบบเพื่อบันทึกคำศัพท์', true);
                openAuthModal();
                return;
            }
            const res = await fetch('/api/vocab/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ vocab_id: vocabId, field: field })
            });
            if (res.ok) {
                const data = await res.json();
                const wordObj = state.vocabWords.find(w => w.id === vocabId);
                if (wordObj) wordObj[field] = data.value;
                renderVocabGrid();
                showToast(field === 'is_favorite' ? 'อัปเดตรายการคำศัพท์โปรดแล้ว' : 'บันทึกความคืบหน้าคำศัพท์แล้ว');
            }
        }

        function setVocabView(mode) {
            if (mode === 'list') {
                document.getElementById('vocab-list-container').classList.remove('hidden');
                document.getElementById('vocab-flashcard-container').classList.add('hidden');
                document.getElementById('btn-vocab-list').className = 'px-4 py-2 rounded-lg text-sm font-semibold bg-navy-900 text-white';
                document.getElementById('btn-vocab-flash').className = 'px-4 py-2 rounded-lg text-sm font-semibold bg-white text-navy-900 border border-slate-300';
            } else {
                document.getElementById('vocab-list-container').classList.add('hidden');
                document.getElementById('vocab-flashcard-container').classList.remove('hidden');
                document.getElementById('btn-vocab-flash').className = 'px-4 py-2 rounded-lg text-sm font-semibold bg-navy-900 text-white';
                document.getElementById('btn-vocab-list').className = 'px-4 py-2 rounded-lg text-sm font-semibold bg-white text-navy-900 border border-slate-300';
                renderFlashcard();
            }
        }

        function renderFlashcard() {
            if (!state.vocabWords.length) return;
            const w = state.vocabWords[state.flashcardIndex];
            document.getElementById('flashcard-box').classList.remove('flipped');
            document.getElementById('fc-counter').innerText = `${state.flashcardIndex + 1} / ${state.vocabWords.length}`;
            document.getElementById('fc-cat').innerText = w.category;
            document.getElementById('fc-word').innerText = w.word;
            document.getElementById('fc-phonetic').innerText = `[${w.phonetic}]`;
            document.getElementById('fc-pos').innerText = w.pos;
            document.getElementById('fc-meaning').innerText = w.meaning_th;
            document.getElementById('fc-ex-en').innerText = `"${w.example_en}"`;
            document.getElementById('fc-ex-th').innerText = w.example_th;
        }

        function nextFlashcard() {
            if (!state.vocabWords.length) return;
            state.flashcardIndex = (state.flashcardIndex + 1) % state.vocabWords.length;
            renderFlashcard();
        }

        function prevFlashcard() {
            if (!state.vocabWords.length) return;
            state.flashcardIndex = (state.flashcardIndex - 1 + state.vocabWords.length) % state.vocabWords.length;
            renderFlashcard();
        }

        async function markFlashcardLearned() {
            if (!state.vocabWords.length) return;
            const w = state.vocabWords[state.flashcardIndex];
            if (!w.is_learned) {
                await toggleVocabFlag(w.id, 'is_learned');
            }
            nextFlashcard();
        }

        async function loadGrammarTopics() {
            const res = await fetch('/api/grammar');
            const data = await res.json();
            state.grammarTopics = data.topics;
            renderGrammarSidebar();
            selectGrammarTopic(1);
        }

        function renderGrammarSidebar() {
            const list = document.getElementById('grammar-topic-list');
            list.innerHTML = state.grammarTopics.map(t => `
                <button onclick="selectGrammarTopic(${t.id})" id="g-btn-${t.id}" class="w-full text-left px-4 py-3 rounded-xl text-sm font-semibold transition flex items-center justify-between ${t.id === state.activeGrammarId ? 'bg-navy-900 text-white shadow-md' : 'bg-white text-navy-900 border border-slate-200 hover:bg-sky-50'}">
                    <span>${t.title}</span>
                    <i class="fa-solid fa-chevron-right text-xs opacity-60"></i>
                </button>
            `).join('');
        }

        function selectGrammarTopic(id) {
            state.activeGrammarId = id;
            renderGrammarSidebar();
            const topic = state.grammarTopics.find(t => t.id === id);
            if (!topic) return;

            const box = document.getElementById('grammar-content-box');
            box.innerHTML = `
                <div class="space-y-6">
                    <div>
                        <span class="text-xs font-bold text-sky-600 uppercase tracking-wider">TOEIC Grammar Mastery</span>
                        <h3 class="text-2xl font-bold text-navy-900 mt-1">${topic.title}</h3>
                        <p class="text-slate-700 text-sm sm:text-base mt-3 leading-relaxed">${topic.summary}</p>
                    </div>

                    <div class="bg-skybrand-50 border border-skybrand-200 rounded-2xl p-5 space-y-2.5">
                        <h4 class="font-bold text-navy-900 text-sm"><i class="fa-solid fa-list-check text-sky-600 mr-1.5"></i> โครงสร้างและหลักการสำคัญ</h4>
                        <ul class="space-y-2 text-sm text-slate-800 list-disc pl-5">
                            ${topic.rules.map(r => `<li>${r}</li>`).join('')}
                        </ul>
                    </div>

                    <div class="space-y-2.5">
                        <h4 class="font-bold text-navy-900 text-sm"><i class="fa-solid fa-quote-left text-sky-600 mr-1.5"></i> ตัวอย่างประโยคในข้อสอบ</h4>
                        ${topic.examples.map(ex => `
                            <div class="p-3.5 rounded-xl bg-white border border-slate-200">
                                <p class="font-semibold text-navy-900 text-sm">${ex.en}</p>
                                <p class="text-xs text-slate-600 mt-1">${ex.th}</p>
                            </div>
                        `).join('')}
                    </div>

                    <div class="bg-amber-50 border-l-4 border-l-amber-500 p-4 rounded-r-xl">
                        <p class="text-xs sm:text-sm text-amber-900 font-medium"><i class="fa-solid fa-triangle-exclamation text-amber-500 mr-1.5"></i> ${topic.trap}</p>
                    </div>

                    <div class="pt-4 border-t border-slate-200 space-y-3">
                        <h4 class="font-bold text-base text-navy-900"><i class="fa-solid fa-pen-to-square text-sky-500 mr-1.5"></i> แบบฝึกหัดทดสอบความเข้าใจ</h4>
                        <p class="font-semibold text-navy-800 text-sm sm:text-base bg-slate-50 p-4 rounded-xl border border-slate-200">${topic.quiz.q}</p>
                        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                            ${topic.quiz.options.map((opt, idx) => `
                                <button onclick="checkGrammarQuiz(${topic.id}, ${idx}, this)" class="g-quiz-opt text-left px-4 py-3 rounded-xl border border-slate-300 text-sm font-medium hover:bg-sky-50 transition">
                                    (${String.fromCharCode(65 + idx)}) ${opt}
                                </button>
                            `).join('')}
                        </div>
                        <div id="g-quiz-result" class="hidden p-4 rounded-xl text-sm"></div>
                    </div>
                </div>
            `;
        }

        function checkGrammarQuiz(topicId, selectedIdx, btnEl) {
            const topic = state.grammarTopics.find(t => t.id === topicId);
            const resBox = document.getElementById('g-quiz-result');
            document.querySelectorAll('.g-quiz-opt').forEach(b => b.disabled = true);

            if (selectedIdx === topic.quiz.answer) {
                btnEl.classList.add('bg-emerald-100', 'border-emerald-500', 'text-emerald-900', 'font-bold');
                resBox.className = 'p-4 rounded-xl text-sm bg-emerald-50 border border-emerald-200 text-emerald-900';
                resBox.innerHTML = `<strong><i class="fa-solid fa-circle-check mr-1"></i> ถูกต้อง!</strong> ${topic.quiz.exp}`;
            } else {
                btnEl.classList.add('bg-rose-100', 'border-rose-500', 'text-rose-900');
                resBox.className = 'p-4 rounded-xl text-sm bg-rose-50 border border-rose-200 text-rose-900';
                resBox.innerHTML = `<strong><i class="fa-solid fa-circle-xmark mr-1"></i> ยังไม่ถูกต้อง!</strong> คำตอบที่ถูกคือ (${String.fromCharCode(65 + topic.quiz.answer)}) — ${topic.quiz.exp}`;
            }
            resBox.classList.remove('hidden');
        }

        async function startPracticeExam() {
            const res = await fetch('/api/exam/questions');
            const data = await res.json();
            state.examQuestions = data.questions;
            state.examAnswers = {};
            state.examCurrentIdx = 0;
            state.examSecondsLeft = 25 * 60;

            document.getElementById('exam-intro').classList.add('hidden');
            document.getElementById('exam-results').classList.add('hidden');
            document.getElementById('exam-active').classList.remove('hidden');

            startExamTimer();
            renderExamQuestion();
        }

        function startExamTimer() {
            clearInterval(state.examTimerInterval);
            state.examTimerInterval = setInterval(() => {
                state.examSecondsLeft--;
                if (state.examSecondsLeft <= 0) {
                    clearInterval(state.examTimerInterval);
                    submitPracticeExam();
                    return;
                }
                const mins = String(Math.floor(state.examSecondsLeft / 60)).padStart(2, '0');
                const secs = String(state.examSecondsLeft % 60).padStart(2, '0');
                document.getElementById('exam-timer').innerText = `${mins}:${secs}`;
            }, 1000);
        }

        function renderExamQuestion() {
            stopAudio();
            const q = state.examQuestions[state.examCurrentIdx];
            const total = state.examQuestions.length;

            document.getElementById('exam-part-badge').innerText = `${q.section} - Part ${q.part}`;
            document.getElementById('exam-q-counter').innerText = `ข้อที่ ${state.examCurrentIdx + 1} / ${total}`;

            const audioBox = document.getElementById('exam-audio-box');
            if (q.section === 'Listening' && q.audio_script) {
                audioBox.classList.remove('hidden');
            } else {
                audioBox.classList.add('hidden');
            }

            const passBox = document.getElementById('exam-passage-box');
            if (q.passage) {
                passBox.classList.remove('hidden');
                passBox.innerText = q.passage;
            } else {
                passBox.classList.add('hidden');
            }

            document.getElementById('exam-q-text').innerText = `${state.examCurrentIdx + 1}. ${q.question_text}`;

            const opts = [
                { key: 'A', text: q.option_a },
                { key: 'B', text: q.option_b },
                { key: 'C', text: q.option_c },
                { key: 'D', text: q.option_d }
            ];

            const savedAns = state.examAnswers[q.id];
            document.getElementById('exam-options-box').innerHTML = opts.map(o => `
                <button onclick="selectExamAnswer(${q.id}, '${o.key}')" class="w-full text-left p-4 rounded-xl border transition flex items-center gap-3 ${savedAns === o.key ? 'bg-sky-500 text-navy-900 border-sky-600 font-bold shadow' : 'bg-white border-slate-200 hover:bg-skybrand-50 text-navy-900'}">
                    <span class="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold ${savedAns === o.key ? 'bg-navy-900 text-white' : 'bg-slate-100 text-slate-700'}">${o.key}</span>
                    <span class="text-sm sm:text-base">${o.text}</span>
                </button>
            `).join('');

            document.getElementById('exam-nav-grid').innerHTML = state.examQuestions.map((item, idx) => {
                const answered = Boolean(state.examAnswers[item.id]);
                const activeRing = idx === state.examCurrentIdx ? 'ring-2 ring-navy-900' : '';
                return `<button onclick="jumpExamQuestion(${idx})" class="h-8 rounded-lg text-xs font-bold ${activeRing} ${answered ? 'bg-sky-500 text-white' : 'bg-slate-200 text-slate-700'}">${idx + 1}</button>`;
            }).join('');

            document.getElementById('btn-exam-prev').disabled = state.examCurrentIdx === 0;
            document.getElementById('btn-exam-next').disabled = state.examCurrentIdx === total - 1;
        }

        function playExamAudio() {
            const q = state.examQuestions[state.examCurrentIdx];
            if (q && q.audio_script) speakText(q.audio_script);
        }

        function selectExamAnswer(qid, optKey) {
            state.examAnswers[qid] = optKey;
            renderExamQuestion();
        }

        function navigateExamQuestion(delta) {
            const next = state.examCurrentIdx + delta;
            if (next >= 0 && next < state.examQuestions.length) {
                state.examCurrentIdx = next;
                renderExamQuestion();
            }
        }

        function jumpExamQuestion(idx) {
            state.examCurrentIdx = idx;
            renderExamQuestion();
        }

        async function submitPracticeExam() {
            clearInterval(state.examTimerInterval);
            stopAudio();

            const payload = {
                answers: state.examAnswers,
                question_ids: state.examQuestions.map(q => q.id)
            };

            const res = await fetch('/api/exam/submit', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();

            document.getElementById('exam-active').classList.add('hidden');
            document.getElementById('exam-results').classList.remove('hidden');

            document.getElementById('res-total-score').innerText = data.total_score;
            document.getElementById('res-listening-score').innerText = data.listening_score;
            document.getElementById('res-reading-score').innerText = data.reading_score;
            document.getElementById('res-listening-raw').innerText = `ถูก ${data.listening_raw} ข้อ`;
            document.getElementById('res-reading-raw').innerText = `ถูก ${data.reading_raw} ข้อ`;

            let msg = 'ระดับเริ่มต้น: หมั่นทบทวนคำศัพท์และไวยากรณ์พื้นฐานเพื่อเพิ่มคะแนน';
            if (data.total_score >= 800) msg = 'ยอดเยี่ยมระดับมืออาชีพ! คุณมีความพร้อมสูงมากสำหรับการสอบ TOEIC จริง';
            else if (data.total_score >= 600) msg = 'ทำได้ดีมาก! คุณผ่านเกณฑ์มาตรฐานบริษัทชั้นนำส่วนใหญ่แล้ว';
            document.getElementById('res-feedback-msg').innerText = msg;

            const partsGrid = document.getElementById('res-parts-grid');
            partsGrid.innerHTML = [1, 2, 3, 4, 5, 6, 7].map(p => {
                const pct = data.part_percentages[String(p)] || 0;
                const color = pct >= 70 ? 'text-emerald-600' : (pct >= 50 ? 'text-sky-600' : 'text-rose-600');
                return `
                    <div class="bg-skybrand-50 border border-skybrand-200 rounded-xl p-3 text-center">
                        <span class="text-xs font-bold text-slate-500 block">Part ${p}</span>
                        <span class="text-xl font-bold ${color}">${pct}%</span>
                    </div>
                `;
            }).join('');

            const reviewList = document.getElementById('res-review-list');
            reviewList.innerHTML = data.review.map((r, i) => `
                <div class="glass-card rounded-2xl p-5 border-l-4 ${r.is_correct ? 'border-l-emerald-500' : 'border-l-rose-500'} space-y-2">
                    <div class="flex items-center justify-between">
                        <span class="text-xs font-bold text-slate-500">ข้อที่ ${i + 1} (${r.section} - Part ${r.part})</span>
                        <span class="text-xs font-bold px-2.5 py-0.5 rounded-full ${r.is_correct ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'}">
                            ${r.is_correct ? 'ตอบถูก' : 'ตอบผิด'}
                        </span>
                    </div>
                    ${r.audio_script ? `<p class="text-xs bg-slate-100 p-2.5 rounded-lg text-slate-600"><strong>Audio Script:</strong> ${r.audio_script}</p>` : ''}
                    <p class="font-bold text-navy-900 text-sm sm:text-base">${r.question_text}</p>
                    <div class="text-xs sm:text-sm space-y-1">
                        <p>คำตอบของคุณ: <strong class="${r.is_correct ? 'text-emerald-600' : 'text-rose-600'}">${r.user_answer ? r.user_answer + ') ' + r.options[r.user_answer] : 'ไม่ได้ตอบ'}</strong></p>
                        <p>เฉลยที่ถูกต้อง: <strong class="text-emerald-700">${r.correct_option}) ${r.options[r.correct_option]}</strong></p>
                    </div>
                    <div class="bg-skybrand-50 p-3 rounded-xl text-xs sm:text-sm text-navy-800 mt-2">
                        <strong>คำอธิบาย:</strong> ${r.explanation_th}
                    </div>
                </div>
            `).join('');

            if (state.loggedIn) showToast('บันทึกคะแนนสอบลงในประวัติเรียบร้อยแล้ว!');
        }

        function resetExamUI() {
            document.getElementById('exam-results').classList.add('hidden');
            document.getElementById('exam-intro').classList.remove('hidden');
        }

        async function loadDrillQuestion() {
            stopAudio();
            state.drillAnswered = false;
            const diff = document.getElementById('drill-difficulty').value;
            const res = await fetch(`/api/drill/question?difficulty=${encodeURIComponent(diff)}`);
            const q = await res.json();
            state.drillCurrentQuestion = q;

            document.getElementById('drill-meta-badge').innerText = `${q.section} - Part ${q.part}`;
            const diffBadge = document.getElementById('drill-diff-badge');
            diffBadge.innerText = q.difficulty;
            diffBadge.className = q.difficulty === 'Easy' ? 'bg-emerald-100 text-emerald-800 font-bold text-xs px-3 py-1 rounded-full' :
                                  q.difficulty === 'Medium' ? 'bg-amber-100 text-amber-800 font-bold text-xs px-3 py-1 rounded-full' :
                                  'bg-rose-100 text-rose-800 font-bold text-xs px-3 py-1 rounded-full';

            const audioBox = document.getElementById('drill-audio-box');
            if (q.section === 'Listening' && q.audio_script) audioBox.classList.remove('hidden');
            else audioBox.classList.add('hidden');

            const passBox = document.getElementById('drill-passage');
            if (q.passage) {
                passBox.classList.remove('hidden');
                passBox.innerText = q.passage;
            } else {
                passBox.classList.add('hidden');
            }

            document.getElementById('drill-question-text').innerText = q.question_text;
            document.getElementById('drill-feedback').classList.add('hidden');

            const opts = [
                { key: 'A', text: q.option_a },
                { key: 'B', text: q.option_b },
                { key: 'C', text: q.option_c },
                { key: 'D', text: q.option_d }
            ];

            document.getElementById('drill-options').innerHTML = opts.map(o => `
                <button onclick="submitDrillAnswer('${o.key}', this)" class="drill-opt-btn w-full text-left p-4 rounded-xl border border-slate-200 bg-white hover:bg-skybrand-50 transition flex items-center gap-3">
                    <span class="w-8 h-8 rounded-lg bg-slate-100 text-navy-900 font-bold text-sm flex items-center justify-center">${o.key}</span>
                    <span class="text-sm sm:text-base font-medium text-navy-900">${o.text}</span>
                </button>
            `).join('');
        }

        function playDrillAudio() {
            if (state.drillCurrentQuestion && state.drillCurrentQuestion.audio_script) {
                speakText(state.drillCurrentQuestion.audio_script);
            }
        }

        async function submitDrillAnswer(selectedKey, btnEl) {
            if (state.drillAnswered) return;
            state.drillAnswered = true;

            const q = state.drillCurrentQuestion;
            const isCorrect = (selectedKey === q.correct_option);
            const fbBox = document.getElementById('drill-feedback');
            const fbTitle = document.getElementById('drill-feedback-title');
            const fbExp = document.getElementById('drill-feedback-exp');

            document.querySelectorAll('.drill-opt-btn').forEach(b => b.disabled = true);

            if (isCorrect) {
                btnEl.classList.add('bg-emerald-100', 'border-emerald-500');
                fbBox.className = 'rounded-xl p-5 border bg-emerald-50 border-emerald-300 text-emerald-950 space-y-2';
                fbTitle.innerHTML = `<i class="fa-solid fa-circle-check text-emerald-600 mr-1.5"></i> ยอดเยี่ยม! คำตอบถูกต้อง (+10 คะแนน)`;
                state.drillSessionPoints += 10;
                document.getElementById('drill-session-points').innerText = state.drillSessionPoints;

                await fetch('/api/drill/score', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ points: 10 })
                });
            } else {
                btnEl.classList.add('bg-rose-100', 'border-rose-500');
                fbBox.className = 'rounded-xl p-5 border bg-rose-50 border-rose-300 text-rose-950 space-y-2';
                fbTitle.innerHTML = `<i class="fa-solid fa-circle-xmark text-rose-600 mr-1.5"></i> ยังไม่ถูก! เฉลยที่ถูกต้องคือข้อ (${q.correct_option})`;
            }

            fbExp.innerText = q.explanation_th;
            fbBox.classList.remove('hidden');
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    """Renders the main TOEIC MASTER Single-Page Web Application."""
    return render_template_string(HTML_TEMPLATE)

init_db()

if __name__ == '__main__':
    print("=" * 65)
    print("TOEIC MASTER – Learn, Practice & Improve is running!")
    print("Open your browser and go to: http://127.0.0.1:5000")
    print("Demo Account: demo@toeic.com / demo123")
    print("=" * 65)
    app.run(debug=True, host='0.0.0.0', port=5000)
