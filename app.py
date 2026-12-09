
def fetch_thaiorc_rows(
    url: str = DEFAULT_THAIORC_URL,
    timeout: int = 20,
) -> Tuple[List[Dict], str]:

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36",
        "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
    }

    resp = requests.get(
        url,
        headers=headers,
        timeout=timeout,
        verify=certifi.where()
    )
    resp.raise_for_status()

    html = _decode_response(resp)
    soup = BeautifulSoup(html, "html.parser")

    rows = []

    # อ่านข้อมูลจากตาราง HTML โดยตรง
    for table in soup.find_all("table"):
        for tr in table.find_all("tr"):
            cells = tr.find_all(["td", "th"], recursive=False)

            if len(cells) < 3:
                continue

            values = [
                cell.get_text(" ", strip=True)
                for cell in cells
            ]

            row_text = " ".join(values)
            draw_date = _parse_thai_date(row_text)

            if not draw_date:
                continue

            # แยกตัวเลขตามแต่ละช่อง ไม่ค้นหาทั้งหน้าเว็บ
            numbers = []
            for value in values:
                found = re.findall(r"(?<!\d)\d+(?!\d)", value)
                numbers.append(found)

            # หาเลขรางวัลที่ 1
            six = ""
            for group in numbers:
                six = next(
                    (n for n in group if len(n) == 6),
                    ""
                )
                if six:
                    break

            if not six:
                continue

            # หาเลข 3 ตัวและ 2 ตัวจากช่องข้อมูล
            three_values = []
            two_values = []

            for group in numbers:
                for n in group:
                    if len(n) == 3 and n not in three_values:
                        three_values.append(n)
                    elif len(n) == 2 and n not in two_values:
                        two_values.append(n)

            rows.append({
                "date": draw_date,
                "six": six,
                "front3_1": three_values[0] if len(three_values) > 0 else "",
                "front3_2": three_values[1] if len(three_values) > 1 else "",
                "back3_1": three_values[2] if len(three_values) > 2 else "",
                "back3_2": three_values[3] if len(three_values) > 3 else "",
                "last2": two_values[-1] if two_values else "",
            })

    # เรียงจากงวดล่าสุด
    rows.sort(
        key=lambda x: x["date"],
        reverse=True
    )

    return rows, url
