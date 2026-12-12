"""여러 화면에서 같이 쓰는 도우미 함수들."""
import re
import uuid
from datetime import datetime, date, time, timedelta

import streamlit as st

import config as C


# ---------------- 시간 ----------------
def now_kst() -> datetime:
    return datetime.now(C.KST).replace(tzinfo=None)


def today_kst() -> date:
    return now_kst().date()


def now_str() -> str:
    return now_kst().strftime("%Y-%m-%d %H:%M:%S")


def to_min(hhmm: str) -> int:
    """'14:30' -> 870 (자정부터 몇 분인지)"""
    h, m = str(hhmm).split(":")[:2]
    return int(h) * 60 + int(m)


def to_hhmm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def slot_starts() -> list:
    """운영 시간 안의 모든 예약 칸 시작 시각(분) 목록"""
    return list(range(C.OPEN_MIN, C.CLOSE_MIN, C.SLOT_MINUTES))


def hours_label() -> str:
    """운영 시간 문구: '24시간' 또는 '10:00~22:00'"""
    if C.OPEN_MIN == 0 and C.CLOSE_MIN >= 24 * 60:
        return "24시간"
    return f"{to_hhmm(C.OPEN_MIN)}~{to_hhmm(C.CLOSE_MIN)}"


def overlaps(s1: int, e1: int, s2: int, e2: int) -> bool:
    """두 시간 구간 [s1, e1), [s2, e2)가 겹치는지"""
    return s1 < e2 and s2 < e1


def duration_label(n_slots: int) -> str:
    """칸 수 -> '1시간 30분' 같은 문구"""
    total = n_slots * C.SLOT_MINUTES
    h, m = divmod(total, 60)
    parts = []
    if h:
        parts.append(f"{h}시간")
    if m:
        parts.append(f"{m}분")
    return " ".join(parts)


def weekday_kr(d: date) -> str:
    return "월화수목금토일"[d.weekday()]


def date_label(d: date) -> str:
    return f"{d.month}/{d.day}({weekday_kr(d)})"


def new_id(prefix: str) -> str:
    return f"{prefix}{now_kst().strftime('%m%d')}-{uuid.uuid4().hex[:6].upper()}"


# ---------------- 입력 검사 ----------------
STUDENT_ID_RE = re.compile(r"^\d{4}-\d{5}$")


def check_identity(student_id: str, name: str):
    """학번·이름 형식을 검사한다. 문제가 있으면 오류 문구, 없으면 None."""
    if not student_id or not name:
        return "학번과 이름을 모두 입력해 주세요."
    if not STUDENT_ID_RE.match(student_id.strip()):
        return "학번은 2024-12345 형식으로 입력해 주세요."
    if len(name.strip()) < 2:
        return "이름을 정확히 입력해 주세요."
    return None


PRIVACY_NOTE = ("(필수체크) 입력한 학번과 이름은 다른 회원에게 보이지 않고 운영진만 확인하며, "
                "중복 방지와 본인 확인에만 사용합니다.")


def flash(msg: str) -> None:
    """st.rerun() 뒤에도 보이도록 알림 문구를 저장해 둔다 (streamlit_app.py에서 띄움)."""
    st.session_state["flash"] = msg


# ---------------- 운영진 ----------------
def admin_code() -> str:
    try:
        return str(st.secrets.get("admin_code", C.DEFAULT_ADMIN_CODE))
    except Exception:
        return C.DEFAULT_ADMIN_CODE


def is_admin() -> bool:
    return st.session_state.get("is_admin", False)


# ---------------- 화면 요소 ----------------
def leaf_svg(category: str, size: int = 26) -> str:
    """다류 색에 맞는 찻잎(기타는 꽃) 아이콘 SVG"""
    main, sub = C.TEA_COLORS.get(category, C.TEA_COLORS["기타"])
    if category not in C.TEA_COLORS or category == "기타":
        return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
                f'style="vertical-align:middle"><g fill="{main}">'
                '<circle cx="12" cy="6.5" r="3.5"/><circle cx="17.2" cy="10.3" r="3.5"/>'
                '<circle cx="15.2" cy="16.5" r="3.5"/><circle cx="8.8" cy="16.5" r="3.5"/>'
                f'<circle cx="6.8" cy="10.3" r="3.5"/></g>'
                f'<circle cx="12" cy="12" r="2.6" fill="{sub}"/></svg>')
    stroke = ' stroke="#B4A86A" stroke-width="0.8"' if category == "백차" else ""
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'style="vertical-align:middle">'
            f'<path d="M5 19C5 10 11 4 20 4c0 9-6 15-15 15z" fill="{main}"{stroke}/>'
            f'<path d="M5 19L14 10" stroke="{sub}" stroke-width="1.2" fill="none"/></svg>')


def badge(text: str, bg: str, fg: str) -> str:
    return (f'<span style="background:{bg};color:{fg};padding:2px 10px;'
            f'border-radius:10px;font-size:0.85em;font-weight:600;'
            f'white-space:nowrap">{text}</span>')


def stock_badge(status: str) -> str:
    bg, fg = C.STOCK_BADGE.get(status, ("#F1EFE8", "#5F5E5A"))
    return badge(status, bg, fg)


def esc(text) -> str:
    """사용자가 입력한 글을 HTML로 띄울 때 태그가 실행되지 않도록 바꾼다."""
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def card(html: str) -> None:
    st.markdown(
        f'<div style="border:1px solid rgba(128,128,128,0.25);border-radius:12px;'
        f'padding:14px 16px;margin-bottom:10px;">{html}</div>',
        unsafe_allow_html=True)
