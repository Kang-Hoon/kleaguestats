#!/usr/bin/env python3
"""앱이 읽는 가벼운 이벤트 파일(data/events_app.csv)을 만든다.
events.csv 의 source 열(줄마다 반복되는 주소, 파일의 60% 이상)을 뺀다.
이벤트의 source 는 경기(matches.csv)의 source 와 같으므로 앱은 경기 출처로 대신 쓴다.
데이터를 바꾼 뒤에는 이 도구를 다시 실행해 함께 커밋한다:  python3 tools/make_app_data.py
"""
import csv, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
M = {m['match_id']: m['source'] for m in csv.DictReader(open(os.path.join(D, 'matches.csv'), encoding='utf-8'))}
rows = list(csv.DictReader(open(os.path.join(D, 'events.csv'), encoding='utf-8')))
diff = [r['event_id'] for r in rows if r['source'] != M.get(r['match_id'])]
assert not diff, f'경기 출처와 다른 이벤트 출처 {len(diff)}건 (예: {diff[:3]}) — 앱 파일에서 source 를 빼면 정보가 사라집니다'
cols = [c for c in rows[0].keys() if c != 'source']
with open(os.path.join(D, 'events_app.csv'), 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n', extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print('events_app.csv', len(rows), '행,', os.path.getsize(os.path.join(D, 'events_app.csv')) // 1024 // 1024, 'MB')
