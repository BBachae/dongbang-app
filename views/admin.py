"""🔐 운영진 페이지: 재고·일정·예약·요청·나눔 관리"""
from datetime import date

import pandas as pd
import streamlit as st

import config as C
import storage as S
import logic as L
from utils import (admin_code, is_admin, now_str, today_kst, new_id, to_min, to_hhmm,
                   slot_starts, date_label, leaf_svg, flash)


def login_box() -> bool:
    if is_admin():
        return True
    st.header("🔐 운영진 페이지")
    st.caption("운영진 코드를 입력하면 재고 업데이트, 일정 등록, 대시보드 등을 쓸 수 있어요.")
    with st.form("login"):
        code = st.text_input("운영진 코드", type="password")
        ok = st.form_submit_button("들어가기")
    if ok:
        if code == admin_code():
            st.session_state["is_admin"] = True
            st.rerun()
        else:
            st.error("코드가 맞지 않아요.")
    return False


# ---------------- 재고 ----------------
def inventory_update():
    st.subheader("🍃 오늘 재고 업데이트")
    st.caption("상태만 골라서 저장하면 돼요. 저장할 때마다 날짜별 기록이 남아서 대시보드의 소진 분석에 쓰여요.")
    teas = L.active_teas()
    if teas.empty:
        st.info("등록된 차가 없어요. '차 등록·관리' 탭에서 먼저 추가해 주세요.")
        return
    order = {c: i for i, c in enumerate(C.TEA_CATEGORIES)}
    teas = teas.assign(_c=teas["category"].map(order)).sort_values(["_c", "name"])
    edit = st.data_editor(
        teas[["tea_id", "category", "name", "status"]],
        column_config={
            "tea_id": None,
            "category": st.column_config.TextColumn("다류", disabled=True),
            "name": st.column_config.TextColumn("차 이름", disabled=True),
            "status": st.column_config.SelectboxColumn("재고 상태", options=C.STOCK_STATUSES, required=True),
        },
        hide_index=True, width="stretch", key="inv_editor")
    who = st.text_input("업데이트하는 운영진 이름", key="inv_who")
    if st.button("💾 재고 저장", type="primary"):
        if not who.strip():
            st.error("업데이트하는 사람 이름을 적어 주세요.")
            return
        full = S.read_table("inventory")
        ts = now_str()
        logs = []
        for _, row in edit.iterrows():
            mask = full["tea_id"] == row["tea_id"]
            full.loc[mask, "status"] = row["status"]
            full.loc[mask, "updated_at"] = ts
            full.loc[mask, "updated_by"] = who.strip()
            logs.append({"logged_at": ts, "tea_id": row["tea_id"], "name": row["name"],
                         "category": row["category"], "status": row["status"],
                         "updated_by": who.strip()})
        S.write_table("inventory", full)
        S.append_rows("inventory_log", logs)
        flash(f"재고 저장 완료 ({ts[:16]})")
        st.rerun()


def tea_manage():
    st.subheader("➕ 새 차 등록")
    category = st.selectbox("다류", C.TEA_CATEGORIES, key="new_cat",
                            help="6대 다류(황차 제외)에 맞게 고르고, 해당하지 않으면 '기타'를 골라 주세요.")
    st.markdown(f"아이콘 미리보기: {leaf_svg(category, 28)}", unsafe_allow_html=True)
    with st.form("new_tea", clear_on_submit=True):
        name = st.text_input("차 이름", placeholder="동정오룡")
        detail = st.text_input("세부 종류 (기타일 때)", placeholder="국화차, 루이보스 등") if category == "기타" else ""
        guide = st.text_area(
            "우리기 가이드", height=110,
            placeholder="물 온도, 찻잎 양, 우리는 시간 등을 이 차에 맞게 적어 주세요.\n"
                        "예) 95℃ · 개완 5g · 세차 후 첫 우림 15초, 이후 5초씩 늘리기")
        status = st.radio("처음 재고 상태", C.STOCK_STATUSES, horizontal=True)
        note = st.text_input("한 줄 메모 (선택)", placeholder="꽃향이 진해요.")
        ok = st.form_submit_button("등록", type="primary")
    if ok:
        if not name.strip():
            st.error("차 이름을 입력해 주세요.")
        else:
            ts = now_str()
            tid = new_id("T")
            S.append_row("inventory", {
                "tea_id": tid, "name": name.strip(), "category": category,
                "detail": (detail or "").strip(), "status": status, "guide": guide.strip(),
                "note": note.strip(),
                "added_at": ts, "updated_at": ts, "updated_by": "등록", "active": "Y"})
            S.append_row("inventory_log", {"logged_at": ts, "tea_id": tid, "name": name.strip(),
                                           "category": category, "status": status, "updated_by": "등록"})
            flash(f"'{name}' 등록 완료!")
            st.rerun()

    st.divider()
    st.subheader("✏️ 우리기 가이드 · 메모 수정")
    teas = L.active_teas()
    if teas.empty:
        return
    st.caption("표에서 바로 고치고 저장하면 돼요. 칸을 두 번 누르면 수정할 수 있어요.")
    edit = st.data_editor(
        teas[["tea_id", "category", "name", "guide", "note"]],
        column_config={
            "tea_id": None,
            "category": st.column_config.TextColumn("다류", disabled=True),
            "name": st.column_config.TextColumn("차 이름"),
            "guide": st.column_config.TextColumn("우리기 가이드", width="large"),
            "note": st.column_config.TextColumn("메모"),
        }, hide_index=True, width="stretch", key="tea_info_editor")
    if st.button("💾 차 정보 저장"):
        full = S.read_table("inventory")
        for _, r in edit.iterrows():
            m = full["tea_id"] == r["tea_id"]
            full.loc[m, "name"] = str(r["name"]).strip()
            full.loc[m, "guide"] = "" if pd.isna(r["guide"]) else str(r["guide"]).strip()
            full.loc[m, "note"] = "" if pd.isna(r["note"]) else str(r["note"]).strip()
        S.write_table("inventory", full)
        flash("차 정보를 저장했어요.")
        st.rerun()

    st.divider()
    st.subheader("🗂️ 차 목록에서 내리기")
    names = {r["tea_id"]: f"{r['name']} ({r['category']})" for _, r in teas.iterrows()}
    tid = st.selectbox("내릴 차", list(names), format_func=names.get)
    if st.button("목록에서 내리기"):
        full = S.read_table("inventory")
        full.loc[full["tea_id"] == tid, "active"] = "N"
        S.write_table("inventory", full)
        flash(f"{names[tid]}을(를) 목록에서 내렸어요.")
        st.rerun()


# ---------------- 일정 ----------------
def schedule_manage():
    st.subheader("📅 동방 일정 등록")
    st.caption("일정이 등록되면 그 시간의 좌석이 자동으로 빠지고, 자리가 모자라면 일반 예약이 자동 취소돼요 (동방 일정 우선).")
    times = [to_hhmm(m) for m in slot_starts()] + [to_hhmm(C.CLOSE_MIN)]
    use_all = st.radio("좌석 사용", ["동방 전체 사용", "일부 좌석만 사용"], horizontal=True, index=None)
    signup = st.checkbox("회원 신청 받기 (교육처럼 신청자를 받을 때 체크)")
    with st.form("new_event"):
        title = st.text_input("제목", placeholder="예: 운영진 회의, 다구 사용법 교육")
        c1, c2, c3 = st.columns(3)
        d = c1.date_input("날짜", value=today_kst(), min_value=today_kst())
        start = c2.selectbox("시작", times[:-1], index=times.index("15:00") if "15:00" in times[:-1] else 0)
        end = c3.selectbox("끝", times[1:], index=times[1:].index("16:00") if "16:00" in times[1:] else 0)
        seats = C.TOTAL_SEATS
        if use_all == "일부 좌석만 사용":
            seats = st.number_input("사용 좌석 수", 1, C.TOTAL_SEATS - 1, 6)
        capacity = st.number_input("신청 정원", 1, 50, 6) if signup else 0
        desc = st.text_area("설명 (선택)", placeholder="준비물, 참가비, 진행자 등")
        ok = st.form_submit_button("일정 등록", type="primary")
    if ok:
        if not title.strip():
            st.error("제목을 입력해 주세요.")
        elif use_all is None:
            st.error("좌석 사용(동방 전체 / 일부 좌석)을 골라 주세요.")
        elif to_min(end) <= to_min(start):
            st.error("끝나는 시간이 시작 시간보다 뒤여야 해요.")
        else:
            S.append_row("schedule", {
                "event_id": new_id("E"), "title": title.strip(),
                "date": d.isoformat(), "start": start, "end": end, "seats": int(seats),
                "signup": "Y" if signup else "N", "capacity": int(capacity),
                "description": desc.strip(), "created_at": now_str(), "deleted": ""})
            cancelled = L.apply_event_priority(d, start, end, int(seats), title.strip())
            msg = f"'{title}' 일정을 등록했어요."
            if cancelled:
                msg += f" 겹치는 일반 예약 {len(cancelled)}건이 자동 취소됐어요: {', '.join(cancelled)}"
            flash(msg)
            st.rerun()

    st.divider()
    st.subheader("📋 예정된 일정 · 신청자")
    ev = L.active_events()
    ev = ev[ev["date"] >= today_kst().isoformat()].sort_values(["date", "start"])
    signups = S.read_table("schedule_signups")
    if ev.empty:
        st.caption("예정된 일정이 없어요.")
    for _, e in ev.iterrows():
        n = int((signups["event_id"] == e["event_id"]).sum())
        label = f"{C.EVENT_ICON} {e['date']} {e['start']}~{e['end']} {e['title']}"
        if e["signup"] == "Y":
            label += f" (신청 {n}/{e['capacity']})"
        with st.expander(label):
            people = signups[signups["event_id"] == e["event_id"]][["student_id", "name", "created_at"]]
            if len(people):
                st.dataframe(people.rename(columns={"student_id": "학번", "name": "이름", "created_at": "신청 시각"}),
                             hide_index=True, width="stretch")
            if st.button("일정 삭제", key=f"del_{e['event_id']}"):
                full = S.read_table("schedule")
                full.loc[full["event_id"] == e["event_id"], "deleted"] = "Y"
                S.write_table("schedule", full)
                flash("일정을 삭제했어요.")
                st.rerun()


# ---------------- 예약 ----------------
def reservation_manage():
    st.subheader("🪑 예약 현황")
    d = st.date_input("날짜", value=today_kst(), key="adm_res_day")
    df = S.read_table("reservations")
    day = df[df["date"] == d.isoformat()].sort_values("start")
    if day.empty:
        st.caption("이 날 예약이 없어요.")
        return
    st.dataframe(day[["res_id", "start", "end", "student_id", "name", "people", "status", "cancel_reason"]]
                 .rename(columns={"res_id": "예약번호", "start": "시작", "end": "끝", "student_id": "학번",
                                  "name": "이름", "people": "인원", "status": "상태", "cancel_reason": "취소 사유"}),
                 hide_index=True, width="stretch")
    n_people = sum(L._int(x, 1) for x in day.loc[day["status"] == L.ACTIVE, "people"])
    st.caption(f"이 날 예약 {int((day['status'] == L.ACTIVE).sum())}건 · 총 {n_people}명")


# ---------------- 요청 ----------------
def request_manage():
    st.subheader("🙋 요청 관리")
    st.caption("상태를 바꾸고 저장하면 회원 화면에 바로 반영돼요. 작성자·투표자 정보는 여기서만 보여요.")
    req = L.requests_with_votes().sort_values("votes", ascending=False)
    if req.empty:
        st.caption("요청이 없어요.")
        return
    edit = st.data_editor(
        req[["req_id", "type", "title", "votes", "name", "student_id", "created_at", "status"]],
        column_config={
            "req_id": None,
            "type": st.column_config.TextColumn("종류", disabled=True),
            "title": st.column_config.TextColumn("제목", disabled=True),
            "votes": st.column_config.NumberColumn("👍", disabled=True),
            "name": st.column_config.TextColumn("작성자", disabled=True),
            "student_id": st.column_config.TextColumn("학번", disabled=True),
            "created_at": st.column_config.TextColumn("작성 시각", disabled=True),
            "status": st.column_config.SelectboxColumn("상태", options=C.REQUEST_STATUSES, required=True),
        }, hide_index=True, width="stretch", key="req_editor")
    if st.button("💾 상태 저장"):
        full = S.read_table("requests")
        for _, r in edit.iterrows():
            full.loc[full["req_id"] == r["req_id"], "status"] = r["status"]
        S.write_table("requests", full)
        flash("요청 상태를 저장했어요.")
        st.rerun()

    with st.expander("투표자 명단 보기 (공구 인원 연락용)"):
        names = dict(zip(req["req_id"], req["title"]))
        rid = st.selectbox("요청", list(names), format_func=names.get)
        v = S.read_table("votes")
        v = v[v["req_id"] == rid][["student_id", "name", "created_at"]]
        st.dataframe(v.rename(columns={"student_id": "학번", "name": "이름", "created_at": "투표 시각"}),
                     hide_index=True, width="stretch")


# ---------------- 나눔 ----------------
def sharing_manage():
    st.subheader("🎁 나눔 관리")
    st.caption("나눔은 선착순이라 인원이 차면 자동으로 마감돼요. 여기서는 신청자 학번 확인과 직접 마감만 해요.")
    sh = S.read_table("sharing").sort_values("created_at", ascending=False)
    if sh.empty:
        st.caption("나눔 글이 없어요.")
        return
    names = {r["share_id"]: f"{r['title']} ({r['status']})" for _, r in sh.iterrows()}
    sid = st.selectbox("나눔 선택", list(names), format_func=names.get)
    s = sh[sh["share_id"] == sid].iloc[0]
    sign = S.read_table("sharing_signups")
    mine = sign[sign["share_id"] == sid].sort_values("created_at")
    st.write(f"선착순 **{L._int(s['slots'], 1)}명** · 신청 **{len(mine)}명** · "
             f"나눔하는 사람: {s['name']} ({s['student_id']}) · 📍 {s['when_where']}")
    st.dataframe(mine[["student_id", "name", "created_at"]]
                 .rename(columns={"student_id": "학번", "name": "이름", "created_at": "신청 시각"}),
                 hide_index=True, width="stretch")
    if s["status"] == "모집 중" and st.button("마감 처리"):
        full = S.read_table("sharing")
        full.loc[full["share_id"] == sid, "status"] = "마감"
        S.write_table("sharing", full)
        flash("나눔을 마감했어요.")
        st.rerun()


# ---------------- 데이터 ----------------
def data_manage():
    from sample_data import seed_sample_data
    st.subheader("🗄️ 데이터")
    st.write(f"현재 저장소: **{S.backend_name()}**")
    if st.button("🔄 최신 데이터 다시 불러오기"):
        S.refresh()
        st.rerun()
    st.divider()
    st.markdown("**시연용 샘플 데이터 넣기**")
    st.caption("차 목록, 지난 30일 예약·재고 기록, 일정, 요청, 나눔 예시를 넣어요. "
               "대시보드 기능을 확인할 때 쓰고, 실제 운영 전에는 시트에서 지우면 돼요.")
    if st.button("샘플 데이터 넣기"):
        n = seed_sample_data()
        flash(f"샘플 데이터 {n}줄을 넣었어요.")
        st.rerun()


def render():
    if not login_box():
        return
    top = st.columns([5, 1])
    top[0].header("🔐 운영진 페이지")
    if top[1].button("로그아웃"):
        st.session_state["is_admin"] = False
        st.rerun()
    tabs = st.tabs(["재고 업데이트", "차 등록·관리", "일정 등록", "예약 현황", "요청 관리", "나눔 관리", "데이터"])
    with tabs[0]:
        inventory_update()
    with tabs[1]:
        tea_manage()
    with tabs[2]:
        schedule_manage()
    with tabs[3]:
        reservation_manage()
    with tabs[4]:
        request_manage()
    with tabs[5]:
        sharing_manage()
    with tabs[6]:
        data_manage()
