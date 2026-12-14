---
type: discussion
kind: survey
goal: alert-design
topic: homelab
subjects: [falco, falcosidekick, tetragon, tracee, kubearmor, raspberry-pi-5, cri-o, alertmanager]
status: done
related: [docs/homelab/discussion/261214_1559_alert-rules-severity-and-dedup-design.md]
---

# 컨테이너 런타임 탐지 도구는 이 클러스터에서 도는가 — 조사 (2026-12-14)

## 질문

논의 문서 4-4의 옵션 F가 물었다.
공개 서비스의 취약점으로 컨테이너 안에서 코드가 실행되는 침입을 보려면 런타임 탐지 도구가 필요하다.
후보는 무엇이고, 이 클러스터의 노드(Raspberry Pi 5, arm64, 커널 6.12 rpt, Debian 13, CRI-O)에서 도는가.
자원 부담은 얼마이고, 알림을 지금의 Alertmanager 경로로 보낼 수 있으며, 기본 규칙의 소음은 어느 정도인가.

## 조사

조사일은 전부 2026-12-14이고, 문서는 각 저장소의 기본 브랜치 기준이다.
`[원문]`은 원문을 내려받아 대조한 것이고, `[추출]`은 페이지를 열어 뽑은 발췌라 문장이 미세하게 다를 수 있다.

### 1. 후보

| 도구 | 방식 | 하는 일 | 상태 | 최신 릴리스 |
|---|---|---|---|---|
| Falco | syscall — 커널 모듈 또는 modern eBPF | 탐지 | CNCF Graduated | 0.45.2 (2026-10-29) |
| Tetragon | eBPF | 탐지와 차단 | Cilium의 하위 프로젝트 | v1.8.0 (2026-10-30) |
| Tracee | eBPF | 탐지 | Aqua Security 프로젝트 | v0.24.1 (2025-11-19) |
| KubeArmor | LSM(AppArmor · SELinux · BPF-LSM)으로 차단, eBPF로 알림 | 차단과 알림 | CNCF Sandbox | v1.7.7 (2026-11-24) |

- Falco `[원문]`: "There are several supported drivers: - Modern eBPF probe *(default)* - Kernel module".
- Falco `[원문]`: "The legacy `ebpf` driver was removed in Falco 0.44.0; use `modern_ebpf` or `kmod`."
- Tetragon `[원문]`: "There are two ways that Tetragon performs enforcement: overriding the return value of a function and sending a signal (e.g., `SIGKILL`) to the process."
- KubeArmor `[원문]`: "By default, KubeArmor set the Global default posture to `audit`".
- 출처: <https://falco.org/docs/concepts/event-sources/kernel/> · <https://falco.org/docs/troubleshooting/start-up-error/> · <https://tetragon.io/docs/concepts/enforcement/> · <https://github.com/aquasecurity/tracee> · <https://github.com/kubearmor/KubeArmor>

### 2. 이 환경에서 도는가 — BTF가 갈림길이다

eBPF 기반 도구 셋은 커널이 BTF를 내보내야 돈다.

- Falco modern eBPF `[원문]`: "The 2 main required features are: 1. BPF ring buffer support. 2. A kernel that exposes BTF."
- Tetragon `[원문]`: "Tetragon needs BTF (BPF Type Format) support to load its BPF programs using CO-RE".
- Tracee `[원문]`: "check if `/sys/kernel/btf/vmlinux` exists. If absent, you might need to upgrade to a newer OS version, or contact your OS provider."
- 출처: <https://falco.org/docs/concepts/event-sources/kernel/> · <https://tetragon.io/docs/installation/faq/> · <https://github.com/aquasecurity/tracee/blob/main/docs/docs/install/prerequisites.md>

Raspberry Pi OS의 커널에는 BTF가 없다는 보고가 있다.

- raspberrypi/linux #6622(열림, 2025-01-21) `[원문]`: "kernel BTF is missing at /sys/kernel/btf/vmlinux, was CONFIG_DEBUG_INFO_BTF enabled?"
- 같은 이슈의 커널 메인테이너(2025-01-22) `[원문]`: "I'll leave this issue open for comments, but I'm pretty sure the answer is going to be a no."
- 같은 이슈의 사용자(2026-10-03) `[원문]`: "Pi 5 here (6.12.75+rpt-rpi-2712, Raspberry Pi OS) … That was the version looping "no BTF found" every 10 seconds before."
  이 사용자는 같은 커밋과 설정으로 커널을 따로 빌드해 뽑은 BTF 파일을 넣어 해결했다고 적었다.
- `bcm2712_defconfig`(rpi-6.12.y) `[원문]`: `CONFIG_DEBUG_INFO_BTF` 줄과 `CONFIG_BPF_LSM` 줄이 없다.
  있는 것은 `CONFIG_SECURITY_APPARMOR=y`다.
  배포 커널은 이 파일과 다른 설정으로 빌드된다는 서술이 같은 이슈에 있어, 이 파일이 배포 커널을 그대로 말해 주지는 않는다.
- 출처: <https://github.com/raspberrypi/linux/issues/6622> · <https://github.com/raspberrypi/linux/blob/rpi-6.12.y/arch/arm64/configs/bcm2712_defconfig>

BTF 없이 가는 길은 둘이다.

- Falco의 커널 모듈 드라이버는 BTF를 요구하지 않는다 `[원문]`: aarch64의 kmod는 ">= 3.10".
- Tetragon은 바깥에서 만든 BTF 파일을 받는다 `[원문]`: "Tetragon will also look into `/var/lib/tetragon/btf` for the `vmlinux` file ... Or you can use the `--btf` flag".

그 밖의 요구 사항.

- CRI-O: Falco 차트의 컨테이너 소켓 목록에 `"/run/crio/crio.sock"`이 있고 `[원문]`, Tetragon 차트도 CRI-O 소켓을 주석에 적는다 `[원문]`.
- Cilium 없는 Tetragon — Isovalent(벤더, 2023-09-05) `[추출]`: "Tetragon doesn't rely on the underlying CNI at all."
  flannel을 직접 말한 공식 문서는 찾지 못했다.
- KubeArmor `[원문]`: 지원 표에 "RaspberryPi (ARM) | Debian | Full | Full"이 있으나 나열된 Debian은 Buster · Bullseye다.
  BPF-LSM을 쓰려면 `CONFIG_BPF_LSM=y`와 부트 인자가 필요하다.
- 출처: <https://github.com/falcosecurity/charts/blob/master/charts/falco/values.yaml> · <https://github.com/cilium/tetragon/blob/main/install/kubernetes/tetragon/values.yaml> · <https://isovalent.com/blog/post/can-i-use-tetragon-without-cilium-yes/> · <https://github.com/kubearmor/KubeArmor/blob/main/getting-started/support_matrix.md>

### 3. Raspberry Pi 5에서 실제로 돌린 보고

| 도구 | 보고 | 환경 | 결과 |
|---|---|---|---|
| Falco | #3683 (닫힘, 2025-10) | Pi 5, `6.12.47+rpt-rpi-2712`, 0.41.3, legacy eBPF | 시작 실패, 0.42에서 해결됐다는 답 |
| Falco | #4057 (열림, 2026-10-29) | Pi 5, `6.12.109+rpt-rpi-2712`, 0.45.2, 커널 모듈 | 첫 빌드 실패, 다시 돌리면 성공 |
| Falco | #3476 (닫힘, 2025-02) | Pi 5, 16K 페이지 커널, 0.40.0 | 페이지 크기 문제, 이후 수정 |
| Tetragon | #5026 (닫힘, 2026-05) | Pi 5, Debian 13, 6.12.87, 16K 페이지, v1.6.0 | 시작 실패, 수정이 main에 병합됨 |
| Tetragon | #1788 (닫힘, 2023-11) | Pi, 커널 6.1, BTF를 켜서 재빌드 | 파드가 뜨지 않음, 원인 미상 |
| KubeArmor | #1967 (열림, 2025-02) | arm Pi 노드 + CRI-O, Ubuntu 커널 5.15 | AppArmor용 파드가 arm 노드에 배정되지 않음 |

- Falco #4057 `[원문]`: "The build will fail on first build when /root/.falco doesn't exist. But when running the same command again, it will successfully build."
- Falco의 두 보고는 Docker 실행이고, Kubernetes와 CRI-O 조합은 아니다.
- Tetragon #5026의 수정이 어느 릴리스에 들어갔는지는 확인하지 못했다.
- 출처: <https://github.com/falcosecurity/falco/issues/3683> · <https://github.com/falcosecurity/falco/issues/4057> · <https://github.com/falcosecurity/falco/issues/3476> · <https://github.com/cilium/tetragon/issues/5026> · <https://github.com/cilium/tetragon/issues/1788> · <https://github.com/kubearmor/KubeArmor/issues/1967>

### 4. 자원 부담

- Falco `[원문]`: "Falco's hot path is single-threaded, so it should not be able to exceed the capacity of one full CPU."
- Falco `[원문]`: "A common misconception is to think that Falco has constant resource utilization. ... The more system calls the applications make, the more work Falco has to handle."
- Falco 차트 기본값 `[원문]`: 요청 CPU 100m · 메모리 512Mi, 한도 CPU 1000m · 메모리 1024Mi.
- Tetragon — Isovalent(벤더, 2023-10-31) `[추출]`: 커널 빌드 부하에서 "adding a minimal 1.68% overhead".
  하드웨어 사양과 메모리 수치는 없다.
- Tetragon 차트 기본값 `[원문]`: 요청과 한도가 비어 있다.
- ARM 보드에서 측정한 수치는 어느 도구에 대해서도 찾지 못했다.
- 출처: <https://falco.org/docs/troubleshooting/performance/> · <https://isovalent.com/blog/post/tetragon-release-10/>

### 5. 알림을 지금의 경로로 보내기

Falco는 falcosidekick이 Alertmanager로 직접 보낸다.

- 기본 등급 대응(master, 3.0.0-beta 문서) `[원문]`: "`severity` is `critical` (Emergency, Alert, Critical), `warning` (Error, Warning) or `info` (Notice and below), the values of the monitoring mixins; `custom_severity_map` overrides it."
- 라벨 `[원문]`: "`alertname` (the rule), `source`, `priority` ..., `severity`, `hostname` and `tags`".
- 최신 정식판(2.35.1)은 설정 키 이름이 다르고(`alertmanager.customseveritymap`, `alertmanager.minimumpriority`), 기본 대응 표는 그 판의 문서에서 확인하지 못했다.
- Loki로도 보낼 수 있다 `[원문]`: 스트림 라벨은 `source` · `priority` · `level` · `hostname` · `k8s_ns_name`이고, 규칙 이름과 파드는 로그 줄 안에 있다.
- Falco 자체도 규칙별 발화 횟수를 Prometheus 메트릭으로 낸다 `[원문]`: `falcosecurity_falco_rules_matches_total{priority="4",rule_name="…"}`.
- 출처: <https://github.com/falcosecurity/falcosidekick/blob/master/docs/outputs/alertmanager.md> · <https://github.com/falcosecurity/falcosidekick/blob/2.35.1/docs/outputs/alertmanager.md> · <https://github.com/falcosecurity/falcosidekick/blob/master/docs/outputs/loki.md> · <https://falco.org/docs/concepts/metrics/>

Tetragon은 이벤트를 JSON 로그와 gRPC로 낸다 `[원문]`.

- "A base Tetragon installation will produce `process_exec` and `process_exit` events".
- 메트릭(`tetragon_policy_events_total` 등)은 기본으로 켜져 있다.
- Alertmanager로 직접 보내는 출력과 등급 개념은 문서에서 찾지 못했다.
- 출처: <https://tetragon.io/docs/concepts/events/> · <https://tetragon.io/docs/installation/metrics/>

KubeArmor와 Tracee는 Alertmanager로 보내는 공식 경로를 찾지 못했다.

### 6. 기본 규칙의 소음과 유지 부담

- Falco `[원문]`: 기본 배포에는 성숙도 stable 규칙만 들어 있다 — "Only rules at the `maturity_stable` level are distributed with the Falco release package".
- Falco `[원문]`: "Newcomers to Falco will be encouraged to start by configuring their setup with introductory rules labeled as "Falco's default rules" (`maturity_stable`)."
- 같은 문서의 단서 `[원문]`: "The maturity level of the rules, however, does not directly reflect their potential for generating noise in the adopters' environment."
- 같은 문서 `[원문]`: "Falco rules require constant tuning and maintenance to ensure the desired monitoring quality."
- Falco `[원문]`: "Almost all Falco Rules have cases where the behavior detected by the rule should be allowed."
- Tetragon `[원문]`: 탐지 규칙은 사용자가 직접 쓴다 — "`TracingPolicy` allows for powerful, yet low-level configuration and, as such, requires knowledge about the Linux kernel and containers".
- Tetragon의 예제 정책 `[원문]`: "they are not curated in terms of suitability for specific use cases or best practices."
- 출처: <https://github.com/falcosecurity/rules/blob/main/CONTRIBUTING.md> · <https://falco.org/docs/concepts/rules/adoption-rules/> · <https://falco.org/docs/concepts/rules/exceptions/> · <https://tetragon.io/docs/concepts/tracing-policy/> · <https://tetragon.io/docs/policy-library/>

### 7. Falco의 기본 규칙은 무엇을 잡나

기본 배포에 들어가는 stable 규칙 파일(`falco_rules.yaml`, main 브랜치)을 내려받아 읽었다 `[원문]`.
규칙은 25개이고, 취약점이 악용되는 순간이 아니라 그 뒤에 공격자가 컨테이너 안에서 하는 행동을 본다.

| 공격자의 행동 | 규칙 | 등급 |
|---|---|---|
| 서버 프로세스에서 셸을 띄움 | `Run shell untrusted` | NOTICE |
| 셸의 입출력을 네트워크에 연결 | `Redirect STDOUT/STDIN to Network Connection in Container` | NOTICE |
| 터미널이 붙은 셸 | `Terminal shell in container` | NOTICE |
| 이미지에 없던 바이너리를 실행 | `Drop and execute new binary in container` | CRITICAL |
| 파일 없이 메모리에서 실행 | `Fileless execution via memfd_create` | CRITICAL |
| `/dev/shm`에서 실행 | `Execution from /dev/shm` | WARNING |
| 키 · 비밀번호 · AWS 자격증명 검색 | `Search Private Keys or Passwords`, `Find AWS Credentials` | — · WARNING |
| `/etc/shadow` 등 읽기 | `Read sensitive file untrusted` | WARNING |
| 컨테이너에서 Kubernetes API 접속 | `Contact K8S API Server From Container` | NOTICE |
| 컨테이너 탈출 | `Detect release_agent File Container Escapes` | CRITICAL |
| 커널 모듈 주입 | `Linux Kernel Module Injection Detected` | WARNING |
| 흔적 지우기 | `Clear Log Activities`, `Remove Bulk Data from Disk` | — |

규칙 파일에서 읽은 단서.

- `Run shell untrusted`가 감시하는 부모 프로세스는 목록으로 정해져 있다.
  `nginx` · `httpd` · `apache` · DB 서버 · `PM2` 등이고, Go 바이너리나 Node.js 프로세스는 기본 목록에 없다.
  설명문: "This rule can be noisier, as you can see in the exhaustive existing tuning."
- `Redirect STDOUT/STDIN to Network Connection in Container`의 설명문: "This detection is behavior-based and may generate noise in the system".
- `Drop and execute new binary in container`의 설명문: "is_exe_upper_layer filter field only applies for container runtimes that use overlayfs as union mount filesystem."
- `Terminal shell in container`의 설명문: "Rather than considering it a standalone rule, it may be best used as generic auditing rule".

기본 묶음에 없는 것.

- 환경 변수를 읽는 것을 보는 규칙.
- 예상 밖의 외부 연결 일반을 보는 규칙. 리버스 셸의 모양만 잡는다.
- 채굴을 직접 보는 규칙.

규칙의 성격에서 나오는 한계.

- 새 프로세스를 띄우지 않고 서버 프로세스 안에서만 움직이는 코드 실행은 위 규칙 대부분을 지나간다.
- SQL 주입 · 인증 우회 · SSRF처럼 프로세스가 평소 하던 시스템 호출을 그대로 쓰는 악용은 구분되지 않는다.

출처: <https://github.com/falcosecurity/rules/blob/main/rules/falco_rules.yaml>

### 찾지 못한 것

- Raspberry Pi OS 배포 커널(trixie, 6.12 rpt)의 실제 설정을 적은 일차 출처.
  BTF와 BPF-LSM의 유무는 defconfig와 이슈 댓글로만 확인했다.
- Falco의 modern eBPF를 Pi 5 rpt 커널에서 돌린 보고.
- Falco를 Pi 5의 Kubernetes와 CRI-O 위에서 돌린 보고.
- Tetragon이 Pi 5에서 정상 동작했다는 보고, 바깥 BTF 파일로 돌린 보고.
- Tracee와 KubeArmor를 Pi 5 + 커널 6.12에서 돌린 보고.
- ARM · 저사양 보드에서 측정한 자원 수치.
- 1인 · 홈랩 운영자가 기본 규칙의 소음을 겪은 일차 경험담.

## 논의 문서로 가져가는 것

- eBPF 기반 셋(Falco의 modern eBPF · Tetragon · Tracee)은 커널의 BTF를 요구한다.
- Raspberry Pi OS 커널에는 BTF가 없다는 보고가 이 클러스터와 같은 커널 버전(`6.12.75+rpt-rpi-2712`)에서 나와 있고, 커널 메인테이너는 켜지 않을 뜻을 비쳤다.
  이 클러스터의 노드에서 직접 확인한 것은 아니다.
- BTF 없이 가는 길은 Falco의 커널 모듈 드라이버와, Tetragon에 바깥 BTF 파일을 주는 것이다.
  둘 다 커널이 올라갈 때마다 다시 빌드하는 일이 따른다.
- Pi 5 + 커널 6.12에서 돌린 보고가 있는 것은 Falco뿐이고, 전부 문제 보고다.
- Falco만 Alertmanager로 직접 보내는 경로가 있고, 등급을 critical · warning · info로 옮기는 기본 대응이 있다.
- Falco의 기본 규칙은 stable 묶음부터 시작하라는 지침이 있으나, 성숙도가 소음 수준을 뜻하지는 않고 지속적인 조정이 필요하다고 문서가 적는다.
- Tetragon은 기본 규칙이 없고 사용자가 정책을 직접 써야 한다.
- Falco의 기본 규칙 25개는 셸 생성, 새 바이너리 실행, 컨테이너 탈출 같은 침입 뒤의 행동을 잡는다.
  환경 변수 읽기, 외부 연결 일반, 서버 프로세스 안에서만 움직이는 코드 실행, 애플리케이션 로직의 악용은 잡지 못한다.
- 셸 생성 규칙이 감시하는 부모 프로세스 목록에 Go 바이너리와 Node.js가 없어, 이 클러스터에서는 목록을 고쳐야 한다.
