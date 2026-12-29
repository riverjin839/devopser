# 전체 기능과 화면 여는 법

[← 목차](./README.md)

PEP 에 어떤 기능이 있고 어디서 여는지 한 장에 모았습니다. 사용법은 오른쪽 「설명」을 따라가세요.

## 1. 처음 로그인하면

![내 정보 등록](./images/profile.png)

처음 한 번 **내 정보 등록** 창이 뜹니다. 이메일·IP 주소·좌석 위치를 넣고 **등록**을 누르면 다시 묻지 않습니다. 관리자가 만든 임시 비밀번호라면 비밀번호도 먼저 바꿉니다.

## 2. 화면 찾기

![화면 검색](./images/command-palette.png)

**Ctrl+K**(맥은 ⌘K)를 누르고 아래 표의 화면 이름을 치면 바로 열립니다. 클러스터 이름으로도 찾습니다.
이름이 나오지 않으면 관리자가 그 화면을 꺼 둔 것입니다.

## 3. 기능 목록

### 클러스터

왼쪽 메뉴 **K8S 운영**에서 클러스터 이름을 누르면 아래 탭이 나옵니다.

| 기능 | 하는 일 | 여는 곳 | 설명 |
|---|---|---|---|
| 상태 | 지금 문제와 최근 점검 | 상태 | [K8S 운영·점검](../PEP%20MANUAL/1-K8S-운영-점검.md) |
| 노드 | 노드 상태, 랙 위치, 유지보수 | 노드 | [클러스터 화면](./k8s-cluster-guide.md#1-노드) |
| 메트릭 | 노드의 CPU·메모리·디스크 등 | 메트릭 | [클러스터 화면](./k8s-cluster-guide.md#2-메트릭) |
| 상세 관리 | 파드·디플로이먼트 등 리소스 조회와 변경 | 상세 관리 | [클러스터 화면](./k8s-cluster-guide.md#3-상세-관리) |
| 변경 | 무엇이 언제 바뀌었나 | 변경 | [클러스터 화면](./k8s-cluster-guide.md#4-변경) |
| 자원 | 요청량과 실제 사용량 | 자원 | [K8S 운영·점검](../PEP%20MANUAL/1-K8S-운영-점검.md) |
| 서비스 구성 | etcd·kubelet·Cilium 등의 설정 값과 버전 | 구성 | [클러스터 화면](./k8s-cluster-guide.md#5-서비스-구성) |
| 접근 권한 | 개발자용 kubeconfig 발급·회수 | 구성 | [클러스터 화면](./k8s-cluster-guide.md#6-접근-권한) |
| 노드 라벨 · 노드 이미지 | 라벨 편집, 받아 둔 이미지 확인과 배포 | 구성 | [클러스터 화면](./k8s-cluster-guide.md#7-노드-라벨과-노드-이미지) |
| GitLab | 점검·메트릭 정의를 MR 로 관리 | 구성 | [클러스터 화면](./k8s-cluster-guide.md#8-gitlab) |
| k9s · SSH · etcdctl · Ansible | 브라우저에서 바로 쓰는 콘솔 | 콘솔 | [클러스터 화면](./k8s-cluster-guide.md#9-콘솔) |

### 점검

왼쪽 메뉴 **K8S 점검**에서 엽니다.

| 기능 | 하는 일 | 설명 |
|---|---|---|
| 인스펙터 | 점검 항목을 묶어 실행하고 정기 실행까지 | [인스펙터](./k8s-inspector-guide.md) |
| AI 진단 · 장애 분석 | 점검 결과와 로그에서 원인 후보를 찾음 | [인스펙터](./k8s-inspector-guide.md#7-ai-진단) |
| TCPDUMP | 통신이 끊기는 구간 찾기 | [TCPDUMP](../PEP%20MANUAL/2-TCPDUMP.md) |

### 구축

왼쪽 메뉴 **K8S 구축**에서 엽니다.

| 기능 | 하는 일 | 설명 |
|---|---|---|
| 신규 구축 | Kubespray 로 K8S 설치, 구성은 GitLab 브랜치에 저장 | [K8S 구축](./cluster-build-guide.md#2-신규-구축) |
| 노드 추가 · 업그레이드 · 노드 삭제 | 쓰고 있는 클러스터 작업 | [K8S 구축](./cluster-build-guide.md#4-노드-추가) |

### 자동화와 자산

| 화면 이름 (Ctrl+K) | 하는 일 | 설명 |
|---|---|---|
| 배치잡 | 반복 작업 등록과 예약 실행 | [자동화·자산](./automation-assets-guide.md#1-배치잡) |
| Ansible 플레이북 | 플레이북 등록·실행·이력 | [자동화·자산](./automation-assets-guide.md#2-ansible-플레이북) |
| 스크립트 라이브러리 | 스크립트 저장, 버전, 시험 실행 | [자동화·자산](./automation-assets-guide.md#3-스크립트-라이브러리) |
| NS 마이그레이션 | 네임스페이스를 다른 클러스터로 옮기기 | [자동화·자산](./automation-assets-guide.md#4-ns-마이그레이션) |
| 노드 일괄 실행 | 여러 노드에 같은 명령 | [K8S 운영·점검](../PEP%20MANUAL/1-K8S-운영-점검.md) |
| 클러스터 관리 | 클러스터 목록과 네트워크 대역 | [자동화·자산](./automation-assets-guide.md#5-클러스터-관리) |
| 노드 서버스펙 · DC 인벤토리 | 서버 사양과 랙·스위치 배치 | [자동화·자산](./automation-assets-guide.md#6-서버와-데이터센터) |
| 공통 서비스 · LAKE 서비스 · NFS 모니터링 | 함께 쓰는 서비스의 설정과 상태 | [자동화·자산](./automation-assets-guide.md#7-함께-쓰는-서비스) |
| 클러스터 링크 · CIDR 계산기 · mc 클라이언트 | 작은 도구 | [자동화·자산](./automation-assets-guide.md#8-작은-도구) |

### 업무와 지식

| 화면 이름 (Ctrl+K) | 하는 일 | 설명 |
|---|---|---|
| 업무 관리 · 주간보고 · 시트 | 업무 등록, 보고서, 엑셀 편집 | [업무·문서](../PEP%20MANUAL/3-업무-문서.md) |
| 오늘 할 일 · 스프린트 · 멤버별 업무 · WBS | 일정과 진행 상황 보기 | [업무·지식](./work-knowledge-guide.md) |
| 워크플로 | 절차를 그림으로 정리 | [업무·지식](./work-knowledge-guide.md#5-워크플로) |
| Jira Excel 가져오기 | Jira 이슈를 업무로 옮기기 | [업무·지식](./work-knowledge-guide.md#6-jira-excel-가져오기) |
| 문서 관리 | 문서 찾기·쓰기·템플릿 | [문서 관리](./document-management-guide.md) |
| LLM 위키 · AI 도우미 | 사내 문서를 근거로 묻고 정리 | [업무·지식](./work-knowledge-guide.md#7-ai-도우미) |
| 차트메이커 | Grafana 에 없는 차트 9종 | [업무·지식](./work-knowledge-guide.md#9-차트메이커) |

### 관리자

| 기능 | 설명 |
|---|---|
| 계정, 클러스터 권한, 화면 공개 범위, AI·알림 연동, 백업 | [관리자 설정](./admin-guide.md) |
