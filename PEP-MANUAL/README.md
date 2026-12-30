# PEP-MANUAL

PEP(Platform Engineering Portal) 사용 안내 모음.

| 문서 | 내용 | 읽는 사람 |
|---|---|---|
| [전체 기능과 화면 여는 법](./feature-list.md) | 기능 목록, 첫 로그인, 화면 찾기 | **처음이라면 여기부터** |
| [시작하기](./getting-started.md) | 로그인, 메뉴 찾기, 내 권한 | 모두 |
| [K8S 운영·점검](./1-K8S-운영-점검.md) | 클러스터 상태, 자원, 장애 분석, 노드 일괄 실행 | 클러스터 운영자 |
| [TCPDUMP](./2-TCPDUMP.md) | 통신이 끊기는 구간 찾기 | 클러스터 운영자 |
| [업무·문서](./3-업무-문서.md) | 업무 등록, 주간보고, 시트 | 모두 |
| [클러스터 화면](./k8s-cluster-guide.md) | 노드, 메트릭과 에이전트 설치, 리소스, 설정, 권장 설정 점검, 접근 권한, 콘솔 | 클러스터 운영자 |
| [인스펙터](./k8s-inspector-guide.md) | 점검 그룹 만들기, 정기 실행, AI 진단 | 클러스터 운영자 |
| [K8S 구축](./cluster-build-guide.md) | Kubespray 로 신규 구축, 노드 추가, 업그레이드와 영향 확인, 노드 삭제, 부하 시험, 이력 | 클러스터 운영자 |
| [K8S 인젝터](./k8s-injector-guide.md) | etcd 백업·재시작 같은 작업 등록·실행, 노드 고르기, 정기 실행 | 클러스터 운영자, 관리자 |
| [자동화와 자산](./automation-assets-guide.md) | 플레이북, 스크립트, 마이그레이션, 서버·랙 대장 | 클러스터 운영자 |
| [업무와 지식](./work-knowledge-guide.md) | 멤버별 업무, WBS, AI 도우미, 위키, 알림 | 모두 |
| [관리자 설정](./admin-guide.md) | 클러스터 등록, 계정과 권한, AI·MCP, 백업 | 관리자 |
| [문서 관리 — 기능 소개](./document-management-overview.md) | 무엇을 할 수 있고 어떤 화면이 있는지 | 처음 쓰는 사람, 도입 검토 |
| [문서 관리 — 사용자 매뉴얼](./document-management-guide.md) | 화면을 따라 하는 사용 방법 | 문서를 읽고 쓰는 사람 |
| [폐쇄망 개발 — 개발자 매뉴얼](./airgap-dev-guide.md) | 소스를 복사해 들여와 개발하고, K8S 에 배포하고, 외부 새 버전을 반영하는 방법 | 폐쇄망 안의 개발자 |

> 문서 관리 편 기준: PEP `devops_management` main 에 병합된 화면([#1488](https://github.com/riverjin839/devops_management/pull/1488), v2.51.0 다음 릴리스부터).
> TCPDUMP 편 기준: PEP v2.49.1. 폐쇄망 개발 편 기준: PEP v2.49.2.
> K8S 인젝터 편 기준: PEP v2.58.0. 이보다 낮은 버전에는 메뉴가 없습니다.
> K8S 구축 편 기준: PEP v2.62.1. 신규 구축·노드 추가·노드 삭제 그림은 v2.52.2 화면이라 상단바 모양이 조금 다릅니다.
> 그 밖의 편 기준: PEP v2.62.1.
> 그림의 문서·이름·날짜는 모두 **예시 데이터**이며 실제 운영 데이터가 아닙니다.
