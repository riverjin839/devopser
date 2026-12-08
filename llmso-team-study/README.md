## LLM 서빙·최적화 팀 스터디

CloudNet@ "Hands-On LLM Serving and Optimization" 강의로 하는 팀 내부 스터디. 약 6회, 회당 90분.

| 회차 | 주제 | 자료 |
| --- | --- | --- |
| 1회 | LLM은 어떻게 토큰을 뽑나 — 추론 원리와 vLLM 첫걸음 | [MD](session01/README.md) · [HTML](session01/index.html) |

## 폴더 구성

```
llmso-team-study/
├── diagrams/              Archify 동적 다이어그램 원본 HTML + 정의 파일(specs_session1.py)
└── session01/
    ├── README.md          1회차 본문 (GitHub 에서 바로 렌더링)
    ├── index.html         노션 페이지와 같은 모양의 단일 HTML (왼쪽 목차, 콜아웃, 토글, 정답 가리기)
    └── images/            다이어그램 PNG 스냅샷
```

## MD 에 그림 붙이는 방식

- 다이어그램은 PNG 스냅샷을 `images/` 에 두고 상대 경로로 붙임 → GitHub, VS Code, Obsidian 에서 그대로 보임
- Archify 원본은 동적 HTML 이라 MD 안에 직접 넣을 수 없음 → PNG 를 누르면 `../diagrams/*.html` 로 가게 링크로 감쌈
- 책(강의 PDF) 그림은 저작권 때문에 공개 레포에 올리지 않음 → 그 자리에 "책 그림 — 제목 (Fig 번호)" 표시만 둠
- velog 처럼 상대 경로를 못 읽는 곳에 올릴 때는 이미지 경로를 커밋 SHA 고정 raw 주소로 바꿈

```bash
SHA=$(git rev-parse HEAD)
sed "s#](images/#](https://raw.githubusercontent.com/riverjin839/devopser/$SHA/llmso-team-study/session01/images/#g" \
  session01/README.md > session01-velog.md
```

## HTML 보기

- 클론해서 `session01/index.html` 을 브라우저로 열면 됨
- GitHub 웹은 HTML 을 소스로만 보여줌 → 웹에서 바로 보려면 GitHub Pages 를 켜거나 raw.githack.com 같은 HTML 프리뷰 주소를 씀
