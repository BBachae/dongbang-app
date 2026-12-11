"""설다연 동아리방 운영 웹앱 (메인 파일)

실행: streamlit run streamlit_app.py
"""
import os

import streamlit as st

import config as C
import storage as S
from utils import is_admin
from views import home, reserve, schedule, tea, requests_view, sharing, admin, dashboard, about

st.set_page_config(page_title=C.APP_TITLE, page_icon=C.APP_ICON, layout="wide")

# 일반 메뉴 (로그인 없이 보는 화면. 대시보드만 들어가면 운영진 코드를 물어봄)
MAIN_PAGES = {
    "🏠 오늘의 동아리방": home.render,
    "🪑 좌석 예약": reserve.render,
    "📅 동아리방 행사 일정": schedule.render,
    "🍃 차 재고": tea.render,
    "🙋 요청 & 투표": requests_view.render,
    "🎁 나눔": sharing.render,
    "📊 대시보드": dashboard.render,
    "ℹ️ 앱 소개 & 사용법": about.render,
}
# 운영진 메뉴 (구분선 아래 따로)
ADMIN_PAGES = {
    "🔐 운영진 모드": admin.render,
}
PAGES = {**MAIN_PAGES, **ADMIN_PAGES}


def _pick_main():
    st.session_state["page"] = st.session_state["nav_main"]
    st.session_state["nav_admin"] = None


def _pick_admin():
    st.session_state["page"] = st.session_state["nav_admin"]
    st.session_state["nav_main"] = None


def main():
    page = st.session_state.get("page", list(MAIN_PAGES)[0])
    if page not in PAGES:
        page = list(MAIN_PAGES)[0]
    st.session_state["page"] = page
    # 홈의 '바로 가기' 버튼 등으로 page가 바뀐 경우 두 메뉴의 선택 표시를 맞춘다.
    st.session_state["nav_main"] = page if page in MAIN_PAGES else None
    st.session_state["nav_admin"] = page if page in ADMIN_PAGES else None

    with st.sidebar:
        logo = os.path.join(os.path.dirname(os.path.abspath(__file__)), C.LOGO_PATH)
        if os.path.exists(logo):
            st.image(logo, width=64)
        st.markdown(f"## {C.APP_TITLE}")
        st.caption("서울대 차 동아리 설다연 동아리방 운영 앱")
        st.radio("메뉴", list(MAIN_PAGES), key="nav_main", on_change=_pick_main,
                 label_visibility="collapsed")
        st.divider()
        st.radio("운영진 메뉴", list(ADMIN_PAGES), key="nav_admin", on_change=_pick_admin,
                 label_visibility="collapsed")
        st.divider()
        if is_admin():
            st.success("운영진 모드")
        if S.backend_name().startswith("로컬"):
            st.warning("테스트 모드: 데이터가 이 컴퓨터의 CSV에 저장돼요.")
        st.caption("문의 사항은 잡담방이나 임원진들 개인톡으로 부탁드립니다.")

    # rerun 직전에 저장해 둔 알림이 있으면 띄운다.
    if "flash" in st.session_state:
        st.toast(st.session_state.pop("flash"), icon="✅")

    try:
        PAGES[page]()
    except Exception as e:  # 저장소 연결 오류 등이 나도 앱 전체가 멈추지 않게
        st.error("데이터를 불러오는 중 문제가 생겼어요. 잠시 후 새로고침해 주세요.")
        with st.expander("오류 자세히 보기"):
            st.exception(e)


main()
