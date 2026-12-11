"""🏠 홈: 오늘의 동아리방 한눈에 보기"""
from datetime import date, timedelta

import streamlit as st

import config as C
import logic as L
from utils import (hours_label, to_hhmm, now_kst, today_kst, date_label, leaf_svg, stock_badge,
                   esc, card)


def go_to(page: str):
    st.session_state["page"] = page


def week_range(today: date):
    """오늘이 들어 있는 주의 월요일 ~ 일요일"""
    monday = today - timedelta(days=today.weekday())
    return monday, monday + timedelta(days=6)


def render():
    now = now_kst()
    today = today_kst()
    cur = now.hour * 60 + now.minute
    monday, sunday = week_range(today)
    st.title(f"{C.APP_ICON} 오늘의 동아리방")
    st.caption(f"{date_label(today)} {now:%H:%M} 기준 · 예약 가능 시간 {hours_label()}")

    table = L.seat_table(today)
    cur_row = table[(table["start_min"] <= cur) & (cur < table["start_min"] + C.SLOT_MINUTES)]
    ev = L.active_events()
    week_ev = ev[(ev["date"] >= monday.isoformat()) & (ev["date"] <= sunday.isoformat())]
    week_ev = week_ev.sort_values(["date", "start"])
    teas = L.active_teas()

    # ---------- 상단 숫자 카드 ----------
    c1, c2, c3 = st.columns(3)
    if cur_row.empty:
        c1.metric("현재 남은 자리", f"{to_hhmm(C.OPEN_MIN)}부터", help=f"예약 가능 시간 {hours_label()}")
    else:
        r = cur_row.iloc[0]
        c1.metric("현재 남은 자리", "🔒 일정 중" if r["locked"] else f"{r['free']} / {C.TOTAL_SEATS}석")
    c2.metric("이번 주 동아리방 일정", f"{len(week_ev)}개")
    c3.metric("마실 수 있는 차", f"{int((teas['status'] != '소진').sum())}종")

    # ---------- 현재 남은 자리 (지금부터 4시간, 숫자) ----------
    st.subheader("🪑 오늘 남은 자리")
    upcoming = table[table["start_min"] + C.SLOT_MINUTES > cur].head(8)
    if upcoming.empty:
        st.caption("오늘 예약 시간이 끝났어요. 내일 자리는 좌석 예약에서 확인하세요.")
    else:
        cells = []
        for r in upcoming.itertuples():
            num = ('<div style="font-size:1.3em">🔒</div>' if r.locked
                   else f'<div style="font-size:1.6em;font-weight:700">{r.free}</div>')
            cells.append(
                f'<div style="flex:1;min-width:70px;text-align:center;border:1px solid rgba(128,128,128,0.25);'
                f'border-radius:10px;padding:8px 4px"><div style="font-size:0.85em;color:gray">{r.start}</div>'
                f'{num}<div style="font-size:0.75em;color:gray">석 남음</div></div>')
        st.markdown(f'<div style="display:flex;gap:8px;flex-wrap:wrap">{"".join(cells)}</div>',
                    unsafe_allow_html=True)
    st.write("")
    st.button("좌석 예약하러 가기 →", on_click=go_to, args=("🪑 좌석 예약",))

    left, right = st.columns(2)

    # ---------- 이번 주 동아리방 일정 (월~일) ----------
    with left:
        st.subheader("📅 이번 주 동아리방 일정")
        st.caption(f"{date_label(monday)} ~ {date_label(sunday)}")
        if week_ev.empty:
            st.caption("이번 주는 예정된 일정이 없어요.")
        for d, group in week_ev.groupby("date", sort=True):
            day = date.fromisoformat(d)
            label = date_label(day) + (" · 오늘" if day == today else "")
            st.markdown(f"**{label}**")
            for _, e in group.iterrows():
                seats = L._int(e["seats"])
                use = "동방 전체 사용" if seats >= C.TOTAL_SEATS else f"{seats}석 사용"
                card(f'<b>{C.EVENT_ICON} {e["start"]}~{e["end"]} {esc(e["title"])}</b>'
                     f'<div style="color:gray;font-size:0.88em">{use}</div>')
        st.button("전체 일정 보기 →", on_click=go_to, args=("📅 동아리방 행사 일정",))

    # ---------- 차 재고 확인 ----------
    with right:
        st.subheader("🍃 차 재고 확인")
        if teas.empty:
            st.caption("등록된 차가 없어요.")
        else:
            order = {c: i for i, c in enumerate(C.TEA_CATEGORIES)}
            view = teas.assign(_c=teas["category"].map(order)).sort_values(["_c", "name"])
            lines = [f'<div style="margin:4px 0">{leaf_svg(t["category"], 18)} {esc(t["name"])} '
                     f'{stock_badge(t["status"])}</div>' for _, t in view.iterrows()]
            st.markdown("".join(lines), unsafe_allow_html=True)
        st.button("차 재고 자세히 보기 →", on_click=go_to, args=("🍃 차 재고",))
