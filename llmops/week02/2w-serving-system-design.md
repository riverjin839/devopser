# 2주차 · 서빙 시스템 설계와 프로덕션 베스트 프랙티스

> **교재** Hands-On LLM Serving and Optimization — CH3, CH4
> **진행** 내부 스터디 60분 · 실습 환경: 로컬 PC (GPU 없이 가능), Docker(Triton), kind/K8s(KubeRay)
> **오늘의 질문** 배칭과 스트리밍은 한 시스템 안에서 어떻게 공존하는가? 직접 만들까, 사서 쓸까?

---

## 목차

| 구분 | 내용 | 시간 | 원본 영상 |
|---|---|---|---|
| 0 | 오프닝 · 지난주 연결 | 3분 | 2w-1 |
| **1** | **단일 모델 서빙 직접 만들기 (CH3)** | 17분 | 2w-1 |
| **2** | **멀티 모델 서빙과 설계 트레이드오프 (CH3)** | 10분 | 2w-1 |
| **3** | **에이전트 시대의 서빙 · 엔터프라이즈 구조 (CH4)** | 12분 | 2w-2 |
| **4** | **오픈소스 vs 클라우드, 성능 지표 (CH4)** | 13분 | 2w-2 |
| 5 | 정리 · 과제 · Q&A | 5분 | 2w-2 |

<details>
<summary>세부 목차 펼치기</summary>

- **1. 단일 모델 서빙 직접 만들기**
  - 1.1 왜 밑바닥부터 만드나
  - 1.2 서비스 아키텍처 — 6개 구성 요소
  - 1.3 단일 요청 처리 — 프로세스 분리와 큐
  - 1.4 배칭 — Sequence ID로 요청과 실행 분리
  - 1.5 스트리밍 + 배칭 — 요청별 이벤트 큐와 SSE
  - 1.6 vLLM으로 백엔드 교체
  - 1.7 단일 모델 서빙의 일반 설계 — 관심사 3분할
- **2. 멀티 모델 서빙**
  - 2.1 구성 요소 5개와 요청 흐름
  - 2.2 LRU 캐시와 Worker Factory
  - 2.3 Triton을 백엔드로
  - 2.4 두 가지 숙제 — Cold Start, Hot Model
  - 2.5 비용 최적화 설계 vs 지연 최적화 설계
- **3. 에이전트 시대의 서빙**
  - 3.1 에이전트가 서빙 요구사항을 바꾸는 방식
  - 3.2 Knowledge Agent 해부
  - 3.3 RAG와 CAG
  - 3.4 엔터프라이즈 7계층 서빙 아키텍처
- **4. 만들까 살까 · 성능 측정**
  - 4.1 오픈소스 스택 — K8s + Ray Serve
  - 4.2 클라우드 벤더 6단계 (SageMaker)
  - 4.3 Build or Buy
  - 4.4 성능 지표 — E2E · TTFT · ITL · RPS · TPS
- **5. 정리 · 과제**

</details>

---

## 1. 단일 모델 서빙 직접 만들기

### 1.1 왜 밑바닥부터 만드나

> **결론 먼저**
> vLLM · Triton은 복잡함을 감춰주지만, **트레이드오프도 같이 감춘다.**
> 원리를 직접 만들어봐야 프레임워크 옵션을 제대로 고르고 튜닝할 수 있다.

```mermaid
flowchart LR
    S1["① 단일 요청"] --> S2["② 배칭"] --> S3["③ 스트리밍 + 배칭"] --> S4["④ vLLM으로 교체해 비교"]
```

| 배울 것 | 키워드 |
|---|---|
| 요청 추적 | Sequence, Request ID |
| 처리량 | Batching |
| 체감 지연 | Streaming (SSE) |
| 안정성 | Process isolation |
| 자원 | Model cache, Memory |

---

### 1.2 서비스 아키텍처 — 6개 구성 요소

> **결론 먼저**
> **CPU는 요청 관리, GPU는 추론만.** 역할을 쪼개 GPU가 놀지 않게 만드는 것이 설계의 핵심.

```mermaid
flowchart LR
    C(["Client"]) --> API["🌐 API Server<br/>HTTP 요청 · 응답"]
    API --> ENG["🎼 LLM Engine<br/>전체 지휘자"]
    ENG --> WM["📋 Workload Manager<br/>큐잉 · 배치 구성"]
    ENG --> EX["🧩 Model Executor<br/>워커 관리 · IPC"]
    EX --> W["🎮 Model Worker<br/>별도 프로세스에서 추론"]
    W --> MM["📦 Model Manager<br/>모델 로드 · 캐시"]
```

| 구성 요소 | 한 줄 역할 |
|---|---|
| **API Server** | 엔드포인트 노출 (`/generate`, `/generate_batch`, `/generate_stream`) |
| **LLM Engine** | 다른 컴포넌트를 초기화하고 조율하는 오케스트레이터 |
| **Workload Manager** | 요청을 큐에 넣고 어떤 프롬프트를 묶어 실행할지 결정 |
| **Model Executor** | 워커 프로세스를 띄우고 큐로 일을 넘김 |
| **Model Worker** | 실제 forward 실행. **별도 프로세스** → 모델이 죽어도 API는 산다 |
| **Model Manager** | Hugging Face에서 모델 · 토크나이저 로드 |

---

### 1.3 단일 요청 처리 — 프로세스 분리와 큐

```mermaid
sequenceDiagram
    participant C as Client
    participant E as LLMEngine
    participant X as ModelExecutor
    participant W as ModelWorker (별도 프로세스)
    C->>E: basic_generate(prompt)
    E->>E: Sequence 생성 (고유 ID)
    E->>X: execute(sequence)
    X->>W: task_queue.put(prompt)
    W->>W: model.generate()
    W-->>X: result_queue.put(text)
    X-->>E: 결과
    E-->>C: generated_text
```

| 용어 | 한 줄 정의 |
|---|---|
| **task_queue / result_queue** | 부모(API) ↔ 자식(Worker) 프로세스 사이의 유일한 통신 통로 |
| **mp.Process** | 파이썬 멀티프로세싱. 모델 크래시를 API 프로세스로부터 격리 |

> ⚠️ **한계**: Prompt 1 끝 → Prompt 2 → Prompt 3. 한 번에 하나라 **GPU가 대부분 논다.**

---

### 1.4 배칭 — Sequence ID로 요청과 실행 분리

> **결론 먼저**
> 서버는 **사용자 요청 경계를 무시하고** 프롬프트를 다시 묶는다. 결과는 **ID로 되찾는다.**

```mermaid
flowchart LR
    subgraph REQ["웹 요청"]
        R1["Request 1<br/>A, B"]
        R2["Request 2<br/>C, D, E"]
    end
    subgraph GPU["GPU 실행 (batch_size = 4)"]
        B1["Batch 1: A B C D"]
        B2["Batch 2: E"]
    end
    R1 --> B1
    R2 --> B1
    R2 --> B2
    B1 & B2 --> MAP["ID로 응답 매핑<br/>seq-101 → A, seq-103 → C …"]
    MAP --> R1o["Request 1 ← A, B"]
    MAP --> R2o["Request 2 ← C, D, E"]
```

**Workload Manager의 자료구조**

| 자료구조 | 역할 |
|---|---|
| `incoming_queue` | 새로 들어온 Sequence 대기열 |
| `active_sequences` | 지금 GPU 배치에 있는 Sequence |
| `sequence_map` | ID → Sequence 조회 |

**처리 6단계** — ① 요청 접수 → ② 큐잉 → ③ ID 부여 · 배치 구성 → ④ 배치 실행 → ⑤ 모델 추론 → ⑥ ID로 응답 매핑

> 📌 요청과 실행을 분리했기 때문에 **Dynamic Batching · Priority Scheduling · Continuous Batching** 으로 확장할 수 있다.
> 실습 로그: 프롬프트 5개 → `Batch input shape [4, 5]` 다음 `[1, 6]` (FIFO + 고정 크기 4).

---

### 1.5 스트리밍 + 배칭 — 요청별 이벤트 큐와 SSE

> **결론 먼저**
> **안에서는 배치로 계산, 밖으로는 요청별로 흘려보낸다.** 연결 고리는 프롬프트마다 하나씩 있는 **이벤트 큐**.

```mermaid
flowchart LR
    subgraph BG["🔁 백그라운드 스레드 (GPU 배치 루프)"]
        L["배치 꺼내기"] --> F["forward 1 step<br/>배치 전체에서 토큰 1개씩"] --> U["Sequence에 토큰 추가"] --> L
    end
    U --> QA["📨 Queue A"]
    U --> QB["📨 Queue B"]
    U --> QC["📨 Queue C"]
    QA -->|"SSE data: token"| CA["Client A"]
    QB -->|"SSE"| CB["Client B"]
    QC -->|"SSE"| CC["Client C"]
```

**시간에 따라 배치가 바뀌는 모습**

| 시점 | 이벤트 | GPU 배치 |
|---|---|---|
| T0 | A 도착 | [P1] |
| T1 | B 도착 | [P1, P2] |
| T2 | C 도착 | [P1, P2, P3] |
| T3 | **A 완료 → D 합류** | [P2, P3, P4] |

| 용어 | 한 줄 정의 |
|---|---|
| **SSE** (Server-Sent Events) | 서버 → 클라이언트 단방향 스트림. `data: <token>` 한 줄씩 전송 |
| **Event Queue** | 프롬프트별 출력 채널. 배치 루프와 요청 코루틴을 이어줌 |
| **async generator** | 큐에서 토큰을 기다렸다가 `yield` 하는 요청 처리기 |

> 실습 로그: 동시 요청 2개 → `Batch input shape [2, 4]` 고정, 매 step마다 두 프롬프트의 토큰이 **한 번의 forward** 에서 나온다.

---

### 1.6 vLLM으로 백엔드 교체

> **결론 먼저**
> 직접 짠 배칭 · 스트리밍 · 결과 매핑을 vLLM은 **약 10줄**로 대신한다. 하지만 **기본값이 정답은 아니다.**

| 기능 | 직접 구현 | vLLM |
|---|---|---|
| 배칭 | Workload Manager (FIFO, 고정 4) | 내부 스케줄러 (Continuous) |
| 결과 매핑 | `sequence_map` 수동 추적 | 입력 순서대로 반환 |
| KV Cache | HF 기본 | PagedAttention |
| 코드량 | 수백 줄 | 약 10줄 |

**그래도 튜닝해야 하는 것** — 최대 동시 Sequence 수 · Batch Token 수 · GPU Memory Utilization · KV Cache 크기 · Chunked Prefill · 스케줄링 정책

**Static vs Continuous Batching**

```mermaid
flowchart LR
    subgraph ST["Static"]
        s1["A B C 시작"] --> s2["모두 끝날 때까지<br/>새 요청 못 들어옴"]
    end
    subgraph CO["Continuous"]
        c1["A B C 시작"] --> c2["A 완료"] --> c3["빈 자리에 D 즉시"] --> c4["C 완료 → E 즉시"]
    end
```

> ⚠️ 실습 함정: FastAPI 핸들러에서 **동기** `LLM.generate()` 를 부르면 이벤트 루프가 막혀 동시 요청이 **순차 처리**된다 → `AsyncLLMEngine` 을 써야 한 배치에 섞인다.

---

### 1.7 단일 모델 서빙의 일반 설계 — 관심사 3분할

> **결론 먼저**
> 자주 바뀌는 것(모델 · 최적화)과 안정적인 것(인프라)을 **분리**하라.

```mermaid
flowchart TB
    APP(["Customer App"]) --> LB["⚖️ Load Balancer"]
    subgraph A["A. 인프라 관리 — K8s · 클라우드"]
        LB --> I1 & I2 & I3
        subgraph I1["Instance 1"]
            direction TB
            FE1["B. Serving Frontend"] --> BE1["C. Serving Backend"]
        end
        I2["Instance 2"]
        I3["Instance 3"]
    end
    FE1 -.-> EXT[("인증 · 과금 · 메타데이터")]
    BE1 -.-> DISK[("공유 디스크: 모델 파일")]
```

| 영역 | 책임 | 예시 |
|---|---|---|
| **A. 인프라** | 스케일링 · 헬스체크 · 재시작 · 리소스 할당 · 로깅 | Kubernetes, AWS |
| **B. 프론트엔드** | 인증/인가, 외부 연동, 요청 검증 · 정규화 · 배칭, rate limit, 모델 설정 | FastAPI 래퍼 |
| **C. 백엔드** | 모델 실행, 양자화 · KV Cache · Continuous Batching | vLLM, Triton |

**LLM이라서 더 필요한 요구사항** — 큰 모델 메모리, KV Cache 관리, 스트리밍 응답, 이기종 요청의 동시 처리 · 배칭

---

## 2. 멀티 모델 서빙

### 2.1 구성 요소 5개와 요청 흐름

> **결론 먼저**
> 모델마다 서버를 따로 두면 GPU 사용률이 5~20%에 머문다. **여러 모델이 한 서비스를 공유**하면 비용이 줄어든다.

```mermaid
flowchart LR
    C(["POST /predict<br/>model_id + input"]) --> API["🌐 API Server"]
    API --> MM["🗂️ Model Manager<br/>(중심)"]
    MM -->|"캐시 미스"| ST[("📚 Model Store<br/>메타데이터")]
    MM --> ME["🏭 Model Engine<br/>Worker Factory"]
    ME --> W1["TransformerWorker"]
    ME --> W2["TorchVisionWorker"]
    ME --> W3["TritonWorker"]
```

```mermaid
sequenceDiagram
    participant API
    participant MM as ModelManager
    participant MS as ModelStore
    participant ME as ModelEngine
    participant W as ModelWorker
    API->>MM: get_model_worker(model_id)
    alt 캐시 히트
        MM-->>API: 기존 Worker (최근 사용으로 갱신)
    else 캐시 미스
        MM->>MS: 메타데이터 조회
        MM->>ME: Worker 생성 요청
        ME->>W: 모델 로드
        MM->>MM: 캐시 등록 (가득 차면 LRU 제거)
        MM-->>API: 새 Worker
    end
    API->>W: predict(input)
    W-->>API: 결과
```

| 구성 요소 | 한 줄 역할 |
|---|---|
| **Model Store** | 모델 자체가 아니라 **어떻게 실행할지**(framework, type, version)를 저장 |
| **Model Engine** | 메타데이터를 보고 맞는 Worker를 만드는 공장. 새 프레임워크 = Worker 추가 |
| **Model Worker** | 모델을 메모리에 올리고 추론. 공통 `predict()` 인터페이스 |

---

### 2.2 LRU 캐시와 Worker Factory

> **결론 먼저**
> 메모리는 유한하다 → **필요할 때 로드(lazy loading), 넘치면 가장 오래 안 쓴 모델 제거(LRU).**

```mermaid
flowchart LR
    R["요청"] --> Q{"메모리에 있음?"}
    Q -->|"Yes"| U["사용 + 최근으로 갱신"]
    Q -->|"No"| L["로드"] --> F{"max_model_count 초과?"}
    F -->|"Yes"| EV["가장 오래 안 쓴 모델 제거"]
```

> ⚠️ **GPU 실습 함정**: 캐시에서 빼도 `nvidia-smi` 숫자가 안 줄 수 있다. PyTorch caching allocator가 VRAM을 OS에 돌려주지 않기 때문 → `torch.cuda.empty_cache()` 필요. **캐시 상한을 지켰는데 OOM** 이 나는 전형적 원인.

---

### 2.3 Triton을 백엔드로

> **결론 먼저**
> 모델 로딩 · 실행 · 최적화는 **Triton에 위임**하고, 우리 서비스는 요청 처리와 연동만 맡는다.

```mermaid
flowchart LR
    APP["우리 서비스<br/>TritonWorker (래퍼)"] -->|"① 관리 API: load"| T["🟩 Triton Server<br/>(별도 프로세스 · Docker)"]
    APP -->|"② 추론 API: infer"| T
    APP -->|"③ 관리 API: unload"| T
    T --> REPO[("Model Repository<br/>densenet_onnx …")]
```

| TritonWorker 메서드 | 하는 일 |
|---|---|
| `_load_model` | 관리 API로 모델 로드 |
| `predict` | 입력을 `InferInput` 텐서로 변환해 추론 요청 |
| `__del__` | unload API 호출 → 자원 회수 |

---

### 2.4 두 가지 숙제 — Cold Start, Hot Model

| 숙제 | 증상 | 원인 |
|---|---|---|
| **Cold start latency** | 수 초 ~ 수십 초 지연, 타임아웃 연쇄 | 로드 안 된 모델 다운로드 · 로딩 · (필요 시) 다른 모델 제거 |
| **Hot model scaling** | 특정 모델에 트래픽 폭주 → 지연 급증 | 인스턴스마다 캐시가 따로라 복제 · 라우팅 갱신이 복잡 |

---

### 2.5 비용 최적화 설계 vs 지연 최적화 설계

> **결론 먼저**
> **공유하면 싸고, 전용으로 두면 빠르다.** 트래픽을 예측할 수 있느냐가 선택 기준.

```mermaid
flowchart TB
    subgraph COST["💰 비용 최적화 (Fig 3-11)"]
        direction LR
        RA["A. Model Service API<br/>+ 라우팅 맵"] --> MI1["멀티모델 인스턴스 1<br/>A, B"]
        RA --> MI2["멀티모델 인스턴스 2<br/>A, C"]
    end
    subgraph LAT["⚡ 지연 최적화 (Fig 3-12)"]
        direction LR
        PV["프로비저닝 서비스<br/>(요청 전에 미리 생성)"] --> GA["모델 A 전용 그룹"]
        PV --> GB["모델 B 전용 그룹"]
    end
```

| | 비용 최적화 | 지연 최적화 |
|---|---|---|
| 핵심 | 라우팅 맵 + 모델별 replica + **bin packing** | 모델별 **전용 인스턴스 그룹** |
| Cold start | 로드된 곳으로 라우팅해 최소화 | **없음** |
| 확장 | 핫 모델을 여러 인스턴스에 복제 | 모델별 독립 확장 |
| 약점 | 반응형(수요에 뒤처짐), 운영 복잡 | 놀고 있는 모델도 자원 점유 |
| 적합 | 모델 수 많고 트래픽 불규칙 | 꾸준하고 예측 가능한 수요 |

**LLM에도 멀티 모델 서빙이 쓰이는 곳**
- **Prefix cache-aware routing** — 같은 프롬프트 앞부분의 KV Cache를 가진 레플리카로 보냄 (7장)
- **Multi-LoRA** — 베이스 모델 하나 위에 LoRA 어댑터 여러 개 (10장)

> 🎤 **멤버 경험 (LiteLLM + vLLM 온프렘)**: vLLM 업그레이드가 잦아 무중단 전략 필수 → LiteLLM 로드밸런싱으로 vLLM A/B 롤링 업그레이드. Virtual Key + RBAC, Langfuse 연동. 모델 최대 길이 오설정으로 기동 실패 → 전수 점검.

---

## 3. 에이전트 시대의 서빙

### 3.1 에이전트가 서빙 요구사항을 바꾸는 방식

> **결론 먼저**
> 요청 1번 = LLM 호출 1번이 아니다. **에이전트는 한 질문에 여러 번 호출한다.**
> → 토큰 ↑, **체인 호출마다 tail latency 누적**, 예측하기 어려운 연산 패턴.

**에이전트의 4가지 능력** — ① 상위 목표 이해 → ② 방법 추론 · 계획 → ③ 도구 · 데이터 선택과 호출 → ④ 중간 결과로 적응 · 반복

```mermaid
flowchart LR
    U(["질문 1개"]) --> P["Planner<br/>LLM 호출 1"]
    P --> A1["RAG 검색<br/>임베딩 호출"]
    A1 --> A2["분석<br/>LLM 호출 2"]
    A2 --> A3["요약<br/>LLM 호출 3"]
    A3 --> ANS(["답변"])
    style P fill:#fde68a
    style A2 fill:#fde68a
    style A3 fill:#fde68a
```

| 도구 호출 4단계 | |
|---|---|
| 1 | LLM이 질문 + 사용 가능한 도구 목록을 보고 추론 |
| 2 | 도구 이름 + JSON 인자를 출력 |
| 3 | 에이전트가 도구를 실제로 실행 |
| 4 | 결과를 LLM에 다시 넣어 최종 답변 |

> 📌 표준화: **MCP** (Model Context Protocol). 웹 검색 같은 tool call은 **클라이언트 · AI 게이트웨이 · AI 제공사** 중 어디서 실행할지가 설계 포인트.

---

### 3.2 Knowledge Agent 해부

```mermaid
flowchart TB
    Q(["사용자 질문"]) --> AG["🎼 Agent<br/>orchestrator"]
    AG --> PL["🗺️ Planner<br/>LLM이 실행 계획 수립"]
    PL --> EXE["▶️ Action Executor<br/>순서대로 실행 · 결과 체이닝"]
    EXE --> R["query_rag_with_context"]
    EXE --> AN["generate_analysis"]
    EXE --> SU["generate_summary"]
    R --> RAG["📚 RAG System<br/>PDF → 청크 → 임베딩 → 검색"]
    R & AN & SU --> LLMM["🤖 LLM Manager<br/>gpt-4.1-nano"]
    RAG --> EMB["🔢 text-embedding-3-small"]
```

| 구성 요소 | 한 줄 역할 |
|---|---|
| **Agent** | 계획 → 실행 → 최종 응답까지 지휘 |
| **Planner** | 고정 워크플로 대신 **LLM이 스스로 계획** (예: 검색 → 분석 → 요약) |
| **Actions** | 앞 단계 결과를 다음 단계 컨텍스트로 넘김 |
| **RAG System** | 문서 검색과 컨텍스트 공급 |

---

### 3.3 RAG와 CAG

> **결론 먼저**
> **RAG** = 질문할 때마다 찾아서 넣는다. **CAG** = 미리 KV Cache에 넣어둔다.
> 양자택일이 아니라 **조합**한다.

**RAG 두 개의 흐름**

```mermaid
flowchart LR
    subgraph OFF["🗂️ 인덱스 구축 (오프라인)"]
        D["문서 PDF · HTML"] --> P["정제 · 파싱"] --> CH["청킹 ~1000토큰"] --> E["임베딩<br/>(배치 추론)"] --> V[("Vector DB")]
    end
    subgraph ON["🔎 질의 (온라인)"]
        Q["질문"] --> QE["질문 임베딩"] --> S["코사인 유사도 검색"] --> TOP["관련 청크"] --> L["LLM: 질문 + 청크"]
    end
    V --> S
```

| 청크 크기 | 장점 | 단점 |
|---|---|---|
| 작게 | 검색 정밀도 ↑ | 문맥 손실 |
| 크게 | 문맥 풍부 | 무관한 내용 섞임 (dilution) |

> 📌 LLM 입장에서 RAG는 **프롬프트가 길어진 것**일 뿐이다. 내부 연산은 평소 self-attention과 같다 → **Prefill 비용 ↑**.

**RAG vs CAG**

```mermaid
flowchart LR
    subgraph R["RAG"]
        q1["질문"] --> s1["매번 검색"] --> l1["LLM"]
    end
    subgraph C["CAG"]
        pre["지식 문서를<br/>KV Cache에 미리 로드"] --> l2["LLM"]
        q2["질문"] --> l2
    end
```

| | RAG | CAG |
|---|---|---|
| 강점 | 최신성, 대규모 지식 | 검색 지연 0, 구조 단순 |
| 약점 | 검색 실패 가능, 인프라 복잡 | 큰 컨텍스트 + 캐시 메모리 비용 |
| 적합 | 자주 바뀌는 대량 문서 | 반복 질의, 고정된 지식 |

---

### 3.4 엔터프라이즈 7계층 서빙 아키텍처

> **결론 먼저**
> 계층을 나누는 진짜 이유는 기술보다 **조직**이다. 여러 팀이 서로 막지 않고 각자 혁신할 수 있게.

```mermaid
flowchart TB
    L1["1️⃣ Public API<br/>인증 · Rate limit · 테넌트 · 과금 · 글로벌 라우팅"]
    L2["2️⃣ Resource Management<br/>리전별 GPU 할당 · 우선순위 · 유휴 GPU 관리"]
    L3["3️⃣ Model Selection & Orchestration<br/>요청마다 모델 선택 · Speculative decoding"]
    L4["4️⃣ Distributed Serving<br/>Multi-GPU/Node · KV/Prompt Cache · Cache-aware Routing"]
    L5["5️⃣ Core Inference<br/>vLLM · Triton · TensorRT-LLM · SGLang"]
    L6["6️⃣ Model Optimization<br/>양자화 · LoRA · Prefix caching · Chunked prefill"]
    L7["7️⃣ Model<br/>학습된 모델 공급"]
    L1 --> L2 --> L3 --> L4 --> L5 --> L6 --> L7
```

| 계층 | 핵심 질문 |
|---|---|
| Public API | 수많은 연결을 어떻게 인증 · 제한 · 과금하나? |
| Resource Mgmt | 누구에게 GPU를 몇 장? 놀고 있는 GPU는? |
| Model Selection | 단순 질문은 작은 모델, 복잡한 추론은 큰 모델 — 품질 · 지연 · 비용 균형 |
| Distributed Serving | GPU 여러 장 · 노드 여러 대에 어떻게 나누고, 캐시를 어떻게 공유하나? |
| Core Inference | Cold start, Hot model (CH3) |
| Model Optimization | 재학습 없이 성능 · 효율 개선 (CH5~7, 9) |

---

## 4. 만들까 살까 · 성능 측정

### 4.1 오픈소스 스택 — K8s + Ray Serve

> **결론 먼저**
> **Kubernetes 위에 전부 올린다.** 검증된 오픈소스를 조합하고, 얇은 커스텀 로직만 직접 짠다.

```mermaid
flowchart TB
    ING["Ingress<br/>rate limit 50 rps"] --> PUB["Public API · FastAPI<br/>JWT / API Key → tenant"]
    HPA["HPA<br/>CPU 70% → 3~15 Pod"] -.-> PUB
    PUB --> SEL["Model Selection<br/>alias · canary · tenant override · default"]
    SEL --> RS["Ray Serve<br/>Single: replica × GPU<br/>Multi: @serve.multiplexed (LRU 내장)"]
    RS --> VL["vLLM AsyncLLMEngine"]
```

| 구현 포인트 | 한 줄 |
|---|---|
| **인증** | JWT는 서명 검증 후 클레임에서 tenant 추출, API Key는 Redis에서 tenant 역참조 |
| **모델 선택** | 출력이 길면(예: > 1,024토큰) **Speculative decoding**, 짧으면 그대로 전달 |
| **엔드포인트 라우팅** | 모델 별칭 조회 → 카나리 → 테넌트 전용 엔드포인트 → 기본 경로 |
| **Ray Serve** | CH3에서 손으로 짠 ModelManager · LRU를 데코레이터 한 줄로 대체 |
| **KubeRay RayService** | Ray 클러스터 + Serve 앱을 하나의 CR로 → 무중단 업그레이드 · HA |

**Speculative Decoding** — 작고 빠른 draft 모델이 여러 토큰을 미리 생성 → 큰 모델이 한 번에 검증. 출력이 길수록 이득.

---

### 4.2 클라우드 벤더 6단계 (AWS SageMaker 예시)

> **결론 먼저**
> 1번에서 6번으로 갈수록 **자유도 ↑ · 운영 부담 ↑**. 벤더가 맡던 계층이 하나씩 내 책임이 된다.

```mermaid
flowchart LR
    O1["1 Bedrock<br/>🚕 택시"] --> O2["2 JumpStart<br/>🚗 렌터카"] --> O3["3 BYO Model<br/>엔진만 내 것"] --> O4["4 BYO Code<br/>서빙 코드 직접"] --> O5["5 BYO Image<br/>컨테이너 직접"] --> O6["6 BYO Infra<br/>🏗️ 거의 전부 직접"]
```

| # | 방식 | 내가 책임지는 것 | 적합 |
|---|---|---|---|
| 1 | **Bedrock** | 없음 (API 호출, 토큰 과금) | 인프라 없이 빠른 프로토타입 |
| 2 | **JumpStart** | 인스턴스 타입 · 개수 (시간 과금) | 유명 오픈 모델 원클릭 배포 |
| 3 | **BYO Model** | 모델 아티팩트 (DLC 이미지 사용) | 파인튜닝 모델을 표준 컨테이너로 |
| 4 | **BYO Code** | 로딩 · 전·후처리 코드 (`model.py`) | 비표준 입출력, 한 컨테이너 여러 모델 |
| 5 | **BYO Image** | Docker 이미지 전체 | 기본 컨테이너가 발목 잡을 때 |
| 6 | **BYO Infra** | 트래픽 · 오토스케일 · 보안 · 관측 (EKS 등) | 스팟 GPU, MIG, 컴플라이언스, 최신 최적화 |

---

### 4.3 Build or Buy

> **결론 먼저**
> 이분법이 아니라 **스펙트럼**. 대부분의 팀은 **벤더 플랫폼 + 필요한 20%만 커스터마이즈**.
> 직접 안 만들더라도 **만드는 법을 알아야** 벤더 옵션의 숨은 트레이드오프가 보인다.

```mermaid
flowchart LR
    S["단순하게 시작<br/>Bedrock / API"] --> G["트래픽 · 요구사항 증가"] --> C["커스터마이즈 확대<br/>BYO Code / Image"] --> F["대규모 · 특수 요구<br/>BYO Infra"]
    F -. "볼륨 정체 · 복잡도 대비 이득 없음" .-> S
```

> 📌 **손익분기 감각** — 토큰당 과금과 전용 인스턴스 시간 과금이 같아지는 처리량을 계산해보면 된다. 스터디 예시 계산에서는 **초당 약 3,255 토큰** 이상을 꾸준히 처리하면 전용 인스턴스가 유리했다 (가격 · 모델에 따라 달라짐).

---

### 4.4 성능 지표 — E2E · TTFT · ITL · RPS · TPS

> **결론 먼저**
> 지연은 **3개**(E2E · TTFT · ITL), 처리량은 **2종**(RPS · TPS)으로 본다. 어떤 걸 우선할지는 **유스케이스**가 정한다.

```mermaid
flowchart LR
    REQ["요청 도착"] -->|"TTFT<br/>(Prefill)"| T1["첫 토큰"]
    T1 -->|"ITL"| T2["토큰 2"]
    T2 -->|"ITL"| T3["토큰 3"]
    T3 -->|"… ITL"| TN["토큰 N"]
    REQ -. "E2E Latency" .-> TN
```

**E2E ≈ TTFT + ITL × (N − 1)** (N = 생성 토큰 수, ITL 일정 가정)

| 지표 | 정의 | 중요한 유스케이스 |
|---|---|---|
| **E2E** | 요청 ~ 마지막 토큰까지 | 에이전트 체인 (다음 단계가 **전체 출력**을 기다림) |
| **TTFT** | 요청 ~ 첫 토큰 | **챗봇 스트리밍** (체감 속도) |
| **ITL / TPOT** | 토큰 사이 간격 | 긴 응답 읽기 경험 |
| **RPS / RPM** | 초 · 분당 처리 요청 수 | 일반 서비스 용량 (요청 길이에 민감) |
| **TPS** | 초당 **생성(출력)** 토큰 수 | LLM 표준 처리량, 토큰당 비용 계산 |

> ⚠️ **벤치마크를 곧이곧대로 믿지 말 것** — 입력을 짧게 자르거나, 입출력 길이를 균일하게 맞추거나, 배치를 최적으로 구성하면 TPS는 얼마든지 부풀릴 수 있다. **측정 조건**을 먼저 확인.

---

## 5. 정리 · 과제

### 한 장 요약

```mermaid
flowchart LR
    A["단일 모델 서빙<br/>큐 · Sequence ID · 이벤트 큐"] --> B["멀티 모델 서빙<br/>LRU · Worker Factory · Triton"]
    B --> C["설계 트레이드오프<br/>비용 최적 vs 지연 최적"]
    C --> D["에이전트 서빙<br/>다중 호출 · RAG · CAG"]
    D --> E["7계층 아키텍처<br/>K8s + Ray Serve / SageMaker 6단계"]
    E --> F["측정<br/>TTFT · ITL · E2E · TPS"]
```

### 스스로 답해보기

1. 배칭과 스트리밍을 같이 쓸 때, **요청별 이벤트 큐**가 없으면 무슨 문제가 생기는가?
2. 멀티 모델 서빙에서 **cold start** 와 **hot model** 을 각각 어떻게 완화하는가?
3. 우리 서비스는 SageMaker 6단계 중 어디에 있어야 하나? 그 판단을 검증할 **지표**는?
4. 챗봇과 에이전트 워크플로는 왜 우선해야 할 지연 지표가 다른가?

### 2주차 과제

- 학습 내용을 블로그 · GitHub 등에 정리하고 링크 공유
- 선택 도전과제
  - 로컬 PC에 kind(K8s)로 RayService 배포해보기
  - CH3 단일 · 멀티 모델 서빙 예제 실행 후 로그로 배칭 동작 확인
  - AWS EKS + Ray Serve 실습 (6주차 연계)

---

[← 1주차](../week01/1w-model-serving-transformer.md) · [llmops 목차](../README.md) · [3주차 →](../week03/3w-bottlenecks-and-optimization.md)
