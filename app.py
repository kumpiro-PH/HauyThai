# -*- coding: utf-8 -*-
from datetime import date
import re
from bs4 import BeautifulSoup
import requests

DEFAULT_THAIORC_URL = "https://lotto.thaiorc.com/thai/lottery.php"

THAI_MONTHS = {
    "มกราคม": 1, "ม.ค.": 1,
    "กุมภาพันธ์": 2, "ก.พ.": 2,
    "มีนาคม": 3, "มี.ค.": 3,
    "เมษายน": 4, "เม.ย.": 4,
    "พฤษภาคม": 5, "พ.ค.": 5,
    "มิถุนายน": 6, "มิ.ย.": 6,
    "กรกฎาคม": 7, "ก.ค.": 7,
    "สิงหาคม": 8, "ส.ค.": 8,
    "กันยายน": 9, "ก.ย.": 9,
    "ตุลาคม": 10, "ต.ค.": 10,
    "พฤศจิกายน": 11, "พ.ย.": 11,
    "ธันวาคม": 12, "ธ.ค.": 12,
}


def _decode_response(resp: requests.Response) -> str:
    raw = resp.content
    for enc in [resp.encoding, resp.apparent_encoding, "utf-8", "cp874"]:
        if not enc:
            continue
        try:
            return raw.decode(enc, errors="strict")
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _parse_thai_date(text: str) -> date | None:
    """แปลงข้อความวันที่ไทย เช่น '1 ธันวาคม 2569' หรือ '01/12/2569' เป็น datetime.date"""
    m_slash = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if m_slash:
        d, m, y = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        if y > 2400:
            y -= 543
        try:
            return date(y, m, d)
        except ValueError:
            return None

    m_thai = re.search(r"(\d{1,2})\s+([ก-์\.]+)\s+(\d{4})", text)
    if m_thai:
        d = int(m_thai.group(1))
        month_str = m_thai.group(2).strip()
        y = int(m_thai.group(3))
        m = THAI_MONTHS.get(month_str)
        if m:
            if y > 2400:
                y -= 543
            try:
                return date(y, m, d)
            except ValueError:
                return None
    return None


def fetch_thaiorc_rows(url: str = DEFAULT_THAIORC_URL, timeout: int = 15) -> tuple[list[dict], str]:
    """
    ดึงข้อมูลผลสลากจากหน้าเว็บ ThaiORC
    หมายเหตุ: ควรตรวจสอบ key ของ dict ให้ตรงกับที่ dedupe_thai / save_thai_csv ใน thai_engine.py คาดหวัง
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    }
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()

    html = _decode_response(resp)
    soup = BeautifulSoup(html, "html.parser")
    text_lines = [line.strip() for line in soup.get_text("\n").splitlines() if line.strip()]
    joined_text = "\n".join(text_lines)

    draw_date = _parse_thai_date(joined_text)

    # ตัวอย่างการดึงชุดตัวเลขตามความยาวหลัก (ปรับ selector ให้ตรงกับโครงสร้างตารางจริงของหน้าเว็บ)
    six_matches = re.findall(r"\b\d{6}\b", joined_text)
    three_matches = re.findall(r"\b\d{3}\b", joined_text)
    two_matches = re.findall(r"\b\d{2}\b", joined_text)

    row = {
        "date": draw_date,
        "six": six_matches[0] if six_matches else "",
        "front3_1": three_matches[0] if len(three_matches) >= 1 else "",
        "front3_2": three_matches[1] if len(three_matches) >= 2 else "",
        "back3_1": three_matches[2] if len(three_matches) >= 3 else "",
        "back3_2": three_matches[3] if len(three_matches) >= 4 else "",
        "last2": two_matches[0] if two_matches else "",
    }
    rows = [row] if row["date"] and row["six"] else []
    return rows, url
