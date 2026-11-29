---
type: discussion
kind: survey
goal: public-face
topic: ops-workflow
subjects: [github-actions, github-profile-readme]
status: done
related: [261129_1618_profile-recent-completed-tickets.md]
---

# GitHub Actions 예약 실행의 한계와 다른 저장소에서의 트리거 — 조사 (2026-11-29)

## 질문

논의 문서의 4-1(갱신을 어디서 어떻게 돌리나)이 두 가지를 알고자 했다.
예약 워크플로를 손대지 않고 두면 계속 도는가.
다른 저장소의 사건(이슈가 닫힘)으로 프로필 저장소의 워크플로를 깨울 수 있는가.

## 조사

### 예약 워크플로는 비활성화될 수 있다

출처: GitHub Docs, "Disabling and enabling a workflow" — https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows (조사일 2026-11-29)

> "To prevent unnecessary workflow runs, scheduled workflows may be disabled automatically."

> "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days."

무엇이 "repository activity"인지는 이 페이지에 정의가 없다.
워크플로 자신이 만든 커밋이 활동으로 세어지는지는 이 조사로 알 수 없다.

### 예약 실행은 지연될 수 있고 최소 간격이 있다

출처: GitHub Docs, "Events that trigger workflows" — https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows (조사일 2026-11-29)

> "The `schedule` event can be delayed during periods of high loads of GitHub Actions workflow runs."

> "The shortest interval you can run scheduled workflows is once every 5 minutes."

### 다른 저장소에서 깨우는 길

출처: 같은 페이지 (조사일 2026-11-29)

`repository_dispatch`는 GitHub API로 일으키는 webhook 사건이라고 적혀 있다.

> "You can use the GitHub API to trigger a webhook event called `repository_dispatch`"

이 페이지는 그 API를 부르는 데 필요한 토큰과 권한을 말하지 않고 REST API 문서로 넘긴다.
`GITHUB_TOKEN`으로 만든 사건에 대해서는 이렇게 적혀 있다.

> "other `GITHUB_TOKEN`-triggered events do not create workflow runs at all."

예외로 `workflow_dispatch`와 `repository_dispatch`를 든다.

### 조사하지 못한 것

- 워크플로의 기본 토큰(`GITHUB_TOKEN`)으로 다른 조직의 public 저장소 이슈 · 타임라인을 읽을 수 있는지는 문서로 확인하지 않았다.
- 다른 저장소에 `repository_dispatch`를 보내는 데 필요한 토큰의 종류는 확인하지 않았다.

## 논의 문서로 가져가는 것

- public 저장소의 예약 워크플로는 60일간 저장소 활동이 없으면 자동으로 꺼진다. 무엇이 활동인지는 문서에 없다.
- 예약 실행은 지연될 수 있다. 하루 한 번 갱신에는 영향이 없다.
- 다른 저장소의 사건으로 깨우려면 API 호출(`repository_dispatch`)이 필요하다. 필요한 토큰은 확인하지 않았다.
