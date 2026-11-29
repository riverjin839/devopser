## Cilium 아키텍처 - userspace 와 kernelspace 로 나눠 보기

> **목표** : Cilium 구성요소를 userspace(제어) 와 kernelspace(데이터패스) 로 나눠 보고, BPF 프로그램이 만들어져서 패킷에 닿기까지의 길을 한 번에 따라감

- 그림 : AntV Infographic 0.2.20 (hierarchy-structure 템플릿, 위 userspace · 아래 kernelspace)
- 출처 : Cilium 공식 문서 Component Overview, eBPF Datapath Introduction, eBPF Maps, System Requirements (v1.20.5 소스 트리), cilium 레포 `pkg/datapath/loader`
- 기준 버전 : Cilium v1.20.5 (2026-11 기준 최신 태그). 우리 운영 클러스터는 1.18.4

---

## 1. 개요

Cilium 은 eBPF(extended Berkeley Packet Filter) 로 K8s 네트워킹·보안·관측을 처리하는 CNI(Container Network Interface) 임. 구성은 두 층으로 나뉨.

<!-- diagram: cil-ig-01-overview.html -->

- userspace = 판단하고 준비하는 쪽. cilium-agent, operator, CNI 플러그인, Hubble, K8s API
- kernelspace = 실제로 패킷을 처리하는 쪽. BPF 프로그램, BPF map, netdevice
- agent 는 K8s 를 watch 해서 정책·서비스·Pod 정보를 BPF map 에 쓰고, BPF 프로그램을 컴파일해서 커널에 올림
- 패킷이 지나갈 때는 userspace 를 거치지 않음. 커널 안의 BPF 프로그램이 map 을 조회해서 바로 판정함

**제어는 userspace 에서, 패킷 처리는 kernelspace 에서 한다. 그래서 agent 가 잠깐 죽어도 이미 올라간 데이터패스는 계속 돔.**

---

## 2. 개념 정리

### 2-1. 구성요소

| 구성요소 | 영역 | 위치 | 하는 일 |
|---|---|---|---|
| cilium-agent | userspace | 노드마다 1개 (DaemonSet) | K8s 이벤트 watch, BPF 프로그램 컴파일·로드, map 갱신 |
| cilium-dbg | userspace | agent 컨테이너 안 | 같은 노드 agent 의 REST API 조회, BPF map 직접 확인 |
| cilium-operator | userspace | 클러스터에 1벌 | IPAM(IP Address Management), CRD(Custom Resource Definition) 정리 등 클러스터 단위 작업 |
| cilium-cni | userspace | 노드의 CNI 바이너리 | Pod 생성·삭제 때 kubelet 이 호출 → agent API 로 데이터패스 설정 요청 |
| Hubble Server | userspace | agent 에 내장 | BPF 기반 플로우를 gRPC(gRPC Remote Procedure Calls) 로 제공, Prometheus 메트릭 |
| Hubble Relay · UI | userspace | 별도 Deployment | 모든 노드 Hubble Server 를 묶어서 클러스터 전체 플로우 제공 · 서비스 맵 화면 |
| BPF 프로그램 | kernelspace | netdevice·cgroup hook | 패킷마다 정책·LB(Load Balancing)·NAT(Network Address Translation) 처리 |
| BPF map | kernelspace | 커널 메모리 | agent 와 BPF 프로그램이 같이 쓰는 키-값 저장소 |

- 혼동 주의 : `cilium-dbg` = agent 안의 디버그 CLI(Command Line Interface), `cilium` = 클러스터 밖에서 kubeconfig 로 쓰는 설치·관리 CLI
- operator 는 패킷 경로에 없음. 잠깐 죽어도 트래픽은 흐름. 단, 새 Pod IP 할당이 늦어지고 kvstore 모드에서는 heartbeat 가 끊겨 agent 가 재시작할 수 있음

### 2-2. BPF 프로그램이 커널에 올라가는 길

첨부 그림의 윗줄(Source Code → LLVM/clang → Bytecode) 과 가운데(Verifier + JIT) 를 Cilium 기준으로 다시 그린 것임.

<!-- diagram: cil-ig-02-pipeline.html -->

| 단계 | 영역 | 내용 |
|---|---|---|
| 1 소스 | userspace | `bpf_lxc.c`(Pod 쪽), `bpf_host.c`(노드 쪽), `bpf_xdp.c`, `bpf_overlay.c` 등 |
| 2 컴파일 | userspace | agent 가 clang 으로 C → BPF 바이트코드 ELF(Executable and Linkable Format) 생성 |
| 3 템플릿 캐시 | userspace | 같은 설정이면 한 번만 컴파일하고, Pod 별 값(IP, identity 등)만 바꿔 끼워 재사용 |
| 4 Verifier | kernelspace | `bpf()` 시스템콜로 로드 → 무한 루프·잘못된 메모리 접근이 없는지 검사. 실패하면 로드 거부 |
| 5 JIT | kernelspace | JIT(Just-In-Time) 컴파일러가 바이트코드를 CPU 명령(x86, arm64)으로 변환 |
| 6 부착 | kernelspace | netdevice 에 tcx 또는 tc, XDP 로 attach. cgroup 에는 socket hook |
| 7 실행 | kernelspace | 패킷이 올 때마다 네이티브 속도로 실행, BPF map 읽기·쓰기 |

- agent 이미지에 clang 이 들어 있는 이유가 2단계 때문임. 노드 설정(터널 모드, 기능 플래그)에 맞춰 노드에서 직접 컴파일함
- 템플릿 캐시 덕분에 Pod 가 수백 개 떠도 컴파일은 설정 종류 수만큼만 일어남

> 주의 : Verifier 는 커널 버전마다 허용 범위가 다름. 커널을 내리거나 배포판을 바꾸면 같은 Cilium 버전이라도 로드가 실패할 수 있음. agent 로그에서 `verifier` 문자열을 먼저 찾을 것

### 2-3. 패킷이 지나는 hook 지점

첨부 그림의 아랫줄(netdevice → TC Ingress → Network Stack → TC Egress → netdevice) 에 해당함.

<!-- diagram: cil-ig-03-hooks.html -->

| hook | 위치 | Cilium 이 하는 일 |
|---|---|---|
| XDP(eXpress Data Path) | 드라이버 수신 직후, 스택 이전 | prefilter. CIDR(Classless Inter-Domain Routing) map 보고 이상 트래픽 조기 드롭, NodePort 가속 |
| TC Ingress | 스택 초기 처리 후, L3 이전 | L3/L4 정책, 서비스 LB, Pod 로 redirect. veth 호스트 쪽에 붙여 Pod 에서 나가는 트래픽 전부 검사 |
| TC Egress | 송신 직전 | 정책, NAT, 대역 제한(EDT) |
| socket operations | root cgroup | TCP 가 ESTABLISHED 되는 순간 감지, 같은 노드 상대면 가속 대상 지정 |
| socket send/recv | TCP 소켓 send 시점 | 메시지를 상대 소켓으로 바로 넘김 → 같은 노드 통신이 스택을 건너뜀 |
| L7 Policy | userspace Envoy | HTTP 경로·메서드 같은 L7 정책은 Envoy 프록시로 redirect 해서 처리 |

- "TC" 는 앞 글의 tc 와 같은 traffic control 계층임. 단, Cilium 은 qdisc 가 아니라 BPF 프로그램을 TC hook 에 붙임
- 커널이 지원하면 기존 tc 대신 tcx(커널 6.6+) 로 붙임. tcx 를 붙이면 그 인터페이스의 예전 tc 필터 평가는 꺼짐
- `redirect` 점선 = BPF 가 스택을 거치지 않고 다른 인터페이스로 바로 보내는 경로 (bpf_redirect)

### 2-4. 노드 간 상태 전파

<!-- diagram: cil-ig-04-datastore.html -->

| 저장소 | 기본 여부 | 특징 |
|---|---|---|
| K8s CRD | 기본 | CiliumIdentity, CiliumEndpoint, CiliumNode 등으로 상태 공유. 별도 인프라 불필요 |
| etcd (kvstore) | 선택 | 변경 알림·저장이 더 효율적이라 대규모에서 최적화용. K8s etcd 를 같이 쓰거나 전용 etcd 를 둠 |

- 흐름 : 노드 A 에 Pod 생성 → agent A 가 identity 할당·CiliumEndpoint 기록 → 다른 노드 agent 가 watch → 각자 ipcache map 갱신
- 결과적으로 모든 노드의 BPF map 이 "이 IP 는 어떤 identity 인가" 를 알게 되고, 정책 판정은 IP 가 아니라 identity 로 함

---

## 3. 구조 - BPF map 한도

map 은 만들 때 최대 크기가 정해짐. 꽉 차면 새 항목 삽입이 실패함.

| map | 범위 | 기본 한도 | 의미 |
|---|---|---|---|
| Connection Tracking | 노드 | TCP 512k, UDP 256k | 노드당 동시 TCP 연결 512k |
| NAT | 노드 | 512k | NAT 항목 512k |
| Endpoints | 노드 | 64k | 노드당 로컬 endpoint + 호스트 IP 64k |
| IP cache | 노드 | 512k | 전 클러스터 endpoint IP |
| Service LB | 노드 | 64k | 약 3k 개 ClusterIP/NodePort 서비스 |
| Policy | endpoint | 16k | endpoint 당 허용 identity·포트·프로토콜 조합 16k |

- `--bpf-map-dynamic-size-ratio` 를 주면 CT(Connection Tracking)·NAT 같은 큰 map 을 노드 메모리 비율로 자동 산정함
- CT 한도를 직접 늘리면 NAT 한도는 CT(TCP+UDP) 합의 2/3 를 넘으면 안 됨

---

## 4. 비교 - 기존 kube-proxy · iptables 구조와

| 항목 | iptables 기반 (kube-proxy) | Cilium eBPF |
|---|---|---|
| 서비스 LB | 규칙을 순서대로 훑음, 서비스 수에 비례해 느려짐 | map 해시 조회, 서비스 수와 무관하게 일정 |
| 정책 기준 | IP 주소 | identity (라벨 기반) |
| 갱신 | 규칙 전체 재작성 | map 항목 단위 갱신 |
| 관측 | conntrack, 로그 위주 | Hubble 플로우, drop 사유 |
| 단점 | 대규모에서 갱신·조회 비용 | 커널 버전 의존, 디버깅에 BPF 지식 필요 |
| 언제 쓰나 | 소규모, 커널 제약 있는 환경 | 대규모, 정책·관측이 중요한 환경 |

---

## 5. 사용법 예시

### 5-1. 구성 확인 명령

```bash
# agent 상태 요약 (KubeProxyReplacement, BandwidthManager, 호스트 라우팅 모드 등)
kubectl -n kube-system exec ds/cilium -- cilium-dbg status --verbose

# 노드에 올라간 BPF 프로그램과 붙은 위치
kubectl -n kube-system exec ds/cilium -- bpftool net show

# 주요 map 조회
kubectl -n kube-system exec ds/cilium -- cilium-dbg bpf lb list        # 서비스 LB
kubectl -n kube-system exec ds/cilium -- cilium-dbg bpf ipcache list   # IP → identity
kubectl -n kube-system exec ds/cilium -- cilium-dbg bpf ct list global | wc -l   # CT 사용량

# 상태 전파용 CRD
kubectl get ciliumendpoints -A | head
kubectl get ciliumidentities | wc -l
kubectl get ciliumnodes
```

### 5-2. 플로우 관측

```bash
# 특정 네임스페이스 drop 만 보기
hubble observe -n <NAMESPACE> --verdict DROPPED --last 50
```

### 5-3. Helm values (map 크기 · 상태 저장소)

```yaml
# 개념 예시. 운영 values 에 맞춰 키 이름 확인 후 적용
bpf:
  mapDynamicSizeRatio: 0.0025   # 노드 메모리의 0.25% 를 CT·NAT 등 큰 map 에 사용
identityAllocationMode: crd     # 기본. kvstore 로 바꾸면 etcd 설정 필요
```

---

## 6. 실무에서 확인

<!-- diagram: cil-ig-05-myenv.html -->

### 6-1. 300+ 노드에서 볼 숫자

- identity 수 : 사용자 ~1,000명 × 네임스페이스·라벨 조합 → `kubectl get ciliumidentities | wc -l` 을 주기적으로 기록
- CT map 사용량 : StarRocks·Trino·Spark 처럼 연결을 많이 여는 워크로드 노드에서 CT 가 먼저 참. 차면 새 연결이 드롭됨
- Policy map 16k : 네임스페이스마다 정책이 많으면 endpoint 당 조합이 커짐. 넓은 CIDR·포트 범위 정책을 조심

### 6-2. CRD 모드의 API 서버 부담

- CRD 모드에서는 CiliumEndpoint 변경이 전부 K8s API 를 거침. Pod 가 대량으로 생성·삭제되는 Spark·Airflow 배치 시간대에 API 서버·etcd 부하를 같이 봐야 함
- 이 부하가 문제가 되면 kvstore(전용 etcd) 모드가 선택지임. 단, etcd 를 하나 더 운영해야 함

### 6-3. 업그레이드 함정

- 폐쇄망 : cilium, cilium-operator, cilium-envoy, hubble-relay, hubble-ui 이미지를 모두 Nexus 에 미러해야 함. 하나라도 빠지면 일부 기능만 깨짐
- agent 가 재시작되면 BPF 프로그램을 다시 컴파일·로드함. 이미 올라간 데이터패스는 유지되지만, 300+ 노드를 한 번에 돌리면 API 서버 watch 재연결이 몰림 → 롤링 단위를 작게
- 1.18 → 1.20 은 마이너 두 단계라 한 단계씩 올림
- 커널 : 최소 5.10 (RHEL 8 계열은 4.18 백포트). tcx 는 6.6+, netkit 은 6.8+ 라서 노드 커널이 섞여 있으면 노드마다 붙는 방식이 다를 수 있음

> 주의 : 노드 커널 버전이 섞인 상태에서 `cilium-dbg status` 가 노드마다 다르게 나오는 건 정상일 수 있음. 문제를 볼 때는 문제 노드의 커널 버전부터 확인

### 6-4. 장애 볼 때 순서

1. `hubble observe --verdict DROPPED` 로 drop 사유 확인 (정책, CT 가득 참, 라우팅 없음 등)
2. `cilium-dbg status` 로 agent·컨트롤러 실패 여부 확인
3. 정책 문제면 `cilium-dbg bpf ipcache list` 로 상대 IP 의 identity 가 맞게 잡혔는지 확인
4. map 이 가득 찬 문제면 dynamic size ratio 또는 개별 한도 조정

---

## 7. 용어 정리

약자는 `약자(풀네임)` : 뜻 순서로 적음.

- **eBPF(extended Berkeley Packet Filter)** : 커널 안에서 안전하게 실행되는 작은 프로그램. 원래 패킷 필터(tcpdump)용에서 범용으로 확장됨
- **BPF map** : BPF 프로그램과 userspace 가 같이 읽고 쓰는 커널 키-값 저장소
- **CNI(Container Network Interface)** : 컨테이너 네트워크 플러그인 규격. Pod 생성 때 kubelet 이 호출함
- **LLVM(Low Level Virtual Machine)** : 컴파일러 기반 도구 모음. 지금은 약자 뜻보다 프로젝트 이름으로 쓰임. clang 은 LLVM 의 C 언어 프런트엔드
- **ELF(Executable and Linkable Format)** : 리눅스 실행·오브젝트 파일 형식. BPF 오브젝트도 ELF 로 나옴
- **Verifier** : 약자 아님. BPF 프로그램이 커널을 망가뜨리지 않는지 로드 전에 검사하는 커널 기능
- **JIT(Just-In-Time)** : 실행 직전 컴파일. BPF JIT 는 바이트코드를 CPU 명령으로 바꿈
- **XDP(eXpress Data Path)** : 드라이버가 패킷을 받자마자 BPF 를 돌리는 hook. 가장 빠른 지점
- **TC(Traffic Control)** : 커널 트래픽 제어 계층. Cilium 은 여기에 BPF 프로그램을 붙임
- **tcx** : 커널 6.6+ 의 새 TC BPF 부착 방식. 공식 풀네임은 따로 없고 tc 의 확장판이란 뜻으로 씀. 링크 기반이라 여러 프로그램 관리가 쉬움
- **netkit** : 커널 6.8+ 의 veth 대체 장치. BPF 프로그램을 장치 자체에 품어서 Pod 트래픽 경로가 짧아짐
- **veth(virtual ethernet)** : 가상 이더넷 쌍. 한쪽은 Pod, 한쪽은 노드에 있는 랜선 같은 장치
- **IPAM(IP Address Management)** : Pod IP 대역 할당 관리
- **CRD(Custom Resource Definition)** : K8s 사용자 정의 리소스. Cilium 은 상태 공유에 씀
- **identity** : 같은 라벨 묶음에 붙는 숫자 ID. 정책은 IP 대신 이 숫자로 판정함
- **ipcache** : IP → identity 대응표 BPF map
- **CT(Connection Tracking)** : 연결 상태 추적 테이블
- **NAT(Network Address Translation)** : 주소 변환
- **LB(Load Balancing)** : 부하 분산
- **CIDR(Classless Inter-Domain Routing)** : `10.0.0.0/8` 같은 IP 대역 표기
- **EDT(Earliest Departure Time)** : 패킷에 가장 이른 송신 시각을 찍어 대역을 제한하는 방식
- **gRPC(gRPC Remote Procedure Calls)** : 구글이 만든 RPC 프레임워크. 약자 첫 글자가 자기 이름을 가리키는 재귀 약자임
- **CLI(Command Line Interface)** : 명령줄 도구
- **Envoy** : 약자 아님. Cilium 이 L7 정책에 쓰는 userspace 프록시

---

## 8. 한 장 요약

| 항목 | 핵심 |
|---|---|
| userspace | agent·operator·CNI·Hubble 이 K8s 를 보고 판단·준비 |
| kernelspace | BPF 프로그램과 map 이 패킷마다 판정 |
| 로드 경로 | C 소스 → clang → ELF 템플릿 → Verifier → JIT → tcx·tc·XDP 부착 |
| hook | XDP(수신 직후), TC Ingress·Egress, socket, L7 은 Envoy |
| 상태 전파 | 기본 CRD, 대규모 최적화는 etcd |
| map 한도 | CT 512k, Policy 16k, 동적 비율로 조정 |
| 우리 환경 | identity 수·CT 사용량 기록, 이미지 전부 미러, 롤링 작게, 커널 버전 확인 |

**판단은 userspace 가, 처리는 kernelspace 가 한다. 그래서 장애를 볼 때도 agent 상태와 BPF map 상태를 따로 봐야 함.**

관련 글 : Linux tc · Cilium Maglev · Cilium native routing
