# 근로의욕 발생기

오늘 번 돈이 동전으로 쌓이는 바탕화면 인형뽑기예요. 연봉을 적어 두면 5초마다 동전이 하나씩 떨어지고, 퇴근할 때가 되면 통이 가득 차요. 기다리는 동안 인형 144종을 뽑아 진열장을 채울 수 있어요. 소리는 나지 않아요.

![보라색 기계, 크리스마스 테마, 사이버펑크 테마](docs/machines.png)

## 다운로드와 실행

[최신 릴리스](https://github.com/genie4youu/motivation-arcade/releases/latest)에서 컴퓨터에 맞는 ZIP을 내려받아요. Python은 따로 설치하지 않아도 돼요.

| 컴퓨터 | 파일 |
| --- | --- |
| Windows 10/11 (64비트) | `motivation-arcade-windows-x64.zip` |
| Mac, Apple Silicon(M 시리즈) | `motivation-arcade-macos-arm64.zip` |
| Mac, Intel | `motivation-arcade-macos-x86_64.zip` |

**Windows**

1. ZIP을 **모두 압축 풀기**로 풀고, 폴더 안의 **MotivationArcade.exe**를 더블클릭해요. 옆에 있는 `_internal` 폴더도 함께 둬야 해요.
2. 「Windows의 PC 보호」 창이 나오면 **추가 정보 → 실행**을 눌러요. 서명하지 않은 앱이라서 나와요.

**Mac**

1. ZIP을 풀고 **MotivationArcade.app**을 더블클릭해요.
2. 열 수 없다는 창이 나오면 닫은 뒤 **시스템 설정 → 개인정보 보호 및 보안**에서 **그래도 열기**를 눌러요. Apple 공증을 받지 않은 앱이라서 나와요. ([Apple 안내](https://support.apple.com/ko-kr/102445))

처음 켤 때 연봉과 출근 시각을 물어봐요. 끌 때는 기계를 우클릭해서 **종료**를 눌러요. Mac에서는 Control-클릭도 돼요.

## 노는 법

출구 옆의 **동전 투입구**를 누르면 뽑기가 시작돼요. 몇 번을 뽑아도 무료예요.

| 조작 | 하는 일 |
| --- | --- |
| ← → 또는 손잡이 | 집게를 옮겨요 |
| 스페이스 또는 노란 버튼 | 집어요. 가운데 구멍까지 옮겨 오면 성공이에요 |
| 하늘색 버튼 | 기계를 흔들어 인형과 공을 섞어요 |
| 빨간 버튼 | 빈자리를 다시 채워요 |
| Esc | 뽑기를 끝내요 |
| 간판 누르기 | 동전이 하나 떨어져요. 번 돈에는 더하지 않아요 |
| 끌기 | 기계를 좌우로 옮겨요 |

우클릭 메뉴에서는 이런 걸 할 수 있어요.

- **인형 진열장:** 지금까지 뽑은 인형을 봐요. 한 쪽에 12종씩, 흔함 7 · 귀함 4 · 전설 1종이에요.
- **기계 색, 테마 고르기:** 단색 4가지와 크리스마스 · 설날 · 사이버펑크 같은 테마 12가지가 있어요.
- **크기 바꾸기:** 기계 둘레에 점선 테두리가 뜨면 오른쪽 위의 **노란 모서리**를 끌어요. 60%부터 170%까지 10%씩 고를 수 있고, 가로세로 비율과 바닥 자리는 그대로예요. 모서리를 두 번 누르면 100%로 돌아가고, Esc를 누르거나 다른 곳을 누르면 끝나요.
- **금액 가리기:** 돈 대신 %만 보여 줘요.
- **얌전 모드:** 떨어지는 장면과 반짝임을 멈춰요.

![웃픈 하루와 직장인 생존템 진열장](docs/shelf.png)

## 돈 계산

- 하루치는 연봉을 그해 평일 수로 나눈 값이에요. 세금과 공휴일은 계산하지 않아요.
- 출근 시각부터 휴게 시간을 포함해 9시간 동안 차요. 야근은 0원이고 주말은 쉬어요.

## 저장하는 것

연봉 · 출근 시각 · 뽑은 인형은 **이 컴퓨터에만** 저장하고 인터넷으로 보내지 않아요. 암호화하지는 않아요. 지우려면 아래 폴더를 삭제해요.

- Windows: `%LOCALAPPDATA%\MotivationArcade`
- Mac: `~/Library/Application Support/MotivationArcade`

오류 기록은 Windows는 같은 폴더의 `error.log`, Mac은 `~/Library/Logs/MotivationArcade/error.log`에 남아요.

## 소스로 실행하고 빌드하기

tkinter가 들어 있는 Python 3.14가 필요해요. Mac은 [python.org의 Python](https://www.python.org/downloads/macos/)을 쓰면 돼요.

```
python -m pip install -r requirements.txt
python arcade.pyw
python build.py
```

`--demo`를 붙이면 예시 연봉 4,000만원으로 켜지고 아무것도 저장하지 않아요. `build.py`는 실행한 컴퓨터용 ZIP을 `dist/`에 만들어요.

| 파일 | 내용 |
| --- | --- |
| `arcade.pyw` | 화면과 조작 |
| `arcade_core.py` | 돈 · 동전 · 뽑기 확률 계산, 화면에 나오는 말 |
| `toybox.py` | 인형과 공이 밀리고 쌓이는 계산 |
| `pixel_ui.py` | 글씨와 도트 창(메뉴 · 진열장 · 입력창) |
| `desktop*.py` | Windows와 Mac이 다른 부분 |
| `art/pixel/`, `frames/` | 원본 그림, `tools/make_frames.py`로 잘라 만든 그림(numpy 필요). 기계 · 동전 · 인형 그림은 크기마다 `frames/size/<%>/`에 한 벌씩 있어요 |
| `tools/` | 계산 시험과 화면 확인 |

## 크레딧

글씨체는 [개구(Gaegu)](https://fonts.google.com/specimen/Gaegu)이고 라이선스는 [fonts/OFL.txt](fonts/OFL.txt)에 있어요.
