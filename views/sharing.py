"""🎁 나눔 화면 (선착순)

나눔할 사람이 언제·어디서 나눔하는지 직접 적어서 올리면, 받고 싶은 사람이 선착순으로 신청한다.
나눔을 올린 사람과 신청자의 이름은 모두에게 공개된다(학번은 중복 확인용으로만 쓰고 공개하지 않음).
"""
import streamlit as st

import storage as S
import logic as L
from utils import new_id, now_str, check_identity, esc, badge, card, flash

STATUS_COLOR = {
    "모집 중": ("#EAF3DE", "#27500A"),
    "마감": ("#F1EFE8", "#5F5E5A"),
}
SHARING_NOTE = ("(필수체크) 이름은 나눔 글과 신청자 명단에 모두에게 공개돼요. "
                "학번은 중복 신청 확인에만 쓰이고 운영진만 볼 수 있어요.")


def close_sharing(share_id: str) -> None:
    full = S.read_table("sharing")
    full.loc[full["share_id"] == share_id, "status"] = "마감"
    S.write_table("sharing", full)


def render():
    st.header("🎁 나눔")
    st.caption("나눔할 차·다과를 올리면 받고 싶은 사람이 선착순으로 신청해요. "
               "신청한 뒤에는 글에 적힌 시간과 장소에서 직접 받아 가면 돼요.")

    tab1, tab2 = st.tabs(["나눔 목록", "나눔 올리기"])

    with tab1:
        sh = S.read_table("sharing").sort_values("created_at", ascending=False)
        sign = S.read_table("sharing_signups")
        show_closed = st.toggle("마감된 나눔도 보기", value=False)
        if not show_closed:
            sh = sh[sh["status"] != "마감"]
        if sh.empty:
            st.info("진행 중인 나눔이 없어요.")
        for _, s in sh.iterrows():
            mine = sign[sign["share_id"] == s["share_id"]].sort_values("created_at")
            slots = L._int(s["slots"], 1)
            bg, fg = STATUS_COLOR.get(s["status"], ("#F1EFE8", "#5F5E5A"))
            names = ", ".join(esc(n) for n in mine["name"]) or "아직 없어요"
            card(f'<div><b>🎁 {esc(s["title"])}</b> {badge(s["status"], bg, fg)}</div>'
                 f'<div style="margin-top:6px;white-space:pre-wrap">{esc(s["content"])}</div>'
                 f'<div style="margin-top:6px">📍 {esc(s["when_where"])}</div>'
                 f'<div style="margin-top:4px;font-size:0.9em">👥 선착순 {slots}명 · 신청 {len(mine)}명</div>'
                 f'<div style="margin-top:4px;font-size:0.9em">🙋 신청자: {names}</div>'
                 f'<div style="color:gray;font-size:0.82em;margin-top:4px">'
                 f'나눔: {esc(s["name"])} · {s["created_at"][:10]}</div>')

            if s["status"] == "모집 중" and len(mine) < slots:
                with st.expander("받고 싶어요"):
                    with st.form(f"share_{s['share_id']}"):
                        a, b = st.columns(2)
                        sid = a.text_input("학번", placeholder="2024-12345")
                        name = b.text_input("이름")
                        agree = st.checkbox(SHARING_NOTE)
                        ok = st.form_submit_button("신청")
                    if ok:
                        err = check_identity(sid, name)
                        if not err and not agree:
                            err = "안내에 동의해 주세요."
                        latest = S.read_table("sharing_signups")
                        latest = latest[latest["share_id"] == s["share_id"]]
                        if not err and (latest["student_id"] == sid.strip()).any():
                            err = "이미 신청했어요."
                        if not err and len(latest) >= slots:
                            err = "아쉽게도 방금 마감됐어요."
                        if err:
                            st.error(err)
                        else:
                            S.append_row("sharing_signups", {
                                "share_id": s["share_id"], "student_id": sid.strip(),
                                "name": name.strip(), "created_at": now_str()})
                            if len(latest) + 1 >= slots:  # 마지막 자리였으면 자동 마감
                                close_sharing(s["share_id"])
                            flash(f"신청 완료! {s['when_where']}에서 받아 가세요.")
                            st.rerun()

    with tab2:
        with st.form("share_form"):
            title = st.text_input("제목")
            content = st.text_area("내용", placeholder="무엇을 얼마나 나눔하는지 적어 주세요.")
            when_where = st.text_input("언제, 어디서 나눔하나요?")
            slots = st.number_input("선착순 인원", 1, 100, 5)
            st.markdown("**나눔하는 사람 정보** (이름은 나눔 글에 공개돼요)")
            c, d = st.columns(2)
            sid = c.text_input("학번", placeholder="2024-12345")
            name = d.text_input("이름")
            agree = st.checkbox(SHARING_NOTE, key="share_agree")
            ok = st.form_submit_button("나눔 올리기", type="primary")
        if ok:
            err = check_identity(sid, name)
            if not err and not agree:
                err = "안내에 동의해 주세요."
            if not err and (not title.strip() or not content.strip() or not when_where.strip()):
                err = "제목, 내용, 언제·어디서를 모두 적어 주세요."
            if err:
                st.error(err)
            else:
                S.append_row("sharing", {
                    "share_id": new_id("S"), "title": title.strip(), "content": content.strip(),
                    "when_where": when_where.strip(), "slots": int(slots),
                    "student_id": sid.strip(), "name": name.strip(),
                    "status": "모집 중", "created_at": now_str()})
                st.success("나눔을 올렸어요! 감사해요 🍵")
