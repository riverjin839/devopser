# Cilium LB 간헐 장애 분석과 트래픽 흐름 그림

Cilium 1.18.4, Kubernetes v1.36.4(최근 업그레이드), BGP, kube-proxy replacement 환경에서 겪은 문제를 정리했습니다. 증상은 **ETP=Cluster인 LoadBalancer IP로 다른 노드에서 접속하면 10번에 1번꼴로 응답이 없는 것**이었고, 이 문서는 그 원인 분석과 관련 트래픽 흐름 그림을 담고 있습니다.

그림은 [anatomy](https://github.com/wheresryan22/anatomy) 스킬로 만든 인터랙티브 HTML입니다. 파일 하나에 모든 것이 들어 있으므로 브라우저로 바로 열면 됩니다. 그림에 나오는 IP 주소는 설명용 예시입니다.

## 1. 증상

| 관찰 | 의미 |
|---|---|
| 같은 노드에서 테스트하면 정상 | 노드 자신의 접속은 socket-LB가 connect() 시점에 backend로 바꾸므로 NodePort/LB 포워딩 경로를 타지 않음 |
| 다른 노드(같은 구간)에서 `nc -zv <LBIP> <port>` 시 10번에 1번 실패 | 연결(flow)마다 결과가 달라짐 → 라우터 ECMP 해시가 고른 next-hop 중 **일부 노드만 불량** |
| ETP=Local은 정상, ETP=Cluster만 실패 | Cluster에서는 모든 노드가 LB IP를 BGP로 광고하고, Local에서는 backend가 있는 노드만 광고함 → **backend가 없는 노드(신규 노드 또는 cordon된 노드)가 범인일 가능성** |

## 2. 원인 후보와 결론

1. **신규 노드 / cordon(SchedulingDisabled) 노드가 ECMP에 포함됨**
   - cordon을 걸어도 Cilium BGP 광고는 멈추지 않습니다.
   - ETP=Cluster에서는 이런 노드도 다른 노드의 pod로 포워딩해야 합니다.
2. **`net.ipv4.conf.all.rp_filter=1`(strict) 노드 발견** ← 유력
   - 실제로 적용되는 값은 `all`과 인터페이스 값 중 큰 쪽입니다. 그래서 Cilium이 자기 인터페이스에 0을 걸어 둬도 `all=1`이면 무시됩니다.
   - bond0(public, 수신)와 bond1(private, 노드 간)처럼 들어오는 인터페이스와 돌아갈 인터페이스가 다르면 strict 검사에서 조용히 drop됩니다.
3. 업그레이드 부작용 점검 항목
   - kube-proxy DaemonSet이 다시 배포됐는지
   - Node InternalIP가 바뀌었는지
   - BPF LB 맵에 stale backend가 남았는지
   - Cilium 1.18 지원 매트릭스에 k8s 1.36이 포함되는지

### 확인 명령

```bash
# 범인 노드 찾기: 클라이언트에서 LB IP를 노드별로 강제 지정 (같은 서브넷일 때)
for n in <node1IP> <node2IP> ...; do
  sudo ip route replace <LBIP>/32 via $n
  ok=0; for i in $(seq 20); do nc -z -w2 <LBIP> <port> && ok=$((ok+1)); done
  echo "$n : $ok/20"
done
sudo ip route del <LBIP>/32

# rp_filter가 이 패킷을 버리는지 커널에 직접 물어보기
ip route get <LBIP> from <clientIP> iif bond0     # "invalid cross-device link"가 나오면 drop되는 경로
sysctl net.ipv4.conf.all.rp_filter net.ipv4.conf.bond0.rp_filter net.ipv4.conf.bond1.rp_filter
nstat -az TcpExtIPReversePathFilter               # 테스트 중 값이 오르면 확정

# Cilium 장치 / 모드 확인
cilium-dbg status --verbose | grep -iE "Devices|Direct Routing|Mode|Masquerading"
kubectl -n kube-system get ds kube-proxy
```

### 조치

```bash
cat <<EOF > /etc/sysctl.d/99-zz-k8s-rpfilter.conf
net.ipv4.conf.all.rp_filter = 0
net.ipv4.conf.default.rp_filter = 0
EOF
sysctl --system
```

- 노드 프로비저닝(이미지, ansible, CIS 하드닝)에도 같은 값을 반영해 재발을 막습니다.
- 유지보수할 노드는 cordon 전에 BGP 광고에서 먼저 뺍니다. `CiliumBGPClusterConfig`의 nodeSelector에서 라벨로 제외하면 됩니다.

### 패킷 단위 추적 도구

| 도구 | 용도 |
|---|---|
| `nc -p <srcport>` | 출발지 포트 고정 → 같은 ECMP 해시 → 간헐 장애를 재현 가능하게 만듦 |
| `tcpdump` | 어느 노드에 도착했는지 확인 (ingress에서는 tc BPF보다 먼저 캡처되고, XDP drop은 보이지 않음) |
| `hubble observe --verdict DROPPED`, `cilium-dbg monitor --type drop` | Cilium BPF에서 버린 패킷 (rp_filter drop은 커널 스택에서 일어나므로 안 보임) |
| `pwru` | 커널 함수 경로와 drop reason (`SKB_DROP_REASON_IP_RPFILTER`) |
| `perf` (skb:kfree_skb), `dropwatch`, `retis` | 커널 drop 집계 |

## 3. 그림

| 그림 | 내용 | 조작 |
|---|---|---|
| [Fig 1 · BGP ECMP · ETP · rp_filter](./diagrams/fig1-ecmp-etp-rpfilter.html) | 노드 5대 ECMP. node-5(신규, rp_filter=1)가 포워딩 패킷을 drop → 약 1/5 실패 | ETP Cluster/Local, rp_filter 0/1 (`E`/`R`) |
| [Fig 2 · XDP packet path](./diagrams/fig2-xdp-packet-path.html) | NIC 드라이버의 XDP 훅 → DROP / TX / REDIRECT / PASS(skb → tcpdump → tc → netfilter → socket) | XDP on/off (`X`) |
| [Fig 3 · client → LB IP → cn pod](./diagrams/fig3-client-lbip-cn-pod.html) | CiliumLoadBalancerIPPool · sharing-key · ECMP · BPF LB 조회 · cn pod 3개. bond0 수신과 bond1 노드 간 포워딩, Cilium 처리 지점 ①~④ | ETP Cluster/Local (`E`) |
| [Fig 4 · 응답 경로 SNAT vs DSR](./diagrams/fig4-reply-snat-vs-dsr.html) | TCP 연결 하나(SYN → 200 OK)의 구간별 src/dst. 가는 길(`#go`)과 오는 길(`#back`)을 페이지로 나눔 | SNAT/DSR (`D`) |
| [Fig 5 · masquerade on/off](./diagrams/fig5-masquerade-on-off.html) | pod 아웃바운드: masquerade 여부, 라우터의 PodCIDR 경로, 클러스터 안/밖 목적지별 src 변화와 응답 유실 | `M` · `R` · `T`, 가는 길/오는 길 페이지 |
| [Fig 6 · warp → MinIO AIStor](./diagrams/fig6-warp-minio-aistor.html) | 노드 64대 × 드라이브 20, EC 8+3. bond0(S3 요청)와 bond1(shard 11개 분산/수집) 트래픽 비교 | PUT / GET / 혼합 (`O`) |

### 그림별 요점

- **Fig 1**
  - 실패율 ≈ 불량 노드 수 / 광고 노드 수입니다.
  - Local로 바꾸면 backend가 없는 노드가 광고에서 빠져 실패가 사라집니다.
- **Fig 2**
  - XDP에서 끝난 패킷(DROP/TX/REDIRECT)은 skb, tcpdump, tc, netfilter, rp_filter를 하나도 거치지 않습니다.
- **Fig 3**
  - sharing-key로 묶인 서비스는 포트가 겹치지 않아야 하고, ETP도 서로 맞춰 두는 것이 안전합니다.
- **Fig 4**
  - DSR에서는 응답이 node-b의 bond0에서 src=LB IP로 바로 나갑니다.
  - 따라서 상위망의 uRPF, 안티스푸핑, 상태 기반 방화벽 설정을 확인해야 합니다.
- **Fig 5**
  - masquerade를 끄면 상위 라우터가 PodCIDR로 돌아오는 경로(BGP PodCIDR 광고 등)를 알아야 응답을 받을 수 있습니다.
  - `ipv4NativeRoutingCIDR` 안쪽으로 가는 트래픽은 masquerade 설정과 상관없이 SNAT되지 않습니다.
- **Fig 6**
  - PUT 1건에 bond1로 객체의 약 1.375배가 흐르고, GET은 약 1배가 흐릅니다. warp 처리량의 상한은 bond1에서 먼저 걸리기 쉽습니다.
  - 64 × 20 = 1280드라이브는 11로 나눠떨어지지 않으므로, 실제 stripe와 parity는 `mc admin info`로 확인이 필요합니다.
