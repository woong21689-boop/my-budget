# 💰 나만의 용돈 기입장 (Budget App)

Python 표준 라이브러리만 사용하여 만든 콘솔 기반 가계부 프로그램입니다.  
수입·지출 기록부터 검색, 월별 요약, 예산 초과 경고, CSV 가져오기/내보내기까지 터미널에서 간편하게 관리할 수 있습니다.

---

## 🛠️ 실행 환경
- **Python 3.10 이상**
- 외부 라이브러리 설치(`pip install`) 필요 없음 (표준 라이브러리만 사용)

---

## 🚀 실행 방법

터미널에서 프로젝트 폴더(`my-budget`)로 이동한 뒤 아래 형식으로 실행합니다.

```bash
python -m budget_app <명령어> [옵션]
```

전체 도움말이나 각 명령어의 사용법은 `--help` 옵션으로 언제든 확인할 수 있습니다.

```bash
python -m budget_app --help
python -m budget_app search --help
```

---

## 📁 저장 파일 위치 및 형식

프로그램을 처음 실행하면 `./data` 폴더와 **3개의 JSONL 파일**이 자동으로 생성됩니다.  
다른 폴더에 저장하고 싶다면 `--data-dir <폴더경로>` 옵션을 붙여 실행하세요.

| 파일 경로 | 설명 |
| --- | --- |
| `./data/transactions.jsonl` | 거래 내역 저장 (한 줄에 거래 1건, 제너레이터 스트리밍 처리) |
| `./data/categories.jsonl` | 등록된 카테고리 목록 (초기 기본값: `food`, `transport`, `rent`, `salary`, `etc`) |
| `./data/budgets.jsonl` | 월별 예산 설정 정보 |

> **데이터 안전 장치:** 거래를 수정(`update`)하거나 삭제(`delete`)할 때는 임시 파일(`.tmp`)에 먼저 기록한 뒤 원본 파일과 교체(원자적 저장)하여 파일 손상을 방지합니다.

---

## 📌 주요 명령어 예시

### 1. 거래 추가 (`add` - 대화형 입력)
명령어를 입력하면 날짜, 타입, 카테고리, 금액, 메모, 태그를 순서대로 물어봅니다.
```bash
python -m budget_app add
```

### 2. 거래 목록 조회 (`list`)
최신순으로 거래 내역을 확인합니다. (`--limit` 기본값: 10)
```bash
python -m budget_app list --limit 5
```

### 3. 조건별 검색 (`search`)
기간, 카테고리, 타입, 메모 키워드, 태그로 원하는 내역만 최신순으로 찾습니다.
```bash
python -m budget_app search --from 2026-12-01 --to 2026-12-31 --category food
python -m budget_app search --type expense --q 점심 --tag meal
```

### 4. 월별 요약 및 예산 확인 (`summary`)
해당 월의 총수입·총지출·잔액, 지출 TOP N 카테고리, 예산 사용률 및 초과 경고를 출력합니다.
```bash
python -m budget_app summary --month 2026-12 --top 3
```

### 5. 예산 설정 및 조회 (`budget`)
```bash
# 월 예산 설정
python -m budget_app budget set --month 2026-12 --amount 500000

# 설정된 예산 목록 보기
python -m budget_app budget list
```

### 6. 카테고리 관리 (`category`)
사용 중인 거래 내역이 있는 카테고리는 데이터 보호를 위해 삭제가 차단됩니다.
```bash
python -m budget_app category list
python -m budget_app category add --name cafe
python -m budget_app category remove --name cafe
```

### 7. 거래 수정 (`update` - 옵션 기반 방식 고정)
수정할 거래의 `--id`와 변경하고 싶은 항목만 옵션으로 입력합니다.
```bash
python -m budget_app update --id TX-000001 --amount 18000 --memo "저녁 식사"
```

### 8. 거래 삭제 (`delete`)
```bash
python -m budget_app delete --id TX-000001
```

### 9. CSV 내보내기 / 가져오기 (`export` / `import`)
`export`는 `--month` 또는 `--from` & `--to` 조건 중 하나가 필수입니다.
```bash
# 특정 월 내역을 CSV로 저장
python -m budget_app export --out export.csv --month 2026-12

# 특정 기간 내역을 CSV로 저장
python -m budget_app export --out export.csv --from 2026-12-01 --to 2026-12-31

# CSV 파일에서 거래 일괄 가져오기
python -m budget_app import --from import.csv
```

---

## 📊 Import / Export CSV 스키마

- **인코딩:** UTF-8 (첫 줄 헤더 필수 포함)

| column | required | 설명 | 예시 |
| --- | --- | --- | --- |
| `date` | Y | 거래 날짜 (`YYYY-MM-DD`) | `2026-12-20` |
| `type` | Y | 거래 타입 (`income` 또는 `expense`) | `expense` |
| `category` | Y | 등록된 카테고리명 | `food` |
| `amount` | Y | 양수 정수 금액 | `15000` |
| `memo` | N | 메모 (문자열) | `점심 식사` |
| `tags` | N | 쉼표(`,`)로 구분된 태그 목록 | `meal,card` |

---

## 🧩 프로젝트 구조 (모듈 분리)

역할에 따라 5개의 파일로 나누어 유지보수하기 쉽게 설계했습니다.

- `budget_app/models.py`: 거래 내역(`Transaction`) 데이터 구조 정의 (`dataclass`)
- `budget_app/decorators.py`: 예외 처리 및 실행 시간 측정 공통 데코레이터 (`@handle_errors_and_log`)
- `budget_app/storage.py`: 3개 JSONL 파일 입출력, `yield` 제너레이터 스트리밍, 원자적 저장
- `budget_app/service.py`: 입력 검증, CRUD, 검색, 월별 요약, 예산·카테고리·CSV 비즈니스 로직
- `budget_app/cli.py`: `argparse` 기반 터미널 명령어 및 출력 처리