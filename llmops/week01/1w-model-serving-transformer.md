# 1주차 · 모델 서빙 개요와 Transformer 기초

> **교재** Hands-On LLM Serving and Optimization — CH1, CH2
> **진행** 내부 스터디 60분 · 실습 환경: Google Colab (무료 GPU)
> **오늘의 질문** 왜 LLM 서빙에서 최적화는 "선택"이 아니라 "필수"인가?

---

## 목차

| 구분 | 내용 | 시간 | 원본 영상 |
|---|---|---|---|
| 0 | 오프닝 | 5분 | 1w-1 |
| **1** | **모델 서빙 개요 (CH1)** | 12분 | 1w-1 |
| 2 | LLM 기초와 Transformer 해부 | 18분 | 1w-2, 1w-3 |
| 3 | LLM 추론 동작 원리 (CH2) | 18분 | 1w-4 |
| 4 | 정리 · 과제 · Q&A | 7분 | 1w-4 |

<details>
<summary>세부 목차 펼치기</summary>

- **1. 모델 서빙 개요**
  - 1.1 모델의 구성 — 아키텍처 · 가중치 · 실행 코드 ✅
  - 1.2 모델 생명주기 — 학습 → 최적화 → 서빙
  - 1.3 서빙이란 — 로딩 → 요청 → 추론 → 응답
  - 1.4 왜 최적화인가 — GPU 비용, Throughput, Latency
  - 1.5 vLLM 맛보기 — 아키텍처, HF·TGI 대비 처리량
  - 1.6 서빙 방식 4가지 — On-Device / Single / Multi-model / Platform
  - 1.7 운영 키워드 — 라우팅, Tensor Parallel, Bin Packing, KServe·Ray Serve
- **2. LLM 기초와 Transformer 해부**
  - 2.1 AI ⊃ ML ⊃ DL ⊃ GenAI, 가중치 = 학습된 지식
  - 2.2 CPU vs GPU
  - 2.3 Attention Is All You Need — 인코더/디코더, 텐서, 임베딩
  - 2.4 GPT-2 Small 스펙 읽기
  - 2.5 Transformer Explainer 데모
  - 2.6 dtype과 메모리 계산
- **3. LLM 추론 동작 원리**
  - 3.1 Decoder-only 추론 흐름
  - 3.2 Attention · Multi-Head Attention (GQA·MQA)
  - 3.3 ~ 3.4 Colab 실습 — Qwen2.5-0.5B config, 토큰 단위 생성
  - 3.5 KV Cache
  - 3.6 Prefill vs Decode
  - 3.7 vLLM 실행 · Streaming
  - 3.8 Batching — Static / Dynamic / Continuous
- **4. 정리 · 과제**

</details>

---

## 1. 모델 서빙 개요

### 1.1 모델의 구성 — 아키텍처 · 가중치 · 실행 코드

> **결론 먼저**
> 모델 = **설계도(아키텍처)** + **숫자(모델 데이터)** + **실행기(실행 코드)**.
> 가중치 파일 하나만으로는 모델이 돌지 않는다. 셋이 모두 있어야 서빙할 수 있다.

#### ① 한 장 요약

```mermaid
flowchart LR
    subgraph M["🧠 모델 (실행 가능한 소프트웨어)"]
        direction TB
        A["📐 모델 아키텍처<br/><b>무엇을 계산하나</b><br/>레이어 · 연결 · 연산 순서"]
        D["🔢 모델 데이터<br/><b>무엇으로 계산하나</b><br/>Weight · Bias · Config"]
        E["⚙️ 모델 실행 코드<br/><b>어떻게 돌리나</b><br/>초기화 · 로드 · 추론"]
    end
    IN(["입력<br/>프롬프트 / 이미지"]) --> E
    A --> E
    D --> E
    E --> OUT(["출력<br/>예측 / 생성 토큰"])
```

#### ② 핵심 용어

| 용어 | 한 줄 정의 | 비유 |
|---|---|---|
| **아키텍처** (Architecture) | 입력이 어떤 레이어를 어떤 순서로 지나 출력이 되는지 정한 구조 | 건물 설계도 |
| **가중치** (Weight) | 학습으로 얻은 숫자. 모델이 "아는 것"의 실체 | 벽돌 하나하나 |
| **편향** (Bias) | 각 레이어 출력에 더해지는 보정값 | 기준선 조정 |
| **Config** | 레이어 수, hidden size, 헤드 수 같은 구조 설정값 | 설계도의 치수표 |
| **state_dict** | PyTorch에서 레이어 이름 → 가중치 텐서를 담은 딕셔너리 | 부품 목록 |
| **Checkpoint** | 특정 시점에 저장한 가중치 스냅샷 | 세이브 파일 |
| **실행 코드** | 구조 생성 → 가중치 로드 → 추론 모드 → 예측을 수행하는 코드 | 시공 · 가동 |

#### ③ 세 요소를 LLM에 대입하면

```mermaid
flowchart TB
    subgraph ARCH["📐 아키텍처 — LLM의 계산 경로"]
        direction LR
        T1[Embedding] --> T2["Transformer Block × N"]
        T2 --> T3[Attention] --> T4[FFN] --> T5[Output Head]
    end
    subgraph DATA["🔢 모델 데이터"]
        direction LR
        W[Weight] ~~~ B[Bias] ~~~ C[Config] ~~~ EM[임베딩 · 입출력 텐서 정의]
    end
    DATA -. "각 레이어에 값을 채움" .-> ARCH
```

> 📌 **포인트** 2·3장에서 배울 최적화(KV Cache, Attention 최적화 등)는 전부 이 아키텍처의 **Attention · FFN 부분**을 손보는 기법이다. 아키텍처를 알아야 최적화 옵션이 이해된다.

#### ④ 실행 코드의 동작 순서

```mermaid
sequenceDiagram
    autonumber
    participant S as 서빙 코드
    participant M as 모델 객체
    participant F as 가중치 파일
    S->>M: 모델 클래스 생성 (아키텍처)
    F->>M: load_state_dict (가중치 주입)
    S->>M: model.eval() (추론 모드)
    S->>M: 입력 전달
    M-->>S: 예측 결과
```

```python
model = TheModelClass()                                   # ① 구조 생성
model.load_state_dict(torch.load("model_weights.pt",      # ② 가중치 로드
                                 weights_only=True))
model.eval()                                              # ③ 추론 모드
pred = model(inputs)                                      # ④ 추론
```

#### ⑤ 실제 파일로 보면 — Hugging Face 모델 폴더

```mermaid
flowchart LR
    R["📁 모델 저장소"] --> CFG["⚙️ 설정"]
    R --> WGT["🔢 가중치"]
    R --> TOK["🔤 토크나이저"]
    CFG --> c1["config.json<br/>레이어 수 · hidden size · 헤드 수"]
    CFG --> c2["generation_config.json<br/>max_length · temperature · top_p"]
    WGT --> w1["model.safetensors ✅ 권장"]
    WGT --> w2["pytorch_model.bin ⚠️ pickle"]
    WGT --> w3[".pt / .pth"]
    TOK --> k1["tokenizer.json<br/>vocab + merge 규칙"]
    TOK --> k2["tokenizer_config.json<br/>special token"]
    TOK --> k3["vocab.json / vocab.txt"]
```

| 파일 | 역할 | 서빙 시 주의 |
|---|---|---|
| `config.json` | 이 파일만으로 모델 구조 재구성 가능 | 서빙 엔진이 가장 먼저 읽는다 |
| `generation_config.json` | 생성 기본값 | 요청 파라미터로 덮어쓸 수 있다 |
| `model.safetensors` | 가중치 (안전 · 빠른 로딩) | **기본 선택** |
| `pytorch_model.bin` | 가중치 (pickle 기반) | 로딩 시 임의 코드 실행 위험 |
| `tokenizer.*` | 텍스트 ↔ 토큰 ID 변환 | 모델과 버전이 반드시 일치해야 한다 |

#### ⑥ 왜 아키텍처와 가중치를 따로 저장할까?

```mermaid
flowchart LR
    SEP["아키텍처 ↔ 가중치<br/>분리 저장"] --> V["🔁 버전 교체<br/>구조 그대로, 가중치만 교체"]
    SEP --> P["🧩 부분 로딩<br/>맞는 key만 선택 로드"]
    SEP --> FT["🎯 Fine-tuning<br/>기존 가중치에서 이어 학습"]
    SEP --> L["➕ 레이어 추가<br/>새 구조 + 기존 checkpoint"]
```

> 결론: **운영 유연성**. 하나의 파일로 묶으면 편하지만, 버전 관리와 재사용이 어려워진다.

#### ⑦ 1분 체크

- [ ] 가중치 파일만 받았다. 바로 서빙할 수 있을까? → **불가.** 구조(config)와 실행 코드가 필요하다.
- [ ] `.bin`보다 `.safetensors`를 쓰는 이유는? → **보안**(pickle 코드 실행 차단) + **로딩 속도**
- [ ] 서빙 엔진이 모델 구조를 알아내는 파일은? → **`config.json`**

---

### 1.2 모델 생명주기 — *작성 예정*
### 1.3 서빙이란 — *작성 예정*
### 1.4 왜 최적화인가 — *작성 예정*
### 1.5 vLLM 맛보기 — *작성 예정*
### 1.6 서빙 방식 4가지 — *작성 예정*
### 1.7 운영 키워드 — *작성 예정*

## 2. LLM 기초와 Transformer 해부 — *작성 예정*
## 3. LLM 추론 동작 원리 — *작성 예정*
## 4. 정리 · 과제 — *작성 예정*
