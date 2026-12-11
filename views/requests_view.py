"""🙋 요청 & 수요 투표 화면

- 글은 익명으로 보이고, 학번·이름은 운영진만 볼 수 있다.
- 투표는 '저도 원해요'만 있고, 같은 학번은 한 글에 한 번만 투표할 수 있다.
"""
import streamlit as st

import config as C
import storage as S
import logic as L
from utils import new_id, now_str, check_identity, PRIVACY_NOTE, esc, badge, card, flash

STATUS_COLOR = {
    "검토 중": ("#F1EFE8", "#444441"),
    "공구 진행": ("#E6F1FB", "#0C447C"),
    "완료": ("#EAF3DE", "#27500A"),
    "보류": ("#FCEBEB", "#791F1F"),
}
TYPE_ICON = {"차": "🍵", "다구": "🫖", "공구": "📦", "기타": "💬"}


def render():
    st.header("🙋 요청 & 수요 투표")
    st.caption("마시고 싶은 차, 동방에 있었으면 하는 다구, 같이 사고 싶은 공구를 익명으로 올려 주세요. "
               f"'저도 원해요'가 {C.VOTE_THRESHOLD}개 이상 모이면 운영진이 공구를 검토해요.")

    tab1, tab2 = st.tabs(["요청 목록", "요청 올리기"])

    with tab1:
        req = L.requests_with_votes()
        votes = S.read_table("votes")
        c1, c2, c3 = st.columns([2, 2, 1])
        types = c1.multiselect("종류", C.REQUEST_TYPES, default=C.REQUEST_TYPES)
        statuses = c2.multiselect("상태", C.REQUEST_STATUSES, default=["검토 중", "공구 진행"])
        sort = c3.radio("정렬", ["인기순", "최신순"])
        req = req[req["type"].isin(types) & req["status"].isin(statuses)]
        req = req.sort_values(["votes", "created_at"] if sort == "인기순" else ["created_at"],
                              ascending=False)

        if req.empty:
            st.info("조건에 맞는 요청이 없어요. 첫 요청을 올려 보세요!")

        for _, r in req.iterrows():
            bg, fg = STATUS_COLOR.get(r["status"], ("#F1EFE8", "#444441"))
            hot = " " + badge("🔥 공구 검토 대상", "#FAECE7", "#712B13") if r["votes"] >= C.VOTE_THRESHOLD else ""
            link = (f'<div style="font-size:0.88em;margin-top:4px">🔗 <a href="{esc(r["link"])}" '
                    f'target="_blank">참고 링크</a></div>') if r["link"].startswith("http") else ""
            card(f'<div><b>{TYPE_ICON.get(r["type"], "💬")} {esc(r["title"])}</b> '
                 f'{badge(r["status"], bg, fg)}{hot}</div>'
                 f'<div style="margin-top:6px;white-space:pre-wrap">{esc(r["content"])}</div>{link}'
                 f'<div style="color:gray;font-size:0.82em;margin-top:6px">익명 · {r["created_at"][:10]} · '
                 f'👍 <b>{r["votes"]}</b>명이 원해요</div>')
            with st.expander(f"👍 저도 원해요 ({r['votes']})"):
                with st.form(f"vote_{r['req_id']}"):
                    a, b = st.columns(2)
                    sid = a.text_input("학번", placeholder="2024-12345")
                    name = b.text_input("이름")
                    agree = st.checkbox(PRIVACY_NOTE)
                    ok = st.form_submit_button("투표하기")
                if ok:
                    err = check_identity(sid, name)
                    if not err and not agree:
                        err = "개인정보 안내에 동의해 주세요."
                    if not err and ((votes["req_id"] == r["req_id"]) &
                                    (votes["student_id"] == sid.strip())).any():
                        err = "이미 투표한 요청이에요. 한 사람당 한 번만 투표할 수 있어요."
                    if err:
                        st.error(err)
                    else:
                        S.append_row("votes", {"req_id": r["req_id"], "student_id": sid.strip(),
                                               "name": name.strip(), "created_at": now_str()})
                        flash("투표했어요! 👍")
                        st.rerun()

    with tab2:
        with st.form("request_form"):
            rtype = st.radio("종류", C.REQUEST_TYPES, horizontal=True,
                             format_func=lambda t: f"{TYPE_ICON[t]} {t}")
            title = st.text_input("제목", placeholder="동방에 대만 우롱차 있었으면 좋겠어요")
            content = st.text_area("내용", placeholder="어떤 차·다구인지, 왜 원하는지 자유롭게 적어 주세요.")
            link = st.text_input("참고 링크 (선택)", placeholder="https://")
            st.markdown("**작성자 정보** (다른 회원에게는 '익명'으로만 보여요)")
            a, b = st.columns(2)
            sid = a.text_input("학번", placeholder="2024-12345")
            name = b.text_input("이름")
            agree = st.checkbox(PRIVACY_NOTE)
            ok = st.form_submit_button("요청 올리기", type="primary")
        if ok:
            err = check_identity(sid, name)
            if not err and not agree:
                err = "개인정보 안내에 동의해 주세요."
            if not err and (not title.strip() or not content.strip()):
                err = "제목과 내용을 입력해 주세요."
            if err:
                st.error(err)
            else:
                rid = new_id("Q")
                S.append_row("requests", {
                    "req_id": rid, "type": rtype, "title": title.strip(),
                    "content": content.strip(), "link": link.strip(),
                    "student_id": sid.strip(), "name": name.strip(),
                    "status": "검토 중", "created_at": now_str()})
                # 글쓴이도 원하는 사람이므로 1표로 시작
                S.append_row("votes", {"req_id": rid, "student_id": sid.strip(),
                                       "name": name.strip(), "created_at": now_str()})
                st.success("요청을 올렸어요! '요청 목록' 탭에서 확인할 수 있어요.")
