## K8s · GPU · AIStor DAY별 점검 체크리스트

RHEL 8/9 베어메탈 위의 K8s 클러스터(일반 Computing · Storage(AIStor) · GPU)를 반입부터 일상 운영까지 단계별로 점검하는 체크리스트.
AIStor · Kubernetes · NVIDIA 공식 설정 가이드(2026-12-15 기준)와 대조해 보완함.

| 파일 | 내용 |
|---|---|
| [K8s_GPU_AIStor_DAY별_점검체크리스트.xlsx](./K8s_GPU_AIStor_DAY별_점검체크리스트.xlsx) | 기준본. 시트: Day 0 · Day 1 · Day 2 · Day 3 · 공식문서_검토 · 요약_현황(수량 집계 수식 · 차트) |
| [checklist.md](./checklist.md) | 엑셀 전체 항목을 마크다운 표로 옮긴 사본 (GitHub에서 바로 보기용) |

### DAY 정의

| DAY | 정의 | 시점 | 항목 수 |
|---|---|---|---|
| Day 0 | 사전 · 반입 감사: 설계 정합성, 반입 하드웨어 · 펌웨어 · BIOS 확인 | 설치 전 1회 | 18 |
| Day 1 | 구축 · 인수 검증: OS 튜닝, K8s · AIStor · GPU 스택 구성, 성능 · Burn-in 검증 후 Go-Live | 구축 시 1회 | 32 |
| Day 2 | 설치 이후 점검: 안정화, 기준선 수립, 운영 절차(재부팅 · 복구 · 패치 · 업그레이드) 검증 | 설치 후 1주 ~ 1개월 (이후 분기 재수행 권장) | 17 |
| Day 3 | 운영 중 일상점검: 운영자가 매일 오전 직접 점검하고 결과(정상/주의/이상) 기록 | 매일 | 29 |

트랙별 수량 (요약_현황 시트와 동일)

| 트랙 | Day 0 | Day 1 | Day 2 | Day 3 | 합계 |
|---|---|---|---|---|---|
| 공통 RHEL | 7 | 9 | 6 | 12 | 34 |
| 일반 Computing | 3 | 3 | 3 | 4 | 13 |
| Storage (AIStor) | 4 | 10 | 4 | 5 | 23 |
| GPU K8s | 4 | 10 | 4 | 8 | 26 |
| 합계 | 18 | 32 | 17 | 29 | 96 |

### 공식문서 검토로 바뀐 점

각 시트 마지막 열 `공식문서 근거`에 `[신규]` · `[수정]` 표시. 전체 28건은 `공식문서_검토` 시트 참고.

- 수정
  - Day 1 AIStor `vm.swappiness` 1 → 0 (AIStor Performance tuning)
  - Day 1 AIStor 드라이브 마운트: by-path 수동 마운트 → K8s는 DirectPV 관리, Linux 직접 설치는 LABEL 기반 fstab (AIStor Storage requirements)
  - Day 2 인증서 항목에 kubelet `rotateCertificates` 확인 추가, 성능 재측정에 `mc support perf` 추가
- 신규 (주요)
  - Day 0: 노드 고유성(MAC · product_uuid), 버전 호환성 매트릭스, etcd 홀수 멤버, AIStor 노드 대칭성 · SSE4.2/AVX2, IOMMU · PCIe ACS
  - Day 1: kube/system-reserved, 보안 기본선(PSS · 감사로그 · Secret 암호화), minio tuned 프로파일, XFS `max_retries=0`, 링버퍼 · RTT, AIStor Operator · 라이선스 · TLS · IDP · SSE · CORS, `mc support diag`, GPU Operator PSA · NFD, Fabric Manager, nvidia-peermem, GPU P2P 매트릭스
  - Day 2: SUBNET 진단 정기 재수행 / Day 3: `dcgmi diag -r 1` 일일 readiness

### 협의 필요

| 항목 | 내용 |
|---|---|
| minio tuned 프로파일 | IPv6와 TCP SYN cookies를 끔 → CNI · 듀얼스택 · 보안 정책 영향 확인 후 적용 |
| auditd 비활성 권고 | RHEL 보안 기준과 충돌 → 비활성 대신 AIStor 드라이브 경로 제외 권장 |
| 커널 6.8 이상 권장 | RHEL 8(4.18) · 9(5.14)는 지원 범위지만 권장 미만 → 신규 구축이면 RHEL 10 검토 여부 결정 |
| 권장 하드웨어 사양 | AIStor 권장(100/400GbE, 64코어, 256GiB)과 현 설계(25GbE 본딩 등) 차이 → 사유 기록 |

### 사용 시 주의

- 명령어의 `<alias>`, `<s3-vip>`, `<alertmanager>`, `<node>` 등은 환경에 맞게 바꿔 사용
- Velero · Kueue 항목은 해당 도구를 쓰는 경우에만 적용
- 노드 재부팅, etcd 복원 리허설, 테스트 Xid 주입(`/dev/kmsg`)은 계획된 작업 창에서만 수행
- 명령어는 공식 문서와 대조했지만 실제 클러스터에서 실행 검증은 하지 않음
