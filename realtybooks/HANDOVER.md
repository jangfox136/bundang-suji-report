# RealtyBooks 인수인계 — 2026-12-01 KST

## 가장 먼저 읽을 것

사용자가 사용량 부족으로 작업 중단과 handover 작성을 요청했다. **아래 상태에서 멈췄으며, 새 구현은 완료·배포하지 않았다.** 다음 세션에서 이 파일을 읽고 이어서 작업한다. 기존 사이트를 다시 처음부터 만들지 않는다.

### 최신 사용자 요구

- 명세서 `REALTYBOOKS_TRANSCRIBED.md`대로 RealtyBooks를 구현한다.
- 명세서의 최초 24단지 범위를 **성남시 분당구 모든 동·모든 아파트 단지**로 확장한다.
- 지도·약도·위치·실거래·장기 가격·현재 호가·주민 의견·개발 호재/악재를 인터넷의 실제 자료로 채운다.
- 사용자는 “데이터를 못 가져온다”는 이유로 빈 프로토타입을 만드는 것을 거절했다. 대체 공개 출처를 계속 찾아야 한다. **그렇다고 가상 수치·위치·평면·후기를 만들거나 부분 확보를 전수 완료로 표시하면 안 된다.**
- 기존 요구인 다크 모드 on/off도 유지한다.

## 명세서와 프로젝트 위치

- 명세서: ChatGPT Library `REALTYBOOKS_TRANSCRIBED.md`, ID `libfile_f02074e4ce58819190601f1935ff1226` (638줄). 이번 세션에서 전체를 읽었다. 다음 세션에서는 필요 부분을 읽는다.
- 작업 폴더: `C:\Users\janghoon\Downloads\부동산`
- 새 프로젝트: `bundang-suji-pages\site\realtybooks\`
- GitHub: `https://github.com/jangfox136/bundang-suji-report`
- 저장소 원격 경로는 `realtybooks/`이다. 로컬의 `site/` 접두사를 원격에 추가하지 않는다.
- 기존 배포: `https://jangfox136.github.io/bundang-suji-report/apt-atlas/`
- 기존 main 최종 커밋: `955931cefd00d30649bd2e001eb8ca045f2a142f`.
- 새 작업은 **별도 브랜치**에 있다. 최종 새 사이트 URL은 아직 정하지 않아도 되지만 `/realtybooks/`를 기본으로 개발했다.
- 로컬 저장소에는 원래 사용자 수정 `site/index.html`이 있다. **덮어쓰거나 임의 커밋하지 말 것.** 로컬 Git remote도 비어 있다. 이번 작업의 원격 반영은 GitHub connector로 했다.

## 명세 핵심

- 이름 RealtyBooks / REAL ESTATE FIELD LIBRARY / “집을 고르기 전에, 동네부터 읽다.”
- 아이보리 `#F9F8F5`, 딥그린 `#1D5B47`, 본문 `#20382F`, 세이지 `#EDF3EC`.
- 전 단지 같은 5장: 01 개요·입지 / 02 세대 타입·2D 공간 / 03 가격 역사·최근 실거래 / 04 현재 매물·호가 / 05 거래량·유동성.
- 실제 GIS 기반 독립 SVG. 외부 타일 없이 확대·이동·약칭 선택. 실제 경계가 없으면 중심점만 표시.
- 2006년부터 실제 거래 역사. 정확한 면적별 연간 평균·중위값, 표본 없는 연도는 공백. 최근 1/2/3년 산점도와 20건씩 표 더보기.
- 원화 내부 단위 만원 정수. 해제 통계 제외, 직거래 표시, 동일기간 유동성 비교.
- 실제 원본 평면도만 면적에 대응시킨다. 다른 면적 도면을 재사용하거나 임의 벽·문을 창작하지 않는다.
- 주민 의견은 작성자 개인정보를 버리고 근거·작성 시점·반론·표본 한계를 관리한다.
- 법정동 18개와 행정동 22개는 다른 구분이다.

## 확보한 실제 데이터 — 재조사하지 말고 활용

### A. 공식 현재 목록·식별정보·좌표 (원격/로컬 모두 존재)

원격 `realtybooks-enrichment` 브랜치의 수집 완료 커밋:
`15d42ace8bd7e89c95dcbea1121f483d4daf82f6`

로컬 `realtybooks/data/sources/`:

1. `city-current-registry.json`: 성남시 공식 2026-07-01 파일 전체 433행 중 분당구 **239행**. 의무·비의무 공동주택을 포함한다. 아파트만의 숫자가 아님.
   - 출처 https://www.data.go.kr/data/15000796/fileData.do
   - 실제 다운로드 https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId=FILE_000000003666989&fileDetailSn=1&insertDataPrcus=N
2. `reb-complex-identifiers.json`: 한국부동산원 단지 식별정보 전국 307,834행 중 분당구 **600행**. `단지종류=1` 209행, 2=185행, 3=206행. 코드 분류의 공식 정의는 최종 재확인 필요. 관찰상 1 아파트 / 2 연립 / 3 다세대.
   - 출처 https://www.data.go.kr/data/15106861/fileData.do
   - 주소·필지고유번호·단지고유번호·별칭·세대수·사용승인일 포함.
3. `kapt-locations.json`: K-apt 공개 지도 `getKaptList.do`의 분당구 **221개 실제 좌표**. TM중부(Bessel)를 WGS84로 변환해 `wgs84`에 저장했다.
   - 출처 https://www.k-apt.go.kr/kaptinfo/openKaptLocation.do
   - 정상 익명 세션의 `_csrf` 필드를 사용한다. 로그인·우회·비밀키 없음.
   - 일부 API 단지명이 문자 그대로 `????`로 반환됐다. **이름으로 쓰지 말고 bjdCode+번지+kaptCode로 연결**해야 한다.
   - `getKaptInfo_poi.do`는 전체 6,396행이나 현재 필터가 분당 0행을 남겼다. getKaptList의 221개는 정상 확보.
4. `data/kapt-verified-seed.json`: K-apt 공개 관리비 표에서 확인한 분당 **211개**. 이름·주소·세대수·준공일. 관리 의무단지이므로 이것만으로 전체 목록이라 할 수 없다.
5. `data/developments.json`: 성남시·국토부 등 공식 발표 기반 개발/철도/생활환경 사실 **13개**. 발표일·단계·관련 동·해당 범위와 원문 링크 포함. 가격 전망 없음.

### B. 핵심 성과: 인증키 없이 국토부 전체 기간 실거래 확보

**원격 `realtybooks-bundang` 브랜치에 실제 `trades-2006.json`부터 `trades-2026.json`까지 21개 파일이 있다. 로컬에는 아직 내려받지 않았다.**

- 수집 workflow ID **46637638821**, 마지막 확인 `completed / success`.
- 파일 위치 `realtybooks/data/sources/trades-YYYY.json`.
- 파일 크기 약 0.4~3.7MB씩. 공개 CSV 사전 건수와 실제 행 수를 대조하는 수집 코드다. 합계 행 수는 아직 계산하지 않았다.
- 공식 지역 확인 `rtms-region.json`도 저장됨.
- 아래 공개 자료제공 경로가 실제 작동했다. **사용자 API 인증키를 요구할 필요가 없다.**
  - GET https://rt.molit.go.kr/pt/xls/xls.do 로 익명 세션 생성
  - POST `/data/sgg.do`, `signguCode=41` → 분당구 코드 `41135` 확인
  - POST `/pt/xls/ptXlsDownDataCheck.do` → `{cnt: N}`
  - POST `/pt/xls/ptXlsCSVDown.do` → CP949 CSV
  - 지역 선택 시 연도별 최대 1년씩 조회. 파라미터는 `scripts/collect_bundang.py` 참조.
- `collection-report.json`은 단계 실행마다 덮어써져 마지막 portal 결과만 남았다. 전체 성공 여부를 이 파일 한 개만 보고 판단하지 말고 **각 연도 파일의 announcedCount/rows 및 실제 기간을 검증**한다.
- 대형 raw JSON을 connector가 거절할 수 있다. 이 경우 클라우드 CI에서 `assemble.py`로 정규화/단지별 분할하고 작은 결과를 가져오는 방식이 효율적이다. 로컬 shell 네트워크는 차단돼 있었다.

### C. 포털 원문과 GIS

`realtybooks-bundang` 브랜치에:

- `portal-complexes.json` 765,888 bytes: 공개 단지 페이지 **533개**, 매물 링크 86개, 초기 파서 기준.
- `portal-listings.json`: 86개 표본. **초기 파서가 주변 매물의 첫 가격을 집을 위험이 있으므로, 검증 전 대표값으로 사용하지 말 것.** 아래 개선 수집이 별도 실행 중이다.
- `administrative-dongs.geojson` 59,492 bytes: 최신 행정동 경계 확보. 로컬에 아직 미반영.
- **`osm.json`은 없었다.** 도로·탄천·역·학교·공원의 Overpass 수집을 다시 실행/수정해야 한다. 행정동만 받았다고 정밀 지도 완료라 하면 안 된다.

공개 단지/매물 문서는 Daangn SSR/JSON-LD에서 가져온다. 문서가 제공한 `window.RELAY_STORE`를 JSON으로 해석하며 숨은 로그인 API는 쓰지 않는다. 구/동 목록과 근처 단지 링크에 다른 지역이 섞이므로 주소와 좌표로 범위를 검증한다.

## 중단 시 진행 중인 원격 작업

다음 실행은 계속 진행될 수 있다. 다음 세션에서 결과를 먼저 확인하고 중복 수집을 피한다.

| 브랜치 | 실행 ID | 상태/목적 |
|---|---:|---|
| realtybooks-bundang | 46637638821 | 완료. 21개 연도 거래 + 초기 포털 자료 + 행정동 경계 |
| realtybooks-enrichment | 46638926615 | 완료. 공식 목록/식별정보/221개 좌표 |
| realtybooks-core | 46641475648 | 마지막 확인 실행 중. registry+trades와 GIS를 별도 체크포인트로 저장 |
| realtybooks-portals | 46641874316 | 마지막 확인 실행 중. 개선 파서로 포털 재수집 |

개선 포털 수집 시작 커밋 `e234a65c093be0d613159fa20c615179dbc77fa9`.

## 작성한 코드

로컬 새 프로젝트의 파일:

- `index.html`, `styles.css`, `logo.svg`: 명세 그린/아이보리 디자인, 반응형, 다크 모드.
- `app.js`: 홈, 분당 전체/법정동/행정동 지도, 검색, 카드 목록, 책 5장, 가격 차트·실거래 표·매물 정렬·유동성 화면.
- `engine.js`: 정확 면적 선택, 통계, 연간 평균/중위, 동일기간 유동성, 월별 미수집/0 구분.
- `scripts/collect_bundang.py`: 공개 국토부 CSV·기본 목록·GIS·초기 포털 수집.
- `scripts/collect_enrichment.py`: 공식 CSV 첨부 해석, REB 식별정보, K-apt 좌표.
- `scripts/portal_parser.py`: 개선된 현재 URL 소유 객체 한정 SSR/JSON-LD 파서. 주변 객체 가격/좌표 차용 금지, 원화→만원 변환, 후기 익명 집계.
- `scripts/collect_portal_verified.py`: 개선 파서로 포털 수집을 교체하는 실행 진입점.
- `scripts/assemble.py`: 현재 공식 목록을 기준으로 별칭·거래·포털·GIS를 결합해 `manifest.json`, `geo.json`, `audit.json`, `data/books/{id}.json` 생성.
- `tests/engine.test.cjs`, `scripts/test_portal_parser.py`.
- `.github/workflows/realtybooks-{collect,enrich,core,portal}.yml`.

**주의:** app.js는 작성 완료 상태이나 새 데이터 전체를 연결한 실제 UI 검증은 하지 못했다. 브라우저 도구는 `Computer Use native pipe unavailable`로 실패했다. 다른 브라우저 제어 기술로 우회하지 않았다.

### 마지막 로컬 생성 결과는 중간 캐시

2026-12-01 20:56 KST `assemble.py` 결과:
- 잠정 단지 221개, 연결 좌표 162개.
- 거래 0건/행정동 0개/포털 0개: **수집 실패가 아니라 원격 결과를 아직 로컬에 가져오지 않아 생성 입력에 없는 상태**다.
- 이 캐시를 완성 데이터로 배포하면 안 된다.
- 여러 번 생성해 `data/books/`에 예전 ID 파일이 남아 있다. 최종 빌드/업로드는 manifest의 ID만 포함하거나 생성 폴더를 안전하게 정리해야 한다.

## 알려진 미완료/우선 검토

1. **원격 실제 21개 연도 거래·행정동·개선 포털 결과를 합친 후 재생성**. 이것이 다음 첫 작업이다. 불필요하게 실거래를 처음부터 재수집하지 않는다.
2. **목록 정합성**: 도시 관리단지와 REB의 법적 개별 단지가 통합/분리되는 사례가 많다(파크타운, 시범삼성한신, 신한·건영, 아름마을 등). 현재 city-first + 지번/별칭 매칭은 잠정이다. 같은 지번의 다른 브랜드를 무조건 합치거나 중복 생성하지 않도록 audit 검토.
3. K-apt 221개 좌표 중 로컬 연결 162개뿐. 이름이 `????`인 API 레코드와 다중 필지/단지 통합을 해결해야 한다. 임의 핀 생성 금지. 개선 포털의 현재 단지 좌표로 보완 가능.
4. `assemble.py` 포털 매칭은 지번을 먼저 본다. 포털 주소가 도로명만 있으면 법정동+공식 별칭+규모/좌표 근거로 정밀 매칭을 보완해야 한다.
5. OSM Overpass 재시도/쿼리 분할. 주소/학교/단지 범위의 창작 금지. `bundang_overpass_query.txt`도 루트에 있다. 관계 ID5423194 / Overpass area3605423194.
6. `assemble.py`는 아직 `periodStats`를 summary에 넣지 않아 05장의 주변 상대 순위가 비어 있을 수 있다. `engine.js` 동일 산식을 Python/빌드에서 재현해 연도·비교월·세대수 대비 계약 비율을 추가한다.
7. 실제 도면은 현재 공개 원문의 **선택 면적**에만 연결된다. 무지개2 공개 원본은 84㎡가 선택돼 있었다. 이것을 49.83㎡에 재사용하지 않는다.
8. 단일 HTML 오프라인 빌드 스크립트는 **아직 작성하지 않았다**. 분리 소스와 함께 만들어야 한다.
9. 모든 등록 단지×5장, URL 직접 진입/뒤로/새로고침, 검색, 지도 마커/드래그/확대, 면적/1·2·3년/더보기/정렬, 모바일 가로 넘침, JS 오류, 원본 출처를 테스트해야 한다.
10. 검증 후 main에 병합·GitHub Pages 배포. 현재 새 사이트 배포 완료라고 보고하지 않는다.

## 통과한 검사

```powershell
node tests/engine.test.cjs
python -m unittest discover -s scripts -p 'test_portal_parser.py'
node --check app.js
```

- engine 통화/중위값/해제/직거래/정확 면적/동일기간/미수집·0 구분 assertions 통과.
- 개선 포털 파서 **7개 테스트 통과**.
- app.js 문법 검사 통과.
- index의 defer 실행 순서(engine → app), 02장 plans 함수의 배열 이름 충돌은 로컬 수정 완료.

## 이어서 시작할 때 권장 순서

1. 이 파일 → 프로젝트 AGENTS.md → 명세서 필요한 부분을 읽는다.
2. 위 GitHub 실행 4개의 결과와 브랜치 최신 HEAD를 확인한다.
3. 데이터가 있는 브랜치를 기준으로 **실제 소스들을 병합하고 CI에서 assemble**하여 대용량 원자료를 작은 단지별 JSON으로 분리한다.
4. 정확 목록/좌표/거래 매칭을 고친 후 포털의 최신 검증 결과와 도면을 연결한다.
5. GIS/통계/5장 경로 테스트와 단일 HTML 빌드를 마친 뒤 배포한다.

### 보관 주의

- 개인 자금계획·소득 MD는 분석 출발점일 뿐, 공개 사이트/저장소에 올리지 않는다.
- API 비밀키·로그인 토큰을 프런트엔드나 Git에 넣지 않는다. 이번 공식 CSV 경로에는 키가 필요하지 않았다.
- 로컬 shell 인터넷 요청은 WinError10013으로 제한됐다. 정상 GitHub Actions 수집은 성공했다. 제한 우회나 사이트 접근 제한 우회는 하지 않는다.
- 다음 세션에서 “이 handover 기준으로 이어서 구현”하면 된다.
