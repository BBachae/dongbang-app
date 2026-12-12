"""🪑 좌석 예약 화면"""
import streamlit as st

import config as C
import storage as S
import logic as L
from utils import (to_min, to_hhmm, date_label, new_id, now_str, now_kst, today_kst,
                   check_identity, PRIVACY_NOTE, esc, duration_label, flash, hours_label)


def seat_grid_html(table, day) -> str:
    """시간대별 남은 자리를 숫자 표로 만든다. 오늘 이미 지난 시간은 회색으로 표시한다."""
    now = now_kst()
    rows = []
    for r in table.itertuples():
        past = day == now.date() and r.start_min + C.SLOT_MINUTES <= now.hour * 60 + now.minute
        if past:
            style = "color:#B4B2A9;"
            status = "지난 시간"
        elif r.locked:
            style = ""
            status = '<span style="color:#888780">🔒 예약 불가</span>'
        else:
            style = ""
            status = f'<b>{r.free}석</b> / {C.TOTAL_SEATS}'
        ev = esc(r.events)
        if r.event_seats and not r.locked:
            ev += f" ({r.event_seats}석 사용)"
        rows.append(
            f'<tr style="{style}border-top:1px solid rgba(128,128,128,0.15)">'
            f'<td style="padding:4px 10px;white-space:nowrap">{r.start}~{r.end}</td>'
            f'<td style="padding:4px 10px;white-space:nowrap">{status}</td>'
            f'<td style="padding:4px 10px;font-size:0.88em">{ev}</td></tr>')
    return ('<div style="max-height:520px;overflow-y:auto;border:1px solid rgba(128,128,128,0.2);'
            'border-radius:10px"><table style="width:100%;border-collapse:collapse;font-size:0.93em">'
            '<tr style="text-align:left;color:gray;position:sticky;top:0;background:#F1EFE8">'
            '<th style="padding:6px 10px">시간</th><th style="padding:6px 10px">남은 자리</th>'
            '<th style="padding:6px 10px">동방 일정</th></tr>' + "".join(rows) + "</table></div>")


def render():
    st.header("🪑 좌석 예약")
    st.caption(f"동방 좌석 {C.TOTAL_SEATS}석 · 예약 가능 시간 {hours_label()} · {C.SLOT_MINUTES}분 단위 · "
               f"오늘부터 {C.BOOKING_DAYS_AHEAD}일 뒤까지 예약 가능")
    st.caption(f"예약은 본인 1명만 할 수 있고, 한 번에 최대 {duration_label(C.MAX_SLOTS_PER_RESERVATION)}이에요. "
               "예약한 시간이 끝난 뒤 그날 남은 자리가 있으면 다시 예약할 수 있어요.")

    tab1, tab2 = st.tabs(["예약하기", "내 예약 조회·취소"])

    with tab1:
        dates = L.bookable_dates()
        day = st.radio("날짜", dates, format_func=date_label, horizontal=True, key="res_day")
        table = L.seat_table(day)
        now = now_kst()

        st.markdown(f"**{date_label(day)} 시간대별 남은 자리**")
        st.markdown(seat_grid_html(table, day), unsafe_allow_html=True)

        # 예약 가능한 시작 시각만 고를 수 있게 한다.
        options = [r.start for r in table.itertuples()
                   if not r.locked and r.free > 0
                   and not (day == now.date() and r.start_min + C.SLOT_MINUTES <= now.hour * 60 + now.minute)]

        st.subheader("예약 정보 입력")
        if not options:
            st.info("이 날은 예약 가능한 시간이 없어요. 다른 날짜를 골라 주세요.")
            return
        with st.form("reserve_form", clear_on_submit=False):
            c1, c2 = st.columns(2)
            start = c1.selectbox("시작 시간", options)
            n_slots = c2.selectbox("이용 시간", list(range(1, C.MAX_SLOTS_PER_RESERVATION + 1)),
                                   format_func=duration_label)
            c4, c5 = st.columns(2)
            sid = c4.text_input("학번", placeholder="2024-12345")
            name = c5.text_input("이름")
            agree = st.checkbox(PRIVACY_NOTE)
            submitted = st.form_submit_button("예약하기", type="primary")

        if submitted:
            err = check_identity(sid, name)
            if not err and not agree:
                err = "개인정보 안내에 동의해 주세요."
            if not err:
                err = L.check_reservation(day, start, n_slots, sid.strip())
            if err:
                st.error(err)
            else:
                end = to_hhmm(to_min(start) + n_slots * C.SLOT_MINUTES)
                res_id = new_id("R")
                S.append_row("reservations", {
                    "res_id": res_id, "date": day.isoformat(), "start": start, "end": end,
                    "student_id": sid.strip(), "name": name.strip(), "people": 1,
                    "status": L.ACTIVE, "cancel_reason": "", "created_at": now_str()})
                st.success(f"예약 완료! {date_label(day)} {start}~{end} · "
                           f"예약번호 **{res_id}**")
                st.balloons()

    with tab2:
        st.caption("예약할 때 입력한 학번과 이름으로 조회해요.")
        with st.form("lookup_form"):
            c1, c2 = st.columns(2)
            sid = c1.text_input("학번", placeholder="2024-12345", key="lk_sid")
            name = c2.text_input("이름", key="lk_name")
            go = st.form_submit_button("조회")
        if go:
            st.session_state["lookup"] = (sid.strip(), name.strip())

        if "lookup" in st.session_state:
            sid, name = st.session_state["lookup"]
            df = S.read_table("reservations")
            mine = df[(df["student_id"] == sid) & (df["name"] == name)]
            mine = mine[mine["date"] >= today_kst().isoformat()].sort_values(["date", "start"])
            if mine.empty:
                st.info("오늘 이후 예약 내역이 없어요.")
            for idx, r in mine.iterrows():
                label = f"**{r['date']} {r['start']}\\~{r['end']}** · `{r['res_id']}`"
                c1, c2 = st.columns([4, 1])
                if r["status"] == L.ACTIVE:
                    c1.markdown(f"✅ {label}")
                    if c2.button("취소", key=f"cancel_{r['res_id']}"):
                        df.loc[idx, "status"] = "취소"
                        df.loc[idx, "cancel_reason"] = "본인 취소"
                        S.write_table("reservations", df)
                        flash("예약을 취소했어요.")
                        st.rerun()
                elif r["status"] == "취소(동방 일정)":
                    c1.markdown(f"🔒 ~~{label}~~  \n{r['cancel_reason']}되었어요. 다른 시간으로 다시 예약해 주세요.")
                else:
                    c1.markdown(f"~~{label}~~ ({r['status']})")
