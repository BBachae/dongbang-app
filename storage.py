"""데이터 저장소.

- Streamlit secrets에 구글 서비스 계정 정보가 있으면 구글 시트에 저장한다.
- 없으면 data/ 폴더의 CSV 파일에 저장한다(내 컴퓨터에서 테스트할 때).

다른 파일에서는 read_table(), append_row(), write_table()만 쓰면 되고,
실제로 어디에 저장되는지는 신경 쓰지 않아도 된다.
"""
import json
import os

import pandas as pd
import streamlit as st

# 테이블(=구글 시트의 탭) 이름과 열 목록
SCHEMAS = {
    "reservations": ["res_id", "date", "start", "end", "student_id", "name",
                     "people", "status", "cancel_reason", "created_at"],
    "schedule": ["event_id", "title", "date", "start", "end", "seats",
                 "signup", "capacity", "description", "created_at", "deleted"],
    "schedule_signups": ["event_id", "student_id", "name", "created_at"],
    "inventory": ["tea_id", "name", "category", "detail", "status", "guide",
                  "note", "added_at", "updated_at",
                  "updated_by", "active"],
    "inventory_log": ["logged_at", "tea_id", "name", "category", "status", "updated_by"],
    "requests": ["req_id", "type", "title", "content", "link", "student_id",
                 "name", "status", "created_at"],
    "votes": ["req_id", "student_id", "name", "created_at"],
    "sharing": ["share_id", "title", "content", "when_where", "slots",
                "student_id", "name", "status", "created_at"],
    "sharing_signups": ["share_id", "student_id", "name", "created_at"],
}

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def _use_sheets() -> bool:
    try:
        has_key = "gcp_service_account" in st.secrets or "gcp_service_account_json" in st.secrets
        return has_key and "sheet_url" in st.secrets
    except Exception:  # secrets.toml 파일이 아예 없을 때
        return False


def _service_account_info() -> dict:
    """서비스 계정 키를 secrets에서 읽는다.

    - gcp_service_account_json: 다운로드한 키 파일(JSON) 내용을 통째로 붙여 넣은 경우
    - [gcp_service_account]: 키 값을 항목별로 옮겨 적은 경우
    """
    if "gcp_service_account_json" in st.secrets:
        return json.loads(st.secrets["gcp_service_account_json"])
    return dict(st.secrets["gcp_service_account"])


def backend_name() -> str:
    return "구글 시트" if _use_sheets() else "로컬 CSV (테스트 모드)"


# ---------------- 구글 시트 ----------------
@st.cache_resource(show_spinner=False)
def _spreadsheet():
    import gspread
    gc = gspread.service_account_from_dict(_service_account_info())
    return gc.open_by_url(st.secrets["sheet_url"])


def _worksheet(table: str):
    import gspread
    sh = _spreadsheet()
    try:
        return sh.worksheet(table)
    except gspread.WorksheetNotFound:
        ws = sh.add_worksheet(title=table, rows=200, cols=len(SCHEMAS[table]))
        ws.update(range_name="A1", values=[SCHEMAS[table]])
        return ws


# ---------------- 공통 함수 ----------------
@st.cache_data(ttl=30, show_spinner=False)
def _read_cached(table: str) -> pd.DataFrame:
    cols = SCHEMAS[table]
    if _use_sheets():
        values = _worksheet(table).get_all_values()
        if not values:
            return pd.DataFrame(columns=cols)
        header, rows = values[0], values[1:]
        df = pd.DataFrame(rows, columns=header) if rows else pd.DataFrame(columns=header)
    else:
        path = os.path.join(DATA_DIR, f"{table}.csv")
        if not os.path.exists(path):
            return pd.DataFrame(columns=cols)
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    # 열이 빠져 있으면 빈 값으로 채우고, 순서를 스키마에 맞춘다.
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    return df[cols].astype(str)


def read_table(table: str) -> pd.DataFrame:
    """테이블 전체를 DataFrame(모든 값은 문자열)으로 읽는다."""
    return _read_cached(table).copy()


def append_row(table: str, row: dict) -> None:
    """한 줄을 추가한다."""
    cols = SCHEMAS[table]
    values = [str(row.get(c, "")) for c in cols]
    if _use_sheets():
        _worksheet(table).append_row(values, value_input_option="RAW")
    else:
        os.makedirs(DATA_DIR, exist_ok=True)
        path = os.path.join(DATA_DIR, f"{table}.csv")
        new = pd.DataFrame([values], columns=cols)
        if os.path.exists(path):
            new.to_csv(path, mode="a", header=False, index=False)
        else:
            new.to_csv(path, index=False)
    _read_cached.clear()


def append_rows(table: str, rows: list) -> None:
    """여러 줄을 한 번에 추가한다(시트 API 호출 횟수를 줄이기 위해)."""
    if not rows:
        return
    cols = SCHEMAS[table]
    values = [[str(r.get(c, "")) for c in cols] for r in rows]
    if _use_sheets():
        _worksheet(table).append_rows(values, value_input_option="RAW")
    else:
        os.makedirs(DATA_DIR, exist_ok=True)
        path = os.path.join(DATA_DIR, f"{table}.csv")
        new = pd.DataFrame(values, columns=cols)
        if os.path.exists(path):
            new.to_csv(path, mode="a", header=False, index=False)
        else:
            new.to_csv(path, index=False)
    _read_cached.clear()


def write_table(table: str, df: pd.DataFrame) -> None:
    """테이블 전체를 df 내용으로 덮어쓴다(수정·삭제할 때 사용)."""
    cols = SCHEMAS[table]
    df = df.copy()
    for c in cols:
        if c not in df.columns:
            df[c] = ""
    df = df[cols].astype(str)
    if _use_sheets():
        ws = _worksheet(table)
        ws.clear()
        ws.update(range_name="A1", values=[cols] + df.values.tolist(),
                  value_input_option="RAW")
    else:
        os.makedirs(DATA_DIR, exist_ok=True)
        df.to_csv(os.path.join(DATA_DIR, f"{table}.csv"), index=False)
    _read_cached.clear()


def refresh() -> None:
    """캐시를 비워서 최신 데이터를 다시 읽게 한다."""
    _read_cached.clear()
