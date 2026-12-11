"""좌석 계산, 일정 반영, 자동 취소 등 핵심 로직.

화면 코드와 분리해 두어서 따로 테스트할 수 있다.
"""
from datetime import date, timedelta

import pandas as pd

import config as C
import storage as S
from utils import to_min, to_hhmm, slot_starts, overlaps, today_kst, now_kst, now_str

ACTIVE = "예약"


# ---------------- 데이터 정리 ----------------
def active_reservations(day: date = None) -> pd.DataFrame:
    df = S.read_table("reservations")
    df = df[df["status"] == ACTIVE]
    if day is not None:
        df = df[df["date"] == day.isoformat()]
    return df


def active_events(day: date = None) -> pd.DataFrame:
    df = S.read_table("schedule")
    df = df[df["deleted"] != "Y"]
    if day is not None:
        df = df[df["date"] == day.isoformat()]
    return df


def _int(x, default=0) -> int:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return default


# ---------------- 좌석 계산 ----------------
def seat_table(day: date, res: pd.DataFrame = None, ev: pd.DataFrame = None) -> pd.DataFrame:
    """해당 날짜의 30분 칸마다 일반 예약 인원, 일정 사용 좌석, 남은 자리를 계산한다."""
    if res is None:
        res = active_reservations(day)
    if ev is None:
        ev = active_events(day)
    rows = []
    for s in slot_starts():
        e = s + C.SLOT_MINUTES
        reserved = sum(_int(r.people, 1) for r in res.itertuples()
                       if overlaps(s, e, to_min(r.start), to_min(r.end)))
        ev_here = [x for x in ev.itertuples()
                   if overlaps(s, e, to_min(x.start), to_min(x.end))]
        event_seats = min(C.TOTAL_SEATS, sum(_int(x.seats) for x in ev_here))
        free = max(0, C.TOTAL_SEATS - reserved - event_seats)
        rows.append({
            "start": to_hhmm(s), "end": to_hhmm(e), "start_min": s,
            "reserved": reserved, "event_seats": event_seats, "free": free,
            "locked": event_seats >= C.TOTAL_SEATS,
            "events": ", ".join(f"{C.EVENT_ICON} {x.title}" for x in ev_here),
        })
    return pd.DataFrame(rows)


def bookable_dates() -> list:
    t = today_kst()
    return [t + timedelta(days=i) for i in range(C.BOOKING_DAYS_AHEAD + 1)]


def check_reservation(day: date, start: str, n_slots: int, student_id: str, people: int = 1):
    """예약 가능 여부를 검사한다. 불가능하면 이유(문자열), 가능하면 None."""
    if day not in bookable_dates():
        return f"예약은 오늘부터 {C.BOOKING_DAYS_AHEAD}일 뒤까지만 가능해요."
    s = to_min(start)
    e = s + n_slots * C.SLOT_MINUTES
    if s < C.OPEN_MIN:
        return f"예약은 {to_hhmm(C.OPEN_MIN)}부터 할 수 있어요."
    if (s - C.OPEN_MIN) % C.SLOT_MINUTES:
        return f"시작 시간은 {C.SLOT_MINUTES}분 단위로 골라 주세요."
    if e > C.CLOSE_MIN:
        if C.CLOSE_MIN >= 24 * 60:
            return "예약은 자정(24:00)까지만 할 수 있어요. 다음 날 시간은 그 날짜로 따로 예약해 주세요."
        return f"동방은 {to_hhmm(C.CLOSE_MIN)}에 닫아요. 이용 시간을 줄여 주세요."
    now = now_kst()
    if day == now.date() and s < now.hour * 60 + now.minute - C.SLOT_MINUTES + 1:
        return "이미 지난 시간은 예약할 수 없어요."
    if n_slots > C.MAX_SLOTS_PER_RESERVATION:
        return f"한 번에 최대 {C.MAX_SLOTS_PER_RESERVATION * C.SLOT_MINUTES // 60}시간까지 예약할 수 있어요."
    # 같은 날 아직 끝나지 않은 내 예약이 있으면, 그 예약이 끝난 뒤에 다음 예약을 할 수 있다.
    mine = active_reservations(day)
    mine = mine[mine["student_id"] == student_id]
    now_min = now.hour * 60 + now.minute
    for r in mine.itertuples():
        finished = day < now.date() or (day == now.date() and to_min(r.end) <= now_min)
        if not finished:
            return (f"이 날 이미 {r.start}~{r.end} 예약이 있어요 (예약번호 {r.res_id}). "
                    "그 예약이 끝난 뒤에 남은 자리가 있으면 다시 예약할 수 있어요.")
    table = seat_table(day)
    window = table[(table["start_min"] >= s) & (table["start_min"] < e)]
    for row in window.itertuples():
        if row.locked:
            return f"{row.start}에는 동방 일정({row.events})이 있어 예약할 수 없어요."
        if row.free < people:
            return f"{row.start}에는 남은 자리가 없어요."
    return None


# ---------------- 일정 등록 시 자동 취소 ----------------
def apply_event_priority(day: date, start: str, end: str, seats: int, title: str) -> list:
    """새 동방 일정이 들어오면 자리가 모자라는 시간대의 일반 예약을 취소한다.

    - 전체 사용(좌석 10석) 일정: 겹치는 예약을 모두 취소
    - 일부 사용 일정: 자리가 모자랄 때만 늦게 들어온 예약부터 취소
    취소된 예약번호 목록을 돌려준다.
    """
    all_res = S.read_table("reservations")
    ev = active_events(day)  # 새 일정이 이미 저장된 상태에서 호출된다
    s_new, e_new = to_min(start), to_min(end)
    cancelled = []
    reason = f"동방 일정({title})으로 취소"

    for slot in slot_starts():
        se = slot + C.SLOT_MINUTES
        if not overlaps(slot, se, s_new, e_new):
            continue
        event_seats = min(C.TOTAL_SEATS, sum(_int(x.seats) for x in ev.itertuples()
                                             if overlaps(slot, se, to_min(x.start), to_min(x.end))))
        capacity = C.TOTAL_SEATS - event_seats
        here = all_res[(all_res["status"] == ACTIVE) & (all_res["date"] == day.isoformat())]
        here = here[[overlaps(slot, se, to_min(a), to_min(b))
                     for a, b in zip(here["start"], here["end"])]] if len(here) else here
        here = here.sort_values("created_at", kind="stable")  # 먼저 예약한 사람 우선
        used = 0
        for idx, r in here.iterrows():
            p = _int(r["people"], 1)
            if used + p <= capacity:
                used += p
            else:
                all_res.loc[idx, "status"] = "취소(동방 일정)"
                all_res.loc[idx, "cancel_reason"] = reason
                cancelled.append(r["res_id"])
    if cancelled:
        S.write_table("reservations", all_res)
    return cancelled


# ---------------- 재고 ----------------
def active_teas() -> pd.DataFrame:
    df = S.read_table("inventory")
    return df[df["active"] != "N"]


def last_inventory_update() -> str:
    df = active_teas()
    if df.empty:
        return ""
    vals = [v for v in df["updated_at"] if v]
    return max(vals) if vals else ""


# ---------------- 요청 / 투표 ----------------
def requests_with_votes() -> pd.DataFrame:
    req = S.read_table("requests")
    votes = S.read_table("votes")
    counts = votes.groupby("req_id").size() if len(votes) else pd.Series(dtype=int)
    req["votes"] = req["req_id"].map(counts).fillna(0).astype(int)
    return req
