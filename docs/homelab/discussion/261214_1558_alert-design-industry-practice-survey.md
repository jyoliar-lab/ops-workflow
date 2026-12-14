---
type: discussion
kind: survey
goal: alert-design
topic: homelab
subjects: [alertmanager, prometheus, loki, kube-prometheus-stack]
status: done
related: [docs/homelab/discussion/261214_1559_alert-rules-severity-and-dedup-design.md]
---

# 다른 조직은 알럿을 어떻게 설계하나 — 조사 (2026-12-14)

## 질문

논의 문서의 열린 축 넷이 바깥 사례를 물었다.
등급을 무엇으로 정의하고 무엇을 알럿으로 삼는가(4-1 · 4-2), 한 원인이 여러 알럿을 낼 때 어떻게 줄이는가(4-5), 환경에 따라 등급을 달리하는가(4-6), 입구의 탐색·공격 시도를 지금 있는 Prometheus·Loki로 어떻게 알럿화하는가(4-3 · 4-4).

## 조사

조사일은 전부 2026-12-14다.
인용 옆의 표시는 확인 방식이다.
`[원문]`은 페이지 원문을 내려받아 문장을 대조한 것이고, `[추출]`은 페이지를 열어 뽑은 발췌라 문장이 잘렸거나 미세하게 다를 수 있다.

### 1. 등급의 정의

알럿 등급은 대응 시한·채널로, 인시던트 등급은 영향으로 정의하는 쪽으로 갈린다.

| 출처 | 정의 방식 | 핵심 인용 |
|---|---|---|
| monitoring-mixins 가이드 `[원문]` | 긴급도·라우팅 | "`critical` for alerts that require immediate action." / "`warning` for alerts that require action eventually but not urgently enough to wake someone up" / "`info` … Those alerts aren't usually routed anywhere, but can be inspected during troubleshooting." |
| kubernetes-mixin README `[원문]` | 긴급도 | "While the community has not yet fully agreed on alert severities" / "Critical: An issue, that needs to page a person to take instant action" / "Warning: … in the regular work queue or for during office hours" |
| OpenShift alerting-consistency `[원문]` | 영향 범위 + 시한 | "Reserve critical level alerts only for reporting conditions that may lead to loss of data or inability to deliver service for the cluster as a whole." / "Timeline: ~5 minutes." / warning "Timeline: ~60 minutes" / "Most alerts are likely to be warnings." |
| PagerDuty Alerting Principles `[추출]` | 대응 시한 | High "Requires immediate human action." / Medium "Requires human action within 24 hours." / Notification "No response required. Informational only." |
| Google SRE Book · Workbook `[원문]` | 출력 종류 | "pages and tickets are the only valid ways to get a human to take action." |
| GitLab `[추출]` | 등급이 채널을 정함 | "Alert severity determines where notifications are routed." |
| Atlassian `[원문]` · PagerDuty SEV `[추출]` | 영향(인시던트) | "Incident severity levels are a measurement of the impact an incident has on the business." |

- 출처: <https://github.com/monitoring-mixins/docs/blob/master/README.md> · <https://github.com/kubernetes-monitoring/kubernetes-mixin/blob/master/README.md> · <https://github.com/openshift/enhancements/blob/master/enhancements/monitoring/alerting-consistency.md> · <https://docs.pagerduty.com/ops-guides/incident-response-guide/alerting-principles> · <https://sre.google/workbook/alerting-on-slos/> · <https://gitlab-com.gitlab.io/gl-infra/observability/docs-hub/prep-guide/alerts-and-runbooks/> · <https://www.atlassian.com/incident-management/kpis/severity-levels>
- OpenShift는 critical의 분량에도 선을 긋는다 `[원문]`: "The group of critical alerts should be small, very well defined, highly documented, polished and with a high bar set for entry."
- info를 두고는 입장이 갈린다.
  mixin 가이드는 보통 라우팅하지 않는다고 하고, OpenShift는 "Use these sparingly"라 하며, SRE Workbook은 page와 ticket만 유효하다고 한다.

등급을 정하는 판정 질문은 Rob Ewaschuk의 글에 있다 `[원문]`.

- "Does it detect an otherwise undetected condition that is urgent, actionable and actively or imminently user-visible."
- "Can I take action in response to this alert? Is that action urgent, or could it wait until after I wake up or the end of the weekend or next quarter?"
- 출처: <https://docs.google.com/document/d/199PqyG3UsyXlwieHaqbGiWVa8eMWi8zzAn0YfcApr8Q/edit>

### 2. 무엇을 알럿으로 삼나

증상 우선에는 출처가 일치하고, 원인 기반을 어디까지 허용하느냐만 다르다.

- Prometheus 공식 문서 `[원문]`: "Aim to have as few alerts as possible, by alerting on symptoms that are associated with end-user pain rather than trying to catch every possible way that pain could be caused."
- 같은 문서 `[원문]`: "Only page on latency at one point in a stack. If a lower-level component is slower than it should be, but the overall user latency is fine, then there is no need to page."
- 같은 문서 `[추출]`: 메타모니터링은 따로 두라고 한다 — "It is important to have confidence that monitoring is working."
- Google SRE Book `[원문]`: "it's better to spend much more effort on catching symptoms than causes; when it comes to causes, only worry about very definite, very imminent causes."
- Ewaschuk `[원문]`: 원인 기반의 예외 — "There's (often) no symptoms to "almost" running out of quota or memory or disk I/O, etc., so you want rules to know you're walking towards a cliff. Use these sparingly".
- Ewaschuk `[원문]`: "Err on the side of removing noisy alerts – over-monitoring is a harder problem to solve than under-monitoring."
- SRE Workbook `[원문]`: SLO 소진율 알럿은 저트래픽에서 신호가 부족하다고 적고, 인공 트래픽을 대안으로 들되 단점도 적는다 — "if an issue affects real users but doesn't affect artificial traffic, the successful artificial requests hide the real user signal".
- 출처: <https://prometheus.io/docs/practices/alerting/> · <https://sre.google/sre-book/monitoring-distributed-systems/> · <https://sre.google/workbook/alerting-on-slos/>

"조치 가능해야 한다"는 요구의 범위는 출처마다 다르다.
SRE Book과 Ewaschuk는 page에 대해 말하고, Grafana `[추출]`와 PagerDuty는 알럿 전체에 건다.

### 3. 기본 제공 규칙을 그대로 쓰는 것

수단은 문서화돼 있고, 언제 쓰라는 지침은 없다.

- kube-prometheus README `[원문]`: 규칙을 "composable jsonnet as a library for users to customize to their needs"라고 소개한다.
- kube-prometheus-stack 차트 values `[원문]`: `defaultRules.customRules`("Custom rules to override "for" and "severity" in defaultRules"), `defaultRules.disabled`("Disabled PrometheusRule alerts"), `additionalRuleLabels`, `appNamespacesTarget`("Reduce app namespace alert scope")이 있다.
- OpenShift `[원문]`: 같은 상류 규칙을 받되 critical에 runbook을 의무로 얹는다 — "All critical alerts MUST include a `runbook_url` annotation."
- 출처: <https://github.com/prometheus-operator/kube-prometheus> · <https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/values.yaml>
- 찾지 못한 것: kube-prometheus나 kubernetes-mixin이 기본 규칙을 끄거나 등급을 바꾸라고 권하는 문장.

### 4. 한 원인이 여러 알럿을 낼 때

Alertmanager 공식 문서가 세 수단의 쓰임을 가른다 `[원문]`.

- 묶음: "Grouping categorizes alerts of similar nature into a single notification. This is especially useful during larger outages when many systems fail at once".
- 억제: "This allows establishing dependencies between systems or services such that only the most relevant of a set of interconnected alerts are sent out during an outage."
- 억제의 예: "An alert is firing that informs that an entire cluster is not reachable. Alertmanager can be configured to mute all other alerts concerning this cluster if that particular alert is firing."
- 억제의 함정: `equal`에 적은 레이블이 양쪽에 모두 없으면 억제가 적용된다.
- 억제의 함정: "if group_wait is too short … alerts that should be inhibited might not be inhibited if the inhibiting alerts have not arrived in time."
- 출처: <https://prometheus.io/docs/alerting/latest/alertmanager/> · <https://prometheus.io/docs/alerting/latest/configuration/>

kube-prometheus와 kube-prometheus-stack 차트(확인 시점 `version: 96.2.1`)가 기본으로 싣는 억제 규칙은 셋이다 `[원문]`.

```
- equal: [namespace, alertname]
  source_matchers: ["severity = critical"]
  target_matchers: ["severity =~ warning|info"]
- equal: [namespace, alertname]
  source_matchers: ["severity = warning"]
  target_matchers: ["severity = info"]
- equal: [namespace]
  source_matchers: ["alertname = InfoInhibitor"]
  target_matchers: ["severity = info"]
```

- 기본 라우트의 묶음 기준은 `group_by: [namespace]`다.
- 첫 규칙은 같은 이름이 두 등급으로 정의된 기본 규칙(예: `NodeFilesystemAlmostOutOfSpace`의 warning·critical 쌍)과 맞물리는 구조다.
  이 의도를 설명하는 문장은 저장소에서 찾지 못했고, 두 파일을 나란히 본 결과다.
- InfoInhibitor 런북 `[원문]`: "By themselves, the info-level alerts are sometimes very noisy, but they are relevant when combined with other alerts."
- 출처: <https://raw.githubusercontent.com/prometheus-operator/kube-prometheus/main/manifests/alertmanager-secret.yaml> · <https://raw.githubusercontent.com/prometheus-community/helm-charts/main/charts/kube-prometheus-stack/values.yaml> · <https://runbooks.prometheus-operator.dev/runbooks/general/infoinhibitor/>

억제가 실패한 사례도 있다.
Cloudflare `[추출]`: "We found that Alertmanager inhibitions were not working sometimes." / "the failed inhibited alerts have an inhibition loop."
출처: <https://blog.cloudflare.com/alerts-observability/>

묶음 기준에는 합의가 없다.
kube-prometheus는 `namespace`, 공식 문서의 예시는 `cluster`와 `alertname`이고, 공식 문서는 특정 조합을 지시하지 않는다.

### 5. 환경에 따른 등급

확인한 출처 다수가 규칙과 등급은 그대로 두고 라우팅에서만 가른다.

- Robust Perception `[원문]`: "Each team can then have subroutes that might for example treat non-production pages as tickets".
- GitLab 런북 `[추출]`: 환경 라벨로 채널을 가르고, 호출 여부는 별도 라벨(`pager`)로 둔다.
- AlertKick `[추출]`: 환경 매처 라우트를 맨 앞에 둔다 — "Because first match wins, an `environment = staging` alert with `severity = critical` hits the non-prod subtree and never reaches the production paging routes below it."
- 반대 사례, devopsil `[추출]`: 스테이징용 규칙을 따로 써서 `severity: info`로 낮춘다.
- 출처: <https://www.robustperception.io/laying-out-alertmanager-routes/> · <https://runbooks.gitlab.com/monitoring/alerts_manual/> · <https://alertkick.com/blog/alertmanager-routing-tree-examples/> · <https://devopsil.com/articles/2026-03-20-prometheus-alerting-rules-practical-guide>
- 찾지 못한 것: 두 방식을 직접 비교한 출처, 그리고 한 클러스터 안에서 네임스페이스로 환경을 가를 때의 권위 있는 지침.

### 6. 보안 신호를 Prometheus·Loki 알럿으로

로그 기반 알럿은 Loki가 기본 기능으로 다룬다 `[원문]`.

- "We don't always control the source code of applications we run. Load balancers and many other components … don't expose the metrics we want."
- 고카디널리티 값(IP 등)에 대해: "these metrics can be extracted at _query time_, meaning we don't suffer the cardinality explosion in our metrics store."
- 출처: <https://grafana.com/docs/loki/latest/alert/>

OWASP는 무엇을 탐지 지점으로 삼을지 말하고, 임계 수치는 주지 않는다 `[원문]`.

- Logging Cheat Sheet: 기록 대상으로 "Input validation failures", "Authentication successes and failures", "Authorization (access control) failures", "suspicious JWT validation failures"를 든다.
- 같은 문서: 입력 검증 실패는 "Treat these as suspicious events, not proof of an attack", "Evaluate severity and alerting using repetition, correlation, and request context."
- Top 10 A09:2021: 실패 조건으로 "Penetration testing and scans by dynamic application security testing (DAST) tools … do not trigger alerts."를 든다.
- AppSensor ACE3(없는 자원 요청): "Requests for non-existent resources may occur for many reasons".
- AppSensor UT2(사용 속도): "a high number of requests quickly may indicate … reconnaissance for an attack".
- 출처: <https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html> · <https://top10.owasp.org/2021/A09_2021-Security_Logging_and_Monitoring_Failures/> · <https://owasp.org/www-project-appsensor/?tab=detection-points>

시도 단계의 등급은 출처마다 다르다.

| 출처 | 신호 | 등급 |
|---|---|---|
| systemshardening.com `[추출]` | 단일 출처 인증 실패 급증 | warning |
| 같은 글 | 다수 출처에서 동시 인증 실패 | critical |
| 같은 글 | Kubernetes API 거부가 7일 평균의 3배 초과 | warning |
| VoidQuark `[추출]` | SSH 실패 15건/15분 | critical |
| Sigma `web_susp_useragents` `[원문]` | 스캐너 User-Agent | medium |
| Sigma `web_sql_injection_in_access_logs` `[원문]` | SQL 주입 문자열, 404 응답은 제외 | high |

- 출처: <https://www.systemshardening.com/articles/observability/prometheus-security-metrics/> · <https://voidquark.com/blog/parsing-ssh-logs-with-grafana-loki/> · <https://github.com/SigmaHQ/sigma/tree/master/rules/web/webserver_generic>
- 시도와 성공을 가르지 않는 규칙의 비용은 논문 하나가 다룬다 `[추출]`: "rules that … do not distinguish (un)successful malicious actions, cause significantly more workload for SOC analysts."
  대상은 Suricata 규칙이다.
  출처: <https://arxiv.org/abs/2501.09808>

배경 소음과 표적 공격을 가르는 기준도 갈린다.
GreyNoise(벤더) `[추출]`는 외부 평판 데이터를, systemshardening은 자기 기준선 대비 배수를, OWASP는 "repetition, correlation, and request context"를 든다.

찾지 못한 것.

- 웹 입구의 4xx 급증을 단일 클라이언트 집중도나 기준선 대비 증가로 알럿화한 Prometheus·Loki 규칙의 일차 출처.
- 시도 대 성공의 등급을 정하는 표준 기관의 명시 지침.
- NGINX Gateway Fabric이 상태 코드별 메트릭을 내는지. 문서 사이트를 열지 못했다.
- 1인·소규모 운영 관점의 글. 검색에 나온 것은 열어 확인하지 못했다.

## 논의 문서로 가져가는 것

- 알럿 등급을 대응 시한으로 정의하는 것은 흔한 방식이고, "24시간 이내"는 PagerDuty의 중간 등급과 같다.
- critical의 문턱을 "전체 서비스 불능 또는 데이터 손실"로 높게 두고 대부분을 warning으로 두는 사례가 있다(OpenShift).
- 출처들은 원인보다 증상에 알럿을 걸라는 데 일치하고, 원인 기반은 임박한 고갈류와 메타모니터링에 한해 둔다.
- 차트는 기본 규칙의 등급·지속 시간 변경과 개별 비활성화 수단을 제공한다.
- 차트 기본 억제 규칙 셋은 같은 `namespace`·`alertname`의 상위 등급이 하위 등급을 누르는 구조다.
- 의존 관계 억제는 공식 문서가 용도로 꼽지만, 억제 루프와 도착 순서로 실패한 사례가 있다.
- 환경 구분은 규칙이 아니라 라우팅에서 하는 사례가 다수다.
- 로그 기반 알럿은 Loki의 기본 기능이고, IP 같은 고카디널리티 값은 질의 시점 추출이 맞는 자리라고 한다.
- OWASP는 입력 검증 실패와 인증·인가 실패를 탐지 지점으로 꼽되 "공격의 증거가 아니라 의심 이벤트"로 다루라고 한다.
- 시도 단계의 등급과 배경 소음의 구분 기준에는 합의가 없다.
