---
type: discussion
kind: survey
goal: alert-design
topic: homelab
subjects: [alertmanager, prometheus, loki, kube-apiserver, node-exporter]
status: done
related: [docs/homelab/discussion/261214_1559_alert-rules-severity-and-dedup-design.md]
---

# 관리 작업과 침입이 같은 신호로 보일 때 어떻게 가르나 — 조사 (2026-12-14)

## 질문

논의 문서의 4-4가 물었다.
뚫린 정황을 말하는 신호(노드 로그인 세션, Kubernetes API의 403, 권한 높은 파드)는 운영자 본인의 작업으로도 생긴다.
정상 작업이면 알럿을 보낼 일이 아니고 침입이면 즉각 대응할 일인데, 다른 조직은 이 둘을 어떻게 가르고 등급을 어떻게 매기는가.

## 조사

조사일은 전부 2026-12-14다.
`[원문]`은 페이지 원문을 내려받아 문장을 대조한 것이고, `[추출]`은 페이지를 열어 뽑은 발췌라 문장이 미세하게 다를 수 있다.
규칙집의 등급은 각 저장소 기본 브랜치의 조사일 시점 값이다.

### 1. 같은 신호를 업계 규칙집은 어떻게 매기나

세 규칙집 모두 이 신호들을 중간 이하로 매기고, 오탐 사유로 정상 관리 작업을 적는다.

| 신호 | Falco | Sigma | Elastic |
|---|---|---|---|
| 파드에 명령 실행(exec) | NOTICE | medium | medium |
| 권한 높은 파드 생성 | WARNING | low | medium |
| hostPath 파드 생성 | WARNING | low | medium |
| Secret 조회 | ERROR(성공한 get) | low(열거) | medium, 여러 객체 연속 조회만 high |
| cluster-admin 바인딩 생성 | WARNING | medium(바인딩 변경) | medium |
| 새 systemd 유닛 · 새 cron | — | medium · low | medium · medium |
| authorized_keys 변경 | — | — | medium |
| 처음 보는 IP의 SSH 성공 | — | — | low |
| UID 0 사용자 생성 | — | high | high |

- Sigma의 exec 규칙 `[원문]`: 오탐 — "Legitimate debugging activity. Investigate the identity performing the requests and their authorization."
- Sigma의 systemd 규칙 `[원문]`: 오탐 — "Admin work like legit service installs."
- Falco의 컨테이너 셸 규칙 `[원문]`: "Rather than considering it a standalone rule, it may be best used as generic auditing rule while examining other triggered rules in this container/tty."
- Falco의 CRITICAL은 셋뿐이고 전부 컨테이너 탈출·파일 없는 실행 계열이다 `[원문]`.
- NSA/CISA Kubernetes Hardening Guidance v1.0 `[원문]`: "Cases of privileged Pod execution can be investigated to determine if an administrator made a mistake, an authentic use case necessitates escalated privileges, or a malicious actor deployed a privileged Pod."
- 출처: <https://github.com/falcosecurity/plugins/blob/main/plugins/k8saudit/rules/k8s_audit_rules.yaml> · <https://github.com/falcosecurity/rules/blob/main/rules/falco_rules.yaml> · <https://github.com/SigmaHQ/sigma/tree/master/rules/application/kubernetes/audit> · <https://github.com/SigmaHQ/sigma/tree/master/rules/linux> · <https://github.com/elastic/detection-rules/tree/main/rules/integrations/kubernetes> · <https://github.com/elastic/detection-rules/tree/main/rules/linux> · <https://aquasecurity.github.io/starboard/v0.15.12/specs/NSA_Kubernetes_Hardening_Guidance_1.0.pdf>

규칙집 사이에 등급이 갈리는 곳도 있다.
Secret 조회는 Falco가 높게, Sigma가 낮게 매긴다.

### 2. 가르는 방법

MITRE의 Summiting the Pyramid가 틀을 준다 `[원문]`.
모호한 행위의 의도는 맥락으로 가르고, 맥락은 누가·무엇을·언제·어디서와 앞뒤 행위의 연쇄다.

- "Who: Authentication and privileges, examining who is operating within the network".
- "When: Analyzes access patterns, including the frequency of activity and whether operations are occurring outside of typical or expected hours."
- "Chain-level context focuses on observing co-occurring techniques … in order to establish intent."
- 출처: <https://center-for-threat-informed-defense.github.io/summiting-the-pyramid/analytic-design/context/>

방법별로 정리하면 이렇다.

**누가 · 어디서로 가른다.**

- MITRE ATT&CK T1078 `[원문]`: "Detection of containerized service accounts or compromised kubeconfigs being used for cluster access from unexpected nodes or IPs."
- Falco `Disallowed K8s User` `[원문]`: "Detect any k8s operation by users outside of an allowed set of users."
- Datadog `[추출]`: "look at the `user` and `sourceIPs` attributes to determine if the activity is coming from a known source".
- Elastic은 SSH와 authorized_keys에서 고정 허용 목록 대신 "처음 보는 값" 방식을 쓴다 `[원문]`.
- 전부 Kubernetes 감사 로그나 노드 로그를 전제한다.
- 감사 로그의 필드에도 한계가 있다 `[추출]`: sourceIPs는 "All but the last IP can be arbitrarily set by the client.", userAgent는 "must not be trusted."
- 출처: <https://attack.mitre.org/techniques/T1078/> · <https://www.datadoghq.com/blog/key-kubernetes-audit-logs-for-monitoring-cluster-security/> · <https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/>

**사전에 알려진 변경과 대조한다.**

- Google SRS 5장 `[원문]`: "When an event that generates an audit log occurs, we can associate it with a structured reference such as a bug number, ticket number, or customer case number. Doing so allows us to build programmatic checks of the audit logs."
- NIST SP 800-92 `[원문]`: "Organizations should think carefully about possible sources of context, such as change management information".
- 유지보수 창 — Elastic `[원문]`: "Alerts continue to be generated, however notifications are suppressed".
- Alertmanager `[원문]`: "Silences are a straightforward way to simply mute alerts for a given time."
- 출처: <https://google.github.io/building-secure-and-reliable-systems/raw/ch05.html> · <https://nvlpubs.nist.gov/nistpubs/Legacy/SP/nistspecialpublication800-92.pdf> · <https://www.elastic.co/docs/explore-analyze/alerts-cases/alerts/maintenance-windows>

**드물게 쓰는 경로는 쓰일 때마다 알린다.**

- AWS root `[원문]`: "monitor, alert, and report the sign in and use of root user credentials, including alerts that announce root user sign-in and usage."
- Microsoft Entra 비상 계정 `[원문]`: "Configure alerts for every use of an emergency access account." / "you can verify these accounts are only used for testing or actual emergencies."
- Google SRS `[원문]`: "All uses of a breakglass mechanism should be closely monitored."
- 같은 책의 경고 `[원문]`: "breakglass use can become an everyday occurrence, losing its sense of importance or urgency."
- 출처: <https://docs.aws.amazon.com/IAM/latest/UserGuide/root-user-best-practices.html> · <https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access>

**접근 경로를 하나로 좁히고 그때 다시 인증한다.**

- Google SRS `[원문]`: "you can fall back to a heavily monitored and restricted proxy machine (or bastion)."
- Tailscale SSH check mode `[원문]`: "connections over Tailscale SSH can require a user to re-authenticate before establishing an SSH connection."
- 탐지가 아니라 접근 통제 쪽의 방법이다.
- 출처: <https://tailscale.com/kb/1193/tailscale-ssh>

**정상 사용이 없는 미끼를 둔다.**

- Canarytokens `[추출]`: "Place them where nobody should be poking around and get a clear alarm if they are accessed."
- Lenny Zeltser `[원문]`: "Alerts stay high-signal because nothing legitimate should trigger them."
- 실제 탐지 사례 — Grafana Labs, 2025-04-28 `[원문]`: "One of the thousands of canary tokens we have deployed across our code and infrastructure had been triggered, immediately notifying our global team."
- Kubernetes 서비스 계정을 미끼로 쓴 사례 — Brad Geesaman, 2021 `[원문]`: "any time the `tiller` `serviceaccount` token is used to authenticate successfully against the API server, it indicates malicious access is already obtained".
  전제는 감사 로그다: "This requires that your cluster is configured to send the proper audit logs to a central location".
  저자는 "this approach is experimental"이라고 적는다.
- 한계 — Rhino Security Labs `[원문]`: 공격자가 알럿 없이 미끼임을 식별한 사례 — "This allowed us to determine if a set of compromised keys were being used as honeytokens without triggering their alerts."
  글이 오래됐고 지금의 동작은 확인하지 않았다.
- 한계 — 자기 도구나 크롤러가 미끼를 건드리는 경우를 따로 막아야 한다고 Zeltser와 OWASP AppSensor가 적는다.
- 출처: <https://docs.canarytokens.org/guide/> · <https://zeltser.com/plant-honeytokens> · <https://grafana.com/blog/grafana-security-update-no-customer-impact-from-github-workflow-vulnerability/> · <https://gist.github.com/bgeesaman/5eb2b52c9290c4afd0b1e704e150fa78> · <https://rhinosecuritylabs.com/aws/aws-iam-enumeration-2-0-bypassing-cloudtrail-logging/>

**프로파일링(평소와 다른 것)은 단독으로 쓰지 말라는 경고가 있다.**

- NIST SP 800-61r2 `[원문]`: "In practice, it is difficult to detect incidents accurately using most profiling techniques; organizations should use profiling as one of several detection and analysis techniques."
- 출처: <https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-61r2.pdf>

### 3. 예외의 위험

- MITRE Summiting the Pyramid `[원문]`: "An exclusion reduces unwanted alerts by deliberately creating an area in which the analytic will not fire. If that area is too broad or easily reproduced by an adversary, the exclusion can become an evasion opportunity."
- 같은 문서의 설계 기준 `[원문]`: "prefer specific, known benign activity over broad categories; consider how much control an adversary has over the excluded values; understand the blind spot created by the exclusion; and periodically review whether the exclusion remains necessary and safe."
- Falco `[원문]`: 예외는 행위자·행위·대상을 함께 묶으라고 한다 — "but not a process name only (too broad)."
- Google SRS 15장 `[원문]`: "Operational overload and alert fatigue can lead you to grow a blind spot, and thus normalize deviance."
- 출처: <https://center-for-threat-informed-defense.github.io/summiting-the-pyramid/analytic-design/buildingdetections/> · <https://falco.org/docs/concepts/rules/exceptions/> · <https://google.github.io/building-secure-and-reliable-systems/raw/ch15.html>

오탐을 줄일지 안을지는 갈린다.
Palantir는 낮추지 못하면 알럿을 버리라고 하고 `[원문]`, Red Canary는 넓게 잡고 오탐을 안는다 `[원문]`.
Red Canary의 전제는 모든 이벤트를 분석가가 본다는 것이다.
출처: <https://github.com/palantir/alerting-detection-strategy-framework/blob/master/ADS-Framework.md> · <https://redcanary.com/blog/security-operations/detection-engineering/>

### 4. 보안 알럿의 등급

탐지 규칙의 등급은 확실성으로, 인시던트의 등급은 영향으로 매긴다.

- Sigma 규격 `[원문]`: "`critical`: Highly relevant event that indicates an incident. Critical events should be reviewed immediately. It is used only for cases in which probability borders certainty."
- 같은 규격 `[원문]`: "`low`: Notable event but rarely an incident. Low rated events can be relevant in high numbers or combination with others. Immediate reaction shouldn't be necessary, but a regular review is recommended."
- Elastic `[원문]`: 단독으로는 볼 가치가 없는 신호를 조합의 원료로 둔다 — "activity that isn't worth triaging on its own but matters in combination with other activity."
- GitLab 보안 인시던트 표 `[원문]`: 확인된 장악("External actor controls a highly privileged GitLab service account")이 Severity 1이고, 의심("Suspected unauthorized access into sensitive GitLab systems")이 Severity 2다.
- NIST SP 800-61r2 `[원문]`: "Even if an indicator is accurate, it does not necessarily mean that an incident has occurred."
- 출처: <https://github.com/SigmaHQ/sigma-specification/blob/main/specification/sigma-rules-specification.md> · <https://www.elastic.co/guide/en/security/current/building-block-rule.html> · <https://handbook.gitlab.com/handbook/security/security-operations/sirt/severity-matrix/>

### 5. 한 사람이 운영할 때

- 로그인 알림은 개인 운영자의 흔한 관행으로 나온다.
  Andreas Heigl `[원문]`: "On servers I maintain I usually have a script running that sends an email whenever someone logs in via SSH. … It's not bulletproof but at least provides me with a certain level of safety that everything is all right."
  Linuxiac `[원문]`: "Even if you're the only one with access, it's good practice to keep an eye on connections."
- 두 글 모두 본인 로그인을 걸러 내는 방법이나 확인 절차는 적지 않는다.
- 출발지 허용 목록과 조합한 개인 도구가 있다 `[원문]`: "IF (ssh successful authentication ip address NOT IN ip whitelist) … then send email notification".
- 팀을 전제한 통제는 한 사람에게 그대로 옮겨지지 않는다.
  Teleport `[원문]`: "users cannot approve their own requests".
- MITRE ATT&CK T1078은 본인 확인의 전제를 적는다 `[원문]`: 휴면 계정이 악용되면 "the original account user will not be present to identify any anomalous activity taking place on their account."
- 출처: <https://andreas.heigl.org/2023/11/17/email-notification-for-ssh-logins/> · <https://linuxiac.com/how-to-get-notified-on-ssh-logins-on-linux/> · <https://github.com/t3l3machus/ssh-log-alert> · <https://goteleport.com/docs/identity-governance/access-requests/>

### 6. Kubernetes 감사 로그의 수준

- kubernetes.io `[원문]`: "If the flag is omitted, no events are logged."
- CIS Kubernetes Benchmark 3.2.2 `[원문]`: "For most requests, minimally logging at the Metadata level is recommended".
- Metadata 수준은 요청 본문을 남기지 않는다.
  Elastic의 권한 높은 파드·hostPath·cluster-admin 규칙은 요청 본문을 쓰므로 그 수준에서는 맞지 않는다 `[원문]`.
- 출처: <https://github.com/kubernetes/website/blob/main/content/en/docs/tasks/debug/debug-cluster/audit.md> · <https://github.com/aquasecurity/kube-bench/blob/main/cfg/cis-1.9/controlplane.yaml>

### 찾지 못한 것

- "내가 한 것이 아니면 침입"이라는 자기 확인을 방법으로 명시한 출처.
  로그인 알림 글들은 알림을 보내는 데서 끝난다.
- 확인(acknowledge) 기반 처리를 1인 운영의 보안 알럿에 적용한 사례.
- "충실도가 높고 양이 적은 탐지만 호출한다"를 그 문장으로 말한 일차 출처.
  가장 가까운 것은 Sigma의 critical 정의다.
- Prometheus · Loki · Alertmanager만으로 이 구분을 구현한 사례.
- 작업 시간이 불규칙한 1인 운영에서 시간대 기반 구분의 한계를 다룬 글.
- NSA/CISA 가이드 v1.2, CIS Controls v8, CIS Linux Benchmark의 원문. 열지 못했다.

## 논의 문서로 가져가는 것

- 노드 로그인, 권한 높은 파드, 파드 명령 실행 같은 신호는 업계 규칙집에서도 중간 이하 등급이고, 정상 관리 작업이 오탐 사유로 적혀 있다.
- 탐지 규칙의 critical은 "확률이 확실성에 가까울 때만"이라는 정의가 있다(Sigma).
- 가르는 기준은 누가·어디서·언제와 앞뒤 행위의 연쇄이고, 누가·어디서는 감사 로그와 노드 로그를 전제한다.
- 드물게 쓰는 경로는 쓰일 때마다 알린다는 관행이 있다(AWS root, Entra 비상 계정, break-glass).
  그 경로가 일상이 되면 뜻을 잃는다는 경고가 함께 있다.
- 사전에 알려진 변경과 대조하는 방법이 있고, Alertmanager의 silence가 그 수단이 될 수 있다.
- 미끼는 정상 사용이 없어서 오탐 문제가 생기지 않는다.
  Kubernetes에서는 감사 로그를 전제하고, 공격자가 미끼임을 알아낸 사례가 있다.
- 예외는 사각을 만든다.
  넓거나 공격자가 흉내 낼 수 있는 예외는 회피 통로가 된다.
- 한 사람이 운영할 때의 자기 확인 방식을 명시한 출처는 찾지 못했다.
