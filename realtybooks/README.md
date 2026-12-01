# RealtyBooks · Bundang Field Library

집을 고르기 전에, 동네부터 읽다.

성남시 분당구의 법정동 18개와 행정동 22개를 구분하는 정적 아파트 정보 웹입니다. 각 단지는 개요·입지, 타입·평면도, 가격 역사·실거래, 현재 매물·호가, 거래량·유동성의 동일한 5개 챕터를 사용합니다. GitHub Pages에서 서버나 데이터베이스 없이 작동하며 라이트/다크 모드를 지원합니다.

## 데이터와 계산

- KB부동산의 공개 단지·평형 자료는 전용/공급면적, 타입별 세대수, 매매·전세·월세 등록 건수와 원문 링크에 사용합니다. 등록 건수는 고유 주택 수나 개별 호가가 아닙니다.
- LH·GH·공무원연금공단의 공식 도면과 공개 원문을 연결합니다. PDF는 확인된 단지명·면적의 도면 영역만 그대로 렌더링합니다. 면적의 소수점 대응이 확인되지 않은 자료는 `원문 타입` 탭에서만 표시합니다.
- 하얀6단지의 공개 도면 모음은 부동산노하우의 CC BY-NC-ND 원본을 변경 없이 표시하고 출처·이용조건을 함께 적습니다.
- 공식 첨부파일이라도 다른 단지 도면이면 연결하지 않습니다. 목련1단지에 청솔6단지 도면이 붙은 파일은 제외하고, 단지명이 명시된 다른 공식 PDF를 사용합니다.

- 성남시 공동주택 현황, 한국부동산원 단지 식별정보, K-apt의 주소·단지코드를 대조합니다. 개발 전후 지번은 동일 도로명 주소와 이름을 확인해 연결합니다.
- 국토교통부 공개 자료제공에서 2006~2026년 분당구 아파트 매매를 연도별로 수집했습니다. 취소를 보존하되 화면 통계에서는 제외합니다. 금액은 정수 만원입니다.
- 연간 가격은 동일한 전용면적별 평균·중위값입니다. 직거래를 제외하고 표본이 없는 연도는 선을 끊습니다. 최근 거래 표에는 직거래를 별도 표기합니다.
- 거래량은 최근 두 달을 제외한 동일 기간끼리 비교합니다. 세대수 대비 비율은 계약건수의 비율이며 매도 성공률이 아닙니다.
- 당근부동산 공개 문서의 현재 객체만 읽습니다. SSR 스트림은 리터럴 문법만 해석하며 웹페이지 코드를 실행하지 않습니다. 저자·프로필·연락처와 댓글 원문을 저장하지 않습니다.
- 평면도는 정확한 전용면적·타입과 연결된 원본 이미지 URL입니다. 반올림한 대표 면적만 확인한 그림을 다른 타입의 도면으로 쓰지 않습니다.
- 매물은 출처와 관측시각이 있는 개별 공개 표본입니다. 전체 포털 전수 매물 수나 실시간 최저호가로 표시하지 않습니다.
- 약도는 실제 GIS를 자체 SVG로 그립니다. OSM 공개 원본의 도로·하천·철도·시설과 공개 행정동 경계를 사용하며 외부 지도 타일은 쓰지 않습니다.

## 실행과 검증

이 디렉터리에서 `python -m http.server 8000`을 실행한 뒤 `http://localhost:8000`으로 엽니다. `RealtyBooks_Bundang.html`은 자료를 압축 내장한 단일 HTML입니다. 원문 평면도 이미지와 외부 출처 열기에는 인터넷이 필요합니다.

```sh
python -m pip install requests beautifulsoup4 pyproj openpyxl osmium
python scripts/assemble.py
node tests/engine.test.cjs
python scripts/test_portal_parser.py
python scripts/test_public_stream.py
python scripts/test_hogang_parser.py
python scripts/test_kb_parser.py
node tests/registry.test.cjs
python tests/validate_data.py
npm install --no-save --package-lock=false jsdom@26
node tests/routes.test.cjs
python scripts/build_single.py
```

`data/audit.json`은 원자료 건수, 매칭 건수, 주소 충돌과 항목별 실제 확보 범위를 기록합니다. 테스트 통과와 전 항목 수집 완료는 다른 개념입니다. DOM 경로 검증은 화면의 시각 검증을 대신하지 않습니다.

## 갱신

`collect_hogang_public.py`와 `collect_kb_public.py`는 로그인 없는 공개 단지·타입 자료를 수집합니다. 도면의 출처 재검토에는 `pymupdf`를 설치한 뒤 `collect_lh_plans.py`, `collect_rental_extra.py`, `collect_hayan_plan.py`를 사용합니다. 단지명·전용면적·원본 이미지의 대응을 재검토한 다음 조립합니다. 단일 HTML에는 로컬 공식 도면을 포함하며, 외부 원본 이미지의 표시는 인터넷 연결이 필요합니다.

`scripts/collect_bundang.py trades`는 공식 연간 거래를 수집합니다. `scripts/refresh_portal.py`는 알려진 공개 단지·매물 문서를 갱신합니다. `scripts/collect_geo_extract.py`는 공개 Geofabrik OSM 원본에서 분당 생활권만 추출합니다. 갱신 뒤 `assemble.py`와 검증, `build_single.py`를 순서대로 실행합니다. 출처 구조가 바뀌면 실패 원인과 미확보 범위를 기록하며 임의 값으로 채우지 않습니다.

지도 출처: © OpenStreetMap contributors, ODbL 1.0. 행정동 경계: vuski/admdongkor, CC BY 4.0 / SGIS 공공누리 1유형. 각 자료의 출처·시점은 화면과 JSON에 함께 표시합니다.
