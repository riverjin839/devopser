# K8s · GPU · AIStor DAY별 점검 체크리스트 (전체 항목)

원본: [K8s_GPU_AIStor_DAY별_점검체크리스트.xlsx](./K8s_GPU_AIStor_DAY별_점검체크리스트.xlsx) 에서 생성. 엑셀이 기준본임.

## Day 0

> DAY 0 점검 체크리스트 — 아키텍처 설계 정합성 및 반입 하드웨어 감사

| NO | 구분 | 점검항목 | 명령어 | 기준조건 | 공식문서 근거 |
|---|---|---|---|---|---|
| 1 | 공통 RHEL | OS 버전 및 릴리스 고정 확인 | `cat /etc/redhat-release && subscription-manager release --show` | RHEL 8.x 또는 9.x 표준 릴리스 일치 (폐쇄망 로컬 Repo 버전 고정) | AIStor 공식: Software 체크리스트 / NVIDIA 공식: GPU Operator Platform Support |
| 2 | 공통 RHEL | 커널 및 kernel-devel/headers 일치 | `KVER=$(uname -r); rpm -q kernel-devel-${KVER} kernel-headers-${KVER}` | 실행 중인 커널과 kernel-devel, kernel-headers 패키지 버전 100% 일치 | NVIDIA 공식: GPU Operator Getting Started |
| 3 | 공통 RHEL | NTP(chronyd) 시간 동기화 상태 | `chronyc tracking` | Leap status : Normal, System time offset < 10ms (etcd 쿼럼 안정성 확보) | K8s 공식: etcd 운영 / AIStor 공식: Software 체크리스트 |
| 4 | 공통 RHEL | UEFI Secure Boot 정책 확인 | `mokutil --sb-state` | 클러스터 표준 정책에 따라 Disabled 통일 또는 MOK 서명 키 사전 등록 | - |
| 5 | 공통 RHEL | BMC/IPMI 원격 관리 및 BIOS 펌웨어 확인 | `ipmitool mc info && dmidecode -s bios-version` | OOB 관리망 통신 정상, 동일 노드군 간 BIOS/BMC 펌웨어 버전 통일 | - |
| 6 | 공통 RHEL | 노드 고유성(hostname / MAC / product_uuid) | `hostname; ip -br link \| awk '{print $1,$3}'; cat /sys/class/dmi/id/product_uuid` | 전 노드 hostname·MAC·product_uuid 중복 0건 (중복 시 kubeadm 노드 식별 실패) | [신규] K8s 공식: kubeadm 설치 요건 |
| 7 | 공통 RHEL | 버전 호환성 매트릭스 확정 (K8s·containerd·GPU Operator·AIStor) | `kubeadm version; containerd --version; helm search repo nvidia/gpu-operator --versions \| head -n 3` | GPU Operator 지원 범위 안의 조합으로 고정 (예: v26.7 = K8s 1.33~1.37, containerd 2.0~2.4, RHEL 8/9). AIStor 릴리스 노트도 함께 확인 | [신규] NVIDIA 공식: GPU Operator Platform Support / AIStor 공식: Software 체크리스트 |
| 8 | 일반 Computing | CPU 코어 및 NUMA 토폴로지 확인 | `lscpu \| grep -E 'Model name\|CPU\(s\)\|NUMA node'` | 설계 스펙(vCPU 수량, 소켓별 NUMA 밸런스) 일치 및 하이퍼스레딩 정책 확인 | - |
| 9 | 일반 Computing | 노드 풀 분리 및 전용 Taint/Label 설계 | `kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints` | Control Plane / Infra / Worker 풀 분리 및 시스템 파드 전용 Taint 반영 | - |
| 10 | 일반 Computing | Control Plane / etcd 멤버 수량 및 버전 | `kubectl get nodes -l node-role.kubernetes.io/control-plane; etcdctl version` | etcd 멤버 홀수 구성(운영 5대 권장), etcd 3.5.11 이상 (설계서 기준) | [신규] K8s 공식: etcd 운영 |
| 11 | Storage (AIStor) | 하드웨어 RAID 비활성화(JBOD/HBA 직통) 확인 | `lsblk -d -n -o NAME,VENDOR,MODEL,TRAN` | PERC/MegaRAID 등 HW RAID 볼륨 0건, HBA/JBOD 직통 NVMe 노출 | AIStor 공식: Storage requirements |
| 12 | Storage (AIStor) | AIStor용 NVMe 수량 및 영구 경로(by-path) 확인 | `ls -1 /dev/disk/by-path/*-nvme-* \| grep -v part` | OS 루트 디스크 제외 데이터용 NVMe 최소 4개 이상 및 by-path 영구 경로 존재 | AIStor 공식: Storage requirements |
| 13 | Storage (AIStor) | 프론트엔드/백엔드 NIC 링크 및 L4 분산 경로 | `ethtool <nic> \| grep -E 'Speed\|Link detected'` | 25GbE/100GbE 듀얼 본딩 Link detected: yes, BGP ECMP/Maglev L4 분산 확보 | - |
| 14 | Storage (AIStor) | 노드 간 하드웨어 대칭성 및 CPU 명령어 셋 | `lscpu \| grep -E 'Model name\|^CPU\(s\)'; lscpu \| grep -o -E 'sse4_2\|avx2' \| sort -u; free -g; lsblk -d -o NAME,SIZE,MODEL` | 전 노드 CPU·RAM·드라이브(수량·용량·모델)·OS 동일, sse4_2·avx2 지원, 노드당 물리 코어 8개 이상 (권장: 단일 소켓 64코어 이상, 256GiB 이상) | [신규] AIStor 공식: System tuning 체크리스트 / AIStor 공식: Hardware requirements |
| 15 | GPU K8s | NVIDIA GPU PCIe 인식 및 장착 수량 확인 | `lspci -nn \| grep -iE '10de:.*(0300\|0302)'` | 노드 스펙과 동일한 GPU 수량(예: 8장) 인식, PCIe Gen4/Gen5 x16 협상 | NVIDIA 공식: GPU Operator Platform Support |
| 16 | GPU K8s | 고속 패브릭(IB/RoCEv2) HCA 인식 확인 | `lspci \| grep -iE 'Mellanox\|Infiniband'` | Rail-optimized 설계 수량만큼 HCA 포트 인식 (예: GPU 1장당 전용 1포트) | - |
| 17 | GPU K8s | 랙 전력(PDU) 및 냉각 여유 용량 확인 | `ipmitool sdr type Temperature; ipmitool dcmi power reading` | 노드 최대 TDP 동시 부하 시 랙 PDU 용량의 80% 이내, 흡배기 온도 정상 | - |
| 18 | GPU K8s | IOMMU 모드 및 PCIe ACS 설정 (BIOS/커널) | `cat /proc/cmdline; dmesg \| grep -iE 'iommu\|dmar\|default domain'; lspci -vvv \| grep ACSCtl` | IOMMU 비활성 또는 iommu=pt (Default domain: Translated 아님), PCIe 스위치 ACS SrcValid- (GPU P2P·GPUDirect 경로 확보) | [신규] NVIDIA 공식: NCCL GPU Troubleshooting / AIStor 공식: Performance tuning |

## Day 1

> DAY 1 점검 체크리스트 — OS 튜닝, 스택 구성 및 Go-Live 인수 검증

| NO | 구분 | 점검항목 | 명령어 | 기준조건 | 공식문서 근거 |
|---|---|---|---|---|---|
| 1 | 공통 RHEL | Swap 영구 비활성화 및 유닛 마스크 | `swapon --show && systemctl is-enabled swap.target` | 출력 없음(Swap 0B) 및 swap.target masked 상태 | K8s 공식: kubeadm 설치 요건 / AIStor 공식: System tuning 체크리스트 |
| 2 | 공통 RHEL | 필수 커널 모듈(overlay, br_netfilter) 로드 | `lsmod \| grep -E 'overlay\|br_netfilter'` | overlay, br_netfilter 두 모듈 모두 커널에 상주 | - |
| 3 | 공통 RHEL | 공통 sysctl 네트워크/파일디스크립터 적용 | `sysctl net.ipv4.ip_forward fs.file-max net.netfilter.nf_conntrack_max` | ip_forward=1, file-max>=2097152, nf_conntrack_max>=1048576 | K8s 공식: Container Runtimes |
| 4 | 공통 RHEL | NetworkManager CNI 가상 인터페이스 격리 | `nmcli device status \| grep -E 'cilium\|lxc\|veth\|cali'` | CNI 가상 인터페이스가 모두 unmanaged 상태로 표시 | - |
| 5 | 공통 RHEL | containerd cgroup v2(SystemdCgroup) 정합성 | `grep -E 'SystemdCgroup' /etc/containerd/config.toml` | SystemdCgroup = true 설정 적용 및 containerd active 상태 | K8s 공식: Container Runtimes |
| 6 | 공통 RHEL | SELinux 및 방화벽(firewalld) 정책 적용 | `getenforce && systemctl is-active firewalld` | Permissive(또는 표준 container-selinux) 및 K8s/CNI 포트 통신 정상 | - |
| 7 | 공통 RHEL | K8s 코어 노드 및 CNI/CoreDNS 기동 확인 | `kubectl get nodes -o wide && kubectl get pods -n kube-system` | 전 노드 Ready, CNI·CoreDNS·kube-proxy 파드 전체 Running(1/1) | - |
| 8 | 공통 RHEL | 시스템 자원 예약 (kube-reserved / system-reserved) | `grep -A4 -E 'kubeReserved\|systemReserved\|enforceNodeAllocatable' /var/lib/kubelet/config.yaml` | kubeReserved·systemReserved 값 설정, enforceNodeAllocatable에 pods 포함 (OS·kubelet 자원 고갈 방지) | [신규] K8s 공식: Reserve Compute Resources |
| 9 | 공통 RHEL | 클러스터 보안 기본선 (PSS·RBAC·감사로그·Secret 암호화) | `kubectl get ns -L pod-security.kubernetes.io/enforce; grep -E 'audit-log-path\|encryption-provider-config\|anonymous-auth' /etc/kubernetes/manifests/kube-apiserver.yaml` | 전 네임스페이스에 Pod Security Standards 적용(gpu-operator 등 예외는 privileged로 명시), 감사로그·Secret 암호화 활성, cluster-admin 바인딩 최소화 | [신규] K8s 공식: Security Checklist / NVIDIA 공식: GPU Operator Getting Started |
| 10 | 일반 Computing | RHEL 커널 성능 프로파일 적용 | `tuned-adm active` | Current active profile: throughput-performance | - |
| 11 | 일반 Computing | 클러스터 내부 DNS 응답 지연 검증 | `kubectl run -it --rm dns-test --image=busybox:1.36 -- nslookup kubernetes.default` | 10ms 이내 정상 도메인 질의 응답 (NXDOMAIN/타임아웃 0건) | - |
| 12 | 일반 Computing | kubelet Eviction 임계치 및 CPU 정책 확인 | `grep -E 'evictionHard\|cpuManagerPolicy' /var/lib/kubelet/config.yaml` | memory.available 임계치 설정 및 필요 시 cpuManagerPolicy: static 일치 | K8s 공식: Reserve Compute Resources |
| 13 | Storage (AIStor) | 스토리지 커널 가상메모리 및 NVMe 스케줄러 | `sysctl vm.swappiness vm.dirty_ratio && cat /sys/block/nvme*/queue/scheduler` | vm.swappiness=0 (AIStor 공식 권고, 기존 1에서 변경), dirty_ratio=15 (내부 기준), NVMe 스케줄러 [none] 적용 | [수정] AIStor 공식: Performance tuning |
| 14 | Storage (AIStor) | AIStor 드라이브 XFS 포맷 및 마운트 방식 | `kubectl directpv list drives && findmnt -t xfs -o SOURCE,TARGET,OPTIONS` | K8s: DirectPV가 드라이브를 XFS로 포맷·마운트 관리(수동 fstab 금지). Linux 직접 설치 시: LABEL 기반 fstab, noatime 적용 (ext4·RAID·LVM 금지) | [수정] AIStor 공식: Storage requirements / AIStor 공식: Deploy on Kubernetes |
| 15 | Storage (AIStor) | AIStor S3 처리량(warp) 및 장애 힐링 검증 | `warp mixed --host=<s3-vip>:9000 --access-key=<ak> --secret-key=<sk> --duration=5m` | 목표 GET/PUT 대역폭 충족, 디스크 1개 탈락 시 S3 무중단 및 자동 힐링 완료 | AIStor 공식: System tuning 체크리스트 |
| 16 | Storage (AIStor) | AIStor tuned 프로파일 (CPU governor·THP·네트워크 sysctl) | `tuned-adm active; cat /sys/kernel/mm/transparent_hugepage/enabled; cpupower frequency-info -p` | minio tuned 프로파일 또는 동등 설정 적용, THP [madvise], governor performance. 주의: 이 프로파일은 IPv6와 TCP SYN cookies를 끄므로 CNI·듀얼스택 영향 사전 협의 | [신규] AIStor 공식: Performance tuning / AIStor 공식: System tuning 체크리스트 |
| 17 | Storage (AIStor) | XFS 오류 재시도 비활성 (max_retries) | `cat /sys/fs/xfs/*/error/metadata/{EIO,ENOSPC,default}/max_retries` | AIStor 데이터 드라이브 전체 max_retries=0 (기본 -1은 무한 재시도로 장애 드라이브에서 I/O hang 유발), 재부팅 후 유지(udev/tuned 스크립트) | [신규] AIStor 공식: Storage requirements / AIStor 공식: System tuning 체크리스트 |
| 18 | Storage (AIStor) | NIC 링버퍼 최대화 및 노드 간 지연 | `ethtool -g <nic>; ping -c 20 <peer-node>` | RX/TX Current = Pre-set maximum, 노드 간 RTT 10ms 미만. RoCE 사용 시 PFC·DCQCN·ECN 종단 간 활성 | [신규] AIStor 공식: System tuning 체크리스트 / AIStor 공식: Performance tuning |
| 19 | Storage (AIStor) | 간섭 서비스 제거 및 파일 디스크립터 한도 | `systemctl is-active auditd mlocate-updatedb.timer plocate-updatedb.timer clamd@scan 2>/dev/null; kubectl exec -n <aistor-ns> <aistor-pod> -- sh -c 'ulimit -n'` | updatedb·백신 비활성 또는 AIStor 드라이브 경로 제외, auditd는 보안정책과 협의해 경로 제외, AIStor 프로세스 nofile 65536 이상 | [신규] AIStor 공식: Software 체크리스트 / AIStor 공식: System tuning 체크리스트 |
| 20 | Storage (AIStor) | AIStor Operator·라이선스·TLS 적용 | `kubectl get pods -n aistor && curl -skI https://<s3-vip>:9000/minio/health/live` | adminjob-operator, object-store-operator Running, 유효 라이선스 적용(미적용 시 S3 차단), S3 엔드포인트 TLS 1.2 이상 | [신규] AIStor 공식: Deploy on Kubernetes / AIStor 공식: Security 체크리스트 |
| 21 | Storage (AIStor) | AIStor 보안 설정 (IDP·정책·SSE·CORS) | `mc admin policy ls <alias>; mc encrypt info <alias>/<bucket>; mc admin config get <alias> api \| grep cors` | LDAP/OIDC 연동 및 그룹 정책 정의, 버킷 SSE(KMS) 적용, cors_allow_origin을 실제 origin으로 명시(* 금지) | [신규] AIStor 공식: Security 체크리스트 |
| 22 | Storage (AIStor) | SUBNET 진단 보고서 검증 (mc support diag) | `mc support diag <alias>  (폐쇄망: --airgap 옵션으로 파일 생성 후 업로드)` | SUBNET 진단 전 항목 Pass, 남은 Warning 해소 후 운영 전환 | [신규] AIStor 공식: System tuning 체크리스트 |
| 23 | GPU K8s | RHEL 기본 nouveau 드라이버 영구 차단 | `lsmod \| grep nouveau; cat /etc/modprobe.d/blacklist-nouveau.conf` | lsmod 출력 없음(미로드) 및 blacklist nouveau 등록 완료 | NVIDIA 공식: GPU Operator Getting Started |
| 24 | GPU K8s | NVIDIA GPU/Network Operator 기동 및 토폴로지 | `nvidia-smi topo -m && kubectl get pods -n gpu-operator` | GPU Operator 파드 전체 Running, GPU 간 NVLink(NV18 등) 풀 연결 | NVIDIA 공식: GPU Operator Getting Started |
| 25 | GPU K8s | RDMA(IB/RoCE) 링크 및 MTU(Jumbo Frame) 확인 | `ibstat \| grep -E 'State:\|Physical state:\|Rate:'` | 전 포트 State: Active, Physical state: LinkUp, MTU 4200/9000 일치 | - |
| 26 | GPU K8s | 단일 노드 DCGM 하드웨어 정밀 진단 | `dcgmi diag -r 3` | 모든 진단 항목(Memory, PCIe, Targeted Stress 등) Pass, DBE 0건 | NVIDIA 공식: DCGM Diagnostics |
| 27 | GPU K8s | 멀티노드 Pairwise 및 전체 NCCL 집합통신 검증 | `mpirun -np 16 --hostfile hosts all_reduce_perf -b 8 -e 16G -f 2 -g 1` | 이론 대역폭 대비 80~90% 이상 도달, 특정 노드 저하(Straggler) 0건 | NVIDIA 공식: NCCL GPU Troubleshooting |
| 28 | GPU K8s | GPUDirect Storage(GDS) 및 전수 Burn-in 검증 | `gdscheck -p && gdsio -D /mnt/aistor -d 0 -w 4 -s 10G -i 1M -x 0 -I 1` | nvidia-fs 직통 I/O 정상, 12~24h Burn-in 중 Thermal Throttling 및 Xid 0건 | - |
| 29 | GPU K8s | GPU Operator 사전 요건 (PSA·NFD 중복) | `kubectl get ns gpu-operator --show-labels; kubectl get pods -A \| grep -i node-feature-discovery` | gpu-operator 네임스페이스 pod-security enforce=privileged, NFD는 한 벌만 기동 (기존 NFD가 있으면 Operator의 NFD 배포 비활성) | [신규] NVIDIA 공식: GPU Operator Getting Started |
| 30 | GPU K8s | NVIDIA Fabric Manager 기동 (NVSwitch 기반 HGX/DGX) | `systemctl is-active nvidia-fabricmanager; nvidia-smi -q \| grep -iA2 'Fabric'` | HGX/DGX 노드는 nvidia-fabricmanager active·enabled, Fabric State: Completed / Status: Success (B200 이상은 NVLSM 포함) | [신규] NVIDIA 공식: Fabric Manager User Guide |
| 31 | GPU K8s | GPUDirect RDMA 모듈 (nvidia-peermem 또는 DMA-BUF) | `lsmod \| grep -E 'nvidia_peermem\|nvidia_fs'` | nvidia-peermem 로드, 또는 오픈 커널 모듈과 DMA-BUF 사용 확인 (GDS 사용 시 nvidia_fs 로드) | [신규] NVIDIA 공식: NCCL GPU Troubleshooting / NVIDIA 공식: GPU Operator Getting Started |
| 32 | GPU K8s | GPU 간 P2P 접근 매트릭스 | `nvidia-smi topo -p2p n && nvidia-smi topo -p2p p` | 사용하는 모든 GPU 쌍이 OK (NS/CNS 0건), 필요 시 nvbandwidth로 대역폭 확인 | [신규] NVIDIA 공식: NCCL GPU Troubleshooting |

## Day 2

> DAY 2 점검 체크리스트 — 설치 이후 점검 (Go-Live 후 안정화 · 기준선 수립 · 운영 절차 검증)

| NO | 구분 | 점검항목 | 명령어 | 기준조건 | 점검 시점 | 공식문서 근거 |
|---|---|---|---|---|---|---|
| 1 | 공통 RHEL | 재부팅 후 Day 1 구성 유지(드리프트) 확인 | `swapon --show; lsmod \| grep -E 'overlay\|br_netfilter'; sysctl net.ipv4.ip_forward; getenforce; tuned-adm active` | 첫 재부팅 이후에도 Swap 0B, 커널 모듈·sysctl·SELinux·tuned 프로파일이 Day 1 기준값과 동일 | 설치 후 1주 | K8s 공식: kubeadm 설치 요건 |
| 2 | 공통 RHEL | 노드 순차 재부팅(Drain/Uncordon) 복원력 | `kubectl drain <node> --ignore-daemonsets --delete-emptydir-data && reboot ; kubectl uncordon <node>` | 재부팅 후 10분 이내 Ready 복귀, 워크로드 무중단 재스케줄링, PDB 위반 0건 | 설치 후 1주 | - |
| 3 | 공통 RHEL | 인증서 만료 일정 및 갱신 절차 확인 | `kubeadm certs check-expiration && grep rotateCertificates /var/lib/kubelet/config.yaml` | 전 인증서 잔여 기간 확인(기본 1년), kubelet rotateCertificates: true, 갱신 절차(또는 정기 업그레이드) 문서화, 만료 30일 전 알림 등록 | 설치 후 1주 | [수정] K8s 공식: kubeadm 인증서 관리 |
| 4 | 공통 RHEL | 모니터링·알림 경로 E2E 검증 | `amtool alert add test_alert severity=critical --alertmanager.url=http://<alertmanager>:9093` | 테스트 알림이 메일/메신저로 실제 수신, 전 노드 메트릭·로그 수집 누락 0건 | 설치 후 1주 | - |
| 5 | 공통 RHEL | etcd 스냅샷 무결성 및 복구 리허설 | `etcdctl snapshot status <snapshot>.db -w table && etcdutl snapshot restore <snapshot>.db --data-dir /tmp/etcd-restore-test` | 스냅샷 Hash·Revision 정상, 테스트 환경 복원 성공 및 RTO 기록 (이후 분기 1회 재수행) | 설치 후 2주 | K8s 공식: etcd 운영 |
| 6 | 공통 RHEL | 보안 패치(Errata) 현황 및 롤링 패치 절차 | `dnf updateinfo list --security \| wc -l && rpm -q kernel` | 미적용 Critical/Important 목록화, 노드 롤링 패치(Drain→Patch→Uncordon) 절차 및 일정 합의 | 설치 후 1개월 | - |
| 7 | 일반 Computing | 리소스 사용 기준선(Baseline) 수립 | `kubectl top nodes && kubectl top pods -A --sort-by=cpu \| head -n 20` | 1~2주 피크 기준선 기록, 노드 CPU/메모리 사용률 75% 이하, 기준선 기반 알림 임계치 조정 | 설치 후 2주 | - |
| 8 | 일반 Computing | Request/Limit 적정성 및 Quota 적용 | `kubectl describe resourcequota -A && kubectl get limitrange -A` | 네임스페이스별 ResourceQuota/LimitRange 적용, Request 대비 실사용 괴리 큰 워크로드 조정 | 설치 후 2주 | - |
| 9 | 일반 Computing | HPA 및 PDB 동작 검증 | `kubectl get hpa,pdb -A` | HPA 타겟 정상 산출(<unknown> 0건), 주요 서비스 PDB 설정으로 Drain 시 가용성 보장 | 설치 후 2주 | - |
| 10 | Storage (AIStor) | 운영 데이터 적재 후 S3 성능 재측정 | `mc support perf drive <alias> && mc support perf net <alias> && warp mixed --host=<s3-vip>:9000 --access-key=<ak> --secret-key=<sk> --duration=5m` | 드라이브·네트워크 성능 편차 노드 없음, Day 1 인수 대비 GET/PUT 처리량 90% 이상 유지 | 설치 후 2주 | [수정] AIStor 공식: System tuning 체크리스트 |
| 11 | Storage (AIStor) | 용량 증가 추세 및 증설 임계치 산정 | `mc admin info <alias> && df -hT -t xfs` | 일평균 증가량 산출, 사용률 75~80% 도달 예상 시점 계산 및 증설 트리거 알림 등록 | 설치 후 1개월 | AIStor 공식: System tuning 체크리스트 |
| 12 | Storage (AIStor) | 버킷 정책·ILM·버전관리 설계 반영 | `mc ilm rule ls <alias>/<bucket> && mc version info <alias>/<bucket> && mc admin user ls <alias>` | 운영 버킷별 ILM·버저닝이 설계대로 적용, 미사용·임시 액세스키 0건 | 설치 후 1개월 | - |
| 13 | Storage (AIStor) | SUBNET 진단 정기 재수행 | `mc support diag <alias>  (폐쇄망: --airgap)` | 설치 직후 결과와 비교해 신규 Warning 0건, 드라이브 사용률 80% 미만 | 설치 후 1개월 | [신규] AIStor 공식: System tuning 체크리스트 |
| 14 | GPU K8s | 실워크로드 GPU 효율 기준선 수립 | `nvidia-smi dmon -s pucvmet -c 60` | 학습 잡 실행 중 SM Util·전력·메모리 기준선 기록, 저활용 시 AIStor I/O·네트워크 병목 분석 | 설치 후 2주 | - |
| 15 | GPU K8s | 운영 후 NCCL 집합통신 회귀 측정 | `mpirun -np 16 --hostfile hosts all_reduce_perf -b 8 -e 16G -f 2 -g 1` | Day 1 인수 결과 대비 대역폭 95% 이상 유지, 특정 노드 저하(Straggler) 0건 | 설치 후 2주 | NVIDIA 공식: NCCL GPU Troubleshooting |
| 16 | GPU K8s | Xid 자동 격리(NPD) 동작 시뮬레이션 | `echo 'NVRM: Xid (PCI:0000:3b:00): 79, test' > /dev/kmsg && kubectl get node <node> -o wide` | 테스트 Xid 주입 시 Node Condition 변경 및 자동 Cordon 동작 확인, 테스트 후 원복 | 설치 후 2주 | NVIDIA 공식: GPU Operator Getting Started |
| 17 | GPU K8s | GPU 드라이버·Operator 업그레이드 절차 검증 | `helm list -n gpu-operator && kubectl get clusterpolicy -o jsonpath='{.items[0].spec.driver.version}'` | 드라이버/Operator 버전 고정, Drain 연동 롤링 업그레이드 절차 문서화 및 스테이징 검증 | 설치 후 1개월 | - |

## Day 3

> DAY 3 점검 체크리스트 — 운영 중 일상점검 (Daily Routine Check)

| NO | 구분 | 점검항목 | 명령어 | 기준조건 | 주기 | 공식문서 근거 |
|---|---|---|---|---|---|---|
| 1 | 공통 RHEL | 전 노드 Ready 및 리소스 Pressure 상태 | `kubectl get nodes && kubectl describe nodes \| grep -E '(Memory\|Disk\|PID)Pressure'` | 전 노드 Ready, Memory/Disk/PIDPressure 모두 False, 의도치 않은 SchedulingDisabled 노드 0건 | 일 1회 | K8s 공식: kubeadm 설치 요건 |
| 2 | 공통 RHEL | 비정상 상태 파드 현황 | `kubectl get pods -A --field-selector=status.phase!=Running,status.phase!=Succeeded` | Pending/Failed/Unknown 파드 0건 (CrashLoopBackOff는 다음 항목 재시작 횟수로 함께 확인) | 일 1회 | - |
| 3 | 공통 RHEL | 컨테이너 재시작 급증 파드 확인 | `kubectl get pods -A --sort-by='.status.containerStatuses[0].restartCount' \| tail -n 15` | 전일 대비 재시작 횟수 급증 파드 없음 (OOMKilled·CrashLoopBackOff 원인 분석 완료) | 일 1회 | - |
| 4 | 공통 RHEL | 클러스터 Warning 이벤트 검토 | `kubectl get events -A --field-selector type=Warning --sort-by=.lastTimestamp \| tail -n 30` | FailedScheduling, BackOff, FailedMount, Evicted 등 신규 반복 이벤트 없음 | 일 1회 | - |
| 5 | 공통 RHEL | API Server 및 Control Plane 헬스 | `kubectl get --raw='/readyz?verbose' \| tail -n 3 && kubectl get pods -n kube-system -l tier=control-plane` | readyz check passed, apiserver·controller-manager·scheduler·etcd 파드 전체 Running | 일 1회 | K8s 공식: Security Checklist |
| 6 | 공통 RHEL | 노드 루트/컨테이너 디스크 사용률 | `df -hT / /var /var/lib/containerd /var/lib/kubelet` | 각 파티션 사용률 80% 미만 (kubelet Image GC 상한 85% 도달 전 정리) | 일 1회 | K8s 공식: Reserve Compute Resources |
| 7 | 공통 RHEL | 노드 부하 및 가용 메모리 | `uptime && free -g` | Load Average(15분) < 물리 코어 수, available 메모리 20% 이상 확보 | 일 1회 | - |
| 8 | 공통 RHEL | 커널 치명 로그(OOM, Call Trace, I/O Error) | `dmesg -T --level=err,crit,alert,emerg \| tail -n 50` | Out of memory, Call Trace, Hardware/I/O Error 신규 발생 0건 | 일 1회 | - |
| 9 | 공통 RHEL | conntrack 테이블 포화도 | `cat /proc/sys/net/netfilter/nf_conntrack_count /proc/sys/net/netfilter/nf_conntrack_max` | 현재 사용량 / 최대 한도 비율 80% 미만 유지 | 일 1회 | - |
| 10 | 공통 RHEL | NTP 시간 동기화 유지 상태 | `chronyc tracking \| grep -E 'Leap status\|System time'` | Leap status : Normal, System time offset < 10ms (etcd 쿼럼 안정성 유지) | 일 1회 | AIStor 공식: Software 체크리스트 |
| 11 | 공통 RHEL | 전일 백업 작업 결과(etcd/Velero) | `ls -lt /var/backup/etcd/ \| head -n 3 && velero backup get \| head -n 5` | 전일자 etcd 스냅샷 존재(0 byte 아님), Velero 사용 시 최근 백업 Phase=Completed | 일 1회 | K8s 공식: etcd 운영 |
| 12 | 공통 RHEL | 모니터링·알림 시스템 자체 정상 및 미처리 알림 | `kubectl get pods -n monitoring \| grep -vE 'Running\|Completed' ; amtool alert query --alertmanager.url=http://<alertmanager>:9093` | Prometheus/Alertmanager/Exporter 전체 Running, 미처리 Critical 알림 0건 (Warning은 담당자 배정) | 일 1회 | - |
| 13 | 일반 Computing | Deployment/StatefulSet 레플리카 가용성 | `kubectl get deploy,sts -A --no-headers \| awk '{split($3,a,"/"); if(a[1]!=a[2]) print}'` | 출력 0건 (Ready 레플리카 = 목표 레플리카, 롤아웃 정체 없음) | 일 1회 | - |
| 14 | 일반 Computing | PVC 바인딩 상태 | `kubectl get pvc -A \| grep -v Bound` | 헤더 외 출력 0건 (Pending/Lost PVC 없음) | 일 1회 | - |
| 15 | 일반 Computing | 전일 Job/CronJob 실패 여부 | `kubectl get jobs -A --field-selector status.successful=0` | 전일 실행분 중 실패 Job 0건 (배치·백업 CronJob 정상 완료) | 일 1회 | - |
| 16 | 일반 Computing | 서비스 Endpoint 연결 상태 | `kubectl get endpoints -A --no-headers \| awk '$3=="<none>"'` | 운영 서비스 중 Endpoint가 비어 있는(<none>) 서비스 0건 | 일 1회 | - |
| 17 | Storage (AIStor) | AIStor 서버·드라이브 온라인 상태 | `mc admin info <alias>` | 전 서버 online, Drives offline 0건, 이레이저 세트 정상 | 일 1회 | AIStor 공식: Deploy on Kubernetes |
| 18 | Storage (AIStor) | S3 엔드포인트 헬스체크 응답 | `curl -s -o /dev/null -w '%{http_code} %{time_total}\n' http://<s3-vip>:9000/minio/health/cluster` | HTTP 200 응답, 응답 시간 100ms 이내 (쓰기 쿼럼 확보 상태) | 일 1회 | - |
| 19 | Storage (AIStor) | DirectPV 드라이브·볼륨 상태 | `kubectl directpv list drives && kubectl directpv list volumes` | 전 드라이브 Ready, Error/Lost 상태 드라이브·볼륨 0건 | 일 1회 | AIStor 공식: Storage requirements |
| 20 | Storage (AIStor) | NVMe SMART 미디어 에러 및 수명 마모도 | `for d in /dev/nvme[0-9]*n1; do nvme smart-log $d \| grep -E 'critical_warning\|media_errors\|percentage_used'; done` | critical_warning=0, media_errors=0, percentage_used < 80% | 일 1회 | AIStor 공식: Hardware requirements |
| 21 | Storage (AIStor) | 힐링 진행 상태 및 전일 용량 증가량 | `mc admin heal <alias> && mc admin info <alias> \| grep -i used` | 미완료 힐링 누적 없음, 일일 사용량 증가 추세가 증설 계획 범위 이내 | 일 1회 | AIStor 공식: System tuning 체크리스트 |
| 22 | GPU K8s | GPU 노드 할당 가능 수량(Allocatable) | `kubectl get nodes -l nvidia.com/gpu.present=true -o custom-columns=NAME:.metadata.name,GPU:.status.allocatable.nvidia\.com/gpu` | 노드별 GPU 수량이 설계 수량(예: 8)과 일치, 0으로 떨어진 노드 없음 | 일 1회 | - |
| 23 | GPU K8s | GPU Operator·DCGM Exporter 파드 상태 | `kubectl get pods -n gpu-operator \| grep -vE 'Running\|Completed'` | 헤더 외 출력 0건 (driver, device-plugin, dcgm-exporter 전체 정상) | 일 1회 | NVIDIA 공식: GPU Operator Getting Started |
| 24 | GPU K8s | GPU Uncorrected ECC(DBE)·온도·스로틀링 | `nvidia-smi --query-gpu=index,temperature.gpu,ecc.errors.uncorrected.aggregate.total,clocks_throttle_reasons.active --format=csv` | DBE 0건(1건 이상 시 즉시 Cordon/Drain), 온도 85°C 미만, 스로틀링 비활성(0x0000000000000000) | 일 1회 | - |
| 25 | GPU K8s | DCGM Level 1 준비상태(Readiness) 진단 | `dcgmi diag -r 1` | 전 항목 Pass (Level 1은 워크로드 투입 전 readiness 지표, 실패 시 -r 2 추가 진단 후 노드 격리) | 일 1회 | [신규] NVIDIA 공식: DCGM Diagnostics |
| 26 | GPU K8s | GPU 메모리 Row Remapping 대기/실패 | `nvidia-smi --query-remapped-rows=gpu_bus_id,remapped_rows.pending,remapped_rows.failure --format=csv` | pending=0, failure=0 (pending 발생 시 GPU 리셋 일정 수립, failure 발생 시 RMA) | 일 1회 | - |
| 27 | GPU K8s | 전일 NVIDIA Xid 발생 이력 | `journalctl -k --since yesterday \| grep 'NVRM: Xid'` | Xid 신규 0건 (치명 Xid 발생 시 해당 노드 자동 Cordon 여부 확인) | 일 1회 | - |
| 28 | GPU K8s | RDMA(IB/RoCE) 포트 상태 요약 | `ibstat \| grep -E 'State:' \| sort \| uniq -c` | 전 포트 State: Active / LinkUp, Down·Polling 포트 0건 | 일 1회 | NVIDIA 공식: NCCL GPU Troubleshooting |
| 29 | GPU K8s | 학습 잡 큐 대기 현황(Kueue) | `kubectl get workloads -A && kubectl get clusterqueues` | 2시간 이상 Admission 대기 잡 없음, ClusterQueue 쿼터 대비 사용량 정상 | 일 1회 | - |

## 공식문서 검토

| NO | 벤더 | 공식 권고사항 | 반영 상태 | 반영 위치 / 판단 | 문서 |
|---|---|---|---|---|---|
| 1 | AIStor | vm.swappiness=0 (Never swap) | 수정 반영 | Day 1 Storage: 기존 swappiness=1 → 0으로 변경 | [Performance tuning](https://docs.min.io/aistor/operations/performance-tuning/) |
| 2 | AIStor | Linux는 LABEL 기반 fstab, K8s는 DirectPV 같은 CSI로 드라이브 관리 | 수정 반영 | Day 1 Storage: by-path 수동 마운트 → DirectPV 관리 / LABEL fstab으로 변경 | [Storage requirements](https://docs.min.io/aistor/reference/aistor-server/requirements/storage/) |
| 3 | AIStor | XFS max_retries=0 (무한 재시도 비활성) | 신규 추가 | Day 1 Storage | [Storage requirements](https://docs.min.io/aistor/reference/aistor-server/requirements/storage/) |
| 4 | AIStor | minio tuned 프로파일 (governor performance, THP madvise, 네트워크 sysctl, iommu=pt) | 신규 추가 (협의 필요) | Day 1 Storage. 이 프로파일은 IPv6와 SYN cookies를 꺼서 CNI·듀얼스택·보안 정책과 충돌할 수 있으므로 협의 | [Performance tuning](https://docs.min.io/aistor/operations/performance-tuning/) |
| 5 | AIStor | NIC 링버퍼 최대화, 노드 간 RTT 10ms 미만, RoCE는 PFC·DCQCN·ECN | 신규 추가 | Day 1 Storage | [System tuning 체크리스트](https://docs.min.io/aistor/installation/checklists/hardware-tuning/) |
| 6 | AIStor | updatedb·auditd·백신 비활성 또는 경로 제외, nofile 65536 이상 | 신규 추가 (협의 필요) | Day 1 Storage. auditd 비활성은 RHEL 보안 기준과 충돌 → 경로 제외 방식 권장 | [Software 체크리스트](https://docs.min.io/aistor/installation/checklists/software/) |
| 7 | AIStor | 노드 간 CPU·RAM·드라이브·OS 동일, SSE4.2·AVX2, 8코어 이상 | 신규 추가 | Day 0 Storage | [System tuning 체크리스트](https://docs.min.io/aistor/installation/checklists/hardware-tuning/) |
| 8 | AIStor | mc support diag로 SUBNET 진단 후 Warning 해소 | 신규 추가 | Day 1 Storage(인수), Day 2 Storage(정기 재수행) | [System tuning 체크리스트](https://docs.min.io/aistor/installation/checklists/hardware-tuning/) |
| 9 | AIStor | IDP 연동·그룹 정책, SSE(KMS), TLS, CORS origin 명시 | 신규 추가 | Day 1 Storage (2개 항목) | [Security 체크리스트](https://docs.min.io/aistor/installation/checklists/security/) |
| 10 | AIStor | AIStor Operator(adminjob/object-store) 기동, 유효 라이선스 | 신규 추가 | Day 1 Storage | [Deploy on Kubernetes](https://docs.min.io/aistor/installation/kubernetes/install/deploy-aistor-on-kubernetes/) |
| 11 | AIStor | 커널 6.8 이상 권장 (RHEL 10 = 6.12). 4.x/5.x도 지원 | 협의 필요 | RHEL 8(4.18)·9(5.14)는 지원 범위지만 권장 미만. 신규 구축이면 RHEL 10 검토 여부 결정 필요 | [Software 체크리스트](https://docs.min.io/aistor/installation/checklists/software/) |
| 12 | AIStor | 서버 간 시간 오차 15분 이내 | 기존 반영 확인 | Day 0 공통 NTP < 10ms (공식 기준보다 엄격, etcd 기준 유지) | [Software 체크리스트](https://docs.min.io/aistor/installation/checklists/software/) |
| 13 | AIStor | XFS, RAID/LVM 금지, noatime, 드라이브 사용률 80% 미만 | 기존 반영 확인 | Day 0 Storage RAID 비활성, Day 2·3 용량 감시 | [System tuning 체크리스트](https://docs.min.io/aistor/installation/checklists/hardware-tuning/) |
| 14 | AIStor | 권장 사양: 단일 소켓 64코어 이상, 100/400GbE, NVMe Gen4/5, 256GiB 이상 | 참고 | Day 0 Storage 대칭성 항목 기준조건에 반영. 현 설계(25GbE 본딩 가능)와 차이가 있으면 사유 기록 | [Hardware requirements](https://docs.min.io/aistor/reference/aistor-server/requirements/) |
| 15 | Kubernetes | 노드별 hostname·MAC·product_uuid 고유, 필수 포트 개방 | 신규 추가 | Day 0 공통 (포트는 Day 1 SELinux/방화벽 항목에서 기존 확인) | [kubeadm 설치 요건](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/) |
| 16 | Kubernetes | cgroup v2이면 systemd cgroup driver, ip_forward=1 | 기존 반영 확인 | Day 1 공통 SystemdCgroup·sysctl | [Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) |
| 17 | Kubernetes | etcd 홀수 멤버(운영 5대 권장), 3.5.11 이상, 주기적 스냅샷 | 신규 추가 | Day 0 일반 Computing (스냅샷은 Day 2·3 기존 반영) | [etcd 운영](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/) |
| 18 | Kubernetes | kube-reserved·system-reserved와 enforceNodeAllocatable | 신규 추가 | Day 1 공통 | [Reserve Compute Resources](https://kubernetes.io/docs/tasks/administer-cluster/reserve-compute-resources/) |
| 19 | Kubernetes | 인증서 기본 1년 만료, kubelet rotateCertificates | 수정 반영 | Day 2 공통 인증서 항목에 rotateCertificates 확인 추가 | [kubeadm 인증서 관리](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-certs/) |
| 20 | Kubernetes | Pod Security Standards, RBAC 최소 권한, 감사로그, Secret 암호화 | 신규 추가 | Day 1 공통 | [Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) |
| 21 | NVIDIA | GPU Operator 지원 매트릭스 (v26.7: K8s 1.33~1.37, containerd 2.0~2.4, RHEL 8/9) | 신규 추가 | Day 0 공통 버전 호환성 매트릭스 | [GPU Operator Platform Support](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/platform-support.html) |
| 22 | NVIDIA | gpu-operator 네임스페이스 PSA privileged, NFD 중복 배포 금지 | 신규 추가 | Day 1 GPU | [GPU Operator Getting Started](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/getting-started.html) |
| 23 | NVIDIA | 베어메탈에서 IOMMU Translated 모드 금지, PCIe ACS 비활성 | 신규 추가 | Day 0 GPU (BIOS·커널 cmdline) | [NCCL GPU Troubleshooting](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/troubleshooting/gpu_troubleshooting.html) |
| 24 | NVIDIA | GPUDirect RDMA: nvidia-peermem 로드 또는 DMA-BUF | 신규 추가 | Day 1 GPU | [NCCL GPU Troubleshooting](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/troubleshooting/gpu_troubleshooting.html) |
| 25 | NVIDIA | nvidia-smi topo -p2p로 GPU 쌍 P2P 상태 확인 | 신규 추가 | Day 1 GPU | [NCCL GPU Troubleshooting](https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/troubleshooting/gpu_troubleshooting.html) |
| 26 | NVIDIA | NVSwitch 기반 HGX/DGX는 nvidia-fabricmanager 필수 (B200 이상 NVLSM) | 신규 추가 | Day 1 GPU | [Fabric Manager User Guide](https://docs.nvidia.com/datacenter/tesla/fabric-manager-user-guide/index.html) |
| 27 | NVIDIA | Level 1 = 투입 전 readiness, Level 2 = 실패 후 추가 진단, Level 3/4 = 관리자 정밀 진단 | 신규 추가 | Day 3 GPU에 Level 1 일일 진단 추가 (Day 1의 -r 3은 기존 유지) | [DCGM Diagnostics](https://docs.nvidia.com/datacenter/dcgm/latest/user-guide/dcgm-diagnostics.html) |
| 28 | NVIDIA | nouveau 차단, GPU Operator 파드·validator 정상 | 기존 반영 확인 | Day 1 GPU | [GPU Operator Getting Started](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/getting-started.html) |
