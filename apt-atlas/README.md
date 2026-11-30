# 아파트 아틀라스

지도 → 성남시 → 분당구 → 구미동 → 단지를 탐색하는 GitHub Pages 정적 프로토타입입니다. 기존 매물 리포트와 별도로 `/apt-atlas/`에 배포합니다.

## 구현

- 서울 25개 구, 경기도 31개 시·군의 SVG 경계와 hover 확대
- 성남시 3개 구, 분당구 행정동 지도와 breadcrumb 이동
- 구미동 무지개마을 1·2·3·5단지, 18개 전용면적 묶음
- 전용면적 선택, 정확한 소수점 면적 필터, 실거래 점 차트, 계약 목록
- 관측한 매물 표본과 원문 링크, 출처·수집 범위 표시
- 공통 개념도 확대 뷰어, 공간 선택, 가구 예시 on/off
- 검색, 관심 단지 저장, 링크 복사, 다크 모드 저장, 모바일 레이아웃
- 단지 JSON과 공통 화면 분리, 국토부 API 수집기와 수동 GitHub Actions

## 실행

Python 3.12+와 최신 브라우저를 권장합니다. 외부 npm 패키지가 필요 없습니다.

```sh
cd apt-atlas
python -m http.server 8787 --bind 127.0.0.1
```

`http://127.0.0.1:8787/`을 엽니다. `file://`에서는 ES modules/fetch가 제한될 수 있습니다.

## 실제 자료와 시연 자료

| 항목 | 현재 수록 상태 |
|---|---|
| 매물 | 2026-11-30 기존 리포트의 3개 부분 표본. 전체 목록·최저가 아님 |
| KB 등록 수 | 같은 리포트의 면적별 등록 수. 네이버 건수와 별개 |
| 실거래 | 기존 리포트에 보관된 16개 계약. 최신 원본·해제 재검증 전 |
| 장기 차트 | 기본은 확보한 거래 점만 표시. 체크박스로 켜는 장기 시연은 완전한 가상 값 |
| 평면도 | 실제 단지 구조가 아닌 공통 개념도. 원본 미연결 |
| 토론·입지 분석 | 최근 원문 미수집. 여론 종합을 생성하지 않음 |
| 지도 | KOSTAT 2013 단순화 행정경계. 최신 경계·법정동과 다를 수 있음 |

보관 자료 출처: [기존 매물 리포트](https://jangfox136.github.io/bundang-suji-report/), commit `dcf469bf64542badffcd5945e3e245459aaa7937`.

**기존 JSON의 listings 관측시점과 tradesUpdatedAt을 별도 관리합니다. 실거래 갱신이 오래된 매물의 날짜를 새것처럼 바꾸지 않습니다.**

## 공식 실거래 연결

1. [국토부 아파트 매매 실거래가 상세 API](https://www.data.go.kr/data/15126468/openapi.do) 활용 승인을 받고 인증키를 발급받습니다.
2. 저장소 Settings → Secrets and variables → Actions에 `MOLIT_SERVICE_KEY`를 등록합니다. 프런트엔드 JSON·JS·HTML에는 넣지 않습니다.
3. Actions의 **Refresh Apartment Atlas trades**를 수동 실행합니다. `months=12`는 최근 12개 계약월을 재조회하며, 장기 이력 첫 수집은 120 등을 지정할 수 있습니다. 매월 단위 자료이므로 부분 월과 신고 지연에 유의합니다.
4. 응답과 단지명 별칭 매칭을 확인합니다. 별칭이 일치하지 않으면 파일을 덮어쓰지 않고 실패합니다.
5. 성공하면 같은 workflow에서 JSON을 커밋하고 Pages를 배포합니다. 정기 스케줄은 아직 설정하지 않았습니다.

지역코드·계약월 단위로 한 번 호출하여 네 단지에 재사용합니다. 모든 페이지를 확인하고, 실패·반복 페이지·건수 불일치가 있으면 기존 JSON을 보존합니다. 조회한 기간을 통째로 대체하여 해제·정정 반영을 돕고, 해제행은 별도로 보관합니다. 동일 날짜·층·면적의 실제 다른 세대를 임의로 중복 제거하지 않습니다. API 승인키로 실호출 검증은 아직 하지 않았습니다.

```sh
python -m unittest discover -s tools -p 'test_*.py'
python tools/refresh_data.py --months 12
```

## 확장 규약

`data/complexes.json`에 단지를 추가하면 카드·상세·가격·매물 화면은 공통 템플릿으로 렌더링됩니다.

- `id`: 고유 slug. 브라우저 링크에 사용
- `lawdCode`, `legalDong`, `aliases`: 실거래 API의 법정동·단지명 정확 매칭
- `areas[].key`: 전용면적 정수 묶음. 거래의 `area`, `areaExact`는 원본 소수점 보존
- `areas[].trades`: 가격은 **만원**. 계약일, 정확한 면적, 층, 출처, 확인 상태 보존
- `areas[].listings`: 가격·묶음 상단 가격, 출처 ID, 링크, 확인 시각, 조건, 부분 확인 상태
- `analysis`: 긍정 반복·불만 반복·논쟁·공식 확인·현장 확인·표본 한계. 미수집일 때 생성 금지
- 실제 평면도 확장: `plans[]`에 면적/타입, 원본 asset 경로, 출처 URL, 권한, 확인일을 추가한 뒤 뷰어에 연결. 현재는 시연 도해만 구현

향후 K-apt 단지 기본 정보, R-ONE 지역통계, 허용된 매물 제공 방식, 원본 평면도를 별도 어댑터로 연결합니다. [K-apt API](https://www.data.go.kr/data/15058453/openapi.do), [R-ONE 공식 개발가이드](https://www.reb.or.kr/r-one/portal/openapi/openApiDevPage.do). R-ONE은 브라우저의 교차 출처 직접 호출을 지원하지 않으므로 수집 작업에서 JSON을 생성해야 합니다. 포털 매물·토론·평면도를 자유롭게 재배포 가능한 API로 가정하지 않습니다.

## 지도 출처

통계청 KOSTAT 2013 행정경계, [southkorea/southkorea-maps](https://github.com/southkorea/southkorea-maps) `kostat/2013/json`의 단순화 TopoJSON을 변환했습니다. KOSTAT 데이터의 공유·변형 허용 조건을 따릅니다. 경기도는 구의 외곽 arc를 병합하여 시 단위로 렌더링합니다. 최신 행정구역·법정동 확정 자료로 사용하지 않습니다.

디자인 참고: [SemiBooks](https://semi.euiyun.com/index.html). 도서관 탐색과 직접 만지는 도해라는 개념을 참고했으며 원본 이미지나 코드는 복제하지 않았습니다.
