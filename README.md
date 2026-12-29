## devopser

DevOps / 플랫폼 운영 문서 모음.

### 구성

| 폴더 | 내용 |
|---|---|
| [PEP MANUAL](./PEP%20MANUAL) | PEP(Platform Engineering Portal) 사용자 매뉴얼 — 시작하기, K8S 운영·점검, TCPDUMP(캡처·판정·드롭 추적), 업무·문서 |
| [mlpe-study](./mlpe-study) | ML Platform Engineering 스터디 동적 다이어그램 (Archify HTML) |
| [longhorn](./longhorn) | Longhorn 구성 표준 가이드, V2(SPDK)·VM·SAN 이슈 근거 문서(원문 발췌), 노드 트러블슈팅 가이드 (재부팅 후 디바이스명 변경 /dev/sdX 이슈), V2 노드 행 장애 대응·Jenkins 이전·Longhorn 중지 런북 |
| [starrocks](./starrocks) | K8s Operator 기반 StarRocks(shared-data) 운영자·사용자 매뉴얼, 구성 흐름도 |
| [xu-cicd-separation](./xu-cicd-separation) | xu 전용 CI/CD 구축·I 지역 분리 협의 계획서, K8s 서비스 전수 조사·담당자 매핑 가이드, 서비스 인벤토리 수집기(Python) |
| [n9k-ecmp](./n9k-ecmp) | Cisco N9K 사용법과 ECMP 동작 (K8s·Cilium BGP 기준), 다이어그램 스펙 |
| [y1-ai-dataplatform](./y1-ai-dataplatform) | Y1 AI DATAPLATFORM 인프라 아키텍처 설계 제안서(상세 · 요약 · 명령어 포함), 기술 학습 문서, draw.io 그림 25종(Gliffy 호환본 포함), 그림 생성기 · Lake 현행 점검 시트 · 일괄 점검 스크립트 |
| [cilium-bandwidth-manager](./cilium-bandwidth-manager) | Cilium 1.18.4 Bandwidth Manager 적용 및 ETL Job 파드 대역폭 제어 가이드, I 지역 적용 작업 계획서, ETL 개발자 반영 가이드, 구조 흐름도 · 적용 절차 · I 지역 ETL 흐름도 · 개발자 반영 지점 (draw.io) |
| [k8s-ops-guide](./k8s-ops-guide) | K8s 운영 가이드 모음 — K8s · GPU · AIStor DAY별(Day 0~3) 점검 체크리스트(공식문서 대조), 노드 drain 무중단 가이드 (OpenEBS · Fluent Bit · OpenSearch · StarRocks · Airflow 노드 중단 시 동작, 배치 판단, PDB), Archify 다이어그램 |
| [llmops](./llmops) | LLM 서빙 최적화 스터디 주차별 정리 문서 (그림·다이어그램 중심) — 1주차: 모델 서빙 개요·Transformer, 2주차: 서빙 시스템 설계·베스트 프랙티스, 3주차: 병목 분석·필수 최적화 기법 |
| [cilium-lb-troubleshooting](./cilium-lb-troubleshooting) | Cilium 1.18 LB IP 간헐 장애(ETP=Cluster · BGP ECMP · rp_filter) 원인 분석과 점검 명령, 트래픽 흐름 인터랙티브 그림 6종 (ECMP·rp_filter, XDP, LB IP→pod, SNAT vs DSR, masquerade, warp→MinIO AIStor) |
| [architecture/y1-nw-review](./architecture/y1-nw-review) | Y1 네트워크 고도화 검토 요청서 (서버 배치 · Switch · Cilium), 전통 N/W 다이어그램 · Cilium 노드 다이어그램 (draw.io) |
| [PEP-MANUAL](./PEP-MANUAL) | PEP(Platform Engineering Portal) 사용 안내 — 전체 기능 목록, 클러스터·인스펙터·K8S 구축·자동화·업무·관리자 매뉴얼, 문서 관리, 폐쇄망 개발 매뉴얼(화면 그림 포함) |
