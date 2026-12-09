# ==========================================
# THAI AI PROFESSIONAL v8.0 ACCURACY & DATA FIX
# ==========================================
import csv
import os
import shutil
import re
from datetime import datetime
from collections import Counter

# ==========================================
# 1. CONFIGURATION & GLOBAL VARIABLES
# ==========================================

VERSION = "THAI AI PROFESSIONAL v8.9 STREAMLIT HYBRID"
HISTORY_FILE = "history_thai.csv"
BACKUP_FILE = "history_thai.csv.bak"

LINE = "=" * 65
SUBLINE = "-" * 65

history = []
formulas = []

AI_SETTINGS = {
    "formula_weight": 1.00,
    "cross_weight": 0.90,
    "daily_weight": 1.50,  
    "echo_weight": 0.70,
    "recovery_weight": 0.60,
}

DAILY_NUMBERS = {
    "Monday": "5360249",
    "Tuesday": "7306481",
    "Wednesday": "6845902",
    "Thursday": "5078136",
    "Friday": "9627401",
    "Saturday": "8413657",
    "Sunday": "0465391",
}

DAY_MENU = {
    "1": "Monday",
    "2": "Tuesday",
    "3": "Wednesday",
    "4": "Thursday",
    "5": "Friday",
    "6": "Saturday",
    "7": "Sunday",
}

# ==========================================
# PERMANENT HYBRID DAILY ENGINE (FIXED)
# ==========================================
THAI_MONTHS = {
    "มกราคม": 1, "กุมภาพันธ์": 2, "มีนาคม": 3, "เมษายน": 4,
    "พฤษภาคม": 5, "มิถุนายน": 6, "กรกฎาคม": 7, "สิงหาคม": 8,
    "กันยายน": 9, "ตุลาคม": 10, "พฤศจิกายน": 11, "ธันวาคม": 12,
}

def infer_day_name(date_text):
    """แปลงวันที่จากรูปแบบไทย/อังกฤษ/ตัวเลขเป็นชื่อวันภาษาอังกฤษ"""
    text = str(date_text or "").strip()
    if not text:
        return ""

    # รูปแบบตัวเลข: DD/MM/YYYY หรือ DD-MM-YYYY (รองรับ พ.ศ.)
    m = re.search(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", text)
    if m:
        day, month, year = map(int, m.groups())
        if year >= 2400:
            year -= 543
        try:
            return datetime(year, month, day).strftime("%A")
        except ValueError:
            return ""

    # รูปแบบไทย เช่น 1 พฤศจิกายน 2569
    m = re.search(r"^(\d{1,2})\s+([^\s]+)\s+(\d{4})$", text)
    if m and m.group(2) in THAI_MONTHS:
        day, year = int(m.group(1)), int(m.group(3))
        if year >= 2400:
            year -= 543
        try:
            return datetime(year, THAI_MONTHS[m.group(2)], day).strftime("%A")
        except ValueError:
            return ""

    # รูปแบบ ISO YYYY-MM-DD
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y"):
        try:
            return datetime.strptime(text, fmt).strftime("%A")
        except ValueError:
            pass

    # ถ้าระบุชื่อวันภาษาอังกฤษมาแล้ว
    for day_name in DAY_MENU.values():
        if text.lower() == day_name.lower():
            return day_name
    return ""


def get_record_day(rec):
    """ใช้ชื่อวันที่ที่เชื่อถือได้ก่อน หากว่าง/Unknown ให้คำนวณจากวันที่งวด"""
    saved_day = str(rec.get("day", "") or "").strip()
    valid_days = set(DAY_MENU.values())
    if saved_day.title() in valid_days:
        return saved_day.title()
    return infer_day_name(rec.get("date", ""))


def _history_date_key(rec, fallback_index=0):
    """เรียงประวัติตามวันที่จริง; วันที่อ่านไม่ได้คงลำดับเดิมไว้"""
    raw = str(rec.get("date", "") or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
                "%d %B %Y", "%d %b %Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            return (1, datetime.strptime(raw, fmt).timestamp(), fallback_index)
        except ValueError:
            pass
    return (0, float(fallback_index), fallback_index)


def get_daily_components(day_name, history_data):
    """คืนค่า Static, Dynamic และ Hybrid แยกกัน"""
    static_val = DAILY_NUMBERS.get(day_name, "0000000")
    day_records = [
        (idx, rec) for idx, rec in enumerate(history_data)
        if get_record_day(rec).lower() == day_name.lower()
    ]
    day_records.sort(key=lambda item: _history_date_key(item[1], item[0]))
    day_records = [rec for _, rec in day_records]

    # Dynamic ต้องมาจากวันเดียวกันเท่านั้น ไม่มี fallback ไปใช้ทุกวัน
    dynamic_val = "-"
    if len(day_records) >= 3:
        digit_scores = Counter()
        total_records = len(day_records)
        for idx, rec in enumerate(day_records):
            recency_weight = 1.0 + (idx / max(total_records - 1, 1))
            draw_digits = safe_digits(rec.get("first", "")) + safe_digits(rec.get("back2", ""))
            for digit in draw_digits:
                digit_scores[digit] += 10 * recency_weight

        ranked_dynamic = sorted(
            "0123456789",
            key=lambda d: (-digit_scores[d], d)
        )
        dynamic_val = "".join(ranked_dynamic[:7])

        # Hybrid: คะแนนความถี่เฉพาะวัน + โบนัสตำแหน่งจาก Static
        hybrid_scores = Counter(digit_scores)
        for i, digit in enumerate(static_val):
            hybrid_scores[digit] += (7 - i) * 20
        ranked_hybrid = sorted(
            "0123456789",
            key=lambda d: (-hybrid_scores[d], d)
        )
        hybrid_val = "".join(ranked_hybrid[:7])
        status = f"Hybrid: Static + Dynamic ({len(day_records)} draws)"
    else:
        # ข้อมูลวันนั้นยังไม่ถึงเกณฑ์: ใช้ Static เท่านั้น
        hybrid_val = static_val
        status = f"Static only (ข้อมูลวันนั้น {len(day_records)}/3 งวด)"

    return {
        "static": static_val,
        "dynamic": dynamic_val,
        "hybrid": hybrid_val,
        "day_records": len(day_records),
        "status": status,
    }


def generate_hybrid_daily(day_name, history_data):
    return get_daily_components(day_name, history_data)["hybrid"]


def get_daily_numbers(day_name=None):
    if day_name is None:
        day_name = datetime.now().strftime("%A")
    details = get_daily_components(day_name, history)
    label = f"{day_name} ({details['status']})"
    return details["hybrid"], label


def select_daily_number(choice):
    choice = str(choice).strip().lower()
    if choice == "m":
        return "-", "Manual"
    day_name = DAY_MENU.get(choice)
    if day_name is None:
        return "-", "Manual"
    return get_daily_numbers(day_name)

# ==========================================
# 2. FILE MANAGEMENT (SAFE SAVE)
# ==========================================
def load_history():
    data = []
    if not os.path.exists(HISTORY_FILE): return data
    with open(HISTORY_FILE, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        for row in reader:
            data.append({
                "date": row.get("งวดหวยย้อนหลัง", "").strip(),
                "day": row.get("วัน", "").strip() or infer_day_name(row.get("งวดหวยย้อนหลัง", "")),
                "first": row.get("รางวัลที่ 1", "").strip(),
                "front3": row.get("เลขหน้า 3 ตัว", "").split(),
                "back3": row.get("เลขท้าย 3 ตัว", "").split(),
                "back2": row.get("เลขท้าย 2 ตัว", "").strip()
            })
    return data

def save_history():
    fieldnames = ["งวดหวยย้อนหลัง", "วัน", "รางวัลที่ 1", "เลขหน้า 3 ตัว", "เลขท้าย 3 ตัว", "เลขท้าย 2 ตัว"]
    tmp_file = HISTORY_FILE + ".tmp"
    
    try:
        with open(tmp_file, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for item in history:
                writer.writerow({
                    "งวดหวยย้อนหลัง": item.get("date", ""),
                    "วัน": item.get("day", ""),
                    "รางวัลที่ 1": item.get("first", ""),
                    "เลขหน้า 3 ตัว": " ".join(item.get("front3", [])),
                    "เลขท้าย 3 ตัว": " ".join(item.get("back3", [])),
                    "เลขท้าย 2 ตัว": item.get("back2", "")
                })
        
        if os.path.exists(HISTORY_FILE):
            shutil.copyfile(HISTORY_FILE, BACKUP_FILE)
            
        os.replace(tmp_file, HISTORY_FILE)
    except Exception as e:
        print(f"\n❌ เกิดข้อผิดพลาดในการบันทึกข้อมูล: {e}")

# ==========================================
# 3. UTILITIES & HELPERS
# ==========================================
def safe_int(value, default=0):
    try: return int(value)
    except: return default

def safe_digits(value):
    return "".join(ch for ch in str(value) if ch.isdigit())

def calculate_digit_accuracy(prediction, answer):
    prediction = safe_digits(prediction)
    answer = safe_digits(answer)
    p_counter = Counter(prediction)
    a_counter = Counter(answer)
    hit = sum((p_counter & a_counter).values())
    max_digit = max(len(prediction), len(answer))
    accuracy = round((hit / max_digit) * 100) if max_digit else 0
    return hit, accuracy

def calculate_score(result, answer):
    hit, _ = calculate_digit_accuracy(result, answer)
    return min(hit * 25, 100)

def format_result(value, mode="back3"):
    value = safe_digits(value)
    if mode == "first": return value.zfill(6)[-6:]
    if mode in ("front3", "back3"): return value.zfill(3)[-3:]
    if mode == "back2": return value.zfill(2)[-2:]
    return value

def get_target_digits(target, mode="back3"):
    target = safe_digits(target).zfill(6)
    if mode == "first": return target
    if mode == "front3": return target[:3]
    if mode == "back3": return target[-3:]
    if mode == "back2": return target[-2:]
    return target

# ==========================================
# 4. FORMULAS
# ==========================================
def formula_cross_multiply(number, mode="back3", daily_number="-"):
    target = get_target_digits(number, "first")[-4:]
    d1 = safe_int(target[0])
    d2 = safe_int(target[1])
    top_row = (d1 * d2 + 7) % 10
    bottom_row = (d1 + d2 + 3) % 10
    value = f"{top_row}{bottom_row}"
    return format_result(value, mode)

def formula1(target, mode="back3", daily_number="-"):
    digits = get_target_digits(target, "first")
    total_sum = sum(safe_int(x) for x in digits)
    val = (total_sum * 17 + safe_int(digits[-1]) * 23) % 1000
    return format_result(val, mode)

def formula2(number, mode="back3", daily_number="-"):
    a, b, c, d, e, f = map(safe_int, get_target_digits(number, "first"))
    val = (a * b) + (c * d) + (e * f)
    return format_result(val, mode)

def formula3(number, mode="back3", daily_number="-"):
    return format_result(sum(map(safe_int, get_target_digits(number, "first"))) * 111, mode)

def formula4(number, mode="back3", daily_number="-"):
    digits = list(map(safe_int, get_target_digits(number, "first")))
    value = sum(digits[:3]) * sum(digits[3:])
    if value == 0: return formula5(number, mode, daily_number)
    return format_result(value, mode)

def formula5(number, mode="back3", daily_number="-"):
    digits = [safe_int(x) for x in get_target_digits(number, "first")]
    score = Counter({x: c * 5 for x, c in Counter(digits).items()})
    for i in range(len(digits) - 1):
        score[(digits[i] + digits[i + 1]) % 10] += 2
        score[(digits[i] * digits[i + 1]) % 10] += 2
        score[abs(digits[i] - digits[i + 1])] += 1
    ranking = sorted(score.items(), key=lambda x: (-x[1], x[0]))
    length = {"first": 6, "front3": 3, "back3": 3, "back2": 2}.get(mode, 4)
    return "".join(str(d) for d, _ in ranking[:length]).zfill(length)

def formula6(number, mode="back3", daily_number="-"):
    d = list(map(safe_int, get_target_digits(number, "first")))
    return format_result((d[0] + d[2] + d[4]) * (d[1] + d[3] + d[5]), mode)

def formula7(number, mode="back3", daily_number="-"):
    d = list(map(safe_int, get_target_digits(number, "first")))
    return format_result((d[0] * 10 + d[1]) + (d[4] * 10 + d[5]), mode)

def formula8(number, mode="back3", daily_number="-"):
    return format_result(sum(map(safe_int, get_target_digits(number, "first"))) * 123, mode)

def formula9(number, mode="back3", daily_number="-"):
    d = list(map(safe_int, get_target_digits(number, "first")))
    return format_result(abs((d[0] * 100 + d[1] * 10 + d[2]) - (d[3] * 100 + d[4] * 10 + d[5])), mode)

def formula10(number, mode="back3", daily_number="-"):
    d = list(map(safe_int, get_target_digits(number, "first")))
    return format_result((d[0] * d[5]) + (d[1] * d[4]) + (d[2] * d[3]), mode)

def formula11(number, mode="back3", daily_number="-"):
    d = [safe_int(x) for x in get_target_digits(number, "first")]
    val = (d[0] * d[1] + d[4] * d[5]) % 1000
    return format_result(val, mode)

def formula12(number, mode="back3", daily_number="-"):
    d = [safe_int(x) for x in get_target_digits(number, "first")]
    b = (d[3] + d[4]) % 10
    return format_result(int(f"{b}{(b + 1) % 10}{(b + 2) % 10}{(b + 3) % 10}"), mode)

def formula13(number, mode="back3", daily_number="-"):
    d = [safe_int(x) for x in get_target_digits(number, "first")]
    return format_result((d[0] + d[2] + d[5]) * 9, mode)

def formula14(number, mode="back3", daily_number="-"):
    first_digits = get_target_digits(number, "first")
    f = safe_int(first_digits[5]) if len(first_digits) >= 6 else 0
    return format_result(int(f"{f}{f}{(f + 1) % 10}{(f + 1) % 10}"), mode)

def formula_neighbor(number, mode="back3", daily_number="-"):
    d = [safe_int(x) for x in get_target_digits(number, "first")]
    res_front = (d[5] - 1) % 10 if len(d) >= 6 else 0
    res_back = (d[3] + 2) % 10 if len(d) >= 4 else 0
    return format_result(int(f"{res_front}{res_back}{(res_back + 1) % 10}{(res_back + 2) % 10}"), mode)

formulas = [
    ("Formula 1", formula1), ("Formula 2", formula2), ("Formula 3", formula3),
    ("Formula 4", formula4), ("Formula 5", formula5), ("Formula 6", formula6),
    ("Formula 7", formula7), ("Formula 8", formula8), ("Formula 9", formula9),
    ("Formula 10", formula10), ("Formula 11", formula11), ("Formula 12", formula12),
    ("Formula 13", formula13), ("Formula 14", formula14), ("Formula Neighbor", formula_neighbor),
    ("Cross Multiply", formula_cross_multiply)
]

FORMULA_MAP = dict(formulas)
MODE_RESULT = {
    "first": lambda x: x.get("first", ""),
    "front3": lambda x: x.get("front3", [""])[0] if x.get("front3") else "",
    "back3": lambda x: x.get("back3", [""])[0] if x.get("back3") else "",
    "back2": lambda x: x.get("back2", ""),
}

# ==========================================
# 5. AI ENGINES & CORE ANALYSIS (ผูกระบบน้ำหนักแล้ว)
# ==========================================
def dynamic_formula_wrapper(func, target, mode, daily_number="-", pad_result=True):
    target = safe_digits(target).zfill(6)
    mode_length = {"first": 6, "front3": 3, "back3": 3, "back2": 2}
    length = mode_length.get(mode, 3)

    if daily_number and daily_number != "-":
        daily_digits = safe_digits(daily_number)
        if len(daily_digits) == 7:
            # ใช้เลข Daily ครบ 7 หลักกับฐาน 6 หลัก:
            # 5 ตำแหน่งแรกจับคู่ตรงตำแหน่ง และพับ 2 หลักสุดท้ายรวมในตำแหน่งที่ 6
            daily_for_base = daily_digits[:5] + str(
                (safe_int(daily_digits[5]) + safe_int(daily_digits[6])) % 10
            )
        else:
            daily_for_base = (daily_digits + "0" * 6)[:6]

        blended_target = []
        for i in range(6):
            blended_target.append(
                str((safe_int(target[i]) + safe_int(daily_for_base[i])) % 10)
            )
        target = "".join(blended_target)

    st = target if mode == "first" else target[:3].zfill(6) if mode == "front3" else target[-3:].zfill(6) if mode == "back3" else target[-2:].zfill(6)

    try: 
        result = func(st, mode, daily_number)
    except TypeError:
        try: 
            result = func(st, mode)
        except TypeError: 
            result = func(st)

    result_digits = safe_digits(result)
    if pad_result:
        return result_digits.zfill(length)[-length:]
    return result_digits[-length:] if length < 6 else result_digits

def analyse_formulas(mode="back3", target_number=None, daily_number="-"):
    """ประเมินย้อนหลังโดยใช้เฉพาะข้อมูลที่มีอยู่ก่อนงวดเป้าหมาย"""
    results = []
    get_result = MODE_RESULT.get(mode, MODE_RESULT["back3"])
    test_range = min(len(history) - 1, 70)
    target_history = history[-(test_range + 1):] if test_range > 0 else history
    f_weight = AI_SETTINGS.get("formula_weight", 1.0)
    c_weight = AI_SETTINGS.get("cross_weight", 0.9)

    for name, func in formulas:
        classic_score = weighted_score = 0
        h100 = h75 = h50 = h25 = valid = 0
        current_weight = c_weight if name == "Cross Multiply" else f_weight

        for index in range(len(target_history) - 1):
            current_rec = target_history[index]
            next_rec = target_history[index + 1]
            nxt_res = get_result(next_rec)
            if nxt_res == "":
                continue
            valid += 1

            # คำนวณ Daily Number จากข้อมูลก่อนงวดเป้าหมายเท่านั้น
            prediction_daily = "-"
            next_day = get_record_day(next_rec)
            if next_day:
                prior_history = target_history[:index + 1]
                prediction_daily = get_daily_components(
                    next_day, prior_history
                )["hybrid"]

            prediction = dynamic_formula_wrapper(
                func, current_rec.get("first", ""), mode, prediction_daily
            )
            pt = calculate_score(prediction, nxt_res)
            classic_score += pt
            weighted_score += (pt * (index + 1)) * current_weight
            if pt == 100:
                h100 += 1
            elif pt >= 75:
                h75 += 1
            elif pt >= 50:
                h50 += 1
            elif pt >= 25:
                h25 += 1

        percent = (classic_score / (valid * 100) * 100) if valid else 0
        results.append((weighted_score, classic_score, percent, name,
                        h100, h75, h50, h25))
    return sorted(results, key=lambda x: (-x[0], -x[1], -x[2]))


def get_best_prediction(mode, target_number, daily_number="-"):
    results = analyse_formulas(mode=mode, target_number=target_number, daily_number=daily_number)
    length = {"first": 6, "front3": 3, "back3": 3, "back2": 2}.get(mode, 3)
    if not results: return "-" * length
    return dynamic_formula_wrapper(FORMULA_MAP[results[0][3]], target_number, mode, daily_number)[-length:].zfill(length)

# ==========================================
# 6. UI & MENUS
# ==========================================
def show_dashboard():
    daily_value, day_name = get_daily_numbers()

    print("\n" + LINE)
    print("🧠 THAI AI PROFESSIONAL v8.0 ACCURACY & DATA FIX")
    print(f"Version : {VERSION}")
    print(f"⚙️ Daily Engine Mode : Permanent Hybrid (Static + Dynamic)")
    print(LINE)
    print(f"📚 History Records : {len(history)}")
    print(f"🧮 Formula Loaded  : {len(formulas)}")
    print(f"📅 Today           : {day_name}")
    today_name = datetime.now().strftime("%A")
    daily_details = get_daily_components(today_name, history)
    print(f"🔢 Static Daily    : {daily_details['static']}")
    print(f"🔢 Dynamic Daily   : {daily_details['dynamic']}")
    print(f"🔢 Active Hybrid   : {daily_value}\n")

    if not history:
        print("⚠️ Database Status : EMPTY")
        print(LINE)
        return

    latest = history[-1]
    print(f"📌 Latest Draw     : {latest.get('date', '')}")
    print(f"🎯 First Prize     : {latest.get('first', '')}")
    print(f"🔹 Front3          : {' '.join(latest.get('front3', []))}")
    print(f"🔸 Back3           : {' '.join(latest.get('back3', []))}")
    print(f"⭐ Back2           : {latest.get('back2', '')}")

    print("\n✅ Database Status : HEALTHY")
    print(LINE)

MENU_ITEMS = [
    ("1", "เพิ่มผลรางวัลงวดใหม่"),
    ("2", "แสดงข้อมูลย้อนหลัง"),
    ("3", "ลบข้อมูล"),
    ("4", "วิเคราะห์สูตร"),
    ("5", "📊 ตรวจสอบความแม่นยำเลขไหล (Echo Backtest)"),
    ("6", "ตรวจสอบสถานะระบบ AI"),
    ("7", "Cyclic Echo Engine"),
    ("8", "All-in-One Master Report"),
    ("9", "⚙️ ตั้งค่าน้ำหนัก AI (Weight Settings)"),
    ("10", "📈 รันระบบทดสอบย้อนหลัง (Backtest)"),
    ("11", "🔢 รวมความถี่เลขจาก 15 สูตร (15-Formula Frequency Engine)"),
    ("0", "ออกจากโปรแกรม"),
]

def show_menu():
    print(f"\n{LINE}")
    print("========== THAI AI PROFESSIONAL v7.8 ==========")
    for key, title in MENU_ITEMS:
        print(f"{key}. {title}")
    return input("\nเลือกเมนู : ").strip()

def show_history():
    print("\n" + LINE)
    print("📚 ประวัติผลสลากกินแบ่งรัฐบาล")
    print(LINE)
    if not history:
        print("❌ ไม่มีข้อมูล\n" + LINE)
        return
    print(f"{'ลำดับ':<6}{'งวดวันที่':<18}{'รางวัลที่ 1':<10}{'หน้า 3 ตัว':<15}{'ท้าย 3 ตัว':<15}{'ท้าย 2 ตัว'}")
    print(SUBLINE)
    for index, item in enumerate(history, start=1):
        print(f"{index:<6}{item.get('date', ''):<18}{item.get('first', ''):<10}{'/'.join(item.get('front3', [])):<15}{'/'.join(item.get('back3', [])):<15}{item.get('back2', '')}")
    print(SUBLINE)
    print(f"รวมทั้งหมด {len(history)} งวด")
# ==========================================
# ⚠️ SMART PENALTY HELPER (เช็คการพลาดติดกันของสูตร)
# ==========================================
def get_formula_miss_streak(formula_name, mode, history_data):
    if len(history_data) < 5:
        return 0
        
    streak = 0
    check_range = min(len(history_data) - 1, 10) # เช็คย้อนหลังเต็มที่ 10 งวด
    
    # ย้อนเช็คทีละงวดจากปัจจุบันกลับไปในอดีต
    for i in range(len(history_data) - 1, len(history_data) - check_range - 1, -1):
        past_draw = history_data[i]
        past_base = history_data[i-1].get("first", "")
        ans = past_draw.get(mode, "")
        
        # ปรับรูปแบบคำตอบให้ตรงกับโหมด (เช่น ถ้าเป็น first ให้เช็คแค่ 2 ตัวท้ายบน)
        if mode == "first": 
            ans = ans[-2:] if ans else ""
        elif mode == "back2":
            ans = past_draw.get("back2", "")
            
        if not ans: continue
            
        pred = dynamic_formula_wrapper(FORMULA_MAP[formula_name], past_base, mode, "-")
        hits = [d for d in pred if d in ans]
        
        if not hits:
            streak += 1 # ถ้าไม่เข้าเลย นับเพิ่ม 1
        else:
            break # ถ้าเจอว่าเข้าเป้า ให้หยุดนับทันที
            
    return streak
# ==========================================
# 7. ALL-IN-ONE MASTER REPORT (MERGED DISPLAY)
# ==========================================
def menu_all_in_one_report():
    if not history:
        print("❌ ไม่มีข้อมูลในฐานข้อมูล (History ว่างเปล่า)")
        return

    db_target = history[-1].get("first", "")
    print(f"\n💡 เลขฐานล่าสุดในคลังข้อมูลคือ: {db_target} (งวด {history[-1].get('date', '')})")
    user_input = input("ป้อนเลข 6 หลักงวดล่าสุดเอง (หรือกด Enter เพื่อใช้เลขจากคลังข้อมูล): ").strip()
    if user_input and (len(user_input) != 6 or not user_input.isdigit()):
        print("❌ ต้องเป็นเลข 6 หลักเท่านั้น")
        return
    target_number = db_target if not user_input else user_input

    print("\n----------------------------------------\n📅 เลือกเลขประจำงวด\n1. วันจันทร์\n2. วันอังคาร\n3. วันพุธ\n4. วันพฤหัสบดี\n5. วันศุกร์\n6. วันเสาร์\n7. วันอาทิตย์\nm. ไม่ใช้เลขประจำงวด\n----------------------------------------")
    daily_choice = input("เลือกเมนู (1-7 หรือ m): ").strip().lower()
    daily_number, day_name = select_daily_number(daily_choice)
    if daily_choice in DAY_MENU:
        daily_details = get_daily_components(DAY_MENU[daily_choice], history)
        print("\\n📅 DAILY NUMBER CHECK")
        print(f"   Static  : {daily_details['static']}")
        print(f"   Dynamic : {daily_details['dynamic']}")
        print(f"   Hybrid  : {daily_details['hybrid']}")
        print(f"   Source  : {daily_details['status']}")

    # --- Calculations ---
    analysis = {m: analyse_formulas(m, target_number, daily_number) for m in ["first", "front3", "back3", "back2"]}
    
    # 2D Target
    results_back2 = analysis["back2"] if analysis["back2"] else []
    best_2d_name = results_back2[0][3] if results_back2 else "-"
    best_2d_pred = get_best_prediction("back2", target_number, daily_number)
    
    # First Prize Predict
    first_best_pred = get_best_prediction("first", target_number, daily_number)

    # ==========================================
    # คำนวณแบบผสมวัน (Day Filtered)
    # ==========================================
    f1_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 1"], target_number, "back3", daily_number)
    f2_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 2"], target_number, "back3", daily_number)
    f3_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 3"], target_number, "back3", daily_number)
    f4_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 4"], target_number, "back3", daily_number)
    f5_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 5"], target_number, "back3", daily_number) 
    f9_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 9"], target_number, "back3", daily_number) 
    f11_res = dynamic_formula_wrapper(FORMULA_MAP["Formula 11"], target_number, "front3", daily_number)
    cross_res = dynamic_formula_wrapper(FORMULA_MAP["Cross Multiply"], target_number, "back3", daily_number)

    # ==========================================
    # คำนวณแบบดิบ (Raw Math - ไม่ผสมวัน)
    # ==========================================
    f1_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 1"], target_number, "back3", "-")
    f2_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 2"], target_number, "back3", "-")
    f3_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 3"], target_number, "back3", "-")
    f4_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 4"], target_number, "back3", "-")
    f5_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 5"], target_number, "back3", "-") 
    f9_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 9"], target_number, "back3", "-") 
    f11_raw = dynamic_formula_wrapper(FORMULA_MAP["Formula 11"], target_number, "front3", "-")
    cross_raw = dynamic_formula_wrapper(FORMULA_MAP["Cross Multiply"], target_number, "back3", "-")

    # Dynamic Targeting (Top 2)
    front3_top = analysis["front3"][:2] if analysis["front3"] else []
    back3_top = analysis["back3"][:2] if analysis["back3"] else []

    f3_names = [x[3] for x in front3_top]
    f3_preds = [dynamic_formula_wrapper(FORMULA_MAP[n], target_number, "front3", daily_number) for n in f3_names]
    
    b3_names = [x[3] for x in back3_top]
    b3_preds = [dynamic_formula_wrapper(FORMULA_MAP[n], target_number, "back3", daily_number) for n in b3_names]
    
    str_f3_names = ", ".join([n.replace("Formula ", "F").replace("Neighbor", "Neigh") for n in f3_names]) if f3_names else "-"
    str_f3_preds = " - ".join(f3_preds) if f3_preds else "-"
    
    str_b3_names = ", ".join([n.replace("Formula ", "F").replace("Neighbor", "Neigh") for n in b3_names]) if b3_names else "-"
    str_b3_preds = " - ".join(b3_preds) if b3_preds else "-"

    # ==========================================
    # ⚡️ ดึงเลขเด่นและประยุกต์ใช้ SMART PENALTY
    # ==========================================
    top_backtest_formulas = [x[3] for x in analysis["first"][:3]] if analysis["first"] else []
    
    pool_digits = []
    penalty_logs = []
    
    for f_name in top_backtest_formulas:
        miss_streak = get_formula_miss_streak(f_name, "first", history)
        pred = dynamic_formula_wrapper(FORMULA_MAP[f_name], target_number, "first", daily_number)
        
        if miss_streak >= 4:
            penalty_logs.append(f"║ 🎯 {f_name:<18}: [{pred}] 🚫 แบนทิ้ง (พลาดติด {miss_streak} งวด)")
        elif miss_streak == 3:
            penalty_logs.append(f"║ 🎯 {f_name:<18}: [{pred}] ⚠️ ลดน้ำหนัก 50% (พลาด 3 งวด)")
            pool_digits.extend(list(pred)) 
        elif miss_streak >= 1:
            penalty_logs.append(f"║ 🎯 {f_name:<18}: [{pred}] 🟡 รอ Rebound (พลาด {miss_streak} งวด)")
            pool_digits.extend(list(pred) * 2) 
        else:
            penalty_logs.append(f"║ 🎯 {f_name:<18}: [{pred}] 🟢 เดินดี (เพิ่งเข้าเป้า)")
            pool_digits.extend(list(pred) * 2) 
            
    most_common_digits = [d for d, count in Counter(pool_digits).most_common(5)]
    backtest_pool_str = ", ".join(sorted(most_common_digits)) if most_common_digits else "-"

    # 2. ข้อมูลจากสมองซีกขวา (Echo Engine)
    echo_core_digits = get_echo_core(history)
    echo_core_str = ", ".join(echo_core_digits)

    # 3. 🔥 ผสานข้อมูลเพื่อหา "เลขชนสุดยอด (Super Core)"
    super_core_digits = sorted(list(set(most_common_digits) & set(echo_core_digits)))
    if super_core_digits:
        super_core_str = " - ".join(super_core_digits)
    else:
        super_core_str = "ไม่มีเลขชน (ระวังเลขสวิง/หาม)"

    # 4. 🎯 ระบบจับคู่เลขชนอัตโนมัติ (Super 2D Pairings)
    super_core_pairs = []
    if len(super_core_digits) >= 2:
        for i in range(len(super_core_digits)):
            for j in range(i + 1, len(super_core_digits)):
                super_core_pairs.append(f"{super_core_digits[i]}{super_core_digits[j]}")
    elif len(super_core_digits) == 1:
        core_val = super_core_digits[0]
        super_core_pairs.append(f"{core_val}{core_val}")
        for d in most_common_digits:
            if d != core_val and len(super_core_pairs) < 4:
                super_core_pairs.append(f"{core_val}{d}")
                
    super_core_pairs_str = " - ".join(super_core_pairs) if super_core_pairs else "งดลงทุน/รอข้อมูลเพิ่ม"

    # ==========================================
    # กู้คืนตัวแปรที่หายไป (Flow & Unified)
    # ==========================================
    last_draw = history[-1].get("first", "") + history[-1].get("back2", "")
    flow_digits = [d for d in "0123456789" if d in last_draw][:3]
    flow_str = " - ".join(flow_digits) if flow_digits else "1 - 5"
    doubles_list = ["11", "55", "66", "00", "77", "99"]

    unified = list(dict.fromkeys(list(first_best_pred)))
    for d in target_number + "0123456789":
        if len(unified) >= 6: break
        if d not in unified: unified.append(d)
    u_6d = "".join(unified[:6])

    # ==========================================
    # ส่วนแสดงผล (พิมพ์ออกมาแบบหน้าเดียวจบสวยงาม)
    # ==========================================
    print(f"\n╔══════════════════════════════════════════════════════════════════╗")
    print(f"║ ⚙️ Active Daily Number Used : {daily_number} ({day_name})")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🏆 วิเคราะห์เจาะเน้นพิเศษ 8 สูตร (เปรียบเทียบ: สถิติดิบ vs ผสมวัน)")
    print(f"║ ────────────────────────────────────────────────────────────────")
    print(f"║ 🎯 สูตรที่ 1 (ผันแปร)     : ดิบ [{f1_raw}]    | ผสมวัน [{f1_res}] (เด่น 2 ตัว: {f1_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 2 (คูณคู่)       : ดิบ [{f2_raw}]    | ผสมวัน [{f2_res}] (เด่น 2 ตัว: {f2_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 3 (กำลัง111)   : ดิบ [{f3_raw}]    | ผสมวัน [{f3_res}] (เด่น 2 ตัว: {f3_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 4 (F4)        : ดิบ [{f4_raw}]    | ผสมวัน [{f4_res}] (เด่น 2 ตัว: {f4_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 5 (F5)        : ดิบ [{f5_raw}]    | ผสมวัน [{f5_res}] (เด่น 2 ตัว: {f5_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 9 (F9)        : ดิบ [{f9_raw}]    | ผสมวัน [{f9_res}] (เด่น 2 ตัว: {f9_res[-2:]})")
    print(f"║ 🎯 สูตรที่ 11 (น่าจะเป็น)  : ดิบ [{f11_raw}]    | ผสมวัน [{f11_res}] (หน้า 3 ตัว: {f11_res})")
    print(f"║ 🎯 สูตรคูณไขว้ (Cross)   : ดิบ [{cross_raw}]    | ผสมวัน [{cross_res}] (เด่น 2 ตัว: {cross_res[-2:]})")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🎯 กลุ่มเด่น \"หน้า 3 ตัว\" (อิงสถิติ: {str_f3_names:<12}) : {str_f3_preds}")
    print(f"║ 🎯 กลุ่มเด่น \"ท้าย 3 ตัว\" (อิงสถิติ: {str_b3_names:<12}) : {str_b3_preds}")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🏆 เจาะลึกสถานะสูตรแชมป์ (⚡️ Smart Penalty System Active)")
    print(f"║ ────────────────────────────────────────────────────────────────")
    for log in penalty_logs:
        print(log)
    print(f"║")
    print(f"║ 📈 เลขเด่นสมการคณิตศาสตร์ (Backtest)  : [{backtest_pool_str}]")
    print(f"║ 🔄 เลขเด่นพฤติกรรมเลขไหล (Echo Core)  : [{echo_core_str}]")
    print(f"║ 🔥 เลขชนสุดยอด (SUPER CORE)         : [ {super_core_str} ]")
    print(f"║ 🎯 วินคู่ชุดเด็ด (Super 2D Pairings)    : [ {super_core_pairs_str} ]")
    print(f"║ ────────────────────────────────────────────────────────────────")
    print(f"║ 🔥 กลุ่มเลขไหล (Flow Digits) : {flow_str}")
    print(f"║ 🔁 กลุ่มเลขเบิ้ล / หาม (Doubles): {' - '.join(doubles_list[:3])}")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🏆 รางวัลที่ 1 & ภาพรวม AI")
    print(f"║ ────────────────────────────────────────────────────────────────")
    print(f"║ 🎯 Formula Prediction     : {first_best_pred}")
    print(f"║ 💎 Unified Pool           : {' • '.join(unified[:6])}")
    print(f"║    🎯 ชุด 3 ตัวท้ายบน        : {u_6d[3:6]}")
    print(f"║    🎯 ชุด 2 ตัว (2D) บน     : {u_6d[4:6]}")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🏆 สรุปเลขท้าย 2 ตัว (ล่าง)")
    print(f"║ ────────────────────────────────────────────────────────────────")
    print(f"║ 🎯 AI Best 2D (จาก {best_2d_name:<11}) : {best_2d_pred}")
    print(f"║ 📋 Backup (ตัวเสริม)          : {f1_res[-2:]} - {f2_res[-2:]} - {f3_res[-2:]} - {f4_res[-2:]} - {f5_res[-2:]} - {f9_res[-2:]}")
    print(f"║ 🔁 Double Reserve           : {' - '.join(doubles_list[:3])}")
    print(f"╚══════════════════════════════════════════════════════════════════╝\n")

    return target_number, daily_number

# ==========================================
# 🔢 15-FORMULA FREQUENCY SUMMARY (MENU 8)
# ==========================================
def print_combined_15_formula_digits(target, daily_number="-"):
    """นับความถี่จากผล 4 หลักของ 15 สูตร รวมเป็น 60 หลัก"""
    core_formulas = [(name, func) for name, func in formulas
                     if name != "Cross Multiply"][:15]
    all_digits = []
    formula_results = []

    for name, func in core_formulas:
        result = safe_digits(dynamic_formula_wrapper(
            func, target, "first", daily_number, pad_result=False
        ))
        # ใช้ 4 หลักท้ายต่อสูตร: 15 สูตร x 4 หลัก = 60 หลัก
        four_digits = result[-4:].zfill(4)
        formula_results.append((name, four_digits))
        all_digits.extend(four_digits)

    frequency = Counter(all_digits)
    ranked = sorted("0123456789",
                    key=lambda digit: (-frequency[digit], digit))
    top_six = ranked[:6]

    print("\\n" + LINE)
    print("ความถี่ของตัวเลขที่ปรากฏในผลคำนวณ 60 หลัก")
    print(f"เลขฐาน: {target} | Daily Number: {daily_number}")
    print(f"จำนวนสูตร: {len(formula_results)} | จำนวนหลักที่นำมานับ: {len(all_digits)}")
    print(LINE)

    # แสดงเฉพาะ 6 อันดับแรกในรูปแบบการ์ดตัวเลขตามภาพตัวอย่าง
    card_width = 13
    top_line = " ".join(f"┌{'─' * (card_width-2)}┐" for _ in top_six)
    digit_line = " ".join(f"│{digit:^{card_width-2}}│" for digit in top_six)
    count_line = " ".join(
        f"│{str(frequency[digit] ) + ' ครั้ง':^{card_width-2}}│"
        for digit in top_six
    )
    bottom_line = " ".join(f"└{'─' * (card_width-2)}┘" for _ in top_six)
    print(top_line)
    print(digit_line)
    print(count_line)
    print(bottom_line)
    print(LINE)



def print_15_formula_frequency_summary(target, daily_number="-"):
    """สรุปความถี่ดิบ/ผสมวันจาก Formula 1-14 + Neighbor"""
    core_formulas = [(name, func) for name, func in formulas
                     if name != "Cross Multiply"]
    raw_digit, mix_digit = Counter(), Counter()
    raw_support, mix_support = Counter(), Counter()
    raw_pairs, mix_pairs = Counter(), Counter()
    raw_pair_support, mix_pair_support = Counter(), Counter()
    raw_triples, mix_triples = Counter(), Counter()
    raw_triple_support, mix_triple_support = Counter(), Counter()
    raw_outputs, mix_outputs = [], []
    combined_digit, combined_support = Counter(), Counter()
    combined_pairs, combined_pair_support = Counter(), Counter()
    combined_triples, combined_triple_support = Counter(), Counter()

    for name, func in core_formulas:
        raw = safe_digits(dynamic_formula_wrapper(
            func, target, "first", "-", pad_result=False))
        mixed = safe_digits(dynamic_formula_wrapper(
            func, target, "first", daily_number, pad_result=False))
        if raw:
            raw_outputs.append((name, raw))
            raw_digit.update(raw)
            raw_support.update(set(raw))
            raw_pairs.update(raw[i:i+2] for i in range(len(raw)-1))
            raw_pair_support.update(set(raw[i:i+2] for i in range(len(raw)-1)))
            raw_triples.update(raw[i:i+3] for i in range(len(raw)-2))
            raw_triple_support.update(set(raw[i:i+3] for i in range(len(raw)-2)))
        if mixed:
            mix_outputs.append((name, mixed))
            mix_digit.update(mixed)
            mix_support.update(set(mixed))
            mix_pairs.update(mixed[i:i+2] for i in range(len(mixed)-1))
            mix_pair_support.update(set(mixed[i:i+2] for i in range(len(mixed)-1)))
            mix_triples.update(mixed[i:i+3] for i in range(len(mixed)-2))
            mix_triple_support.update(set(mixed[i:i+3] for i in range(len(mixed)-2)))

        # รวมผลดิบและผลผสมวันของแต่ละสูตร เพื่อหาเลขที่ปรากฏบ่อยที่สุดโดยรวม
        if raw:
            combined_digit.update(raw)
            combined_support.update(set(raw))
            combined_pairs.update(raw[i:i+2] for i in range(len(raw)-1))
            combined_pair_support.update(set(raw[i:i+2] for i in range(len(raw)-1)))
            combined_triples.update(raw[i:i+3] for i in range(len(raw)-2))
            combined_triple_support.update(set(raw[i:i+3] for i in range(len(raw)-2)))
        if mixed:
            combined_digit.update(mixed)
            combined_support.update(set(mixed))
            combined_pairs.update(mixed[i:i+2] for i in range(len(mixed)-1))
            combined_pair_support.update(set(mixed[i:i+2] for i in range(len(mixed)-1)))
            combined_triples.update(mixed[i:i+3] for i in range(len(mixed)-2))
            combined_triple_support.update(set(mixed[i:i+3] for i in range(len(mixed)-2)))

    def show_rank(title, freq, support, total):
        print(f"\n{title}")
        print(f"{'อันดับ':<7}{'เลข':<6}{'จำนวนครั้ง':<12}{'สนับสนุนกี่สูตร'}")
        ranked = sorted("0123456789",
                        key=lambda d: (-freq[d], -support[d], d))
        for i, digit in enumerate(ranked, 1):
            print(f"{i:<7}{digit:<6}{freq[digit]:<12}{support[digit]}/{total}")
        print("TOP 5:", " - ".join(ranked[:5]))
        core = [d for d in ranked if support[d] >= 5][:5]
        print("SUPER CORE (สนับสนุน >= 5 สูตร):",
              " - ".join(core) if core else "ยังไม่มี")

    def show_sequences(title, freq, support, width):
        print(f"\n{title}")
        ranked = sorted(freq, key=lambda x: (-freq[x], -support[x], x))[:10]
        if not ranked:
            print("ไม่มีข้อมูล")
            return
        for i, item in enumerate(ranked, 1):
            print(f"{i:>2}. {item} | พบ {freq[item]} ครั้ง | {support[item]} สูตร")

    print("\n" + LINE)
    print("🔢 15-FORMULA FREQUENCY SUMMARY (MENU 8)")
    print(f"ฐานเลข: {target} | Daily Number: {daily_number}")
    print(f"สูตรที่คำนวณได้: ดิบ {len(raw_outputs)}/{len(core_formulas)}"
          f" | ผสมวัน {len(mix_outputs)}/{len(core_formulas)}")
    print("\nผลลัพธ์ 15 สูตร: ดิบ | ผสมวัน")
    mixed_map = dict(mix_outputs)
    for name, raw in raw_outputs:
        print(f"  {name:<18}: {raw:<12} | {mixed_map.get(name, '-')}")
    show_rank("📊 ความถี่เลขดิบ (RAW)", raw_digit, raw_support, len(raw_outputs))
    show_rank("📊 ความถี่เลขผสมวัน (HYBRID)", mix_digit, mix_support, len(mix_outputs))

    print("\\n🔥 เลขที่ปรากฏบ่อยเมื่อรวมผลลัพธ์จาก 15 สูตร (RAW + HYBRID)")
    print("นับผลลัพธ์ดิบและผลลัพธ์ผสมวันรวมกัน โดยแสดงจำนวนครั้งและจำนวนสูตรที่พบ")
    show_rank("🏆 OVERALL DIGIT FREQUENCY", combined_digit,
              combined_support, len(raw_outputs) + len(mix_outputs))
    show_sequences("🏆 TOP 10 คู่เลขรวม 15 สูตร", combined_pairs,
                    combined_pair_support, 2)
    show_sequences("🏆 TOP 10 สามตัวรวม 15 สูตร", combined_triples,
                    combined_triple_support, 3)

    show_sequences("TOP 10 คู่เลขดิบ", raw_pairs, raw_pair_support, 2)
    show_sequences("TOP 10 คู่เลขผสมวัน", mix_pairs, mix_pair_support, 2)
    show_sequences("TOP 10 สามตัวดิบ", raw_triples, raw_triple_support, 3)
    show_sequences("TOP 10 สามตัวผสมวัน", mix_triples, mix_triple_support, 3)
    print("\nหมายเหตุ: นับเฉพาะเลขที่สูตรส่งออกจริง ไม่เติมศูนย์นำหน้า")
    print("ความถี่เป็นสถิติจากสูตร ไม่ใช่ความน่าจะเป็นหรือการรับประกันผล")
    print(LINE)


# ==========================================
# 📈 BACKTEST ENGINE (อัปเดตใหม่: ตารางเจาะลึกสูตรแชมป์ 15 งวด)
# ==========================================
def run_backtest():
    if len(history) < 2:
        print("\n❌ ข้อมูลประวัติในระบบน้อยเกินไป (ต้องการอย่างน้อย 2 งวด)")
        return

    test_range = min(len(history) - 1, 70)
    print(f"\n📈 กำลังประมวลผล Backtest จากข้อมูล {test_range} งวดล่าสุด...\n")

    scores = {"front3": Counter(), "back3": Counter(), "back2": Counter()}
    valid_counts = {"front3": 0, "back3": 0, "back2": 0}

    test_data = history[-(test_range+1):]
    latest_base = history[-1].get("first", "") 

    for i in range(len(test_data) - 1):
        base_number = test_data[i].get("first", "")
        target_draw = test_data[i+1]
        
        ans_front3 = target_draw.get("front3", [""])[0] if target_draw.get("front3") else ""
        ans_back3 = target_draw.get("back3", [""])[0] if target_draw.get("back3") else ""
        ans_back2 = target_draw.get("back2", "")

        if ans_front3: valid_counts["front3"] += 1
        if ans_back3: valid_counts["back3"] += 1
        if ans_back2: valid_counts["back2"] += 1

        for name, func in formulas:
            if ans_front3:
                pred = dynamic_formula_wrapper(func, base_number, "front3", "-")
                scores["front3"][name] += calculate_score(pred, ans_front3)
            if ans_back3:
                pred = dynamic_formula_wrapper(func, base_number, "back3", "-")
                scores["back3"][name] += calculate_score(pred, ans_back3)
            if ans_back2:
                pred = dynamic_formula_wrapper(func, base_number, "back2", "-")
                scores["back2"][name] += calculate_score(pred, ans_back2)

    print(f"╔══════════════════════════════════════════════════════════════════╗")
    print(f"║ 📊 สรุปผล Backtest Engine ({test_range} งวดล่าสุด) & เลขเด่นงวดนี้")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    
    def print_top(mode, title):
        print(f"║ 🏆 {title}")
        print(f"║ ────────────────────────────────────────────────────────────────")
        sorted_scores = sorted(scores[mode].items(), key=lambda x: -x[1])
        max_pt = valid_counts[mode] * 100
        for i in range(3):
            if i < len(sorted_scores):
                name, score = sorted_scores[i]
                acc = (score / max_pt * 100) if max_pt else 0
                
                func = FORMULA_MAP[name]
                current_pred = dynamic_formula_wrapper(func, latest_base, mode, "-")
                
                print(f"║ {i+1}. {name:<18} : แม่น {acc:>5.2f}% => [ ชี้เป้างวดนี้: {current_pred} ]")
        print(f"║")

    print_top("front3", "Top 3 สูตรเจาะตำแหน่ง: หน้า 3 ตัว (Front 3)")
    print_top("back3", "Top 3 สูตรเจาะตำแหน่ง: ท้าย 3 ตัว (Back 3)")
    print_top("back2", "Top 3 สูตรเจาะตำแหน่ง: เลขท้าย 2 ตัว (Back 2)")
    
    # ==========================================
    # 🔎 ตารางเจาะลึกผลงานสูตรแชมป์ล่าง (15 งวดล่าสุด)
    # ==========================================
    top_b2_name = sorted(scores["back2"].items(), key=lambda x: -x[1])[0][0] if scores["back2"] else ""
    
    if top_b2_name:
        print(f"╠══════════════════════════════════════════════════════════════════╣")
        print(f"║ 🔎 เจาะลึกผลงานสูตรแชมป์ล่าง [{top_b2_name}] (15 งวดล่าสุด)")
        print(f"╠══════════════════════════════════════════════════════════════════╣")
        print(f"║ {'งวดวันที่':<15} | {'ผลล่าง':<6} | {'สูตรทายเลข':<15} | {'สถานะการเข้าเป้า'}")
        print(f"║ ────────────────────────────────────────────────────────────────")
        
        lookback = min(len(history) - 1, 15)
        miss_streak = 0
        
        for i in range(len(history) - lookback - 1, len(history) - 1):
            target_draw = history[i+1]
            draw_date = target_draw.get("date", "Unknown")
            ans_back2 = target_draw.get("back2", "")
            
            past_target = history[i].get("first", "")
            
            # สั่งให้สูตรแชมป์คำนวณตัวเลข
            pred_digits = dynamic_formula_wrapper(FORMULA_MAP[top_b2_name], past_target, "back2", "-")
            
            hits = [d for d in pred_digits if d in ans_back2]
            
            if hits:
                status = f"✅ เข้าเป้า ({','.join(hits)})"
                miss_streak = 0 # รีเซ็ตการพลาดถ้ากลับมาเข้า
            else:
                status = "❌ พลาด"
                miss_streak += 1 # นับสะสมการพลาด
                
            print(f"║ {draw_date:<15} | {ans_back2:<6} | {pred_digits:<15} | {status}")
        
        # ระบบแจ้งเตือนสูตรสะดุด
        if miss_streak >= 2:
            print(f"╠══════════════════════════════════════════════════════════════════╣")
            print(f"║ ⚠️ แจ้งเตือน: สูตรแชมป์กำลังสะดุด (พลาดติดกัน {miss_streak} งวด) เตรียมตัว Rebound!")
            
    print(f"╚══════════════════════════════════════════════════════════════════╝\n") 

# ==========================================
# 🔄 CYCLIC ECHO ENGINE (เมนูที่ 7)
# ==========================================
def run_cyclic_echo_engine():
    if len(history) < 10:
        print("\n❌ ข้อมูลประวัติในระบบน้อยเกินไป (ต้องการอย่างน้อย 10 งวดสำหรับวิเคราะห์ Cyclic Echo)")
        return

    print(f"\n{LINE}")
    print("🔄 กำลังประมวลผล Cyclic Echo Engine (ค้นหารูปแบบการสะท้อนของตัวเลข)...")
    print(f"{LINE}\n")

    lookback = min(len(history), 15) 
    recent_data = history[-lookback:]
    
    echo_scores = Counter()
    
    for i in range(1, 4):
        if lookback > i:
            for j in range(lookback - i):
                current_draw = recent_data[j]
                echo_draw = recent_data[j+i]
                
                c_first = current_draw.get("first", "")[-3:]
                c_back2 = current_draw.get("back2", "")
                e_first = echo_draw.get("first", "")[-3:]
                e_back2 = echo_draw.get("back2", "")
                
                for digit in "0123456789":
                    if digit in c_first and digit in e_first:
                        echo_scores[digit] += (4 - i) * 2 
                    if digit in c_back2 and digit in e_back2:
                        echo_scores[digit] += (4 - i) * 3 
                        
    sorted_echo = sorted(echo_scores.items(), key=lambda x: -x[1])
    top_echo_digits = [d for d, score in sorted_echo if score > 0]
    
    for d in "0123456789":
        if d not in top_echo_digits:
            top_echo_digits.append(d)
            
    echo_3d_1 = f"{top_echo_digits[0]}{top_echo_digits[1]}{top_echo_digits[2]}"
    echo_3d_2 = f"{top_echo_digits[0]}{top_echo_digits[2]}{top_echo_digits[3]}"
    echo_2d_1 = f"{top_echo_digits[0]}{top_echo_digits[1]}"
    echo_2d_2 = f"{top_echo_digits[1]}{top_echo_digits[2]}"
    echo_2d_3 = f"{top_echo_digits[0]}{top_echo_digits[3]}"
    
    print(f"╔══════════════════════════════════════════════════════════════════╗")
    print(f"║ 🔄 CYCLIC ECHO ENGINE REPORT (วิเคราะห์รอบสะท้อน {lookback} งวดล่าสุด)")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 📊 อัตราการสะท้อน (Echo Power):")
    for i, (digit, score) in enumerate(sorted_echo[:5]):
        bar = "█" * min(int(score / 2), 20) 
        print(f"║    เลข {digit} : {bar} ({score} pts)")
    print(f"║")
    print(f"║ 🎯 เลขเด่นวงโคจร (Echo Core) : {' - '.join(top_echo_digits[:5])}")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🏆 สรุปตัวเลขจับคู่จากการสะท้อน (Echo Pairings)")
    print(f"║ ────────────────────────────────────────────────────────────────")
    print(f"║ 🎯 ชุด 3 ตัว (Top 3D)  : {echo_3d_1} - {echo_3d_2}")
    print(f"║ 🎯 ชุด 2 ตัว (Top 2D)  : {echo_2d_1} - {echo_2d_2} - {echo_2d_3}")
    print(f"╚══════════════════════════════════════════════════════════════════╝\n")
# ==========================================
# 🔄 ECHO CORE HELPER (สำหรับส่งข้อมูลให้เมนู 8)
# ==========================================
def get_echo_core(history_data):
    if len(history_data) < 10:
        return ["0", "1", "2", "3", "4"] # ค่าเริ่มต้นหากข้อมูลไม่พอ
        
    lookback = min(len(history_data), 15) 
    recent_data = history_data[-lookback:]
    echo_scores = Counter()
    
    for i in range(1, 4):
        if lookback > i:
            for j in range(lookback - i):
                current_draw = recent_data[j]
                echo_draw = recent_data[j+i]
                
                c_first = current_draw.get("first", "")[-3:]
                c_back2 = current_draw.get("back2", "")
                e_first = echo_draw.get("first", "")[-3:]
                e_back2 = echo_draw.get("back2", "")
                
                for digit in "0123456789":
                    if digit in c_first and digit in e_first:
                        echo_scores[digit] += (4 - i) * 2 
                    if digit in c_back2 and digit in e_back2:
                        echo_scores[digit] += (4 - i) * 3 
                        
    sorted_echo = sorted(echo_scores.items(), key=lambda x: -x[1])
    top_echo_digits = [d for d, score in sorted_echo if score > 0]
    
    for d in "0123456789":
        if d not in top_echo_digits:
            top_echo_digits.append(d)
            
    return top_echo_digits[:5]
# ==========================================
# 📊 ECHO ENGINE BACKTEST (ตรวจสอบความแม่นยำเลขไหลย้อนหลัง)
# ==========================================
def run_echo_backtest():
    if len(history) < 20:
        print("\n❌ ข้อมูลประวัติไม่พอ (ต้องการอย่างน้อย 20 งวดสำหรับการทำ Echo Backtest)")
        return

    test_range = min(len(history) - 16, 50) 
    print(f"\n📈 กำลังประมวลผล Echo Backtest (สแกนการเข้าเป้า {test_range} งวดล่าสุด)...\n")
    
    hit_top = 0
    hit_bottom = 0
    
    # ตัวแปรสำหรับเก็บประวัติการเข้าเป้า (เก็บโชว์แค่ 15 งวดล่าสุดเพื่อไม่ให้หน้าจอยาวเกินไป)
    log_details = []
    
    for i in range(len(history) - test_range - 1, len(history) - 1):
        target_draw = history[i+1]
        draw_date = target_draw.get("date", "Unknown")
        ans_first = target_draw.get("first", "")[-2:] # 2 ตัวท้ายรางวัลที่ 1
        ans_back2 = target_draw.get("back2", "")      # เลขท้าย 2 ตัว
        
        past_data = history[i-14 : i+1] 
        echo_core = get_echo_core(past_data)
        
        # หาว่ามีเลขไหนใน Echo Core ที่ตรงกับผลรางวัลบ้าง
        hit_t = [d for d in echo_core if d in ans_first]
        hit_b = [d for d in echo_core if d in ans_back2]
        
        if hit_t: hit_top += 1
        if hit_b: hit_bottom += 1

        # เก็บข้อมูลไว้แสดงตาราง 15 งวดล่าสุด
        if i >= len(history) - 2 - 15:
            log_details.append({
                "date": draw_date,
                "ans_top": ans_first,
                "ans_bot": ans_back2,
                "echo": "-".join(echo_core),
                "hit_t": ",".join(hit_t) if hit_t else "-",
                "hit_b": ",".join(hit_b) if hit_b else "-"
            })

    print(f"╔══════════════════════════════════════════════════════════════════╗")
    print(f"║ 🔎 เจาะลึกผลการเข้าเป้ารายงวด (แสดงรายละเอียด 15 งวดล่าสุด)")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ {'งวดวันที่':<15} | {'ผลบน':<5} | {'ผลล่าง':<6} | {'Echo ให้เลข':<15} | {'เข้าบน':<8} | {'เข้าล่าง'}")
    print(f"║ ────────────────────────────────────────────────────────────────")
    for log in log_details:
        # ใส่สัญลักษณ์ ❌ ถ้าไม่เข้าเลย เพื่อให้ดูง่ายขึ้น
        t_mark = log['hit_t'] if log['hit_t'] != "-" else "❌"
        b_mark = log['hit_b'] if log['hit_b'] != "-" else "❌"
        print(f"║ {log['date']:<15} | {log['ans_top']:<5} | {log['ans_bot']:<6} | {log['echo']:<15} | {t_mark:<8} | {b_mark}")
        
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 📊 สรุปภาพรวม CYCLIC ECHO ({test_range} งวดล่าสุด)")
    print(f"╠══════════════════════════════════════════════════════════════════╣")
    print(f"║ 🎯 เข้าเป้า 'วิ่งบน' (ติด 2 ตัวท้าย รว.1) : {hit_top} งวด (แม่น {hit_top/test_range*100:.2f}%)")
    print(f"║ 🎯 เข้าเป้า 'วิ่งล่าง' (ติดเลขท้าย 2 ตัว) : {hit_bottom} งวด (แม่น {hit_bottom/test_range*100:.2f}%)")
    print(f"╚══════════════════════════════════════════════════════════════════╝\n")
# ==========================================
# ⚙️ AI WEIGHT SETTINGS (เมนูที่ 9)
# ==========================================
def run_weight_settings():
    global AI_SETTINGS
    while True:
        print(f"\n╔══════════════════════════════════════════════════════════════════╗")
        print(f"║ ⚙️ ตั้งค่าน้ำหนัก AI (AI Weight Settings)")
        print(f"╠══════════════════════════════════════════════════════════════════╣")
        print(f"║ 1. น้ำหนักสูตรหลัก (Formula Weight)   : {AI_SETTINGS.get('formula_weight', 1.0):.2f}")
        print(f"║ 2. น้ำหนักสูตรไขว้ (Cross Weight)     : {AI_SETTINGS.get('cross_weight', 0.9):.2f}")
        print(f"║ 3. น้ำหนักเลขประจำวัน (Daily Weight)  : {AI_SETTINGS.get('daily_weight', 1.5):.2f}")
        print(f"║ 4. น้ำหนักเลขสะท้อน (Echo Weight)     : {AI_SETTINGS.get('echo_weight', 0.7):.2f}")
        print(f"║ 5. น้ำหนักฟื้นฟู (Recovery Weight)    : {AI_SETTINGS.get('recovery_weight', 0.6):.2f}")
        print(f"║ 0. ย้อนกลับเมนูหลัก (บันทึกการเปลี่ยนแปลงชั่วคราว)")
        print(f"╚══════════════════════════════════════════════════════════════════╝")
        
        choice = input("\nเลือกหมายเลขที่ต้องการปรับค่าน้ำหนัก (0-5) : ").strip()
        
        if choice == "0":
            print("\n✅ อัปเดตค่าน้ำหนัก AI ในระบบเรียบร้อยแล้ว")
            break
            
        key_map = {
            "1": ("formula_weight", "น้ำหนักสูตรหลัก"),
            "2": ("cross_weight", "น้ำหนักสูตรไขว้"),
            "3": ("daily_weight", "น้ำหนักเลขประจำวัน"),
            "4": ("echo_weight", "น้ำหนักเลขสะท้อน"),
            "5": ("recovery_weight", "น้ำหนักฟื้นฟู")
        }
        
        if choice in key_map:
            dict_key, name_th = key_map[choice]
            current_val = AI_SETTINGS.get(dict_key, 0.0)
            print(f"\nค่าปัจจุบันของ {name_th} คือ {current_val:.2f}")
            new_val_str = input(f"ป้อนค่าน้ำหนักใหม่ (เช่น 1.2, 0.8) : ").strip()
            
            try:
                new_val = float(new_val_str)
                AI_SETTINGS[dict_key] = new_val
                print(f"✅ เปลี่ยนค่า {name_th} เป็น {new_val:.2f} สำเร็จ!")
            except ValueError:
                print("❌ ผิดพลาด: กรุณาป้อนตัวเลขทศนิยมหรือจำนวนเต็มเท่านั้น")
        else:
            print("❌ ไม่พบเมนูที่เลือก กรุณาลองใหม่")
# ==========================================
# 🔍 DATABASE HEALTH CHECK (เมนูที่ 6)
# ==========================================
def check_database_health():
    print(f"\n{LINE}")
    print("🔍 ตรวจสอบสถานะและสุขภาพฐานข้อมูล (Database Health Check)")
    print(f"{LINE}")
    
    total_records = len(history)
    print(f"📁 ไฟล์ข้อมูลหลัก    : {HISTORY_FILE}")
    print(f"📊 จำนวนงวดสะสม   : {total_records} งวด")
    
    if total_records == 0:
        print("❌ สถานะภาพรวม    : ว่างเปล่า (Empty)")
        print("💡 คำแนะนำ       : กรุณาเพิ่มข้อมูลผ่านเมนู 1 หรือรอระบบ Bulk Import (เมนู 5)")
        print(f"{LINE}\n")
        return

    first_draw = history[0].get('date', 'Unknown')
    latest_draw = history[-1].get('date', 'Unknown')
    
    print(f"📅 ข้อมูลเก่าสุด     : {first_draw}")
    print(f"📅 ข้อมูลล่าสุด      : {latest_draw}")

    # ตรวจข้อมูลซ้ำเพื่อแจ้งเตือนเท่านั้น ไม่ลบข้อมูลอัตโนมัติ
    date_counts = Counter(
        str(rec.get("date", "")).strip()
        for rec in history if str(rec.get("date", "")).strip()
    )
    duplicate_dates = [date for date, count in date_counts.items() if count > 1]
    draw_counts = Counter(
        (str(rec.get("date", "")).strip(),
         safe_digits(rec.get("first", "")),
         safe_digits(rec.get("back2", "")))
        for rec in history
    )
    duplicate_draws = [key for key, count in draw_counts.items() if count > 1]
    print(f"🧾 วันที่ซ้ำ          : {len(duplicate_dates)} รายการ")
    print(f"🔁 ชุดผลรางวัลซ้ำ    : {len(duplicate_draws)} รายการ")
    if duplicate_dates:
        print("   วันที่ที่พบซ้ำ    :", ", ".join(duplicate_dates[:5]))
    if duplicate_draws:
        print("   หมายเหตุ          : พบข้อมูลชุดซ้ำ โปรดตรวจสอบก่อนลบ")
    print(f"{LINE}")
    print("⚙️ การประเมินความพร้อมของระบบวิเคราะห์ AI:")
    
    # 1. เช็คความพร้อมของ Cyclic Echo Engine (ต้องการขั้นต่ำ 10, ดีที่สุด 15+)
    if total_records >= 15:
        print("  ✅ Cyclic Echo Engine : ยอดเยี่ยม (ข้อมูลพอกระจายตัว 15 งวด)")
    elif total_records >= 10:
        print("  ⚠️ Cyclic Echo Engine : ทำงานได้ (แต่ขอบเขตแคบกว่า 15 งวด อาจแม่นยำน้อยลง)")
    else:
        print("  ❌ Cyclic Echo Engine : ไม่สามารถทำงานได้ (ต้องการอย่างน้อย 10 งวด)")

    # 2. เช็คความพร้อมของ Backtest Engine (ต้องการขั้นต่ำ 2, ดีที่สุด 70+)
    if total_records > 70:
        print("  ✅ Backtest Engine    : ยอดเยี่ยม (ทดสอบย้อนหลังเต็มประสิทธิภาพ 70 งวด)")
    elif total_records == 70:
        print("  ✅ Backtest Engine    : ดีมาก (ทดสอบย้อนหลังได้ 69 งวด)")
    elif total_records >= 2:
        print(f"  ⚠️ Backtest Engine    : ทำงานได้ (แต่ทดสอบได้แค่ {total_records-1} งวด จากเป้าหมาย 70 งวด)")
    else:
        print("  ❌ Backtest Engine    : ไม่สามารถทำงานได้ (ต้องการอย่างน้อย 2 งวด)")
        
    print(f"{LINE}\n")

# ==========================================
# 🔢 15-FORMULA FREQUENCY ENGINE (เมนูที่ 11)
# ใช้ Formula 1-14 + Formula Neighbor รวม 15 สูตร
# Cross Multiply แยกไว้ต่างหาก ไม่รวมใน 15 สูตรหลัก
# ==========================================
def run_15_formula_frequency_engine():
    if not history:
        print("\n❌ ไม่มีข้อมูลในฐานข้อมูล")
        return

    db_target = safe_digits(history[-1].get("first", ""))
    print("\n" + LINE)
    print("🔢 15-FORMULA FREQUENCY ENGINE")
    print(LINE)
    print(f"เลขฐานล่าสุดจากฐานข้อมูล: {db_target or '-'}")

    user_input = input("ป้อนเลขฐาน 6 หลัก หรือกด Enter เพื่อใช้เลขล่าสุด: ").strip()
    target = safe_digits(user_input) if user_input else db_target
    if len(target) != 6:
        print("❌ เลขฐานต้องมี 6 หลักเท่านั้น")
        return

    use_daily = input("ผสมเลขประจำวันหรือไม่? (y/N): ").strip().lower()
    daily_number, daily_label = "-", "ไม่ผสมเลขประจำวัน"
    if use_daily == "y":
        print("\nเลือกเลขประจำวัน: 1 จันทร์ 2 อังคาร 3 พุธ 4 พฤหัสบดี")
        print("                 5 ศุกร์ 6 เสาร์ 7 อาทิตย์ m ไม่ใช้")
        daily_number, daily_label = select_daily_number(
            input("เลือก (1-7 หรือ m): ").strip().lower()
        )

    # 15 สูตรหลัก: Formula 1-14 และ Formula Neighbor
    core_formulas = [(name, func) for name, func in formulas
                     if name != "Cross Multiply"]

    digit_frequency = Counter()
    digit_formula_support = Counter()
    pair_frequency = Counter()
    pair_support = Counter()
    triple_frequency = Counter()
    triple_support = Counter()
    formula_outputs = []

    for name, func in core_formulas:
        # โหมด first บังคับให้ทุกสูตร nhậnเลขฐาน 6 หลักเต็ม
        prediction = dynamic_formula_wrapper(
            func, target, "first", daily_number, pad_result=False
        )
        prediction = safe_digits(prediction)
        if not prediction:
            continue
        formula_outputs.append((name, prediction))

        digit_frequency.update(prediction)
        for digit in set(prediction):
            digit_formula_support[digit] += 1

        pairs_this_formula = set()
        triples_this_formula = set()
        for i in range(len(prediction) - 1):
            pair = prediction[i:i+2]
            pair_frequency[pair] += 1
            pairs_this_formula.add(pair)
        for i in range(len(prediction) - 2):
            triple = prediction[i:i+3]
            triple_frequency[triple] += 1
            triples_this_formula.add(triple)

        pair_support.update(pairs_this_formula)
        triple_support.update(triples_this_formula)

    print("\n" + LINE)
    print("📌 เลขฐาน 6 หลัก :", target)
    print("📅 Daily Setting :", daily_label, "|", daily_number)
    print("🧮 จำนวนสูตรหลัก :", len(formula_outputs), "/", len(core_formulas))
    print(LINE)
    print("ผลลัพธ์รายสูตร (ทุกสูตรคำนวณจากฐาน 6 หลักเดียวกัน)")
    for name, prediction in formula_outputs:
        print(f"  {name:<18}: {prediction}")

    print("\n" + SUBLINE)
    print("📊 DIGIT FREQUENCY RANKING (นับเฉพาะหลักที่สูตรส่งออกจริง ไม่เติม 0 นำหน้า)")
    print(f"{'อันดับ':<7}{'เลข':<6}{'จำนวนครั้ง':<12}{'สนับสนุนกี่สูตร'}")
    ranked_digits = sorted(
        "0123456789",
        key=lambda d: (-digit_frequency[d], -digit_formula_support[d], d)
    )
    for rank, digit in enumerate(ranked_digits, 1):
        print(f"{rank:<7}{digit:<6}{digit_frequency[digit]:<12}"
              f"{digit_formula_support[digit]}/{len(core_formulas)}")

    top_digits = ranked_digits[:5]
    # Core คือเลขที่ได้รับการสนับสนุนจากหลายสูตร ไม่ใช่แค่เกิดซ้ำในสูตรเดียว
    super_core = [
        d for d in ranked_digits
        if digit_formula_support[d] >= 5
    ][:5]

    print("\n🔥 TOP 5 DIGITS :", " - ".join(top_digits))
    print("💎 SUPER CORE (อย่างน้อย 5 สูตรสนับสนุน) :",
          " - ".join(super_core) if super_core else "ยังไม่มีเลขที่ผ่านเกณฑ์")

    print("\n📌 TOP 10 PAIRS (คู่เลขติดกันจากผลลัพธ์สูตร)")
    ranked_pairs = sorted(
        pair_frequency,
        key=lambda p: (-pair_frequency[p], -pair_support[p], p)
    )[:10]
    if ranked_pairs:
        for rank, pair in enumerate(ranked_pairs, 1):
            print(f"  {rank:>2}. {pair} | พบ {pair_frequency[pair]} ครั้ง"
                  f" | {pair_support[pair]} สูตร")
    else:
        print("  ไม่มีข้อมูล")

    print("\n📌 TOP 10 TRIPLES (เลข 3 ตัวติดกันจากผลลัพธ์สูตร)")
    ranked_triples = sorted(
        triple_frequency,
        key=lambda t: (-triple_frequency[t], -triple_support[t], t)
    )[:10]
    if ranked_triples:
        for rank, triple in enumerate(ranked_triples, 1):
            print(f"  {rank:>2}. {triple} | พบ {triple_frequency[triple]} ครั้ง"
                  f" | {triple_support[triple]} สูตร")
    else:
        print("  ไม่มีข้อมูล")

    print("\nหมายเหตุ: ความถี่และจำนวนสูตรสนับสนุนเป็นสถิติจากสูตรคำนวณ")
    print("ไม่ใช่ความน่าจะเป็นหรือการรับประกันผลรางวัล")
    print(LINE)
    print(f"╚══════════════════════════════════════════════════════════════════╝")

    # เมนู 11 แสดงรายงาน RAW + HYBRID รวม 15 สูตรต่อท้าย

# ==========================================
# 7. MAIN LOOP (COMPLETE VERSION)
# ==========================================
def main():
    global history
    history = load_history()

    while True:
        show_dashboard()
        menu = show_menu()

        if menu == "1":
            date = input("งวดวันที่ : ").strip()
            first_raw = input("รางวัลที่ 1 (6 หลัก) : ").strip()
            front3_raw = input("เลขหน้า 3 ตัว (คั่นด้วยช่องว่าง เช่น 060 521) : ").strip()
            back3_raw = input("เลขท้าย 3 ตัว (คั่นด้วยช่องว่าง เช่น 266 041) : ").strip()
            b2 = input("เลขท้าย 2 ตัว : ").strip()
            
            first = safe_digits(first_raw).zfill(6)[-6:]
            b2 = safe_digits(b2).zfill(2)[-2:]
            
            front3 = [safe_digits(x).zfill(3)[-3:] for x in front3_raw.split() if safe_digits(x)]
            back3 = [safe_digits(x).zfill(3)[-3:] for x in back3_raw.split() if safe_digits(x)]

            if len(first) == 6 and len(b2) == 2:
                history.append({
                    "date": date, 
                    "day": infer_day_name(date) or "Unknown", 
                    "first": first, 
                    "front3": front3, 
                    "back3": back3, 
                    "back2": b2
                })
                save_history()
                print("✅ บันทึกสำเร็จและอัพเดทฐานข้อมูลเรียบร้อย")
            else:
                print("❌ บันทึกไม่สำเร็จ: กรุณาตรวจสอบความยาวของตัวเลข (รางวัลที่ 1 ต้องมี 6 หลัก และเลขท้าย 2 ตัวต้องมี 2 หลัก)")
            
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "2":
            show_history()
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "3":
            show_history()
            if history:
                try:
                    idx = int(input("เลือกลำดับที่จะลบ : ")) - 1
                    if 0 <= idx < len(history):
                        history.pop(idx)
                        save_history()
                        print("✅ ลบข้อมูลสำเร็จ")
                    else:
                        print("❌ ตัวเลขไม่อยู่ในขอบเขต")
                except ValueError:
                    print("❌ กรุณาป้อนเป็นตัวเลขเท่านั้น")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "4":
            print("\nฟังก์ชันวิเคราะห์สูตรทำงานปกติ (ใช้เมนู 8 และ 10 เพื่อดูผลลัพธ์)")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "5":
            if "run_echo_backtest" in globals():
                run_echo_backtest()
            else:
                print("\n⚠️ ฟังก์ชัน Echo Backtest ยังไม่ได้ถูกโหลดในสคริปต์นี้")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "6":
            if "check_database_health" in globals():
                check_database_health()
            else:
                print(f"📚 สถานะฐานข้อมูล: มีประวัติทั้งหมด {len(history)} งวด")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "7":
            if "run_cyclic_echo_engine" in globals():
                run_cyclic_echo_engine()
            else:
                print("\n⚠️ ฟังก์ชัน Cyclic Echo Engine ยังไม่ได้ถูกโหลดในสคริปต์นี้")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "8":
            report_inputs = menu_all_in_one_report()
            if report_inputs:
                report_target, report_daily = report_inputs
                print_combined_15_formula_digits(report_target, report_daily)
            input("\\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "9":
            if "run_weight_settings" in globals():
                run_weight_settings()
            else:
                print("\n⚙️ ค่าปัจจุบัน AI Settings:", AI_SETTINGS)
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "10":
            if "run_backtest" in globals():
                run_backtest()
            else:
                print("\n⚠️ ฟังก์ชัน Backtest ยังไม่ได้ถูกโหลดในสคริปต์นี้")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "11":
            if "run_15_formula_frequency_engine" in globals():
                run_15_formula_frequency_engine()
            else:
                print("\n⚠️ ฟังก์ชัน 15-Formula Frequency Engine ยังไม่ได้ถูกโหลดในสคริปต์นี้")
            input("\nกด Enter เพื่อกลับเมนูหลัก...")
        elif menu == "0":
            save_history()
            print("\n👋 ขอบคุณที่ใช้งาน THAI AI PROFESSIONAL ครับ")
            break
        else:
            print("\n❌ ไม่พบเมนูที่เลือก กรุณาลองใหม่")
            input("\nกด Enter...")

if __name__ == "__main__":
    main()
