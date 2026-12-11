"""시연·채점용 샘플 데이터 생성.

실제 회원 정보가 아니라 가짜 학번·이름으로 만든다.
지난 30일치 예약과 재고 기록을 만들어서 대시보드에 바로 그래프가 나오게 한다.
"""
import random
from datetime import timedelta

import config as C
import storage as S
from utils import today_kst, now_kst, to_hhmm, slot_starts, new_id

NAMES = ["김하늘", "이서준", "박지민", "최유진", "정민서", "강도윤", "조은우", "윤서아",
         "장하린", "임지호", "한예린", "오시우", "서다은", "신준혁", "권나연", "황태오",
         "안소율", "송민재", "류하은", "전우진"]

TEAS = [  # 이름, 다류, 세부, 우리기 가이드(시연용 예시: 실제로는 운영진이 차에 맞게 적음), 메모
    ("우전 녹차", "녹차", "", "물을 70℃ 정도로 식혀서 · 3g · 1분 30초", "첫물차라 여리고 달큰해요"),
    ("벽라춘", "녹차", "", "75℃ · 유리잔에 3g · 2분", ""),
    ("백호은침", "백차", "", "85℃ · 4g · 3분, 두 번째부터 1분씩 늘리기", "은빛 솜털이 있는 싹"),
    ("백모단", "백차", "", "90℃ · 4g · 2분 30초", ""),
    ("동정오룡", "청차", "", "95℃ · 개완 5g · 첫 우림 40초, 이후 10초씩 늘리기", "두세 번째 우림이 제일 맛있어요"),
    ("철관음", "청차", "", "95℃ · 개완 5g · 30초~1분", "꽃향이 진해요"),
    ("대홍포", "청차", "", "끓는 물 · 개완 5g · 20초부터", ""),
    ("기문 홍차", "홍차", "", "95℃ · 3g · 3분 (밀크티는 5g, 5분)", "밀크티 만들기 좋아요"),
    ("정산소종", "홍차", "", "95℃ · 3g · 2분 30초", "훈연향이 나요"),
    ("다르질링 퍼스트플러시", "홍차", "", "90℃ · 3g · 2분 30초", ""),
    ("숙차 보이차", "흑차", "", "끓는 물 · 5g · 세차 2번 후 10~20초", ""),
    ("생차 보이차", "흑차", "", "95℃ · 5g · 세차 1번 후 10초부터", ""),
    ("국화차", "기타", "꽃차", "90℃ · 꽃 3~4송이 · 3분", ""),
    ("루이보스", "기타", "허브차", "끓는 물 · 티백 1개 · 5분", "카페인 없어요. 밤에 마시기 좋아요"),
]


def fake_person(rng):
    name = rng.choice(NAMES)
    sid = f"{rng.choice([2022, 2023, 2024, 2025, 2026])}-{rng.randint(10000, 19999)}"
    return sid, name


def seed_sample_data() -> int:
    rng = random.Random(2026)
    today = today_kst()
    now = now_kst()
    total = 0

    # ---------- 차 & 재고 기록 ----------
    teas, logs = [], []
    start_day = today - timedelta(days=30)
    for name, cat, detail, guide, note in TEAS:
        tid = new_id("T")
        added = start_day if rng.random() < 0.85 else today - timedelta(days=rng.randint(1, 2))
        status, d = "여유", added
        speed = rng.choice([3, 4, 6, 9])  # 인기 있는 차일수록 빨리 줄어든다
        days_in_state = 0
        while d < today:  # 어제 저녁까지의 기록
            logs.append({"logged_at": f"{d.isoformat()} 21:{rng.randint(0, 59):02d}:00", "tea_id": tid,
                         "name": name, "category": cat, "status": status,
                         "updated_by": rng.choice(["채연", "운영진A", "운영진B"])})
            days_in_state += 1
            if status == "여유" and days_in_state >= speed:
                status, days_in_state = "소량", 0
            elif status == "소량" and days_in_state >= max(1, speed // 2):
                status, days_in_state = "소진", 0
            elif status == "소진" and days_in_state >= rng.randint(1, 3):
                status, days_in_state = "여유", 0  # 다시 채워 넣음
            d += timedelta(days=1)
        teas.append({"tea_id": tid, "name": name, "category": cat, "detail": detail, "status": status,
                     "guide": guide, "note": note,
                     "added_at": f"{added.isoformat()} 12:00:00",
                     "updated_at": logs[-1]["logged_at"], "updated_by": logs[-1]["updated_by"],
                     "active": "Y"})
    S.append_rows("inventory", teas)
    S.append_rows("inventory_log", logs)
    total += len(teas) + len(logs)

    # ---------- 지난 30일 예약 (평일 오후·저녁이 붐비는 패턴) ----------
    res = []
    slots = slot_starts()
    for back in range(30, -1, -1):
        d = today - timedelta(days=back)
        weekend = d.weekday() >= 5
        n = rng.randint(4, 9) if weekend else rng.randint(10, 20)
        for _ in range(n):
            # 24시간 운영이지만 새벽엔 거의 없고, 오후·저녁이 붐비는 패턴
            weights = [0.05 if s < 9 * 60 else
                       1 + (3 if 13 * 60 <= s < 18 * 60 else 0) + (2 if 18 * 60 <= s < 22 * 60 else 0)
                       for s in slots]
            s = rng.choices(slots, weights=weights)[0]
            length = rng.choice([2, 2, 3, 4, 4, 6])
            e = min(s + length * C.SLOT_MINUTES, C.CLOSE_MIN)
            if d == today and s > now.hour * 60:
                continue
            sid, name = fake_person(rng)
            status = "취소" if rng.random() < 0.05 else "예약"
            res.append({"res_id": new_id("R"), "date": d.isoformat(), "start": to_hhmm(s), "end": to_hhmm(e),
                        "student_id": sid, "name": name, "people": 1,
                        "status": status, "cancel_reason": "본인 취소" if status == "취소" else "",
                        "created_at": f"{(d - timedelta(days=1)).isoformat()} 20:00:00"})
    # 앞으로 3일 예약 몇 건
    for ahead in range(1, C.BOOKING_DAYS_AHEAD + 1):
        d = today + timedelta(days=ahead)
        for _ in range(rng.randint(2, 5)):
            s = rng.choice([s for s in slots if 13 * 60 <= s < 19 * 60])
            sid, name = fake_person(rng)
            res.append({"res_id": new_id("R"), "date": d.isoformat(), "start": to_hhmm(s),
                        "end": to_hhmm(s + 4 * C.SLOT_MINUTES), "student_id": sid, "name": name,
                        "people": 1, "status": "예약", "cancel_reason": "",
                        "created_at": f"{today.isoformat()} 09:00:00"})
    S.append_rows("reservations", res)
    total += len(res)

    # ---------- 동방 일정 & 신청 ----------
    plan = [(-25, "운영진 회의", "주간 운영진 회의", "19:00", "20:00", 10, "N", 0),
            (-21, "차 교육", "6대 다류 입문", "15:00", "16:30", 6, "Y", 6),
            (-18, "운영진 회의", "주간 운영진 회의", "19:00", "20:00", 10, "N", 0),
            (-14, "다구 교육", "개완 사용법", "16:00", "17:00", 5, "Y", 5),
            (-11, "운영진 회의", "주간 운영진 회의", "19:00", "20:00", 10, "N", 0),
            (-9, "동방 다회", "밀크티 나눔 다회", "17:00", "18:30", 8, "Y", 8),
            (-4, "운영진 회의", "주간 운영진 회의", "19:00", "20:00", 10, "N", 0),
            (-2, "차 교육", "우롱차 이야기", "15:00", "16:30", 6, "Y", 6),
            (0, "동방 다회", "보이차 시음 다회", "17:00", "18:00", 6, "Y", 6),
            (3, "운영진 회의", "주간 운영진 회의", "19:00", "20:00", 10, "N", 0),
            (5, "다구 교육", "자사호 관리법", "16:00", "17:00", 5, "Y", 5),
            (8, "차 교육", "홍차와 밀크티", "15:00", "16:30", 6, "Y", 8)]
    events, signups = [], []
    for off, typ, title, s, e, seats, sign, cap in plan:
        eid = new_id("E")
        d = today + timedelta(days=off)
        events.append({"event_id": eid, "title": title, "date": d.isoformat(),
                       "start": s, "end": e, "seats": seats, "signup": sign, "capacity": cap,
                       "description": "샘플 일정이에요.", "created_at": f"{(d - timedelta(days=7)).isoformat()} 12:00:00",
                       "deleted": ""})
        if sign == "Y":
            k = cap if off < 0 and rng.random() < 0.6 else rng.randint(1, cap)
            used = set()
            for _ in range(k):
                sid, name = fake_person(rng)
                if sid in used:
                    continue
                used.add(sid)
                signups.append({"event_id": eid, "student_id": sid, "name": name,
                                "created_at": f"{(d - timedelta(days=3)).isoformat()} 12:00:00"})
    S.append_rows("schedule", events)
    S.append_rows("schedule_signups", signups)
    total += len(events) + len(signups)

    # ---------- 요청 & 투표 ----------
    reqs = [("차", "대만 아리산 고산우롱 들여왔으면 좋겠어요", "향이 좋아서 동방에서 다 같이 마시면 좋을 것 같아요.", 14, "공구 진행"),
            ("다구", "유리 숙우 하나 더 있으면 좋겠어요", "사람 많을 때 숙우가 부족해요.", 11, "검토 중"),
            ("공구", "말차 + 차선 세트 공구해요", "말차 처음 해 보는 사람끼리 같이 사요!", 8, "검토 중"),
            ("차", "디카페인 차도 비치해 주세요", "저녁에 마실 수 있는 차가 있었으면 해요.", 5, "검토 중"),
            ("다구", "차판(차반) 큰 걸로 바꿔요", "", 3, "보류"),
            ("공구", "보이차 소병 공구", "소병 여러 종류 나눠 마셔 봐요", 12, "완료"),
            ("기타", "동방에 다과 상자 두면 어때요", "다과 나눔용 상자", 2, "검토 중")]
    rq, votes = [], []
    for i, (typ, title, content, nvote, status) in enumerate(reqs):
        rid = new_id("Q")
        d = today - timedelta(days=20 - i * 2)
        sid0, name0 = fake_person(rng)
        rq.append({"req_id": rid, "type": typ, "title": title, "content": content, "link": "",
                   "student_id": sid0, "name": name0, "status": status,
                   "created_at": f"{d.isoformat()} 13:00:00"})
        voters = {sid0: name0}
        while len(voters) < nvote:
            sid, name = fake_person(rng)
            voters[sid] = name
        for sid, name in voters.items():
            votes.append({"req_id": rid, "student_id": sid, "name": name,
                          "created_at": f"{d.isoformat()} 18:00:00"})
    S.append_rows("requests", rq)
    S.append_rows("votes", votes)
    total += len(rq) + len(votes)

    # ---------- 나눔 (선착순) ----------
    sh = [("정산소종 찻잎 나눔해요", "5g씩 소분해서 나눠요.", "12/12(토) 오후 3시, 동아리방", 6),
          ("밀크티용 홍차 티백", "티백 10개 남아서 나눠요.", "이번 주 내내 동아리방 서랍 (이름 적힌 봉투)", 10)]
    shares, ss = [], []
    for title, content, when_where, slots_n in sh:
        shid = new_id("S")
        sid0, name0 = fake_person(rng)
        n_sign = rng.randint(2, slots_n - 1)
        used, used_names = set(), set()
        while len(used) < n_sign:
            sid, name = fake_person(rng)
            if sid in used or name in used_names:
                continue
            used.add(sid)
            used_names.add(name)
            ss.append({"share_id": shid, "student_id": sid, "name": name,
                       "created_at": f"{today.isoformat()} 10:{len(used):02d}:00"})
        shares.append({"share_id": shid, "title": title, "content": content, "when_where": when_where,
                       "slots": slots_n, "student_id": sid0, "name": name0, "status": "모집 중",
                       "created_at": f"{(today - timedelta(days=1)).isoformat()} 12:00:00"})
    S.append_rows("sharing", shares)
    S.append_rows("sharing_signups", ss)
    total += len(shares) + len(ss)
    return total
