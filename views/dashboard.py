"""📊 운영진 대시보드: 쌓인 데이터를 분석·시각화한다."""
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import config as C
import storage as S
import logic as L
from utils import is_admin, today_kst, to_min, slot_starts, to_hhmm, overlaps
from views.admin import login_box

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]
STOCK_COLORS = {"여유": "#639922", "소량": "#EF9F27", "소진": "#B4B2A9"}
TEA_PLOT_COLORS = {k: v[0] for k, v in C.TEA_COLORS.items()}
TEA_PLOT_COLORS["백차"] = "#D9C97A"  # 차트에서는 조금 진하게 해야 잘 보인다


# ---------------- 분석 함수 ----------------
def occupancy_matrix(res: pd.DataFrame) -> pd.DataFrame:
    """요일 × 시간대별 평균 좌석 이용률(%)을 계산한다.

    날짜마다 30분 칸별 이용 인원을 구한 뒤, 같은 요일·같은 시간끼리 평균을 낸다.
    """
    if res.empty:
        return pd.DataFrame()
    slots = slot_starts()
    rows = []
    for d, g in res.groupby("date"):
        wd = date.fromisoformat(d).weekday()
        for s in slots:
            people = sum(L._int(p, 1) for a, b, p in zip(g["start"], g["end"], g["people"])
                         if overlaps(s, s + C.SLOT_MINUTES, to_min(a), to_min(b)))
            rows.append({"weekday": wd, "slot": to_hhmm(s), "rate": people / C.TOTAL_SEATS * 100})
    df = pd.DataFrame(rows)
    mat = df.pivot_table(index="weekday", columns="slot", values="rate", aggfunc="mean")
    mat = mat.reindex(range(7)).fillna(0)
    mat.index = [WEEKDAYS[i] for i in mat.index]
    return mat.round(1)


def daily_last_status(log: pd.DataFrame) -> pd.DataFrame:
    """재고 기록에서 차별·날짜별 마지막 상태만 남긴다 (하루에 여러 번 저장한 경우 대비)."""
    if log.empty:
        return log
    log = log.copy()
    log["day"] = log["logged_at"].str[:10]
    return log.sort_values("logged_at").groupby(["tea_id", "day"], as_index=False).last()


# ---------------- 화면 ----------------
def render():
    if not login_box():
        return
    st.header("📊 운영진 대시보드")

    period = st.radio("기간", [7, 30, 90], index=1, horizontal=True, format_func=lambda d: f"최근 {d}일")
    since = (today_kst() - timedelta(days=period - 1)).isoformat()
    until = today_kst().isoformat()

    res_all = S.read_table("reservations")
    res_p = res_all[(res_all["date"] >= since) & (res_all["date"] <= until)]
    used = res_p[res_p["status"] == L.ACTIVE]          # 실제로 이용한 예약 (취소 제외)
    ev_all = L.active_events()
    ev_p = ev_all[(ev_all["date"] >= since) & (ev_all["date"] <= until)]
    signups = S.read_table("schedule_signups")

    # ---------- 핵심 지표 ----------
    people_total = sum(L._int(p, 1) for p in used["people"])
    seat_hours = sum((to_min(b) - to_min(a)) / 60 * L._int(p, 1)
                     for a, b, p in zip(used["start"], used["end"], used["people"]))
    open_hours = (C.CLOSE_MIN - C.OPEN_MIN) / 60 * C.TOTAL_SEATS * period
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("예약 건수", f"{len(used)}건")
    c2.metric("이용 인원", f"{people_total}명")
    c3.metric("평균 좌석 이용률", f"{seat_hours / open_hours * 100:.1f}%" if open_hours else "-",
              help="(이용 인원 × 이용 시간) ÷ (좌석 수 × 운영 시간 × 일수)")
    mat_all = occupancy_matrix(used)
    if mat_all.empty:
        c4.metric("가장 붐비는 시간", "-")
    else:
        bw, bt = mat_all.stack().idxmax()
        c4.metric("가장 붐비는 시간", f"{bw} {bt}")

    t1, t2, t3, t4 = st.tabs(["🪑 좌석 이용", "🍃 차 재고", "🙋 요청", "📅 일정·교육"])

    # ---------- 좌석 이용 ----------
    with t1:
        st.markdown("**요일 × 시간대별 평균 좌석 이용률(%)** — 진할수록 붐벼요")
        mat = mat_all
        if mat.empty:
            st.info("기간 안에 예약 데이터가 없어요.")
        else:
            fig = px.imshow(mat, color_continuous_scale="Greens", aspect="auto",
                            labels=dict(x="시간", y="요일", color="이용률(%)"))
            fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig, width="stretch")
            busiest = mat.stack().idxmax()
            quiet = mat.loc[:, mat.columns].mean().idxmin()
            st.caption(f"가장 붐비는 시간: **{busiest[0]}요일 {busiest[1]}** · "
                       f"하루 중 평균적으로 가장 한산한 시간: **{quiet}**")

            daily = (used.assign(people=used["people"].apply(lambda p: L._int(p, 1)))
                     .groupby("date").agg(예약=("res_id", "count"), 인원=("people", "sum")).reset_index())
            fig2 = px.line(daily, x="date", y=["예약", "인원"], markers=True,
                           labels={"date": "날짜", "value": "수", "variable": ""})
            fig2.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10), title="날짜별 예약·이용 인원")
            st.plotly_chart(fig2, width="stretch")

            wd = used.assign(요일=used["date"].apply(lambda d: WEEKDAYS[date.fromisoformat(d).weekday()]))
            wd = wd.groupby("요일").size().reindex(WEEKDAYS, fill_value=0).reset_index(name="예약 건수")
            fig3 = px.bar(wd, x="요일", y="예약 건수", color_discrete_sequence=["#1D9E75"])
            fig3.update_layout(height=260, margin=dict(l=10, r=10, t=30, b=10), title="요일별 예약 건수")
            st.plotly_chart(fig3, width="stretch")

    # ---------- 차 재고 ----------
    with t2:
        teas = L.active_teas()
        log = S.read_table("inventory_log")
        log_p = log[log["logged_at"].str[:10] >= since]
        a, b = st.columns(2)
        if not teas.empty:
            cnt = teas.groupby(["category", "status"]).size().reset_index(name="개수")
            fig = px.bar(cnt, x="category", y="개수", color="status", color_discrete_map=STOCK_COLORS,
                         category_orders={"category": C.TEA_CATEGORIES, "status": C.STOCK_STATUSES},
                         labels={"category": "다류", "status": "재고"})
            fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), title="다류별 현재 재고 상태")
            a.plotly_chart(fig, width="stretch")
            share = teas.groupby("category").size().reset_index(name="개수")
            fig = px.pie(share, names="category", values="개수", hole=0.45,
                         color="category", color_discrete_map=TEA_PLOT_COLORS)
            fig.update_layout(height=300, margin=dict(l=10, r=10, t=30, b=10), title="보유 차 다류 비율")
            b.plotly_chart(fig, width="stretch")

        # 날짜별 상태 변화 (차 하나 골라서)
        if not log_p.empty:
            names = dict(zip(log_p["tea_id"], log_p["name"]))
            tid = st.selectbox("재고 변화 보기", list(names), format_func=names.get)
            d = daily_last_status(log_p)
            d = d[d["tea_id"] == tid].copy()
            d["level"] = d["status"].map({"여유": 2, "소량": 1, "소진": 0})
            fig = px.line(d, x="day", y="level", markers=True, line_shape="hv",
                          labels={"day": "날짜", "level": "재고"})
            fig.update_yaxes(tickvals=[0, 1, 2], ticktext=["소진", "소량", "여유"], range=[-0.3, 2.3])
            fig.update_layout(height=240, margin=dict(l=10, r=10, t=10, b=10))
            st.plotly_chart(fig, width="stretch")

    # ---------- 요청 ----------
    with t3:
        req = L.requests_with_votes()
        if req.empty:
            st.info("요청 데이터가 없어요.")
        else:
            top = req.sort_values("votes", ascending=False).head(10)
            fig = px.bar(top.iloc[::-1], x="votes", y="title", color="status", orientation="h",
                         labels={"votes": "👍 수", "title": "", "status": "상태"},
                         color_discrete_map={"검토 중": "#888780", "공구 진행": "#378ADD",
                                             "완료": "#639922", "보류": "#E24B4A"})
            fig.add_vline(x=C.VOTE_THRESHOLD, line_dash="dot", line_color="#D85A30",
                          annotation_text="공구 검토 기준")
            fig.update_layout(height=380, margin=dict(l=10, r=10, t=30, b=10), title="인기 요청 TOP 10")
            st.plotly_chart(fig, width="stretch")
            a, b = st.columns(2)
            bytype = req.groupby("type")["votes"].sum().reset_index()
            fig = px.pie(bytype, names="type", values="votes", hole=0.45, title="종류별 총 투표 수")
            fig.update_layout(height=280, margin=dict(l=10, r=10, t=40, b=10))
            a.plotly_chart(fig, width="stretch")
            bystat = req.groupby("status").size().reindex(C.REQUEST_STATUSES, fill_value=0).reset_index(name="건수")
            fig = px.bar(bystat, x="status", y="건수", title="처리 상태별 요청 수",
                         labels={"status": "상태"}, color_discrete_sequence=["#7F77DD"])
            fig.update_layout(height=280, margin=dict(l=10, r=10, t=40, b=10))
            b.plotly_chart(fig, width="stretch")

    # ---------- 일정·교육 ----------
    with t4:
        if ev_p.empty:
            st.info("기간 안에 동방 일정이 없어요.")
        else:
            ev = ev_p.copy()
            ev["월"] = ev["date"].str[:7]
            cnt = ev.groupby("월").size().reset_index(name="횟수")
            fig = px.bar(cnt, x="월", y="횟수", title="월별 동아리방 일정 수", color_discrete_sequence=["#1D9E75"])
            fig.update_layout(height=280, margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, width="stretch")

            withsign = ev[ev["signup"] == "Y"].copy()
            if not withsign.empty:
                withsign["신청"] = withsign["event_id"].map(signups.groupby("event_id").size()).fillna(0).astype(int)
                withsign["정원"] = withsign["capacity"].apply(L._int)
                withsign["모집률(%)"] = (withsign["신청"] / withsign["정원"].replace(0, 1) * 100).round(0)
                withsign["일정"] = withsign["date"].str[5:] + " " + withsign["title"]
                fig = px.bar(withsign, x="일정", y=["신청", "정원"], barmode="group",
                             labels={"value": "명", "variable": ""}, title="교육·다회 신청 인원 vs 정원")
                fig.update_layout(height=300, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig, width="stretch")
                st.caption(f"평균 모집률 **{withsign['모집률(%)'].mean():.0f}%** · "
                           f"총 참여 신청 **{withsign['신청'].sum()}명**")

    # ---------- 내보내기 ----------
    st.divider()
    st.subheader("⬇️ 데이터 내보내기")
    st.caption("학기 말 활동 보고서 작성용. 개인정보가 들어 있으니 운영진끼리만 공유해 주세요.")
    table = st.selectbox("테이블", list(S.SCHEMAS))
    csv = S.read_table(table).to_csv(index=False).encode("utf-8-sig")
    st.download_button(f"{table}.csv 다운로드", csv, file_name=f"{table}_{until}.csv", mime="text/csv")
