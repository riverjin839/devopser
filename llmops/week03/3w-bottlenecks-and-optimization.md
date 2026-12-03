# 3주차 · LLM 서빙의 병목과 필수 최적화 기법

> **교재** Hands-On LLM Serving and Optimization — CH5, CH6
> **진행** 내부 스터디 60분 · 실습 환경: GPU 1장 (Colab / 로컬), vLLM · SGLang
> **오늘의 질문** 우리 워크로드는 GPU **연산력**이 모자란가, **메모리 대역폭**이 모자란가? 그럼 무엇부터 켜야 하나?

---

## 목차

| 구분 | 내용 | 시간 | 원본 영상 |
|---|---|---|---|
| 0 | 오프닝 · 병목 한 장 요약 | 3분 | 3w-1 |
| **1** | **왜 최적화인가 · GPU 스펙 읽기 (CH5)** | 10분 | 3w-1 |
| **2** | **로딩 병목 — 메모리 계산 (CH5)** | 8분 | 3w-1 |
| **3** | **실행 병목 — 산술 강도와 Roofline (CH5)** | 9분 | 3w-1 |
| **4** | **배칭 · 스케줄링 최적화 (CH6)** | 10분 | 3w-2 |
| **5** | **Attention · 커널 최적화 (CH6)** | 8분 | 3w-2 |
| **6** | **모델 압축 · 프리픽스 캐싱 (CH6)** | 9분 | 3w-2 |
| 7 | 정리 · 과제 · Q&A | 3분 | 3w-2 |

<details>
<summary>세부 목차 펼치기</summary>

- **0. 병목 한 장 요약**
- **1. 왜 최적화인가 · GPU 스펙 읽기**
  - 1.1 최적화가 중요한 3가지 이유
  - 1.2 GPU 스펙 3요소 — Compute · Memory · Interconnect
  - 1.3 GPU 연결 토폴로지
  - 1.4 워크로드별 GPU 고르기
- **2. 로딩 병목**
  - 2.1 모델 로딩 경로
  - 2.2 모델 메모리 계산
  - 2.3 KV Cache 메모리 계산
- **3. 실행 병목**
  - 3.1 메모리 계층 — HBM vs SRAM
  - 3.2 산술 강도와 Roofline
  - 3.3 Prefill vs Decode의 산술 강도
  - 3.4 다른 가속기와 트렌드
- **4. 배칭 · 스케줄링**
  - 4.1 배칭이 Decode를 살린다
  - 4.2 Dynamic → Continuous Batching
  - 4.3 핵심 파라미터 3개
  - 4.4 Prefill과 Decode 섞기 — Chunked Prefill
- **5. Attention · 커널**
  - 5.1 MHA → MQA → GQA → MLA
  - 5.2 Kernel Fusion · FlashAttention
  - 5.3 PagedAttention
- **6. 모델 압축 · 프리픽스 캐싱**
  - 6.1 압축 3종
  - 6.2 양자화 기초 — 포맷과 오차
  - 6.3 W4A16 vs W8A8
  - 6.4 증류 · 가지치기
  - 6.5 프리픽스 캐싱
- **7. 정리 · 과제**

</details>

---

## 0. 병목 한 장 요약

> **결론 먼저**
> LLM 추론의 병목은 **단계마다 다르다.** 병목을 먼저 진단하고, 그에 맞는 기법을 켠다.

```mermaid
flowchart LR
    L["📦 모델 로딩"] -->|"병목"| L1["GPU VRAM 용량"]
    P["🧮 Prefill"] -->|"병목"| P1["연산력 (FLOPS)<br/>입력이 길 때"]
    D["🔁 Decode"] -->|"병목"| D1["메모리 대역폭<br/>거의 항상"]
    K["📚 긴 컨텍스트 · 동시 사용자"] -->|"병목"| K1["KV Cache 메모리"]
    M["🔗 Multi-GPU"] -->|"병목"| M1["Interconnect<br/>NVLink · RDMA"]
```

| 병목 | 대표 처방 (이번 주) |
|---|---|
| VRAM 용량 | 양자화, GQA/MLA 모델 선택, PagedAttention |
| 연산력 (Prefill) | W8A8 양자화, 프리픽스 캐싱, FlashAttention |
| 메모리 대역폭 (Decode) | **배칭**, W4A16 양자화, KV Cache 축소 |
| KV Cache | PagedAttention, GQA/MLA, KV 양자화 |

---

## 1. 왜 최적화인가 · GPU 스펙 읽기

### 1.1 최적화가 중요한 3가지 이유

```mermaid
flowchart TB
    OPT["⚡ 서빙 최적화"] --> CX["😊 고객 경험<br/>TTFT · 응답 지연 ↓"]
    OPT --> CE["💰 비용 효율<br/>같은 GPU로 더 많은 요청"]
    OPT --> SC["📈 확장성<br/>피크 트래픽 · 저사양 칩에서도 구동"]
```

| 축 | 핵심 |
|---|---|
| **고객 경험** | 지연과 만족도는 반비례하지만 **비선형** — 느린 구간을 줄일 때 효과가 가장 크다 |
| **비용 효율** | 학습은 일회성 선투자, **추론은 사용량만큼 계속** 든다 |
| **확장성** | 블랙프라이데이 같은 피크를 감당, 최적화된 모델은 더 싼 칩에서도 돈다 |

---

### 1.2 GPU 스펙 3요소 — Compute · Memory · Interconnect

> **결론 먼저**
> GPU는 **오븐(연산) · 냉장고(메모리 용량) · 운반 속도(대역폭)** 의 균형으로 본다.

```mermaid
flowchart LR
    subgraph KITCHEN["🍕 피자 가게 비유"]
        direction LR
        F["🧊 냉장고 크기<br/>= VRAM 용량<br/>모델 · KV Cache를 담을 수 있나"] --> R["🛒 재료 운반 속도<br/>= 메모리 대역폭<br/>연산기에 데이터를 얼마나 빨리"]
        R --> O["🔥 오븐 성능<br/>= TFLOPS<br/>계산 속도"]
    end
```

| 스펙 | 단위 | LLM에서 의미 | 예: H100 SXM |
|---|---|---|---|
| **Compute** | TFLOPS | 계산 속도 (Prefill에 중요) | FP16 1,979 TFLOPS¹ |
| **Memory 용량** | GB | 모델 + KV Cache를 담을 수 있나 | 80 GB HBM3 |
| **Memory 대역폭** | TB/s | 데이터 공급 속도 (**Decode에 중요**) | 3.35 TB/s |
| **Interconnect** | GB/s | GPU 간 통신 (Tensor Parallel) | NVLink 900 GB/s |
| **Power** | W (TDP) | 데이터센터 · 엣지에서 1급 제약 | 최대 700W |

¹ NVIDIA 스펙 시트 표기(희소성 포함 수치)

---

### 1.3 GPU 연결 토폴로지

> **결론 먼저**
> **한 서버 안이 가장 빠르고, 서버를 넘는 순간 크게 느려진다.** 모델 분할은 가능하면 노드 안에서.

```mermaid
flowchart LR
    A["PCIe만<br/>가장 저렴<br/>GPU별 독립 추론"] --> B["PCIe + NVLink Bridge<br/>GPU 2장을 600 GB/s<br/>(2장까지만)"]
    B --> C["SXM + NVLink + NVSwitch<br/>최대 8장 all-to-all<br/>GPU당 900 GB/s"]
    C --> D["노드 간<br/>InfiniBand / RoCEv2<br/>+ GPUDirect RDMA<br/>400G ≈ 50 GB/s"]
```

| 용어 | 한 줄 정의 |
|---|---|
| **SXM** | 메인보드 전용 소켓에 직접 꽂는 폼팩터. 전력 · 연결 최상 |
| **PCIe 폼팩터** | 일반 슬롯. 호환성 좋고 저렴, 대신 느림 |
| **NVLink** | NVIDIA GPU 간 직접 고속 연결 |
| **NVSwitch** | 여러 GPU를 NVLink로 모두 연결해주는 스위치 칩 |
| **GPUDirect RDMA** | 노드 간 GPU가 CPU를 거치지 않고 서로의 메모리에 접근 |

---

### 1.4 워크로드별 GPU 고르기

| 케이스 | 모델 예 | 추천 | 이유 |
|---|---|---|---|
| 소형 · 지연 덜 중요 | Llama-3-8B 파인튜닝 | **A10 (24GB)** | 담을 수 있고 가장 저렴 (FP8 미지원) |
| 중형 · 긴 컨텍스트 · 높은 배치 | 14B급 (R1-Distill-Qwen-14B) | **L40S (48GB)** | 메모리 여유 + **FP8 지원** |
| 초대형 MoE | DeepSeek-R1 671B | **H200 × 8, NVLink Switch, FP8** | 단일 GPU에 안 들어감 |

> 📌 칩 시장은 빠르게 바뀐다. 표를 외우기보다 **용량 → 대역폭 → 연산 → 연결** 순서로 따지는 사고법을 가져가자.

---

## 2. 로딩 병목 — 메모리 계산

### 2.1 모델 로딩 경로

```mermaid
flowchart LR
    S[("☁️ 원격 저장소")] -->|"다운로드"| DISK[("💾 Disk")]
    DISK -->|"읽기"| CPU["🖥️ CPU 메모리<br/>DRAM: 용량 · 범용"]
    CPU -->|"PCIe 전송"| GPU["🎮 GPU 메모리<br/>HBM: 대역폭 특화"]
```

> 모델이 크면 로딩 자체가 **Cold start** 를 만든다. 그리고 GPU 메모리는 **용량이 작고 비싸다** → 계산이 필요하다.

---

### 2.2 모델 메모리 계산

> **결론 먼저**
> **모델 메모리 = 파라미터 수 × 바이트 수.** config의 `torch_dtype` 을 보면 바이트 수를 알 수 있다.

| 정밀도 | 바이트/파라미터 | Llama-2-7B |
|---|---|---|
| FP32 | 4 | 28 GB |
| FP16 / BF16 | 2 | **14 GB** |
| INT8 / FP8 | 1 | 7 GB |
| INT4 | 0.5 | 3.5 GB |

---

### 2.3 KV Cache 메모리 계산

> **결론 먼저**
> KV Cache는 **모델보다 커질 수 있다.** 동시 처리량(배치 크기)의 상한을 정하는 것은 대개 KV Cache다.

**토큰당 KV Cache = 2 (K, V) × 레이어 수 × KV 헤드 수 × 헤드 차원 × 바이트 수**

```mermaid
flowchart LR
    T["Llama-2-7B<br/>32층 · 32헤드 · 128차원 · FP16"] --> PT["토큰당<br/>2 × 32 × 32 × 128 × 2<br/>= 0.5 MB"]
    PT --> SEQ["× 4,096 토큰<br/>= 요청당 2 GB"]
    SEQ --> B16["× 배치 16<br/>= 32 GB 😱"]
    B16 --> CMP["모델 14 GB보다 큼"]
```

**GPU별 동시 처리 가능 요청 수** (4K 컨텍스트, 요청당 2 GB)

| GPU | 용량 | 모델 뺀 여유 | 이론상 | 실제 |
|---|---|---|---|---|
| A10 | 24 GB | 10 GB | 5 | **약 4** |
| L40S | 48 GB | 34 GB | 17 | **약 16** |

> 실제는 이론보다 적다 — 활성화 메모리 · CUDA 컨텍스트 등 오버헤드가 있다.

```mermaid
flowchart LR
    I["Idle<br/>모델 가중치만"] --> PF["Prefill<br/>KV Cache 생성"] --> DC["Decode<br/>KV Cache 계속 증가"] --> PK["Peak"]
```

> 📌 **경험칙: GPU 메모리는 모델 크기의 약 2배**를 잡아라 (모델 1 + KV Cache · 활성화 1).

---

## 3. 실행 병목 — 산술 강도와 Roofline

### 3.1 메모리 계층 — HBM vs SRAM

```mermaid
flowchart LR
    HBM[("HBM<br/>수십 GB · 느림")] --> L2["L2 Cache<br/>SRAM"] --> L1["L1 / Shared Memory<br/>SRAM"] --> REG["Register<br/>가장 빠름 · 가장 작음"] --> CORE["⚙️ 연산 유닛"]
```

| | HBM | SRAM (on-chip) |
|---|---|---|
| 위치 | 칩 밖 | 연산 유닛 바로 옆 |
| 용량 | 크다 (80~141 GB) | 작다 (MB 단위) |
| 속도 | 상대적으로 느림 | 매우 빠름 |
| 저장 | 가중치, KV Cache | 지금 계산 중인 타일 |

---

### 3.2 산술 강도와 Roofline

> **결론 먼저**
> **산술 강도 = 연산량(FLOP) ÷ 옮긴 데이터(Byte).** GPU의 **ridge point** 보다 낮으면 memory-bound, 높으면 compute-bound.

```mermaid
xychart-beta
    title "L40S Roofline (개념도)"
    x-axis "산술 강도 (FLOP/Byte)" [1, 50, 100, 200, 419, 600, 1000, 1400]
    y-axis "달성 가능 성능 (TFLOPS)" 0 --> 400
    line [0.86, 43, 86, 173, 362, 362, 362, 362]
```

| 구간 | 상태 | 피자 비유 | 처방 방향 |
|---|---|---|---|
| ridge 왼쪽 (< 약 419) | **Memory-bound** | 오븐은 놀고 재료 운반이 못 따라감 | 데이터 이동 줄이기 (배칭, 가중치 양자화) |
| ridge 오른쪽 (> 약 419) | **Compute-bound** | 재료는 충분, 오븐이 꽉 참 | 연산량 줄이기 (W8A8, 캐싱) |

> L40S ridge ≈ FP16 362 TFLOPS ÷ 864 GB/s ≈ **419 FLOP/Byte**

**행렬 곱의 산술 강도** — `[M, K] × [K, N]`, FP16

**AI = 2·M·N·K ÷ 2·(M·K + K·N + M·N)** → 정사각 행렬(n)이면 약 **n / 3**

| 행렬 크기 n | 산술 강도 | L40S에서 |
|---|---|---|
| 64 | 21 | memory-bound |
| 512 | 170 | memory-bound |
| 4,096 | 1,365 | **compute-bound** |

---

### 3.3 Prefill vs Decode의 산술 강도

> **결론 먼저**
> **Prefill은 길어질수록 compute-bound, Decode는 아무리 길어도 memory-bound.**
> Decode는 토큰 1개를 위해 **가중치 전체를 HBM에서 읽어야** 하기 때문.

| 시퀀스 길이 s (h = 4,096) | Prefill 산술 강도 | Decode 산술 강도 | L40S 판정 |
|---|---|---|---|
| 64 | 62 | ≈ 1 | 둘 다 memory-bound |
| 512 | 410 | ≈ 1 | 둘 다 memory-bound |
| 4,096 | 1,365 | ≈ 1 | Prefill = **compute**, Decode = memory |

```mermaid
flowchart LR
    PF["Prefill<br/>[s, h] × [h, h]<br/>행 s개를 한 번에"] --> CB["s가 크면<br/>Compute-bound<br/>→ FLOPS를 줄여라"]
    DC["Decode<br/>[1, h] × [h, h]<br/>행 1개"] --> MB["항상<br/>Memory-bound<br/>→ 데이터 이동을 줄여라"]
```

---

### 3.4 다른 가속기와 트렌드

| 분류 | 예 | 특징 |
|---|---|---|
| 범용 대안 | AMD MI300X, Intel Gaudi | 각자 SW 스택 필요 (ROCm 등) |
| 클라우드 전용 | Google TPU, AWS Inferentia | 해당 클라우드에서만 |
| SRAM 중심 스타트업 | Groq, Cerebras, SambaNova … | 지연은 탁월, 칩 수가 많아 비용 ↑ |

**메모리 벽을 넘는 두 흐름**
1. **연산을 메모리 가까이** — 온칩 SRAM 활용 (Groq 등)
2. **여러 GPU를 하나처럼** — GB200 NVL72: Grace CPU 36 + Blackwell GPU 72를 한 NVLink 도메인으로

> 🎤 **멤버 경험 (조상연)**: Ray Data → Ray Serve → Ray LLM → **KServe + vLLM 플러그인** 으로 진화. Ray Serve 동적 배칭은 batch timeout 튜닝이 핵심, 모델 크기 × 클러스터 GPU 표로 TP 크기를 자동 결정하는 Config Optimizer 개발, vLLM 버전 고정으로 인한 업그레이드 부담.

---

## 4. 배칭 · 스케줄링 최적화

### 4.1 배칭이 Decode를 살린다

> **결론 먼저**
> 배치를 키우면 행렬의 **M(행 수)** 이 커진다 → 가중치를 한 번 읽어 여러 요청에 재사용 → **산술 강도 ↑**.
> Prefill은 이미 병렬이라 효과가 작고, **Decode에서 효과가 크다.**

```mermaid
flowchart LR
    W[("가중치<br/>HBM에서 1번 읽기")] --> R1["요청 1 토큰"]
    W --> R2["요청 2 토큰"]
    W --> R3["요청 3 토큰"]
    W --> RN["… 요청 N 토큰"]
```

---

### 4.2 Dynamic → Continuous Batching

```mermaid
flowchart TB
    subgraph DYN["⛴️ Dynamic: 10인승 배 1척"]
        d1["max batch 도달<br/>또는 max delay 경과 → 출발"] --> d2["가장 먼 집까지 데려다줘야<br/>배가 돌아옴"]
    end
    subgraph CON["🚤 Continuous: 1인승 배 10척"]
        c1["도착하는 즉시 출발"] --> c2["한 척이 돌아오면<br/>바로 다음 사람 태움"]
    end
```

| 방식 | 트리거 | LLM에서의 문제 |
|---|---|---|
| **Static** | 배치가 꽉 차면 | 앞 요청이 오래 대기 → 오프라인용 |
| **Dynamic** | max batch size **또는** max delay | 출력 길이가 제각각 → 짧은 요청이 긴 요청을 기다림 |
| **Continuous** | **iteration마다** 끝난 자리에 새 요청 투입 | — (현재 프로덕션 표준) |

**Dynamic 파라미터 튜닝 감각**

| 설정 | 너무 크면 | 너무 작으면 |
|---|---|---|
| max batch size | 지연 ↑, 메모리 ↑ → OOM | GPU 활용률 ↓ |
| max delay | 먼저 온 요청 오래 대기 | 배치가 안 차서 처리량 ↓ |

---

### 4.3 Continuous Batching 핵심 파라미터 3개 (vLLM)

```mermaid
flowchart LR
    Q["대기 요청"] --> S{"스케줄러"}
    S -->|"동시 요청 수 ≤ max-num-seqs"| B["이번 iteration 배치"]
    S -->|"배치 총 토큰 ≤ max-num-batched-tokens"| B
    S -->|"요청 하나 길이 ≤ max-model-len"| B
```

| 옵션 | 의미 | 주로 막히는 단계 |
|---|---|---|
| `--max-num-seqs` | 한 iteration의 최대 동시 요청 수 (배치 크기) | **Decode** |
| `--max-num-batched-tokens` | 한 iteration에서 배치 전체가 쓸 수 있는 토큰 수 | **Prefill** (입력이 길어서) |
| `--max-model-len` | 요청 하나의 최대 컨텍스트 길이 | — |

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct \
  --max-num-seqs 128 \
  --max-num-batched-tokens 4096 \
  --max-model-len 1024
```

---

### 4.4 Prefill과 Decode 섞기 — Chunked Prefill

> **결론 먼저**
> 긴 Prefill이 들어오면 진행 중이던 Decode가 **멈칫**한다. Prefill을 **잘게 쪼개** Decode 사이에 끼워 넣는다.

```mermaid
flowchart TB
    subgraph BEFORE["❌ 쪼개지 않으면"]
        b1["요청1 Decode"] --> b2["요청2·3 긴 Prefill ███████"] --> b3["요청1 Decode 재개<br/>(ITL 튐)"]
    end
    subgraph AFTER["✅ Chunked Prefill"]
        a1["요청1 Decode + 요청2 Prefill 조각"] --> a2["요청1 Decode + 요청2 Prefill 조각"] --> a3["요청1·2 Decode + 요청3 Prefill 조각"]
    end
```

| 지표 | 효과 |
|---|---|
| **ITL** | ✅ 개선 — Decode가 긴 Prefill에 막히지 않음 |
| **TTFT** | ⚠️ 악화 — Prefill이 여러 iteration에 나뉨 |
| **E2E** | ➖ 개선 안 됨 (약간 악화 가능) |
| **Throughput** | ✅ 대체로 개선 — 빈틈을 채움 |

| 청크 크기 | 결과 |
|---|---|
| 아주 크게 (≈ max-model-len) | 청킹 안 한 것과 같음 |
| 아주 작게 | 한 iteration 토큰이 부족해 GPU를 못 채움 |

> 📌 더 나아가 Prefill과 Decode를 **다른 노드로 분리** → P/D Disaggregation (7장).

---

## 5. Attention · 커널 최적화

### 5.1 MHA → MQA → GQA → MLA

> **결론 먼저**
> 목표는 하나 — **품질은 지키면서 KV Cache를 줄이기.** 모델 아키텍처 수준의 선택이라 **서빙 측에서 바꿀 수 없다** → 모델 고를 때 `config.json` 확인.

```mermaid
flowchart LR
    MHA["MHA<br/>Q마다 KV 1쌍<br/>KV 가장 큼"] --> MQA["MQA<br/>KV 1쌍을 모두 공유<br/>32~64배 절감, 품질 ↓"]
    MQA --> GQA["GQA<br/>그룹마다 KV 공유<br/>절충안 · 현재 주류"]
    GQA --> MLA["MLA (DeepSeek)<br/>KV를 저차원 latent로 압축<br/>필요할 때 복원"]
```

| 방식 | KV 헤드 수 | KV Cache | 예 |
|---|---|---|---|
| MHA | = Q 헤드 수 | 100% | GPT-2, Llama-2-7B |
| GQA | 그룹 수 | Q 헤드 ÷ 그룹 크기 | Llama-3, Qwen2.5 (14 → 2) |
| MQA | 1 | 1 / Q 헤드 수 | PaLM 등 |
| MLA | 압축 latent | 매우 작음 | DeepSeek-V2/V3/R1 |

> 🔭 최신 흐름: Linear Attention 계열(DeltaNet, Kimi Delta Attention)을 주로 쓰고 **중간중간 전역 Attention을 섞는 Hybrid** 구조.

---

### 5.2 Kernel Fusion · FlashAttention

> **결론 먼저**
> 느린 HBM을 **왕복하지 않는 것**이 핵심. 중간 결과를 SRAM · 레지스터 안에서 끝낸다.

```mermaid
flowchart TB
    subgraph NOF["❌ 융합 없음"]
        n1["곱셈"] --> h1[("HBM 쓰기/읽기")] --> n2["덧셈"] --> h2[("HBM 쓰기/읽기")] --> n3["Softmax"]
    end
    subgraph FUS["✅ Kernel Fusion"]
        f1["곱셈 + 덧셈 + Softmax<br/>한 커널, SRAM 안에서"]
    end
```

```mermaid
flowchart LR
    Q["Q 타일"] --> SR["SRAM에서<br/>QKᵀ → Softmax → × V<br/>타일 단위 반복"]
    K["K 타일"] --> SR
    V["V 타일"] --> SR
    SR --> O["출력만 HBM에 기록"]
    X["L×L Attention 행렬"] -. "HBM에 통째로 만들지 않음" .-> SR
```

| 용어 | 한 줄 정의 |
|---|---|
| **Kernel** | GPU에서 실행되는 작은 특화 프로그램 (행렬 곱, Softmax …) |
| **Kernel Fusion** | 여러 연산을 한 커널로 합쳐 메모리 왕복 제거 |
| **FlashAttention** | 하드웨어(메모리 계층)를 인식하는 타일링 Attention. v2·v3에서 H100 활용률 개선 |
| **기타 커널** | FlashInfer, xFormers, Triton(언어) |

> 📌 실무 팁: **엔진 권장 기본값으로 시작**하고, 다른 최적화를 먼저 적용한 뒤 필요할 때 커널을 바꿔본다.

---

### 5.3 PagedAttention

> **결론 먼저**
> KV Cache를 **OS 페이징처럼 고정 크기 블록**으로 나눠 흩어서 저장 → 단편화 제거.

```mermaid
flowchart LR
    subgraph LOG["논리 KV 블록 (요청 1개)"]
        lb0["블록 0"] ~~~ lb1["블록 1"] ~~~ lb2["블록 2"]
    end
    BT["📒 Block Table"]
    subgraph PHY["물리 GPU 메모리"]
        p1["1"] ~~~ p3["3"] ~~~ p7["7"] ~~~ px["… 빈 블록"]
    end
    lb0 --> BT
    lb1 --> BT
    lb2 --> BT
    BT -->|"0 → 7"| p7
    BT -->|"1 → 1"| p1
    BT -->|"2 → 3"| p3
```

| | 기존 (연속 미리 할당) | PagedAttention |
|---|---|---|
| 실제 토큰 저장에 쓰이는 비율 | **20.4% ~ 38.2%** | 낭비 거의 0 |
| 문제 | 내부 · 외부 단편화, 출력 길이 모름 | 필요할 때 블록 단위 할당 |
| 결과 | 동시 요청 수 제한 | **같은 HBM에 더 많은 요청** → 처리량 ↑ |

> 지금은 Continuous Batching과 함께 거의 모든 LLM 서빙 엔진의 **기본값**.

---

## 6. 모델 압축 · 프리픽스 캐싱

### 6.1 압축 3종

```mermaid
flowchart TB
    LLM["🐘 큰 LLM"] --> Q["Quantization<br/>숫자 정밀도 ↓<br/>메모리 · 데이터 이동 ↓"]
    LLM --> D["Distillation<br/>큰 Teacher → 작은 Student<br/>모델 자체가 작아짐"]
    LLM --> P["Pruning<br/>불필요한 가중치 제거<br/>파라미터 ↓"]
    style Q fill:#fde68a,stroke:#b45309
```

> 실용성(쉽고 · 빠르고 · 효과적)에서 **양자화가 압도적** → 집중해서 본다.

---

### 6.2 양자화 기초 — 포맷과 오차

**부동소수점 = 부호 + 지수(범위) + 가수(정밀도)**

| 포맷 | 부호 | 지수 | 가수 | 특징 |
|---|---|---|---|---|
| FP32 | 1 | 8 | 23 | 학습 표준 |
| FP16 | 1 | 5 | 10 | 정밀, 범위 좁음 (최대 65,504) |
| BF16 | 1 | 8 | 7 | FP32와 **범위 같음** → 학습에 안전 |
| FP8 E4M3 | 1 | 4 | 3 | ±448, 가중치 · 활성화용 |
| FP8 E5M2 | 1 | 5 | 2 | ±57,344, 그래디언트용 |
| INT8 / INT4 | 1 | — | 7 / 3 | 지수 없음 → 균일한 간격 |

```mermaid
flowchart LR
    subgraph INT["INT8: 균일 간격"]
        i["|  |  |  |  |  |  |  |"]
    end
    subgraph FP["FP8: 0 근처에 촘촘"]
        f["||||| |  |   |    |"]
    end
```

| 오차 | 원인 | 예 |
|---|---|---|
| **반올림 오차** | 낮은 정밀도로 정확히 표현 못 함 | FP32 7.6 → INT8 8 (오차 0.4) |
| **클리핑 오차** | 표현 범위를 넘음 | FP8 E4M3에서 1,000 → 448 |
| **완화** | **스케일링** (대칭 / 비대칭) | 값 범위를 포맷 범위에 맞춰 압축 |

**양자화가 서빙에 주는 3가지 이득**
1. **모델 크기 ↓** → 더 적은 GPU, 남는 메모리는 KV Cache로
2. **데이터 이동 ↓** → memory-bound Decode 가속
3. **연산 ↑** → 비트 수를 절반으로 줄이면 Tensor Core FLOPS가 대략 2배 (H100: BF16 1,979 → FP8 3,958 TFLOPS)

---

### 6.3 W4A16 vs W8A8

> **결론 먼저**
> **저배치 · 지연 중시 → W4A16**, **고배치 · 처리량 중시 → W8A8 (FP8)**.

| 항목 | W4A16 (weight-only) | W8A8 (weight + activation) |
|---|---|---|
| 모델 크기 · 데이터 이동 | **1/4** | 1/2 |
| 연산 FLOPS | 변화 없음 (역양자화) | **2배** |
| Prefill (compute-bound) | 변화 없음 | **개선** |
| Decode (memory-bound) | **개선 (저배치에 강함)** | 개선 (고배치에 강함) |
| 대표 기법 | GPTQ, AWQ | FP8 (Hopper · Blackwell) |

```mermaid
flowchart TB
    Q1{"모델이 GPU에<br/>안 들어가나?"} -->|"Yes"| W4["W4A16<br/>4배 압축"]
    Q1 -->|"No"| Q2{"배치가 작고<br/>지연이 중요?"}
    Q2 -->|"Yes · 챗봇 · 에이전트"| W4
    Q2 -->|"No · 고배치 처리량"| W8["W8A8 (FP8)"]
    W8 --> Q3{"SLA 충족?"}
    Q3 -->|"Yes"| PUSH["배치를 더 키워 처리량 ↑"]
```

> 실험 (Qwen2.5-7B-Instruct): **저배치**에서 GPTQ W4A16이 원본 대비 지연 · 처리량 약 **300%** 개선, FP8 W8A8은 약 **150%**. **고배치**에서는 W4A16이 원본보다도 느려지고 FP8 W8A8이 우세.

**Weight-only를 빠르게 만드는 혼합 정밀도 커널** — Marlin (Ampere), Machete (Hopper): INT4 × FP16을 역양자화 없이 곱한다.

**그 밖의 양자화**

| 기법 | 한 줄 |
|---|---|
| **KV Cache 양자화** | 메모리 확보 → 배치 ↑. 지연 이득은 **양자화 어텐션 커널**과 함께여야 |
| **GGUF** | 고사양 GPU 없는 환경용 다양한 정밀도 (llama.cpp) |
| **GPT-OSS (MXFP4)** | 양자화된 채로 배포. Blackwell은 FP4 네이티브, Ampere 이하는 지원 부실 |

> ⚠️ 정확도 트레이드오프는 **반드시 벤치마크로 검증**. 대형 모델은 4비트에서도 손실이 작지만, 소형 모델은 크게 무너질 수 있다.

---

### 6.4 증류 · 가지치기

| | 양자화 | 증류 | 가지치기 |
|---|---|---|---|
| 하는 일 | 숫자 정밀도 ↓ | Teacher 출력으로 작은 Student 학습 | 가중치 · 구조 제거 |
| 난이도 | **쉬움** (가중치만 있으면) | 어려움 (학습 비용 · Teacher 전체 접근 필요) | 하드웨어 지원이 관건 |
| 실무 | 가장 먼저 | **이미 공개된 증류 모델이 있으면** 평가 | 가장 덜 쓰임 |

**DeepSeek R1 (671B) vs Distill-Llama-70B** — 파라미터 약 1/10

| 벤치마크 | R1 671B | Distill 70B |
|---|---|---|
| MATH-500 pass@1 | 97.3 | 94.5 |
| GPQA Diamond pass@1 | 71.5 | 65.2 |

> 📌 원칙: **저비용 · 쉬운 해법부터.** 증류 모델이 있으면 먼저 평가, 없으면 양자화.

---

### 6.5 프리픽스 캐싱

> **결론 먼저**
> 요청이 끝나도 KV Cache를 **버리지 않고 남겨둔다.** 같은 앞부분(prefix)을 가진 다음 요청은 그 부분의 Prefill을 건너뛴다 → **TTFT ↓**.

```mermaid
flowchart TB
    ROOT["(root)"] --> HI["'Hi, what is the weather like'"]
    HI --> TD["' today?'  ← Prompt 1"]
    HI --> NW["' now?'  ← Prompt 2 (prefix 재사용)"]
    ROOT --> WH["'What is the weather like today?'  ← Prompt 3 (공유 없음)"]
```

| 구현 | 엔진 | 켜는 법 |
|---|---|---|
| **RadixAttention** | SGLang | 기본 내장 (radix tree, LRU로 정리) |
| **Automatic Prefix Caching** | vLLM | `--enable-prefix-caching` (최신 버전 기본 ON) |

**잘 맞는 유스케이스** — 멀티턴 채팅 (이전 대화가 prefix), 긴 컨텍스트 (같은 시스템 프롬프트 · 문서)

**Best Practice — 변하지 않는 것을 앞에**

```mermaid
flowchart LR
    S["system 프롬프트<br/>(고정)"] --> C["공통 문서<br/>(항상 같은 순서)"] --> U["사용자 질문<br/>(매번 다름)"]
```

> RAG에서 검색된 문서 순서가 요청마다 바뀌면 prefix가 깨진다 → **정렬 규칙을 고정**.

**스케일 아웃하면 생기는 문제** — prefix 캐시는 **인스턴스 로컬**이다. 라운드로빈 · least connection은 캐시를 모른다 → **Cache-aware Router** 로 hit 가능성 높은 인스턴스에 보낸다.

> 히트율이 5%뿐이어도, 그 요청들의 TTFT 개선만으로 켜둘 가치가 있다. 최신 엔진은 켜도 오버헤드가 거의 없다.

---

## 7. 정리 · 과제

### 한 장 요약 — 병목별 처방

```mermaid
flowchart LR
    DIAG["🔍 병목 진단<br/>Roofline · 메모리 계산"] --> MEM["VRAM 부족"]
    DIAG --> BW["Decode memory-bound"]
    DIAG --> CP["Prefill compute-bound"]
    DIAG --> KV["KV Cache 폭증"]
    MEM --> Q4["W4A16 · GQA/MLA 모델"]
    BW --> CB["Continuous Batching · W4A16"]
    CP --> FP8["W8A8 FP8 · Prefix Caching · FlashAttention"]
    KV --> PA["PagedAttention · KV 양자화 · Chunked Prefill"]
```

### 스스로 답해보기

1. Llama-2-7B를 4K 컨텍스트로 서빙할 때, **24GB GPU에서 동시 몇 요청**까지 가능한가? 계산 과정은?
2. Decode가 **배치 크기와 상관없이** memory-bound에서 벗어나기 어려운 이유는? 배칭은 이걸 어떻게 완화하나?
3. Chunked Prefill을 켜면 **TTFT와 ITL은 각각** 어떻게 변하는가? 우리 서비스엔 무엇이 더 중요한가?
4. 우리 워크로드에 **W4A16과 W8A8 중** 무엇을 먼저 시도해야 하나?

### 3주차 과제

- 학습 내용을 블로그 · GitHub 등에 정리하고 링크 공유
- 선택 도전과제
  - vLLM / SGLang에서 `max-num-seqs` · `max-num-batched-tokens` · `max-model-len` 기본값 확인 후 변경 전후 성능 측정
  - Chunked Prefill ON / OFF 비교
  - FlashAttention 2·3·4 정리, 커널 백엔드 바꿔 측정
  - Prefix caching (RadixAttention) ON / OFF 비교, Cache-aware router 적용
  - 증류 모델과 원본 모델 성능 비교

---

[← 2주차](../week02/2w-serving-system-design.md) · [llmops 목차](../README.md)
