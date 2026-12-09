# -*- coding: utf-8 -*-
"""
ThaiORC Lottery Fetcher - Streamlit app
ไฟล์นี้เป็นแอปทดสอบการดึงผลหวยจาก ThaiORC แบบ standalone
ติดตั้งแพ็กเกจ:
    pip install streamlit requests beautifulsoup4 certifi pandas
รัน:
    streamlit run app.py
"""

from datetime import date
import re
from typing import Dict, List, Optional, Tuple, Any

import certifi
import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

# ต้องประกาศค่าคงที่ก่อนนำไปใช้เป็นค่า default ในฟังก์ชัน
DEFAULT_THAIORC_URL = "https://lotto.thaiorc.com/thai/lottery.php"

THAI_MONTHS: Dict[str, int] = {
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


def decode_response(resp: requests.Response) -> str:
    """ถอดรหัส HTML โดยลอง encoding ที่ requests ตรวจพบก่อน"""
    raw = resp.content
    candidates = [resp.encoding, resp.apparent_encoding, "utf-8", "cp874"]
    for encoding in candidates:
        if not encoding:
            continue
        try:
            return raw.decode(encoding, errors="strict")
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def parse_thai_date(text: str) -> Optional[date]:
    """แปลงวันที่ไทย เช่น 1 ธันวาคม 2569, 01/12/2569 หรือ 01-12-2569"""
    text = text.replace("\xa0", " ")

    numeric = re.search(r"(?<!\d)(\d{1,2})[/-](\d{1,2})[/-](\d{4})(?!\d)", text)
    if numeric:
        day, month, year = map(int, numeric.groups())
        if year >= 2400:
            year -= 543
        try:
            return date(year, month, day)
        except ValueError:
            return None

    month_pattern = "|".join(
        sorted((re.escape(m) for m in THAI_MONTHS), key=len, reverse=True)
    )
    thai = re.search(rf"(?<!\d)(\d{{1,2}})\s+({month_pattern})\s+(\d{{4}})(?!\d)", text)
    if thai:
        day = int(thai.group(1))
        month = THAI_MONTHS[thai.group(2)]
        year = int(thai.group(3))
        if year >= 2400:
            year -= 543
        try:
            return date(year, month, day)
        except ValueError:
            return None

    return None


def fetch_html(url: str = DEFAULT_THAIORC_URL, timeout: int = 25) -> str:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    }
    response = requests.get(
        url,
        headers=headers,
        timeout=timeout,
        verify=certifi.where(),
    )
    response.raise_for_status()
    return decode_response(response)


def _cell_numbers(text: str) -> List[str]:
    # รองรับเลขไทยและเลขอารบิก
    thai_digits = "๐๑๒๓๔๕๖๗๘๙"
    text = text.translate(str.maketrans(thai_digits, "0123456789"))
    return re.findall(r"(?<!\d)\d+(?!\d)", text)


def parse_thaiorc_tables(html: str) -> Tuple[List[Dict[str, Any]], List[List[str]]]:
    """
    อ่านแถวจากตาราง HTML
    หมายเหตุ: โครงสร้างเว็บไซต์อาจเปลี่ยนได้ จึงเก็บ raw_cells ไว้ตรวจสอบ
    และไม่ถือว่าการจัดประเภทเลข 3 ตัวจากเว็บถูกต้อง หากหน้าเว็บเปลี่ยนรูปแบบ
    """
    soup = BeautifulSoup(html, "html.parser")
    parsed_rows: List[Dict[str, Any]] = []
    table_preview: List[List[str]] = []

    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)
            if not cells:
                continue

            values = [cell.get_text(" ", strip=True) for cell in cells]
            if not any(values):
                continue

            table_preview.append(values)
            row_text = " ".join(values)
            draw_date = parse_thai_date(row_text)
            if not draw_date:
                continue

            # เก็บตัวเลขแยกตามช่อง ไม่ดึงเลขจากทั้งหน้าเว็บ
            groups = [_cell_numbers(value) for value in values]
            six_candidates = [
                number
                for group in groups
                for number in group
                if len(number) == 6
            ]
            if not six_candidates:
                continue

            # เก็บข้อมูลดิบเพื่อป้องกันการเดาตำแหน่งคอลัมน์ผิด
            parsed_rows.append({
                "date": draw_date,
                "six": six_candidates[0],
                "raw_cells": values,
                "raw_numbers_by_cell": groups,
            })

    # ตัดรายการซ้ำจากตารางเดียวกัน และเรียงงวดล่าสุดก่อน
    unique: Dict[Tuple[date, str], Dict[str, Any]] = {}
    for row in parsed_rows:
        unique[(row["date"], row["six"])] = row

    rows = sorted(unique.values(), key=lambda item: item["date"], reverse=True)
    return rows, table_preview


def fetch_thaiorc_rows(
    url: str = DEFAULT_THAIORC_URL,
    timeout: int = 25,
) -> Tuple[List[Dict[str, Any]], str]:
    """ฟังก์ชันหลักสำหรับเรียกใช้งานจากส่วนอื่นของโปรแกรม"""
    html = fetch_html(url=url, timeout=timeout)
    rows, _ = parse_thaiorc_tables(html)
    return rows, url


def main() -> None:
    st.set_page_config(
        page_title="ThaiORC Lottery Checker",
        page_icon="🎯",
        layout="wide",
    )
    st.title("ตรวจสอบการดึงผลสลากกินแบ่งรัฐบาลจาก ThaiORC")
    st.caption("แอปทดสอบการเชื่อมต่อและตรวจสอบโครงสร้างตาราง HTML")

    url = st.text_input("URL แหล่งข้อมูล", value=DEFAULT_THAIORC_URL)
    timeout = st.number_input("Timeout (วินาที)", min_value=5, max_value=120, value=25)

    if st.button("ดึงข้อมูลจาก ThaiORC", type="primary"):
        try:
            with st.spinner("กำลังเชื่อมต่อและอ่านข้อมูล..."):
                html = fetch_html(url=url.strip(), timeout=int(timeout))
                rows, table_preview = parse_thaiorc_tables(html)

            st.success(f"เชื่อมต่อสำเร็จ — พบแถวตารางทั้งหมด {len(table_preview)} แถว")
            st.write(f"พบแถวที่มีวันที่และเลข 6 หลัก: **{len(rows)} แถว**")

            if rows:
                display_rows = []
                for row in rows:
                    display_rows.append({
                        "วันที่": row["date"].strftime("%d/%m/%Y"),
                        "รางวัลที่ 1 (เลข 6 หลัก)": row["six"],
                        "ข้อมูลดิบในแต่ละช่อง": " | ".join(row["raw_cells"]),
                    })
                st.dataframe(pd.DataFrame(display_rows), use_container_width=True)
                st.download_button(
                    "ดาวน์โหลดข้อมูลดิบที่อ่านได้ (CSV)",
                    data=pd.DataFrame(display_rows).to_csv(index=False).encode("utf-8-sig"),
                    file_name="thaiorc_debug_rows.csv",
                    mime="text/csv",
                )
            else:
                st.warning(
                    "เชื่อมต่อเว็บไซต์ได้ แต่ยังหาแถวที่มีทั้งวันที่และเลข 6 หลักไม่พบ "
                    "อาจเป็นเพราะเว็บไซต์เปลี่ยนโครงสร้าง หรือข้อมูลถูกสร้างด้วย JavaScript"
                )

            with st.expander("ดูตัวอย่างแถวตาราง HTML ที่อ่านได้"):
                st.write(table_preview[:30] if table_preview else "ไม่พบ <table> ในหน้าเว็บ")

        except requests.exceptions.SSLError as exc:
            st.error(f"ปัญหา SSL: {exc}")
        except requests.exceptions.Timeout:
            st.error("เชื่อมต่อไม่ทันเวลา กรุณาลองใหม่หรือตรวจสอบเครือข่าย")
        except requests.exceptions.HTTPError as exc:
            st.error(f"เว็บไซต์ตอบกลับ HTTP error: {exc}")
        except requests.exceptions.RequestException as exc:
            st.error(f"ปัญหาการเชื่อมต่อ: {type(exc).__name__}: {exc}")
        except Exception as exc:
            st.exception(exc)

    st.divider()
    st.subheader("วิธีติดตั้งบน Streamlit Cloud")
    st.code(
        "streamlit\\nrequests\\nbeautifulsoup4\\ncertifi\\npandas",
        language="text",
    )
    st.caption(
        "สร้างไฟล์ requirements.txt แล้วใส่ชื่อแพ็กเกจตามรายการด้านบน "
        "จากนั้น Deploy แอปใหม่"
    )


if __name__ == "__main__":
    main()
