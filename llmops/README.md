## llmops

LLM 서빙 최적화 스터디 정리 문서 (교재: Hands-On LLM Serving and Optimization).

작성 원칙: **그림 · 다이어그램 중심**, **결론 먼저(두괄식)**, 긴 문장 대신 **핵심 용어 정의**. 각 주차 문서는 내부 스터디 **60분** 분량.

| 주차 | 문서 | 범위 | 핵심 키워드 |
|---|---|---|---|
| 1주차 | [모델 서빙 개요와 Transformer 기초](./week01/1w-model-serving-transformer.md) | CH1, CH2 · LLM 기초 | 모델 구성, 서빙 방식 4가지, vLLM, Transformer, KV Cache, Prefill/Decode, Batching |
| 2주차 | [서빙 시스템 설계와 프로덕션 베스트 프랙티스](./week02/2w-serving-system-design.md) | CH3, CH4 | 단일/멀티 모델 서빙, SSE 스트리밍, Triton, 에이전트 · RAG · CAG, 7계층 아키텍처, Ray Serve, SageMaker 6단계, TTFT · ITL · TPS |
| 3주차 | [LLM 서빙의 병목과 필수 최적화 기법](./week03/3w-bottlenecks-and-optimization.md) | CH5, CH6 | GPU 스펙 · 토폴로지, 메모리 계산, Roofline, Continuous Batching, Chunked Prefill, GQA/MLA, FlashAttention, PagedAttention, 양자화, 프리픽스 캐싱 |

### 다이어그램 보기

모든 그림은 [Mermaid](https://mermaid.js.org/)로 작성되어 GitHub에서 바로 렌더링됩니다.
