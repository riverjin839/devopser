## Linux tc - netem · tbf 로 지연 · 유실 · 대역 제한 흉내 내기

> **목표** : tc 로 지연·유실·대역 제한을 직접 걸어보고, Cilium 노드에서 어디까지 써도 되는지 선을 긋기

- 출처 : NetBeez 블로그 「How to Use the Linux Traffic Control」(Panagiotis Vouzis, 2017-11), Cilium 문서 Bandwidth Manager
- 기준 버전 : iproute2 v7.3.0 (2026-11 기준 최신 태그), 원문 예시는 2017년 Debian 기준

---

## 1. 개요

tc(traffic control) 는 커널 패킷 스케줄러를 설정하는 iproute2 도구임. 인터페이스마다 큐잉 규칙(qdisc)을 붙여서 나가는 패킷을 세 가지 면에서 조절함.

- 언제 나갈지 : 지연을 넣음 (netem delay)
- 얼마나 빨리 나갈지 : 초당 보낼 양을 제한함 (tbf rate)
- 나갈지 말지 : 버리거나(loss) 비트를 깨뜨리거나(corrupt) 두 번 보냄(duplicate)

<!-- diagram: tc-01-overview.html -->

- 그림 위 = userspace (앱, tc 명령), 아래 = kernelspace (스택, qdisc, 드라이버)
- tc 는 userspace 에서 netlink 로 커널의 qdisc 설정만 바꿈. 패킷 처리는 전부 kernelspace 에서 일어남
- 앱이 보낸 패킷 → 커널 스택 → **qdisc** → 드라이버 TX 큐 → NIC 순서로 나감
- tc 는 이 중 qdisc 자리만 바꿈. 앱 코드는 손대지 않음
- 원문이 다루는 건 두 가지. netem(지연·유실·손상·중복 흉내) 과 tbf(대역 제한)

**tc 는 나가는 쪽(egress) 큐를 바꾸는 도구다. 들어오는 쪽은 한 번 돌려서 나가는 쪽으로 만들어야 함.**

---

## 2. 개념 정리

### 2-1. qdisc 와 명령 구조

| 단어 | 뜻 |
|---|---|
| qdisc | 큐잉 규칙(queuing discipline). 패킷을 언제, 어떤 순서로 내보낼지 정함 |
| add | 규칙이 없을 때 새로 붙임 |
| change | 이미 있는 규칙의 값만 바꿈 |
| del | 규칙 제거. root 를 지우면 기본 qdisc 로 돌아감 |
| dev eth0 | 대상 인터페이스 |
| root | 인터페이스 egress 최상단 자리 |

- 기본 문형 : `tc qdisc <add|change|del|show> dev <IF> root <qdisc> <옵션>`
- 원문은 기본 qdisc 를 pfifo_fast(단순 FIFO) 로 설명함. 커널 기본값은 맞지만, systemd 배포판은 보통 `net.core.default_qdisc = fq_codel` 로 바꿔둠. `tc qdisc show` 로 먼저 확인하는 게 정답
- add 를 두 번 하면 에러남 → 있으면 change, 없으면 add

> 주의 : 규칙은 egress 에만 걸림. 양쪽 노드에 똑같이 200ms 를 걸면 왕복 기준 400ms 가 됨

### 2-2. netem - 회선 상태 흉내

netem(network emulator) 은 지연, 지터, 유실, 손상, 중복을 인위적으로 만드는 qdisc 임.

<!-- diagram: tc-02-netem.html -->

| 옵션 | 예시 | 효과 |
|---|---|---|
| delay | `delay 200ms` | 고정 지연. 원문 ping 12ms → 약 210ms |
| 지터 | `delay 100ms 10ms` | 90~110ms 사이로 흔들림 |
| 상관(correlation) | `delay 100ms 10ms 25%` | 직전 패킷 지연 값에 25% 끌려감 |
| distribution | `distribution normal` | 지터 분포. normal, pareto, paretonormal |
| loss | `loss 10%` | 무작위 유실. 원문 100패킷 ping 에서 11% 측정 |
| corrupt | `corrupt 5%` | 무작위 위치에 1비트 오류 |
| duplicate | `duplicate 1%` | 패킷 중복 전송 |

- 여러 옵션을 한 줄에 같이 쓸 수 있음 (`delay 100ms loss 1%`)
- 유실·손상은 TCP 재전송, UDP 앱 내성 시험에 바로 쓰임

> 주의 : 원격 접속한 인터페이스에 loss 를 크게 걸면 SSH 세션이 끊김. 관리망이 아닌 인터페이스에서 하거나, `sleep 60; tc qdisc del ...` 같은 자동 원복을 먼저 걸어둘 것

### 2-3. tbf - 토큰 버킷 대역 제한

tbf(token bucket filter) 는 일정 속도로 쌓이는 토큰만큼만 패킷을 내보내는 qdisc 임.

<!-- diagram: tc-03-tbf.html -->

| 파라미터 | 원문 값 | 뜻 |
|---|---|---|
| rate | 1mbit | 토큰이 쌓이는 속도 = 장기 평균 최대 속도 |
| burst | 32kbit | 버킷 크기 = 한 번에 몰아 보낼 수 있는 양 |
| latency | 400ms | 큐에서 이 시간 넘게 기다리면 드롭 |

- 원문 iperf 결과 : 제한 전 약 95Mbps → 1mbit 제한 후 약 1.14Mbps
- burst 가 너무 작으면 rate 를 다 못 씀. 고속 회선일수록 burst 를 키워야 함
- latency 대신 `limit`(바이트) 로 큐 길이를 줄 수도 있음. 둘 중 하나만 씀

---

## 3. 실험 흐름

규칙은 넣고, 재고, 통계 보고, 반드시 지움.

<!-- diagram: tc-04-lifecycle.html -->

| 단계 | 명령 | 볼 것 |
|---|---|---|
| 1 확인 | `tc qdisc show dev eth0` | 기존 qdisc (fq_codel, mq, fq 등) |
| 2 추가 | `tc qdisc add dev eth0 root netem delay 100ms` | 에러 없으면 적용 |
| 3 측정 | `ping`, `iperf3` | 목표 값과 비교 |
| 4 조정 | `tc qdisc change dev eth0 root netem delay 100ms 10ms` | 값만 교체 |
| 5 통계 | `tc -s qdisc show dev eth0` | sent, dropped, overlimits, backlog |
| 6 원복 | `tc qdisc del dev eth0 root` | 기본 qdisc 로 복귀 |

- tbf 에서 overlimits 가 계속 오르면 rate 에 걸리고 있다는 뜻임
- netem 과 tbf 를 같이 쓰려면 부모-자식으로 쌓음 (5-2 참고)

---

## 4. 비교 - 비슷한 도구들

| 도구 | 기능 | 장점 | 단점 | 언제 쓰나 |
|---|---|---|---|---|
| netem | 지연·지터·유실·손상·중복 | 회선 품질 흉내를 한 줄로 | 대역 제한은 약함 (rate 옵션은 있음) | 장애·원거리 시나리오 재현 |
| tbf | 단일 속도 제한 | 단순, 예측 쉬움 | 클래스 구분 없음, 멀티큐 NIC 에서 락 경합 | 테스트 노드 하나 속도 제한 |
| htb | 클래스별 대역 분배 | 서비스별 보장·상한 | 설정 복잡, 필터 필요 | 트래픽 종류별 우선순위 |
| fq_codel | 플로우 공정 큐 + 지연 관리 | 버퍼블로트 억제, 무설정 | 속도 제한 기능 없음 | 일반 서버 기본값 |
| fq + EDT (Cilium) | BPF 가 송신 시각 지정, fq 가 그 시각에 송신 | 멀티큐 락 없음, 대규모에 강함 | Cilium 이 관리, 직접 만질 게 아님 | Pod egress 대역 제한 |

- Cilium 은 예전 bandwidth CNI 플러그인(tbf 기반) 대신 EDT 방식을 씀. tbf 는 qdisc 전역 락 때문에 확장성이 떨어진다는 게 이유임

---

## 5. 사용법 예시

### 5-1. 설치와 단일 규칙

```bash
# 원문은 iproute 패키지. 지금 Debian/Ubuntu 패키지명은 iproute2
apt-get install -y iproute2

# 200ms 고정 지연
tc qdisc add dev eth0 root netem delay 200ms

# 지연 + 지터 + 정규분포
tc qdisc change dev eth0 root netem delay 100ms 20ms distribution normal

# 10% 유실
tc qdisc change dev eth0 root netem loss 10%

# 1mbit 대역 제한 (netem 대신)
tc qdisc del dev eth0 root
tc qdisc add dev eth0 root tbf rate 1mbit burst 32kbit latency 400ms

# 통계, 원복
tc -s qdisc show dev eth0
tc qdisc del dev eth0 root
```

### 5-2. netem 과 tbf 쌓기

```bash
# netem(부모) 아래에 tbf(자식) → 지연 100ms + 1mbit 제한
tc qdisc add dev eth0 root handle 1: netem delay 100ms
tc qdisc add dev eth0 parent 1: handle 10: tbf rate 1mbit burst 32kbit latency 400ms
```

### 5-3. ingress 쪽 지연 - ifb 로 돌리기

```bash
# 들어오는 패킷을 ifb0 로 보내고, ifb0 의 egress 에 netem 을 검
modprobe ifb
ip link add ifb0 type ifb && ip link set ifb0 up
tc qdisc add dev eth0 handle ffff: ingress
tc filter add dev eth0 parent ffff: matchall action mirred egress redirect dev ifb0
tc qdisc add dev ifb0 root netem delay 100ms

# 원복
tc qdisc del dev eth0 ingress
ip link del ifb0
```

### 5-4. K8s - Pod 하나에만 지연 걸기

```bash
# 노드에서 대상 컨테이너 PID 찾기 (containerd)
PID=$(crictl inspect --output go-template --template '{{.info.pid}}' <CONTAINER_ID>)

# Pod netns 의 eth0 에만 적용 → 노드 NIC 는 건드리지 않음
nsenter -t $PID -n tc qdisc add dev eth0 root netem delay 100ms loss 1%
nsenter -t $PID -n tc -s qdisc show dev eth0

# 원복
nsenter -t $PID -n tc qdisc del dev eth0 root
```

```yaml
# 대역 제한은 tc 대신 어노테이션으로 (Cilium Bandwidth Manager 활성 시)
apiVersion: v1
kind: Pod
metadata:
  name: bw-test
  annotations:
    kubernetes.io/egress-bandwidth: "100M"   # Pod 송신 100Mbps 상한
spec:
  containers:
    - name: netshoot
      image: nexus.local/nicolaka/netshoot:latest   # 폐쇄망 미러 이미지 (경로는 예시)
      command: ["sleep", "infinity"]
```

---

## 6. 실무에서 확인

<!-- diagram: tc-05-k8s.html -->

### 6-1. Cilium 노드 NIC 에 root qdisc 를 갈아끼우지 않음

- Bandwidth Manager 가 켜져 있으면 Cilium 이 노드 NIC 에 mq + fq 를 깔고, BPF 가 패킷마다 송신 시각(EDT)을 찍음
- 여기에 `tc qdisc add dev bond0 root netem ...` 을 하면 fq 가 사라짐 → Pod 대역 제한이 통째로 풀리고 BBR 페이싱도 깨짐
- 확인 : `kubectl -n kube-system exec ds/cilium -- cilium-dbg status | grep BandwidthManager`, 노드에서 `tc qdisc show dev bond0`

> 주의 : 300+ 노드 운영 클러스터에서 노드 NIC tc 실험은 금지. 지연·유실 재현은 Pod netns(5-4) 또는 전용 테스트 노드에서만

### 6-2. 대역 제한은 어노테이션, 장애 흉내는 netem

| 목적 | 방법 |
|---|---|
| 특정 사용자 Pod 대역 상한 | `kubernetes.io/egress-bandwidth` 어노테이션 |
| 원거리·불량 회선 재현 | Pod netns 에서 netem |
| 노드 전체 속도 제한 | 하지 않음. 필요하면 스위치 QoS 쪽에서 |

- ingress 어노테이션 지원은 버전에 따라 다름. 최신 문서는 지원으로 적혀 있지만 안정판 문서에는 미지원·비권장으로 적힌 시기가 있었음. 운영 버전 문서로 확인 후 사용
- 멀티테넌트 환경이라 사용자가 어노테이션을 마음대로 달 수 있는지가 관건임. 상한 강제가 필요하면 Kyverno·admission 정책으로 값을 고정해야 함

### 6-3. 써먹을 시나리오

- AIStor(S3) 클라이언트 재시도·타임아웃 검증 : 클라이언트 Pod 에 `delay 200ms loss 2%` 걸고 multipart 업로드 실패율 확인
- StarRocks shared-data CN → 오브젝트 스토리지 지연 내성 : CN Pod 에 지연 걸고 쿼리 시간 변화 측정
- ClusterMesh 원격 클러스터(Y지역) 흉내 : 서비스 호출 Pod 에 지연 넣어 global service 타임아웃 값 정하기
- Airflow·Spark 작업의 네트워크 장애 재시도 동작 확인

### 6-4. 폐쇄망 준비물

- iproute2 는 노드 OS 기본 패키지라 별도 반입 불필요. 단 ifb 모듈(`modprobe ifb`) 이 커널에 있는지 확인
- 측정 도구 이미지(netshoot, iperf3) 는 Nexus 에 미러해 둘 것
- 컨테이너 안에서 직접 tc 를 쓰려면 NET_ADMIN 권한이 필요함 → 사용자 네임스페이스에 주지 않음. 운영자가 노드에서 nsenter 로 거는 방식이 안전함

---

## 7. 용어 정리

약자는 `약자(풀네임)` : 뜻 순서로 적음.

- **tc(traffic control)** : 트래픽 제어. 커널 패킷 스케줄러 설정 도구, iproute2 에 포함
- **qdisc(queueing discipline)** : 큐잉 규칙. 인터페이스 큐에서 패킷을 언제, 어떤 순서로 내보낼지 정함
- **root** : 인터페이스 egress 최상단 qdisc 자리
- **netem(network emulator)** : 네트워크 에뮬레이터. 지연·지터·유실·손상·중복을 흉내 내는 qdisc
- **지터(jitter)** : 약자 아님. 패킷마다 지연이 들쑥날쑥한 폭 (100ms ± 10ms 의 10ms)
- **tbf(token bucket filter)** : 토큰 버킷 필터. 토큰이 있을 때만 송신하는 대역 제한 qdisc
- **burst** : 버킷 크기. 한 번에 몰아 보낼 수 있는 양
- **htb(hierarchy token bucket)** : 계층형 토큰 버킷. 클래스 트리로 대역을 나눠 주는 qdisc
- **fq(fair queue)** : 공정 큐. 플로우별로 큐를 나눠 번갈아 보내고, 패킷에 찍힌 송신 시각을 지킴
- **fq_codel(fair queuing controlled delay)** : 공정 큐에 CoDel 을 더한 것. CoDel 은 큐 대기 시간이 길어지면 드롭해서 큐를 짧게 유지함. 많은 배포판 기본값
- **pfifo_fast(packet FIFO, fast)** : 패킷 수 기준 선입선출(FIFO, First In First Out) 큐를 우선순위 3단으로 묶은 qdisc. 커널 기본값
- **mq(multiqueue)** : 멀티큐. NIC 하드웨어 송신 큐마다 자식 qdisc 를 하나씩 붙이는 껍데기 qdisc
- **ifb(intermediate functional block)** : 중간 기능 블록. ingress 패킷을 받아서 egress 처럼 qdisc 를 걸 수 있게 해주는 가상 장치
- **EDT(Earliest Departure Time)** : 가장 이른 송신 시각. BPF 가 패킷에 "이 시각 전엔 보내지 말 것" 을 찍고 fq 가 지킴
- **BPF / eBPF(extended Berkeley Packet Filter)** : 커널 안에서 안전하게 실행되는 작은 프로그램. Cilium 데이터패스의 기반
- **BPF map** : BPF 프로그램과 userspace 가 같이 읽고 쓰는 커널 키-값 저장소. Cilium 은 Pod 별 대역 한도를 여기에 기록함
- **BBR(Bottleneck Bandwidth and Round-trip propagation time)** : 병목 대역과 왕복 시간(RTT, Round-Trip Time)을 재서 보낼 양을 정하는 TCP 혼잡 제어
- **NIC(Network Interface Card)** : 네트워크 카드
- **TX(transmit)** : 송신. TX ring = 드라이버가 NIC 에 넘길 패킷을 담아두는 원형 버퍼
- **netlink / rtnetlink(routing netlink)** : userspace 와 커널이 주고받는 소켓 통로. tc, ip 명령은 rtnetlink 로 커널에 설정을 보냄
- **netns(network namespace)** : 네트워크 네임스페이스. Pod 마다 따로 갖는 인터페이스·라우팅·qdisc 묶음
- **veth(virtual ethernet)** : 가상 이더넷 쌍. 한쪽 끝은 Pod netns, 반대쪽은 노드에 있는 랜선 같은 장치
- **CNI(Container Network Interface)** : 컨테이너 네트워크 플러그인 규격
- **QoS(Quality of Service)** : 서비스 품질. 트래픽 종류별 우선순위·대역 보장
- **NET_ADMIN** : 리눅스 권한(capability) 중 하나. 인터페이스·qdisc 를 바꿀 수 있는 권한
- **overlimits** : 속도 제한에 걸린 횟수. `tc -s` 로 확인
- **userspace / kernelspace** : 앱과 명령이 도는 사용자 영역 / 패킷 처리가 실제로 일어나는 커널 영역

> 주의 : 지터(jitter) 와 JIT(Just-In-Time) 는 다른 개념임. 지터 = 지연이 매번 흔들리는 정도(네트워크 품질 지표), JIT = 코드를 실행 직전에 기계어로 바꾸는 컴파일 방식. 커널에도 BPF JIT 가 있어서 헷갈리기 쉬움. BPF JIT 는 BPF 바이트코드를 CPU 명령으로 바꾸는 컴파일러라 지터와 무관함

---

## 8. 한 장 요약

| 항목 | 핵심 |
|---|---|
| tc | qdisc 를 바꿔 나가는 패킷의 송신 시점(지연)·속도(대역)·전달 여부(유실·손상·중복)를 조절 |
| netem | delay, 지터, loss, corrupt, duplicate 로 불량 회선 재현 |
| tbf | rate 로 평균 속도, burst 로 몰아치기, latency 로 대기 한도 |
| 순서 | show → add → 측정 → change → tc -s → del |
| ingress | ifb 로 돌려서 egress 에 규칙 |
| 우리 환경 | 노드 NIC root 는 Cilium fq 자리, 실험은 Pod netns 에서 nsenter |
| 대역 제한 | tc 대신 egress-bandwidth 어노테이션 (EDT) |

**tc 실험은 Pod 안에서 하고 끝나면 지운다. 노드 NIC 의 qdisc 는 Cilium 몫으로 남겨둠.**

관련 글 : 패킷 구조 · Ingress 성능 저하 진단 런북
