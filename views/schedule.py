"""📅 동아리방 행사 일정 화면 (회의, 교육, 다회 등 모든 모임)"""
from datetime import date

import streamlit as st

import config as C
import storage as S
import logic as L
from utils import date_label, today_kst, now_str, check_identity, PRIVACY_NOTE, esc, card, flash


def signup_count(event_id: str, signups=None) -> int:
    if signups is None:
        signups = S.read_table("schedule_signups")
    return int((signups["event_id"] == event_id).sum())


def event_card_html(ev, n_signed: int) -> str:
    seats = L._int(ev["seats"])
    use = "동방 전체 사용" if seats >= C.TOTAL_SEATS else (f"{seats}석 사용" if seats else "좌석 사용 없음")
    html = (f'<div style="font-size:1.05em"><b>{C.EVENT_ICON} {esc(ev["title"])}</b></div>'
            f'<div style="margin-top:4px">🕒 {ev["start"]}~{ev["end"]} · {use}</div>')
    if ev["signup"] == "Y":
        cap = L._int(ev["capacity"])
        html += f'<div>🙋 신청 {n_signed} / {cap}명</div>'
    if ev["description"]:
        html += f'<div style="color:gray;margin-top:4px;font-size:0.92em">{esc(ev["description"])}</div>'
    return html


def render():
    st.header("📅 동아리방 행사 일정")
    st.caption("동아리방에서 열리는 회의, 교육, 다회 등의 일정이에요. 일정이 있는 시간은 좌석 예약에도 자동으로 반영돼요.")

    ev = L.active_events()
    ev = ev[ev["date"] >= today_kst().isoformat()].sort_values(["date", "start"])
    signups = S.read_table("schedule_signups")

    if ev.empty:
        st.info("예정된 동방 일정이 없어요.")
        return

    for d, group in ev.groupby("date", sort=True):
        st.subheader(date_label(date.fromisoformat(d)))
        for _, e in group.iterrows():
            n = signup_count(e["event_id"], signups)
            card(event_card_html(e, n))
            if e["signup"] == "Y":
                cap = L._int(e["capacity"])
                full = n >= cap
                with st.expander("신청 마감" if full else "신청하기", expanded=False):
                    if full:
                        st.warning("정원이 다 찼어요.")
                        continue
                    with st.form(f"sign_{e['event_id']}"):
                        c1, c2 = st.columns(2)
                        sid = c1.text_input("학번", placeholder="2024-12345")
                        name = c2.text_input("이름")
                        agree = st.checkbox(PRIVACY_NOTE)
                        ok = st.form_submit_button("신청")
                    if ok:
                        err = check_identity(sid, name)
                        if not err and not agree:
                            err = "개인정보 안내에 동의해 주세요."
                        if not err:
                            mine = signups[(signups["event_id"] == e["event_id"]) &
                                           (signups["student_id"] == sid.strip())]
                            if len(mine):
                                err = "이미 신청한 일정이에요."
                        if err:
                            st.error(err)
                        else:
                            S.append_row("schedule_signups", {
                                "event_id": e["event_id"], "student_id": sid.strip(),
                                "name": name.strip(), "created_at": now_str()})
                            flash(f"'{e['title']}' 신청 완료!")
                            st.rerun()
