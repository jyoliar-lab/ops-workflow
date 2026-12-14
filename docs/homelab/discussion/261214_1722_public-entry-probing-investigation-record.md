---
type: discussion
goal: alert-design
topic: homelab
subjects: [careerhub-public-gateway, oidc-server, cloudflared, api-composer, loki, tempo, node-exporter, cloudtrail]
status: active
ref-adrs: []
related:
  - docs/homelab/discussion/261214_1559_alert-rules-severity-and-dedup-design.md
---

# 공개 입구 표적 탐색 — 2026-12-13 사건 조사 기록

## 이 문서의 자리

2026-12-13의 공개 입구 탐색·공격 시도를 2026-12-14에 조사한 기록이다.
장애가 아니어서 티켓이 없고, 조사에서 읽은 원자료는 보존 기간이 지나면 사라진다.
앞선 장애 기록(`260730_2245_prometheus-tsdb-full-double-monitoring-failure.md`)의 선례를 따라 discussion으로 남긴다.
이 기록이 낳은 설계 논의는 `261214_1559_alert-rules-severity-and-dedup-design.md`다.

원자료가 사는 곳과 수명.

- 공개 게이트웨이 접근 로그와 api-composer 로그: Loki, 조회 한도 30일.
- 트레이스: Tempo.
- AWS 관리 이벤트: CloudTrail 이벤트 기록.
- OIDC 서버 · 관리용 게이트웨이 · `cloudflared` 로그: 파드에만 있고, 파드가 다시 뜨면 사라진다.

## 결론

한 출발지가 42분간 공개된 두 입구를 표적 탐색했고, 원래 공개된 정보 외에 얻은 것은 확인되지 않았다.
게이트웨이, 클러스터, 노드, AWS 어느 쪽에서도 안으로 들어온 흔적을 찾지 못했다.
직접 확인하지 못한 것은 아래 "확인하지 못한 것"에 있다.

## 타임라인 (UTC)

| 시각 | 일 |
|---|---|
| 12-12 23:01 ~ 23:12 | `142.86.138.178`이 공개 게이트웨이에 8건(`/`, `/api`, `/login`, `/robots.txt`), OIDC 서버에 1건. 사전 정찰로 보인다 |
| 12-13 12:46:17 | `142.86.136.70`이 공개 게이트웨이 탐색을 시작한다. User-Agent는 `curl/7.88.1` |
| 12-13 12:46 ~ 12:49 | 경로 추측(`/api/health`, `/api/debug/pprof/`, `/api/openapi.json` 등) |
| 12-13 13:01 ~ 13:03 | 깨진 토큰으로 인증 구간 시도. OIDC 서버에서 공개 문서 조회 |
| 12-13 13:17 ~ 13:24 | 정점. 위조 토큰(`alg: none`, 서명 변조), 주입, SSRF, 경로 우회. 분당 최대 73건 |
| 12-13 13:23 ~ 13:27 | OIDC 서버를 Kubernetes API 서버처럼 탐색 |
| 12-13 13:28:30 | 마지막 요청 |
| 12-14 03:30경 | 사람이 로그를 검색하다 발견한다 |

같은 대역(`142.86.*`)은 직전 7일과 12-13 15:00 이후에 접근이 없다.

## 무엇을 시도했고 어떻게 끝났나

**공개 게이트웨이 (`careerhub.jyo-liar.com`) — 389건**

| 시도 | 결과 |
|---|---|
| 경로 스캔 | 404 (201건) |
| `/.env`, `/etc/passwd`, `/metrics`, `/argocd/`, `/grafana/`, `/kagent/`, `/obs/`, `/auth/*` | 200이지만 393바이트. `/`와 크기가 같아 프런트엔드의 index.html 폴백으로 본다. 본문을 열어 확인한 것은 아니다 |
| `/api/my/*`에 위조 토큰 | 401 (26건). 성공한 인증 요청은 없다 |
| `encoded_query`에 NoSQL 연산자 · SQL 구문 · 정수 오버플로 | 400 (16건) |
| `companyName`에 SQL · NoSQL · 경로 순회 문자열 | 200, 3바이트(빈 결과) |
| `site` · `url` 값에 `169.254.169.254`, `10.18.100.3` | 200, 내부 gRPC 호출로만 끝남 |
| `/api//my/scrap-job`, `/api/%2e%2e/...` 등 경로 우회 | 301 |
| `/build/bundle.js.map` | 200, 339,061바이트. 3번 내려감 |

- 5xx는 0건이다.
- api-composer의 ERROR 로그 16건이 시각이 맞는다.
  `'none' signature type is not allowed`, `token signature is invalid`, `token is malformed`, `cannot unmarshal number 999999999999999999999999`다.
- 트레이스의 `span.net.sock.peer.addr`로 센 수(389건 · 8건)가 접근 로그와 같다.

**OIDC 서버 (`k8s-oidc.jyo-liar.com`) — 77건**

- `/livez`, `/apis`, `/openapi/v2`, `/version/`, `/debug/pprof/`, `/realms/master`, `/dex/...`, `/openid/v1/jwks/..;/version`, `PUT /`, `DELETE /`를 시도했다.
- 63건이 404다.
- 200은 14건이고 `/.well-known/openid-configuration`과 `/openid/v1/jwks`뿐이다.
  AWS STS가 읽도록 원래 공개된 문서이고, 서버는 정적 nginx다.

**SSRF와 주입 시도의 트레이스 5건**

- span은 게이트웨이, api-composer, 내부 gRPC 서비스(`posting-service`, `review-service`)뿐이고 응답은 전부 OK다.
- 바깥이나 내부 주소로 나가는 호출 span은 없다.
- 트레이스에 DB span이 없어, 주입 문자열이 어떤 질의로 실행됐는지는 보이지 않는다.

## 공격자는 무엇을 알고 왔나

프런트엔드만으로는 알 수 없는 값이 섞여 있었다.

| 공격자가 쓴 값 | 배포된 프런트엔드에 있나 | 있는 곳 |
|---|---|---|
| `/api/my/scrap-job/untagged`, `/auth/admin/ticket`, `encoded_query` | 있다 | `careerhub-front`, `auth-service`, `careerhub-api-composer` |
| `/api/contract/version` | 없다 | `careerhub-api-composer`, `careerhub-web` |
| `/kagent/`, `/obs/` | 없다 | `jyoliar-k8s`의 GitOps 매니페스트(관리용 호스트 이름) |
| `10.18.100.3` | 없다 | `onpremise-k8s`의 문서 한 줄, 그리고 `id.careerhub.jyo-liar.com`의 공개 DNS 응답 |
| `k8s-oidc.jyo-liar.com` | 없다 | `jyoliar-k8s`의 터널 설정 |

- 확인한 저장소는 전부 공개 상태다.
- 소스맵으로는 API 경로와 `encoded_query`의 구조까지 알 수 있다.
- `10.18.100.3`은 DNS 조회만으로도 알 수 있어, 저장소를 읽었다는 근거로는 약하다.
  나머지 셋은 공개 저장소를 가리킨다.
- 누구인지, 사이트와 저장소 중 어디서 먼저 왔는지는 알 수 없다.

## 안으로 들어온 흔적이 있는가 — 확인한 것

| 영역 | 확인 방법 | 범위 | 결과 |
|---|---|---|---|
| 공개 게이트웨이 | 접근 로그 11,842건 | 30일 | 인증 구간의 2xx 0건, 5xx 0건. 성공한 POST 17건은 전부 393바이트 폴백 |
| OIDC 서버 | 파드 로그 | 12-11 15:38 이후 | 공격 대역 외의 비정상 요청 없음 |
| 관리용 게이트웨이 2개 | 파드 로그 | 12-12 15:00 이후 | 12-13 하루 접근 0건 |
| `cloudflared` | 파드 로그 | 파드 수명 | 연결 끊김·재연결 경고만 |
| 클러스터 객체 | 직접 조회 | 14 ~ 30일 | 새 파드(크론 제외) · 새 권한 객체 · 새 워크로드 없음 |
| Kubernetes API | 메트릭 | 14일 | 403 응답 0건, 인증 시도는 성공만 |
| 노드 SSH | systemd 유닛 메트릭 | 30일 | 로그인 세션 없음 |
| AWS 역할 수임 | CloudTrail | 12-11 15:00 이후 | 3,490건 전부 홈랩의 출구 주소에서, 실패 0건, 클러스터의 서비스 계정 다섯 종류뿐 |
| AWS 계정 변경 | CloudTrail, 17개 리전 | 30일 | 예상 밖의 출발지 · 변경 없음 |

보조 사실.

- 관리용 호스트(`*.mg.jyo-liar.com`)와 `id.careerhub.jyo-liar.com`은 공개 DNS에서 사설 주소로 풀린다.
  인터넷에서 들어오는 길은 터널이 넘기는 두 호스트뿐이다.
- 노드 SSH의 확인 방법은 실제 접속으로 검증했다.
  로그인하면 `user@<UID>.service` 유닛이 메트릭에 잡힌다.
  성공한 로그인만 보이고, 실패한 시도와 출발지는 보이지 않는다.
- OIDC 발급자를 신뢰하는 IAM 역할 넷은 `aud`와 `sub`를 함께 검사한다.
  `ecr-image-puller`만 `sub`의 네임스페이스 부분이 와일드카드다.
- `cloudflared` 파드 두 개에 붙어 있던 임시 디버그 컨테이너는 운영자가 2026-10-29에 붙인 것이다.

## 다른 시간대

30일간 공개 게이트웨이의 404는 7,741건(65%)이고 거의 전부 자동 스캐너다.
WordPress · PHP · `cgi-bin` 경로를 치는 범용 스캔이 클라우드 주소에서 하루 한 묶음씩 반복된다.
앱의 실제 경로를 알고 공격 목적으로 쓴 출발지는 `142.86.136.70`뿐이다.
소스맵은 30일간 25번 내려갔고, 스캐너 10여 곳이 받아 갔다.

## 확인하지 못한 것

- **주입과 SSRF 입력의 처리.** `companyName`과 `site`가 질의에 어떻게 들어가는지 코드를 읽지 않았다.
  빈 결과가 입력 검증 때문인지 일치하는 데이터가 없어서인지 가르지 못했다.
- **계측되지 않은 외부 호출.** 나가는 호출 span이 없다는 것은 계측된 범위 안에서의 이야기다.
- **Kubernetes 감사 로그.** 수집되지 않는다. API 호출은 메트릭의 건수로만 봤다.
- **Secret.** 조회 도구에 목록 권한이 없어 새로 생긴 Secret 여부를 보지 못했다.
- **Cloudflare 쪽 기록.** 터널 앞단에서 차단된 요청은 클러스터에 남지 않는다.
- **AWS의 데이터 이벤트.** 관리 이벤트만 봤다.
- **`auth-service` · `posting-service`의 로그.** Loki에 잡히지 않아 보지 못했다.
- **기간.** OIDC 서버와 관리용 게이트웨이는 파드에 남은 2 ~ 3일치만 봤다.
- **`admin`의 콘솔 로그인 두 건.** 11-22와 12-02에 Windows 브라우저로 들어온 기록이 있다.
  같은 출구 주소에 MFA를 통과했으나 운영자 본인의 것인지 확인받지 않았다.

## 조사에서 드러난 구조적 관찰

**탐지**

- 알럿이 하나도 없었다. 발견은 우연이었다.
- 공개 입구 둘 중 OIDC 서버는 로그가 수집되지 않는다.
  공격의 77건을 볼 수 있었던 것은 파드가 다시 뜨지 않아서였다.
- 로그 수집 필터가 이름이 `-prod` · `-dev` · `-staging` · `-test`로 끝나는 네임스페이스만 받는다.
  `careerhub-stg`는 `staging`과 철자가 달라 빠져 있고, `nginx-gateway` · `oidc-provider` · `cloudflare-system`도 빠진다.
- 로그 수집기는 워커 5대에만 떠 있고, 컨트롤 플레인 3대에는 없다.
- 노드의 시스템 로그는 수집되지 않는다.
- 관리용 게이트웨이의 접근 로그에는 클라이언트 주소가 `10.244.1.0`으로만 찍힌다.
  서비스의 `externalTrafficPolicy`가 `Cluster`라서다.
  사설 주소로만 열려 있어 이것 때문에 `Local`로 바꾸지는 않기로 했다.

**노출**

- 소스맵이 공개돼 있다.
  열어 보니 비밀 값 · 내부 주소는 없고, 담긴 API 경로는 번들 본체에도 같은 문자열로 있다.
- 공개 경로의 파드 다섯이 `default` 서비스 계정의 토큰을 마운트한다. 묶인 역할은 없다.
- 읽기 전용 파일시스템과 루트 실행 금지는 공개 게이트웨이에만 걸려 있다.
- 네트워크 정책을 집행하는 구성 요소가 없다.
- `cloudflared`가 구버전이라는 경고가 파드 로그에 찍힌다(2026.10.5, 권장 2026.12.0).

## 후속

- 방어 조치는 읽기 전용 루트 파일시스템을 커리어허브와 공개 입구의 기본값으로 만드는 것과 `cloudflared` 버전을 올리는 것으로 정했다. 논의 문서 3-8에 있다.
  소스맵 차단과 서비스 계정 토큰 마운트 해제는 실제를 확인한 뒤 뺐다.
- 알럿 설계는 논의 문서의 열린 축으로 이어진다.
- 수집 범위의 공백은 별도 티켓 감이다.
- 주입과 SSRF 입력의 처리는 코드를 읽으면 닫힌다. 아직 하지 않았다.
