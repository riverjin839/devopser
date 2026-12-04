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
  - 1.1 모델의 구성 — 아키텍처 · 가중치 · 실행 코드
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

### 1.2 모델 생명주기 — 학습 → 최적화 → 서빙

> **결론 먼저**
> 학습은 **정확도**를 겨루고, 서빙은 **지연 · 처리량 · 비용 · 안정성**을 겨룬다.
> 이 스터디는 생명주기 중 **배포 → 서빙 → 최적화** 구간만 다룬다.

```mermaid
flowchart LR
    C["📥 데이터 수집"] --> T["🏋️ 학습"] --> E["📏 평가"] --> D["📦 배포"]
    D --> S["🚀 서빙"] --> O["⚡ 최적화"] --> R["🔁 재학습"] --> T
    style D fill:#fde68a,stroke:#b45309
    style S fill:#fde68a,stroke:#b45309
    style O fill:#fde68a,stroke:#b45309
```

| 구분 | 학습 (Training) | 서빙 (Serving) |
|---|---|---|
| 목표 | 정확도, 학습 효율 | 지연, 처리량, 비용, 안정성, 보안 |
| 실행 | 한 번(가끔 재학습) | 24시간, 요청마다 |
| 비용 성격 | 선투자 | **사용량에 비례해 계속 증가** |
| 이 스터디 | 거의 다루지 않음 | **집중** |

---

### 1.3 서빙이란 — 로딩 → 요청 → 추론 → 응답

> **결론 먼저**
> 서빙 = 학습된 모델을 **API로 노출**해 실시간 요청을 처리하는 일.
> LLM 서빙은 여기에 **토큰 생성 · KV Cache · GPU 메모리**라는 고유 문제가 더해진다.

```mermaid
flowchart LR
    U(["💬 챗봇 사용자"]) -->|"Request"| LB["⚖️ Load Balancer"]
    LB --> EP
    subgraph EP["☁️ 추론 엔드포인트 (예: SageMaker)"]
        direction TB
        IMG["📦 Serving Image"] --> ENG["⚙️ vLLM 엔진"] --> LLM["🧠 LLM 모델"]
    end
    EP -->|"Response (토큰 스트림)"| U
```

| 용어 | 한 줄 정의 |
|---|---|
| **Inference (추론)** | 학습된 가중치로 입력에 대한 출력을 계산하는 것 |
| **Endpoint** | 모델을 호출하는 네트워크 주소 (HTTP / gRPC) |
| **Serving Engine** | 모델 로딩 · 배칭 · 스케줄링 · KV Cache 관리를 맡는 런타임 (vLLM, SGLang, TensorRT-LLM) |

> 📌 LLM 서빙은 일반 모델 서빙 지식만으로 부족하다. **Transformer 구조**를 알아야 병목을 진단할 수 있다 → 2장의 이유.

---

### 1.4 왜 최적화인가 — "선택"이 아니라 "필수"

> **결론 먼저**
> 최적화 없이 LLM을 서빙하면, 사용자가 늘수록 **지연 ↑ · 처리량 정체 · 비용 폭증**.
> 데모에서 잘 돌던 시스템이 실사용에서 **경제적으로 감당 불가**해진다.

```mermaid
flowchart LR
    P["👥 사용자 증가"] --> L["🐢 Latency 증가"]
    P --> TP["📉 Throughput 정체<br/>하드웨어 한계보다 훨씬 아래"]
    P --> CO["💸 비용 선형 이상 증가"]
    L & TP & CO --> X["❌ 운영 불가"]
    OPT["⚡ 서빙 최적화"] -.-> L & TP & CO
```

**최적화가 노리는 6가지 지표**

| 지표 | 방향 |
|---|---|
| Latency | ⬇️ 낮게 |
| Throughput | ⬆️ 높게 |
| GPU 활용률 | ⬆️ 높게 |
| Cost per request | ⬇️ 낮게 |
| Tail latency (p95/p99) | 📏 안정적으로 |
| 메모리 사용 | 🧮 효율적으로 |

> 📌 **숫자로 보는 효과** — 책 저자들은 DeepSeek R1을 vLLM으로 서빙하면서 **설정 2개만 변경**(FP8 MLA 커널 + 배치 크기 증가)해 **38 → 600 TPS (약 15배)** 를 얻었다. 추가 GPU 투자 없이.

---

### 1.5 vLLM 맛보기

> **결론 먼저**
> vLLM = **고처리량 · 메모리 효율** LLM 서빙 엔진의 사실상 표준.
> 핵심 무기는 **PagedAttention + Continuous Batching** (3장 · 6장에서 상세).

#### 아키텍처 한 장

```mermaid
flowchart TB
    API["🌐 LLM / AsyncLLM<br/>사용자 API"] --> LE["🎼 LLMEngine<br/>오케스트레이션"]
    LE --> EC["⚙️ EngineCore"]
    EC --> SCH["🗓️ Scheduler<br/>어떤 요청을 이번 iteration에?"]
    EC --> KVM["🗄️ KV Cache Manager<br/>블록 할당"]
    EC --> EX["🧩 ModelExecutor<br/>워커 · 분산 실행"]
    EX --> W1["🎮 GPUWorker / ModelRunner"]
    EX --> W2["🎮 GPUWorker / ModelRunner"]
```

#### 실행 방법 2가지

| 방식 | 명령 | 언제 |
|---|---|---|
| Python API | `LLM(model=...).generate(prompts)` | 배치 · 오프라인 처리 |
| OpenAI 호환 서버 | `vllm serve <model>` → `/v1/chat/completions` | **온라인 서비스 (대부분)** |

#### 성능을 좌우하는 옵션 — 설정값 하나하나가 최적화 포인트

| 옵션 | 의미 |
|---|---|
| `--dtype bf16` | 연산 정밀도 |
| `--gpu-memory-utilization 0.9` | GPU 메모리의 90%를 엔진이 선점 (가중치 + KV Cache) |
| `--max-num-seqs 16` | 동시에 처리할 최대 시퀀스 수 (배치 크기) |
| `--max-num-batched-tokens 16384` | 한 iteration에 처리할 최대 토큰 수 |
| `--tensor-parallel-size 2` | 모델을 GPU 2장에 분할 |

#### 다른 엔진과 비교 (vLLM 팀 실험, 2023)

```mermaid
xychart-beta
    title "처리량 상대 비교 (HF Transformers = 1)"
    x-axis ["HF Transformers", "HF TGI", "vLLM"]
    y-axis "상대 처리량 (배)" 0 --> 25
    bar [1, 7, 24]
```

> vLLM은 HF Transformers 대비 **최대 24배**, TGI 대비 **최대 3.5배** 높은 처리량을 보고했다 (Llama-7B·13B, A10G·A100 기준). 위 그래프의 TGI 값은 두 비율에서 역산한 근사치.

---

### 1.6 서빙 방식 4가지

> **결론 먼저**
> **만능 서빙 방식은 없다.** 지연 · 비용 · 확장성 · 복잡도 중 무엇을 우선하느냐로 고른다.

```mermaid
flowchart LR
    A["📱 On-Device<br/>단말에서 직접 실행"] --> B["📦 Single-model<br/>컨테이너 1 = 모델 1"]
    B --> C["🗃️ Multi-model<br/>컨테이너 1 = 모델 N"]
    C --> D["🏗️ Serving Platform<br/>게이트웨이 + 워크플로 + 리소스 그룹"]
    A -.- N1["초저지연 · 오프라인 · 프라이버시"]
    B -.- N2["최고 성능 · 독립 확장"]
    C -.- N3["모델 많고 트래픽 적을 때 비용 절감"]
    D -.- N4["대규모 조직 · 복합 AI 서비스"]
```

| 방식 | 장점 | 약점 | 대표 도구 |
|---|---|---|---|
| **On-Device** | 지연 ≈ 0, 데이터가 기기 밖으로 안 나감 | 연산·전력 제약, 업데이트 어려움 | LiteRT, ONNX Runtime, Core ML |
| **Single-model** | 자원 경쟁 없음, 장애 격리, 디버깅 쉬움 | 모델 1,000개 = 서비스 1,000개 | vLLM, TorchServe, TensorRT-LLM |
| **Multi-model** | GPU 공유, 필요 시 로드 / LRU 언로드 | **콜드 스타트**, 모델별 스케일링 어려움 | Triton Inference Server |
| **Platform** | 여러 모델을 그래프로 조합, 팀별 쿼터 | 구축 · 운영 복잡도 | KServe, Ray Serve, MLflow |

**Single-model 컨테이너 내부** — API Server → Model Management → Inference Backend

**Multi-model 동작 흐름**

```mermaid
flowchart TB
    R["요청: 모델 A"] --> Q{"A가 이미<br/>로드됨?"}
    Q -->|"Yes"| RUN["바로 추론"]
    Q -->|"No"| DL["저장소에서 다운로드 → 로드"] --> RUN
    DL --> M{"메모리 > 80%?"}
    M -->|"Yes"| EV["LRU: 가장 안 쓰인 모델 언로드"]
```

> 📌 실무에서는 Single과 Multi를 **섞어서** 쓴다 → 그걸 하나로 묶은 것이 **Serving Platform**.

---

### 1.7 운영 키워드

> **결론 먼저**
> 서빙 인프라의 3대 숙제 = **어디로 보낼까(라우팅) · 얼마나 늘릴까(스케일링) · 어디에 놓을까(배치)**.

#### ① 라우팅 — 라운드로빈은 LLM에 안 맞는다

요청마다 처리 시간이 크게 다르다 (100 토큰 vs 5,000 토큰).

| 전략 | 기준 |
|---|---|
| Weighted Round Robin | 성능 좋은 서버에 더 많이 |
| **Least Connections** | 활성 연결이 가장 적은 서버 |
| Least Response Time | 응답이 가장 빠른 서버 |
| Dynamic | GPU · 메모리 · 큐 길이 실시간 지표 |
| **Cache-aware** | **같은 프롬프트 앞부분(KV Cache)을 가진 서버로** |

#### ② 스케일링 — Scale Out vs Scale Up

```mermaid
flowchart LR
    subgraph OUT["↔️ Scale Out (수평)"]
        o1["Pod"] ~~~ o2["Pod"] ~~~ o3["Pod +"]
    end
    subgraph UP["↕️ Scale Up (수직)"]
        u1["더 큰 GPU<br/>또는 Tensor Parallel"]
    end
    T["트래픽 증가"] --> OUT
    BIG["모델이 GPU 1장보다 큼"] --> UP
```

> ⚠️ **분산 원칙**: 여러 머신(inter-node)보다 **한 머신의 여러 GPU(intra-node)** 가 낫다.
> NVLink **900 GB/s** vs InfiniBand/RoCEv2 400 Gbps(**≈ 50 GB/s**) → 약 **18배** 차이.

#### ③ 배치 — K8s Bin Packing

```mermaid
flowchart LR
    subgraph DEF["기본 스케줄러: 골고루 분산"]
        n1["Node1: 🟩⬜⬜⬜"] ~~~ n2["Node2: 🟩⬜⬜⬜"] ~~~ n3["Node3: 🟩⬜⬜⬜"]
    end
    subgraph BP["Bin Packing: 빈틈없이 채움"]
        b1["Node1: 🟩🟩🟩⬜"] ~~~ b2["Node2: ⬜⬜⬜⬜ (4 GPU 통째로 남음)"]
    end
```

> GPU 4장이 필요한 대형 Pod가 오면, 기본 스케줄러 쪽엔 자리가 없다 → **GPU 파편화**.

#### ④ 플랫폼 · 게이트웨이

| 이름 | 한 줄 |
|---|---|
| **KServe** | K8s 네이티브 서빙, scale-to-zero, 멀티 프레임워크 |
| **Ray Serve** | 여러 모델을 그래프로 엮는 다단계 추론에 강함 |
| **AI Gateway** (Envoy AI Gateway, LiteLLM) | 모델별 replica · route map 관리, 키 · 쿼터 · 관측 |

---

## 2. LLM 기초와 Transformer 해부

### 2.1 AI의 계보와 가중치

> **결론 먼저**
> 학습 = **오차가 줄어드는 방향으로 가중치(숫자)를 조금씩 고치는 것**.
> LLM은 이 아이디어를 수십억 개 가중치로 확장한 것이다.

```mermaid
flowchart LR
    AI["AI"] --> ML["ML<br/>데이터로 규칙 학습"] --> DL["DL<br/>층을 깊게"] --> GEN["GenAI"] --> LLM["LLM"]
```

**가장 작은 신경망 — 키·몸무게로 어른/아이 판별**

```mermaid
flowchart LR
    H["키 × w1"] --> SUM(("Σ"))
    W["몸무게 × w2"] --> SUM
    SUM --> TH{"> 역치?"}
    TH -->|"Yes"| A["어른"]
    TH -->|"No"| C["아이"]
    TH -. "틀리면 w1, w2 수정 (역전파)" .-> H
```

| 용어 | 한 줄 정의 | 학습 중 바뀌나? |
|---|---|---|
| **Token** | 입력 문장의 조각 | ❌ |
| **Weight** | 입력의 영향력을 조절하는 숫자 | ✅ |
| **Parameter** | 모델이 학습하는 숫자 전체 (Weight + Bias …) | ✅ |
| **Gradient** | 파라미터를 어느 방향 · 얼마나 고칠지 알려주는 값 | 매 step 새로 계산 |
| **Backpropagation** | 출력 오차를 뒤에서 앞으로 전파하며 가중치를 고치는 과정 | — |

---

### 2.2 CPU vs GPU — LLM이 GPU를 쓰는 이유

> **결론 먼저**
> LLM 연산의 대부분은 **서로 독립적인 행렬 곱** → 코어 수천 개가 **동시에** 처리할 수 있다.

```mermaid
flowchart LR
    subgraph CPU["🧠 CPU — 소수의 똑똑한 코어"]
        c1["Core"] ~~~ c2["Core"] ~~~ c3["Core"] ~~~ c4["Core"]
    end
    subgraph GPU["🎮 GPU — 수천 개의 단순한 코어"]
        direction TB
        sm1["SM: Warp Scheduler + CUDA/Tensor Core × N"]
        sm2["SM: Warp Scheduler + CUDA/Tensor Core × N"]
        sm3["… SM × 수십~수백 개"]
        vram[("VRAM / HBM")]
    end
```

| 용어 | 한 줄 정의 |
|---|---|
| **SM** (Streaming Multiprocessor) | GPU의 계산 블록. 코어 · 레지스터 · 공유 메모리를 묶은 단위 |
| **Warp** | 같은 명령을 동시에 실행하는 스레드 묶음 (NVIDIA는 32개) |
| **Tensor Core** | 행렬 곱 전용 유닛. 저정밀도(FP16/FP8)에서 특히 빠름 |
| **HBM** | GPU 전용 고대역폭 메모리. 가중치와 KV Cache가 여기 산다 |

---

### 2.3 Attention Is All You Need (2017)

> **결론 먼저**
> Transformer = **Self-Attention으로 문맥을 섞고, FFN으로 다듬는 블록을 N번 쌓은 구조**.
> GPT 계열은 그중 **디코더만** 쓴다.

```mermaid
flowchart LR
    subgraph ORIG["원조 Transformer (번역용)"]
        direction TB
        ENC["인코더<br/>입력 문맥 이해"] --> DEC["디코더<br/>출력 생성"]
    end
    ORIG --> BERT["BERT = 인코더만<br/>양방향 이해 · 분류"]
    ORIG --> GPT["GPT = 디코더만<br/>다음 토큰 예측 · 생성"]
    style GPT fill:#fde68a,stroke:#b45309
```

| 용어 | 한 줄 정의 |
|---|---|
| **Tensor** | 벡터 · 행렬을 더 높은 차원으로 일반화한 데이터 상자 (스칼라 0D → 벡터 1D → 행렬 2D → 3D …) |
| **Embedding** | 토큰을 의미가 담긴 실수 벡터로 바꾼 것 |
| **Self-Attention** | 문장 안 토큰끼리 서로를 참조해 문맥을 반영하는 연산 |
| **Pretraining** | 대량 텍스트로 다음 토큰 예측만 학습 → Base 모델 |
| **Fine-tuning / Instruct** | Base 모델에 지시-응답 데이터로 추가 학습 → Instruct 모델 |

---

### 2.4 GPT-2 Small 스펙 읽기

> **결론 먼저**
> config 숫자 몇 개만 보면 **모델 크기 · 메모리 · 속도**를 가늠할 수 있다.

| 항목 | GPT-2 Small | 의미 |
|---|---|---|
| 파라미터 | **124M** | 모델 크기 |
| Transformer Block | **12** | 깊이 (층 수) |
| Embedding 차원 | **768** | 토큰 하나를 표현하는 숫자 개수 |
| Attention Head | **12** / Block | 서로 다른 관점의 문맥 분석기 |
| FFN 차원 | **3,072** | 768 → 3,072 → 768 로 넓혔다 좁힘 |
| Context 길이 | **1,024** | 한 번에 볼 수 있는 최대 토큰 |
| Vocab | **50,257** | 어휘 사전 크기 = 출력 Logit 개수 |

```mermaid
flowchart LR
    S["GPT-2 Small<br/>124M · 12층"] --> M["Medium<br/>355M · 24층"] --> L["Large<br/>774M · 36층"] --> XL["XL<br/>1.5B · 48층"] --> G3["GPT-3<br/>175B · 96층 · 96헤드"]
```

> 📌 GPT-3는 파라미터의 **약 2/3가 MLP(FFN)** 에 있다. MLP가 "사실 정보 저장소" 역할을 한다는 해석이 여기서 나온다.

---

### 2.5 Transformer Explainer — 한 토큰이 나오기까지

> **결론 먼저**
> 문장 → 토큰 → 768차원 벡터 → **12개 블록 통과 (shape 유지)** → 50,257개 점수 → 다음 토큰 1개.

```mermaid
flowchart LR
    T["'The weather is'"] --> TK["① 토큰화<br/>토큰 ID"]
    TK --> EM["② 임베딩<br/>[배치, 토큰, 768]<br/>+ 위치 인코딩"]
    EM --> BL["③ Transformer Block × 12<br/>[배치, 토큰, 768] 유지"]
    BL --> LG["④ Logit<br/>50,257개 점수"]
    LG --> SM["⑤ Softmax + 샘플링<br/>Temperature · Top-k · Top-p"]
    SM --> NX["'getting'"]
```

#### 블록 하나의 내부

```mermaid
flowchart TB
    IN["입력 x"] --> LN1["LayerNorm"] --> ATT["Masked Multi-Head<br/>Self-Attention<br/>(토큰끼리 대화)"]
    ATT --> ADD1(("+"))
    IN -- "Residual" --> ADD1
    ADD1 --> LN2["LayerNorm"] --> MLP["MLP / FFN<br/>768 → 3072 → 768, GELU<br/>(토큰 혼자 정리)"]
    MLP --> ADD2(("+"))
    ADD1 -- "Residual" --> ADD2
    ADD2 --> OUT["다음 블록으로"]
```

#### Self-Attention 계산 4단계

```mermaid
flowchart LR
    E["토큰 임베딩"] --> QKV["Q · K · V로 투영<br/>(서로 다른 가중치)"]
    QKV --> DOT["Q · Kᵀ 내적<br/>얼마나 관련 있나"]
    DOT --> SC["÷ √dₖ 스케일링"]
    SC --> MK["Mask<br/>미래 토큰 = -∞"]
    MK --> SF["Softmax<br/>합이 1인 가중치"]
    SF --> WV["× V<br/>가중합"]
```

| 용어 | 한 줄 정의 |
|---|---|
| **Q / K / V** | Query = 내가 찾는 것, Key = 내가 가진 꼬리표, Value = 실제로 건넬 내용 |
| **Masked** | 각 토큰은 **자기와 이전 토큰만** 본다 (토큰 3 → 1~3 참고). 추론 때도 유지 |
| **Multi-Head** | 12개 헤드가 서로 다른 패턴(문법 · 지시어 · 위치 …)을 병렬로 본다 → 출력 12개를 이어 붙여 768차원 |
| **Residual** | 블록 출력에 원래 입력을 더해 정보 손실 · 기울기 소실 방지 |
| **LayerNorm** | 벡터 값들의 평균 · 분산을 맞춰 계산을 안정화 |
| **Temperature** | < 1이면 보수적 선택, > 1이면 다양한 선택 |
| **Top-k / Top-p** | 상위 k개만 / 누적 확률 p까지만 후보로 남김 |
| **Weight Tying** | GPT-2는 입력 임베딩과 출력층 가중치를 공유해 파라미터를 절약 |

> 🛠️ **데모**: [Transformer Explainer](https://poloclub.github.io/transformer-explainer/)에서 `The weather` 입력 → Temperature · Top-k를 바꿔가며 다음 토큰이 어떻게 달라지는지 확인.

---

### 2.6 dtype과 메모리 계산

> **결론 먼저**
> **모델 메모리 ≈ 파라미터 수 × 파라미터당 바이트.** 정밀도를 반으로 줄이면 메모리도, 전송량도 반.

| dtype | 비트 | 바이트 | 70B 모델 크기 |
|---|---|---|---|
| FP32 | 32 | 4 | **280 GB** |
| FP16 / BF16 | 16 | 2 | **140 GB** |
| INT8 / FP8 | 8 | 1 | **70 GB** |
| INT4 | 4 | 0.5 | **35 GB** |

```mermaid
flowchart LR
    F32["FP32<br/>1 + 8 + 23"] --> F16["FP16<br/>1 + 5 + 10<br/>정밀 · 범위 좁음"]
    F32 --> B16["BF16<br/>1 + 8 + 7<br/>FP32와 범위 같음"]
    B16 -.- NOTE["학습 기본 포맷<br/>(언더플로우에 강함)"]
```

**LLM 서빙에서 낮은 정밀도가 주는 3가지 이득**
1. **모델 크기 ½** → GPU에 올라가느냐 마느냐가 갈린다
2. **KV Cache ½** → memory-bound인 Decode가 빨라진다
3. **Tensor Core 가속** → FP16/FP8 행렬 곱이 FP32보다 훨씬 빠르다

| 공개 방식 | 의미 |
|---|---|
| **Open Weight** | 가중치 파일(`.safetensors`, `.gguf` …)을 받아 직접 실행 가능 |
| **Closed** | API로만 사용. 모델은 제공사 서버에서만 실행 |

---

## 3. LLM 추론 동작 원리 (CH2)

### 3.1 Decoder-only 추론 흐름

> **결론 먼저**
> LLM은 **한 번에 한 토큰**만 만든다. 만든 토큰을 입력 뒤에 붙여 다시 모델에 넣는 **자기회귀(autoregressive)** 반복.

```mermaid
flowchart LR
    P["프롬프트: 미국의 수도는?"] --> TOK["① Tokenizer<br/>+ Embedding"]
    TOK --> DEC["② Decoder Block × N<br/>(Attention + FFN)"]
    DEC --> HEAD["③ LM Head<br/>마지막 토큰 hidden → vocab 확률"]
    HEAD --> O["Washington"]
    O -. "입력 뒤에 붙여서 다시" .-> TOK
```

| 단계 | 생성 토큰 | 다음 입력 |
|---|---|---|
| 1 | Washington | 프롬프트 + Washington |
| 2 | D.C. | 프롬프트 + Washington D.C. |
| 3 | is | … + is |
| 4 | the | … + the |

> 📌 RNN과 달리 Transformer는 **여러 입력 토큰을 병렬로** 처리할 수 있다 → GPU에 적합, 대형화 쉬움.

---

### 3.2 Attention과 GQA

> **결론 먼저**
> 서빙 엔지니어에게 중요한 사실 하나: **Attention 비용(메모리 · 지연)은 시퀀스 길이에 따라 커진다.**
> 그래서 KV를 줄이는 **GQA / MQA** 가 대세가 됐다.

```mermaid
flowchart TB
    subgraph MHA["MHA: Q 헤드마다 K·V 따로"]
        q1["Q1"] --> kv1["KV1"]
        q2["Q2"] --> kv2["KV2"]
        q3["Q3"] --> kv3["KV3"]
        q4["Q4"] --> kv4["KV4"]
    end
    subgraph GQA["GQA: 그룹이 K·V 공유"]
        g1["Q1"] --> gk1["KV-a"]
        g2["Q2"] --> gk1
        g3["Q3"] --> gk2["KV-b"]
        g4["Q4"] --> gk2
    end
    subgraph MQA["MQA: 모두가 K·V 1개 공유"]
        m1["Q1"] --> mk["KV"]
        m2["Q2"] --> mk
        m3["Q3"] --> mk
        m4["Q4"] --> mk
    end
```

> KV Cache 크기는 **KV 헤드 수에 비례**한다. MHA → GQA → MQA 순으로 줄어든다.

---

### 3.3 Colab 실습 ① — Qwen2.5-0.5B config 읽기

| config 키 | 값 | 해석 |
|---|---|---|
| `hidden_size` | 896 | 토큰 벡터 차원 |
| `num_hidden_layers` | 24 | 디코더 블록 24개 |
| `num_attention_heads` | 14 | Q 헤드 14개 |
| `num_key_value_heads` | **2** | **GQA** — K·V 헤드는 2개뿐 (Q 7개가 KV 1쌍 공유) |
| `head_dim` | 64 | 896 ÷ 14 |
| `intermediate_size` | 4,864 | FFN 은닉 크기 |
| `vocab_size` | 151,936 | 다국어 어휘 |
| `max_position_embeddings` | 32,768 | 최대 시퀀스 |
| `dtype` | bfloat16 | 2바이트 가중치 |
| `use_cache` | True | 생성 시 KV Cache 사용 |
| `tie_word_embeddings` | True | 입력 임베딩 = LM Head 가중치 |
| 총 파라미터 | **약 4.94억** | 임베딩 약 1.36억 + 24개 층 |

**GQA가 shape에 남긴 흔적**

```mermaid
flowchart LR
    X["입력 896"] --> QP["q_proj → 896<br/>(14 헤드 × 64)"]
    X --> KP["k_proj → 128<br/>(2 헤드 × 64)"]
    X --> VP["v_proj → 128<br/>(2 헤드 × 64)"]
    QP & KP & VP --> AT["Attention"] --> OP["o_proj → 896"]
```

> 📌 K·V 출력이 Q의 **1/7** → KV Cache도 MHA 대비 **1/7**.

---

### 3.4 Colab 실습 ② — 토큰을 하나씩 생성해보기

> **결론 먼저**
> KV Cache 없이 생성하면 **토큰이 늘수록 한 토큰 생성 시간이 계속 늘어난다**. 매번 전체 시퀀스를 처음부터 다시 계산하기 때문.

```mermaid
flowchart LR
    S1["step 1: [P] 계산"] --> S2["step 2: [P, t1] 전부 다시"] --> S3["step 3: [P, t1, t2] 전부 다시"] --> S4["… 길어질수록 느려짐"]
```

> 실측: 100토큰 생성에 약 12.9초, 토큰당 평균 약 0.12초. 첫 토큰을 빼면 **생성 시간이 점점 증가**.

---

### 3.5 KV Cache

> **결론 먼저**
> 이미 계산한 토큰의 **Key · Value를 저장해두고 재사용** → 새 토큰은 Q 하나만 계산.
> **메모리를 내주고 연산을 아낀다.**

```mermaid
flowchart TB
    subgraph NO["❌ 캐시 없음"]
        n1["전체 시퀀스 L개 → Q · K · V 전부 계산"] --> n2["L × L 내적"] --> n3["결국 쓰는 건 마지막 토큰 1개"]
    end
    subgraph YES["✅ KV Cache"]
        y1["새 토큰 1개 → Q · K · V 계산"] --> y2["K, V를 캐시 뒤에 이어 붙임"] --> y3["Q 1개 × K L개 = L번 내적"]
    end
```

**왜 가능한가 — 3가지 성질**
1. **Q는 과거에 의존하지 않는다** → 마지막 토큰의 Q만 있으면 된다
2. **출력은 마지막 위치만 쓴다**
3. **K · V는 전체가 필요하지만, 과거 것은 변하지 않는다** → 저장해두면 된다

| | 캐시 없음 | KV Cache |
|---|---|---|
| 100토큰 생성 (책 예제) | **9.12초** | **3.14초** (약 3배 빠름) |
| 토큰당 시간 | 점점 증가 | 첫 토큰 이후 일정 |
| 대가 | — | **GPU 메모리 사용** |

---

### 3.6 Prefill vs Decode

> **결론 먼저**
> LLM 추론은 성격이 정반대인 **두 단계**로 나뉜다.
> **Prefill = compute-bound**, **Decode = memory-bound**. 최적화도 단계별로 달라야 한다.

```mermaid
sequenceDiagram
    participant U as 사용자
    participant G as GPU
    U->>G: 프롬프트 전체
    Note over G: Prefill — 전체 토큰을 한 번에 처리, KV Cache 생성
    G-->>U: 첫 토큰 (TTFT)
    loop Decode — 토큰 1개씩
        Note over G: KV Cache 읽기 + 새 토큰 1개 계산
        G-->>U: 다음 토큰 (ITL)
    end
```

| 구분 | Prefill | Decode |
|---|---|---|
| 처리 단위 | 프롬프트 전체 (병렬) | 토큰 1개씩 (순차) |
| 병목 | **GPU 연산 (FLOPS)** | **HBM 대역폭** |
| 관련 지표 | **TTFT** (첫 토큰까지 시간) | **ITL / TPOT** (토큰 간 시간) |
| 병목이 되는 상황 | 긴 입력 (500쪽 PDF 요약) | 긴 출력 (챗봇 · 스토리 생성) |

> 📌 두 단계를 아예 다른 GPU로 나누는 기법이 **P/D Disaggregation** (llm-d 등) — 7주차 예고.

---

### 3.7 Colab 실습 ③ — vLLM과 Streaming

**같은 프롬프트, 엔진만 교체**

```mermaid
xychart-beta
    title "생성 시간 (초, 낮을수록 좋음)"
    x-axis ["HF pipeline", "vLLM"]
    y-axis "초" 0 --> 20
    bar [19.58, 1.12]
```

**vLLM이 약 17배 빠른 이유**

| # | 요인 | 한 줄 |
|---|---|---|
| 1 | **PagedAttention** | KV Cache를 블록 단위로 관리해 메모리 낭비 제거 |
| 2 | **CUDA Graph** | 실행 그래프를 미리 캡처해 커널 실행 오버헤드 감소 |
| 3 | **최적화 커널** | FlashAttention 등 저수준 커널 직접 사용 |
| 4 | pipeline 오버헤드 없음 | HF pipeline의 전·후처리 레이어 비용 제거 |
| 5 | **Continuous Batching** | 동시 요청이 많을수록 차이가 더 커짐 |

**Streaming** — 토큰이 생성되는 즉시 클라이언트로 전송

```mermaid
flowchart LR
    G["엔진: 토큰 생성"] -->|"The"| C["클라이언트"]
    G -->|"capital"| C
    G -->|"of"| C
    G -->|"… 즉시 하나씩"| C
```

> 전체 생성 시간은 같아도 **체감 지연(TTFT)** 이 크게 줄어든다.

---

### 3.8 Batching — Static · Dynamic · Continuous

> **결론 먼저**
> 여러 요청을 묶으면 GPU가 놀지 않는다 → **처리량 ↑**. 대신 개별 요청은 기다릴 수 있다 → **지연 ↑**.

```mermaid
xychart-beta
    title "프롬프트 4개 처리 시간 (초)"
    x-axis ["순차 처리", "배치 처리"]
    y-axis "초" 0 --> 3
    bar [2.48, 1.38]
```

| 방식 | 언제 실행? | 약점 |
|---|---|---|
| **Static** | 배치가 꽉 찰 때까지 대기 | 먼저 온 요청이 오래 기다림 |
| **Dynamic** | 꽉 차거나 **timeout** 이 지나면 | 배치 안에서 가장 긴 요청이 끝나야 다음 배치 |
| **Continuous** | **끊임없이**, 빈 슬롯에 새 요청 즉시 투입 (토큰 단위) | 스케줄러가 복잡 → 엔진이 해결 (vLLM) |

**오토스케일링과 연결**

| 레벨 | 설정 |
|---|---|
| 오토스케일러 | concurrency target (인스턴스당 목표 동시 요청 수) |
| 레플리카 | batch size (실제 배치 크기) |
| 판단 | 모든 레플리카가 최대 동시성 도달 → **확장**, 절반만 찬 배치로 계속 운영 → **축소** |

---

### 3.9 다음 주 예고 · 참고

- **FlashAttention** — Attention 연산을 SRAM에서 타일 단위로 처리 (3주차)
- **PagedAttention** — vLLM 팀 측정으로 기존 시스템의 KV Cache 실제 사용률은 20.4~38.2%에 그쳤다. 나머지는 낭비 → 블록 단위 관리로 해결 (3주차)
- **GPU Interconnect** — NVLink · NVSwitch · InfiniBand (3주차)

---

## 4. 정리 · 과제

### 한 장 요약

```mermaid
flowchart LR
    A["Transformer 구조<br/>Embedding → Block × N → LM Head"] --> B["자기회귀 생성<br/>한 번에 한 토큰"]
    B --> C["KV Cache<br/>메모리 ↔ 연산 교환"]
    C --> D["Prefill (compute) / Decode (memory)"]
    D --> E["서빙 엔진 vLLM<br/>PagedAttention · Continuous Batching"]
    E --> F["성능 전략<br/>Streaming (체감 지연) · Batching (처리량)"]
```

### 스스로 답해보기

1. GPT-2에 문장 하나가 들어가 다음 단어 하나가 나오기까지, 데이터는 **어떤 순서와 shape** 으로 바뀌는가?
2. KV Cache는 정확히 **무엇을 저장**하고, **어떤 중복 계산**을 없애는가?
3. Prefill과 Decode의 **병목이 다른 이유**는? 각각 어떤 지표(TTFT / ITL)에 영향을 주는가?
4. `num_key_value_heads: 2` 는 서빙 메모리에 어떤 의미인가?

### 1주차 과제

- 학습 내용을 블로그 · GitHub 등에 정리하고 링크 공유
- 선택 도전과제
  - GQA · MQA 동작 원리 정리
  - 실습 ipynb를 로컬 Jupyter에서 실행해보기
  - KV Cache, Prefill/Decode, P/D Disaggregation 정리 + vLLM/SGLang 비교 실습
  - FlashAttention · PagedAttention 정리

---

[← llmops 목차](../README.md) · [2주차 →](../week02/2w-serving-system-design.md)
