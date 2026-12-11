"""🍃 동방 차 재고 & 우리기 가이드 화면

우리기 가이드는 차마다 다르기 때문에 운영진이 차를 등록할 때 직접 적는다.
"""
from datetime import datetime

import streamlit as st

import config as C
import logic as L
from utils import leaf_svg, stock_badge, badge, esc, now_kst


def is_new(added_at: str) -> bool:
    """등록한 날을 포함해 NEW_TEA_DAYS일 동안 True (3이면 10일 등록 → 10·11·12일)"""
    try:
        added = datetime.strptime(added_at[:10], "%Y-%m-%d").date()
    except ValueError:
        return False
    return 0 <= (now_kst().date() - added).days < C.NEW_TEA_DAYS


def tea_card_html(t) -> str:
    new = " " + badge("NEW", "#E6F1FB", "#0C447C") if is_new(t["added_at"]) else ""
    cat = t["category"] + (f" · {esc(t['detail'])}" if t["category"] == "기타" and t["detail"] else "")
    guide = (f'<div style="font-size:0.88em;margin:8px 0 0 34px;white-space:pre-wrap;'
             f'background:rgba(128,128,128,0.07);border-radius:8px;padding:6px 8px">'
             f'🫖 {esc(t["guide"])}</div>') if t["guide"].strip() else ""
    note = (f'<div style="color:gray;font-size:0.85em;margin:6px 0 0 34px">💬 {esc(t["note"])}</div>'
            if t["note"] else "")
    return (f'<div style="border:1px solid rgba(128,128,128,0.25);border-radius:12px;'
            f'padding:12px 14px;margin-bottom:10px">'
            f'<div style="display:flex;align-items:center;gap:8px">{leaf_svg(t["category"])}'
            f'<b style="font-size:1.02em">{esc(t["name"])}</b>{new}</div>'
            f'<div style="color:gray;font-size:0.85em;margin:2px 0 6px 34px">{cat}</div>'
            f'<div style="margin-left:34px">{stock_badge(t["status"])}</div>'
            f'{guide}{note}</div>')


def render():
    st.header("🍃 동방 차 재고 & 우리기 가이드")
    teas = L.active_teas()
    last = L.last_inventory_update()
    if last:
        who = teas.loc[teas["updated_at"] == last, "updated_by"].iloc[0]
        st.caption(f"🕘 최종 업데이트: {last[:16]}" + (f" · {who}" if who else "") +
                   " · 운영진이 매일 저녁 업데이트해요.")

    if teas.empty:
        st.info("아직 등록된 차가 없어요.")
        return

    only = st.toggle("마실 수 있는 차만", value=False)
    view = teas
    if only:
        view = view[view["status"] != "소진"]
    order = {c: i for i, c in enumerate(C.TEA_CATEGORIES)}
    stock_order = {s: i for i, s in enumerate(C.STOCK_STATUSES)}
    view = view.assign(_c=view["category"].map(order), _s=view["status"].map(stock_order))
    view = view.sort_values(["_c", "_s", "name"])

    summary = " &nbsp; ".join(
        f'{leaf_svg(c, 18)} {c} {int((view["category"] == c).sum())}'
        for c in C.TEA_CATEGORIES if (view["category"] == c).any())
    st.markdown(summary, unsafe_allow_html=True)

    cols = st.columns(3)
    for i, (_, t) in enumerate(view.iterrows()):
        cols[i % 3].markdown(tea_card_html(t), unsafe_allow_html=True)
    if view.empty:
        st.info("조건에 맞는 차가 없어요.")
