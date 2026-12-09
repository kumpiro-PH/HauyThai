# -*- coding: utf-8 -*-
"""THAI AI PROFESSIONAL v8.9 - Streamlit edition.
Preserves the 15 original core formulas and Permanent Hybrid Daily Number
from the recovered v8.x engine. Backtest is chronological walk-forward.
"""
from __future__ import annotations

import csv
import io
import re
from collections import Counter
from datetime import datetime, date
from typing import Any

import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

import thai_ai_engine as ai

APP_VERSION = "THAI AI PROFESSIONAL v8.9"
THAIORC_URL = "https://lotto.thaiorc.com/thai/lottery.php"

st.set_page_config(page_title=APP_VERSION, page_icon="🎯", layout="wide")
st.title("🎯 THAI AI PROFESSIONAL v8.9")
st.caption("15 Original Formulas · Permanent Hybrid Daily Number · Walk-forward Backtest")

# ---------- Data normalization ----------
THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")

def digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or "").translate(THAI_DIGITS))


def parse_date(value: Any) -> date | None:
    raw = str(value or "").strip().translate(THAI_DIGITS)
    if not raw:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
        try:
            d = datetime.strptime(raw, fmt).date()
            if d.year >= 2400:
                d = d.replace(year=d.year - 543)
            return d
        except ValueError:
            pass
    # Thai month names supported by the original engine
    m = re.search(r"(\d{1,2})\s+([^\s]+)\s+(\d{4})", raw)
    if m and m.group(2) in ai.THAI_MONTHS:
        y = int(m.group(3)); y = y - 543 if y >= 2400 else y
        try:
            return date(y, ai.THAI_MONTHS[m.group(2)], int(m.group(1)))
        except ValueError:
            return None
    return None


def first_present(row: dict, names: list[str]) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        if name.lower() in lowered and str(lowered[name.lower()] or "").strip():
            return str(lowered[name.lower()]).strip()
    return ""


def normalize_records(frame: pd.DataFrame) -> list[dict]:
    records = []
    for raw in frame.fillna("").to_dict(orient="records"):
        # Support both the original Thai CSV headings and common English headings.
        d_raw = first_present(raw, ["งวดหวยย้อนหลัง", "date_be", "date", "draw_date", "วันที่", "งวดวันที่"])
        first = digits(first_present(raw, ["รางวัลที่ 1", "first_prize", "first", "first prize"]))
        front_raw = first_present(raw, ["เลขหน้า 3 ตัว", "front3", "front_3"])
        back3_raw = first_present(raw, ["เลขท้าย 3 ตัว", "back3", "back_3"])
        back2 = digits(first_present(raw, ["เลขท้าย 2 ตัว", "last_2_digits", "back2", "last2"]))
        d = parse_date(d_raw)
        if not d or len(first) != 6:
            continue
        front3 = [x for x in re.findall(r"\d{3}", digits(front_raw))]
        back3 = [x for x in re.findall(r"\d{3}", digits(back3_raw))]
        records.append({
            "date": d.strftime("%d/%m/%Y"),
            "day": d.strftime("%A"),
            "first": first.zfill(6),
            "front3": front3[:2],
            "back3": back3[:2],
            "back2": back2.zfill(2)[-2:] if back2 else "",
        })
    # Deduplicate by draw date; last imported row wins.
    dedup = {r["date"]: r for r in records}
    return sorted(dedup.values(), key=lambda r: parse_date(r["date"]) or date.min)


def records_to_frame(records: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{
        "date_be": r["date"], "day": r.get("day", ""),
        "first_prize": r["first"],
        "front3": " ".join(r.get("front3", [])),
        "back3": " ".join(r.get("back3", [])),
        "last_2_digits": r.get("back2", ""),
    } for r in records])


def load_default_csv() -> list[dict]:
    # Streamlit Cloud persistent storage is not guaranteed; load bundled CSV if present.
    try:
        with open("history_thai.csv", "r", encoding="utf-8-sig", newline="") as f:
            return normalize_records(pd.read_csv(f, dtype=str).fillna(""))
    except (FileNotFoundError, pd.errors.EmptyDataError, UnicodeDecodeError):
        return []


if "history_records" not in st.session_state:
    st.session_state.history_records = load_default_csv()
if "ai_weights" not in st.session_state:
    st.session_state.ai_weights = dict(ai.AI_SETTINGS)

records: list[dict] = st.session_state.history_records
ai.history = records
ai.AI_SETTINGS.update(st.session_state.ai_weights)

# ---------- Shared prediction engine ----------
CORE_FORMULAS = [(name, fn) for name, fn in ai.formulas if name != "Cross Multiply"][:15]


def daily_for_day(day_name: str, prior: list[dict]) -> dict:
    return ai.get_daily_components(day_name, prior)


def formula_frequency(base: str, daily_number: str) -> tuple[list[dict], Counter, Counter]:
    outputs = []
    freq: Counter = Counter()
    support: Counter = Counter()
    for name, fn in CORE_FORMULAS:
        # Original engine formula wrapper and 6-digit base processing retained.
        raw = digits(ai.dynamic_formula_wrapper(fn, base, "first", daily_number, pad_result=False))
        four = raw[-4:].zfill(4)
        outputs.append({"Formula": name, "ผลลัพธ์": raw, "4 หลักที่นับ": four})
        freq.update(four)
        support.update(set(four))
    return outputs, freq, support


def rank_digits(freq: Counter, support: Counter, daily_number: str, daily_weight: float) -> list[str]:
    score = {d: float(freq[d]) + float(support[d]) * 0.15 for d in "0123456789"}
    # Daily Number contributes as a separate weighted signal; formula definitions are unchanged.
    if daily_number and daily_number != "-":
        for d in digits(daily_number):
            score[d] += daily_weight
    return sorted("0123456789", key=lambda d: (-score[d], -freq[d], -support[d], d))


def make_prediction(base: str, day_name: str, prior: list[dict], daily_weight: float = 1.5) -> dict:
    daily = daily_for_day(day_name, prior)
    outputs, freq, support = formula_frequency(base, daily["hybrid"])
    ranking = rank_digits(freq, support, daily["hybrid"], daily_weight)
    return {"daily": daily, "outputs": outputs, "frequency": freq,
            "support": support, "ranking": ranking,
            "sets": {n: "".join(ranking[:n]) for n in (5, 4, 3, 2)}}


def hit_count(predicted: str, actual: str) -> int:
    return sum((Counter(predicted) & Counter(digits(actual))).values())


def run_walk_forward(test_draws: int, daily_weight: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    if len(records) < 3:
        return pd.DataFrame(), pd.DataFrame()
    start = max(1, len(records) - test_draws)
    detail = []
    formula_totals = {name: {"points": 0, "tests": 0} for name, _ in CORE_FORMULAS}
    ensemble_totals = {n: {"hits": 0, "tests": 0} for n in (5, 4, 3, 2)}
    for idx in range(start, len(records)):
        prior = records[:idx]
        target = records[idx]
        base = prior[-1]["first"]
        day = target.get("day") or (parse_date(target["date"]).strftime("%A") if parse_date(target["date"]) else "Monday")
        daily = ai.get_daily_components(day, prior)
        outputs, freq, support = formula_frequency(base, daily["hybrid"])
        ranking = rank_digits(freq, support, daily["hybrid"], daily_weight)
        actual = target.get("back2", "")
        for item in outputs:
            if actual:
                h = hit_count(item["ผลลัพธ์"][-2:], actual)
                formula_totals[item["Formula"]]["points"] += h
                formula_totals[item["Formula"]]["tests"] += 2
        row = {"งวดเป้าหมาย": target["date"], "ฐานจากงวดก่อน": base,
               "Daily Hybrid": daily["hybrid"], "ผลจริง 2 ตัว": actual}
        for n in (5, 4, 3, 2):
            pred = "".join(ranking[:n])
            hits = sorted(set(pred) & set(digits(actual))) if actual else []
            row[f"ชุด {n} ตัว"] = pred
            row[f"เลขที่ตรง {n} ตัว"] = " ".join(hits)
            row[f"จำนวนเลขตรง {n} ตัว"] = len(hits)
            if actual:
                ensemble_totals[n]["hits"] += len(hits)
                ensemble_totals[n]["tests"] += len(set(digits(actual)))
        detail.append(row)
    formula_rows = []
    for name, vals in formula_totals.items():
        formula_rows.append({"สูตร": name, "จำนวนหลักที่ทดสอบ": vals["tests"],
                             "จำนวนหลักตรง": vals["points"],
                             "อัตราตรงรายหลัก (%)": round(vals["points"] / vals["tests"] * 100, 2) if vals["tests"] else 0})
    for n, vals in ensemble_totals.items():
        formula_rows.append({"สูตร": f"Ensemble Top {n}", "จำนวนหลักที่ทดสอบ": vals["tests"],
                             "จำนวนหลักตรง": vals["hits"],
                             "อัตราตรงรายหลัก (%)": round(vals["hits"] / vals["tests"] * 100, 2) if vals["tests"] else 0})
    return pd.DataFrame(detail), pd.DataFrame(formula_rows).sort_values("อัตราตรงรายหลัก (%)", ascending=False)


# ---------- Sidebar navigation ----------
page = st.sidebar.radio("เมนูหลัก", ["Dashboard", "AI Prediction", "Formula Analysis", "Backtest", "History & Data", "Settings"])
st.sidebar.caption(f"{APP_VERSION} · {len(records)} งวดในหน่วยความจำ")

if page == "Dashboard":
    st.subheader("ภาพรวมระบบ")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("History Records", len(records))
    c2.metric("Core Formulas", len(CORE_FORMULAS))
    c3.metric("Daily Engine", "Permanent Hybrid")
    c4.metric("Backtest", "Walk-forward")
    if records:
        latest = records[-1]
        st.markdown("#### ผลรางวัลล่าสุดในฐานข้อมูล")
        a, b, c, d = st.columns(4)
        a.metric("วันที่", latest["date"])
        b.metric("รางวัลที่ 1", latest["first"])
        c.metric("เลขท้าย 3 ตัว", " / ".join(latest.get("back3", [])) or "—")
        d.metric("เลขท้าย 2 ตัว", latest.get("back2") or "—")
        day = datetime.now().strftime("%A")
        daily = ai.get_daily_components(day, records)
        st.markdown("#### Daily Number วันนี้")
        x, y, z = st.columns(3)
        x.metric("Static", daily["static"])
        y.metric("Dynamic", daily["dynamic"])
        z.metric("Active Hybrid", daily["hybrid"])
        st.caption(daily["status"])
        st.info("ระบบจะใช้ข้อมูลย้อนหลังเฉพาะงวดก่อนหน้าในการคำนวณ Daily Number ระหว่าง Backtest เพื่อลดข้อมูลรั่วไหล")
    else:
        st.warning("ยังไม่มีข้อมูลประวัติ กรุณาอัปโหลด CSV หรือเพิ่มผลรางวัลในหน้า History & Data")

elif page == "AI Prediction":
    st.subheader("AI Prediction — 15 Formula Frequency Engine")
    if not records:
        st.warning("กรุณาเพิ่มข้อมูลประวัติอย่างน้อย 1 งวดก่อน")
    else:
        default_base = records[-1]["first"]
        c1, c2 = st.columns(2)
        base = c1.text_input("เลขฐาน 6 หลัก", value=default_base, max_chars=6)
        day_options = list(ai.DAY_MENU.values())
        default_day = datetime.now().strftime("%A")
        day = c2.selectbox("วันของงวดเป้าหมาย", day_options, index=day_options.index(default_day))
        use_today_history = st.checkbox("ใช้ข้อมูลประวัติทั้งหมดที่มีเพื่อคำนวณ Daily Number", value=True)
        prior = records if use_today_history else records[:-1]
        if st.button("คำนวณ AI Prediction", type="primary"):
            if len(digits(base)) != 6:
                st.error("เลขฐานต้องมี 6 หลัก")
            else:
                result = make_prediction(digits(base), day, prior, st.session_state.ai_weights["daily_weight"])
                daily = result["daily"]
                st.markdown("#### Daily Number")
                a, b, c = st.columns(3)
                a.metric("Static", daily["static"])
                b.metric("Dynamic", daily["dynamic"])
                c.metric("Active Hybrid", daily["hybrid"])
                st.caption(daily["status"])
                st.markdown("#### ชุดตัวเลขจาก Ensemble")
                cols = st.columns(4)
                for col, n in zip(cols, (5, 4, 3, 2)):
                    col.metric(f"Top {n} digits", result["sets"][n])
                st.markdown("#### ผลลัพธ์ครบ 15 สูตร")
                st.dataframe(pd.DataFrame(result["outputs"]), use_container_width=True, hide_index=True)
                freq_frame = pd.DataFrame([{"เลข": d, "ความถี่จากสูตร (60 หลัก)": result["frequency"][d],
                                            "จำนวนสูตรที่สนับสนุน": result["support"][d]} for d in result["ranking"]])
                st.markdown("#### Frequency Ranking")
                st.dataframe(freq_frame, use_container_width=True, hide_index=True)
                st.caption("ชุด 5/4/3/2 หลักเป็นการคัดเลขไม่ซ้ำตามคะแนน ไม่ใช่การเรียง permutation และไม่ใช่การรับประกันผล")

elif page == "Formula Analysis":
    st.subheader("Formula Analysis")
    if len(records) < 2:
        st.warning("ต้องมีประวัติอย่างน้อย 2 งวด")
    else:
        mode_label = st.selectbox("ตำแหน่งผลรางวัลสำหรับประเมิน", ["เลขท้าย 2 ตัว", "เลขท้าย 3 ตัว", "เลขหน้า 3 ตัว"])
        mode = {"เลขท้าย 2 ตัว": "back2", "เลขท้าย 3 ตัว": "back3", "เลขหน้า 3 ตัว": "front3"}[mode_label]
        get_actual = lambda r: r.get(mode, "") if mode == "back2" else (r.get(mode, [""])[0] if r.get(mode) else "")
        rows = []
        test = records[-min(60, len(records)):]
        for name, fn in CORE_FORMULAS:
            total_hit = total_digits = 0
            for i in range(len(test)-1):
                actual = get_actual(test[i+1])
                if not actual: continue
                next_day = test[i+1].get("day", "Monday")
                daily = ai.get_daily_components(next_day, test[:i+1])["hybrid"]
                pred = ai.dynamic_formula_wrapper(fn, test[i]["first"], mode, daily)
                total_hit += hit_count(pred, actual)
                total_digits += len(digits(actual))
            rows.append({"สูตร": name, "หลักตรง": total_hit, "หลักทดสอบ": total_digits,
                         "อัตราตรงรายหลัก (%)": round(total_hit/total_digits*100, 2) if total_digits else 0})
        st.dataframe(pd.DataFrame(rows).sort_values("อัตราตรงรายหลัก (%)", ascending=False), use_container_width=True, hide_index=True)
        st.caption("เป็นการวัดการทับซ้อนของตัวเลขแบบไม่สนตำแหน่ง ไม่ใช่ความแม่นยำของเลขรางวัลเต็มชุด")

elif page == "Backtest":
    st.subheader("Walk-forward Backtest")
    st.caption("แต่ละงวดทดสอบใช้เฉพาะข้อมูลก่อนงวดเป้าหมาย และคำนวณ Hybrid Daily จากประวัติที่มี ณ เวลานั้น")
    if len(records) < 3:
        st.warning("ต้องมีอย่างน้อย 3 งวดที่มีผลรางวัลเพื่อทดสอบ")
    else:
        c1, c2 = st.columns(2)
        ntest = c1.slider("จำนวนงวดทดสอบล่าสุด", 2, min(100, len(records)-1), min(30, len(records)-1))
        dw = c2.slider("Daily Number weight", 0.0, 3.0, float(st.session_state.ai_weights["daily_weight"]), 0.1)
        if st.button("Run Backtest", type="primary"):
            detail, summary = run_walk_forward(ntest, dw)
            st.markdown("#### ผลสรุป")
            st.dataframe(summary, use_container_width=True, hide_index=True)
            st.markdown("#### รายงวด")
            st.dataframe(detail, use_container_width=True, hide_index=True)
            st.download_button("ดาวน์โหลดผล Backtest CSV", detail.to_csv(index=False).encode("utf-8-sig"), "thai_ai_backtest.csv", "text/csv")

elif page == "History & Data":
    st.subheader("History Database & Data Import")
    st.markdown("#### อัปโหลด CSV")
    uploaded = st.file_uploader("เลือกไฟล์ history_thai.csv", type=["csv"])
    if uploaded is not None:
        try:
            raw_bytes = uploaded.getvalue()
            try:
                frame = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, encoding="utf-8-sig").fillna("")
            except UnicodeDecodeError:
                frame = pd.read_csv(io.BytesIO(raw_bytes), dtype=str, encoding="cp874").fillna("")
            imported = normalize_records(frame)
            st.write(f"อ่านได้ {len(imported)} งวด จากไฟล์ {len(frame)} แถว")
            if st.button("แทนที่ฐานข้อมูลด้วยไฟล์นี้"):
                st.session_state.history_records = imported
                st.rerun()
        except Exception as exc:
            st.error(f"อ่าน CSV ไม่สำเร็จ: {type(exc).__name__}: {exc}")
    st.markdown("#### เพิ่มผลรางวัลด้วยตนเอง")
    with st.form("add_draw"):
        c1, c2, c3 = st.columns(3)
        d = c1.date_input("วันที่งวด")
        first = c2.text_input("รางวัลที่ 1 (6 หลัก)", max_chars=6)
        back2 = c3.text_input("เลขท้าย 2 ตัว", max_chars=2)
        front = st.text_input("เลขหน้า 3 ตัว (คั่นด้วยช่องว่าง)")
        back = st.text_input("เลขท้าย 3 ตัว (คั่นด้วยช่องว่าง)")
        submitted = st.form_submit_button("บันทึกงวด")
        if submitted:
            if len(digits(first)) != 6 or (back2 and len(digits(back2)) != 2):
                st.error("กรุณาตรวจสอบความยาวรางวัลที่ 1 (6 หลัก) และเลขท้าย 2 ตัว (2 หลัก)")
            else:
                new = {"date": d.strftime("%d/%m/%Y"), "day": d.strftime("%A"),
                       "first": digits(first).zfill(6),
                       "front3": re.findall(r"\d{3}", digits(front)),
                       "back3": re.findall(r"\d{3}", digits(back)),
                       "back2": digits(back2).zfill(2) if back2 else ""}
                merged = {r["date"]: r for r in st.session_state.history_records}
                merged[new["date"]] = new
                st.session_state.history_records = sorted(merged.values(), key=lambda r: parse_date(r["date"]) or date.min)
                st.rerun()
    if records:
        st.markdown("#### ข้อมูลในหน่วยความจำ")
        st.dataframe(records_to_frame(records), use_container_width=True, hide_index=True)
        st.download_button("ดาวน์โหลด history_thai.csv", records_to_frame(records).to_csv(index=False).encode("utf-8-sig"), "history_thai.csv", "text/csv")
        if st.button("ล้างข้อมูลทั้งหมด", type="secondary"):
            st.session_state.history_records = []
            st.rerun()
    st.markdown("#### ตรวจสอบการเชื่อมต่อ ThaiORC")
    url = st.text_input("ThaiORC URL", THAIORC_URL)
    if st.button("ทดสอบการเชื่อมต่อ ThaiORC"):
        try:
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "th-TH,th;q=0.9"}, timeout=20)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")
            tables = soup.find_all("table")
            st.success(f"เชื่อมต่อสำเร็จ · HTTP {resp.status_code} · พบ {len(tables)} ตาราง")
            st.warning("ยังไม่เพิ่มผลจาก ThaiORC ลงฐานข้อมูลอัตโนมัติ เพราะต้องยืนยัน mapping ของคอลัมน์กับโครงสร้างหน้าเว็บก่อน เพื่อป้องกันการนำเลขผิดช่องเข้าฐานข้อมูล")
            if tables:
                preview = []
                for tr in tables[0].find_all("tr")[:15]:
                    preview.append([td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"], recursive=False)])
                st.dataframe(pd.DataFrame(preview), use_container_width=True, hide_index=True)
        except requests.exceptions.SSLError as exc:
            st.error(f"SSL Error: {exc}")
        except requests.exceptions.RequestException as exc:
            st.error(f"Connection Error: {type(exc).__name__}: {exc}")

elif page == "Settings":
    st.subheader("AI Settings")
    st.caption("น้ำหนักมีผลกับการจัดอันดับ Ensemble เท่านั้น ไม่แก้ไขสูตร 15 สูตรเดิม")
    current = st.session_state.ai_weights
    fw = st.number_input("Formula weight", 0.0, 5.0, float(current.get("formula_weight", 1.0)), 0.1, disabled=True)
    dw = st.slider("Daily Number weight", 0.0, 3.0, float(current.get("daily_weight", 1.5)), 0.1)
    if st.button("บันทึกการตั้งค่า"):
        current["daily_weight"] = dw
        st.session_state.ai_weights = current
        st.success("บันทึกการตั้งค่าใน session นี้แล้ว")
    st.markdown("#### สูตรที่โหลด")
    st.write(", ".join(name for name, _ in CORE_FORMULAS))
    st.caption("ข้อมูล session บน Streamlit Cloud อาจหายเมื่อแอป restart; ดาวน์โหลด CSV เก็บไว้และอัปโหลดกลับเมื่อเริ่ม session ใหม่")

st.sidebar.divider()
st.sidebar.caption("หมายเหตุ: ผลลัพธ์เป็นการวิเคราะห์เชิงสถิติ ไม่ใช่การรับประกันผลสลาก")
