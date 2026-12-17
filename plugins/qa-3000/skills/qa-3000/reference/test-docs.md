# Test documentation formats

Three files per QA cycle, all under `docs/qa/` (kept out of git by
`.git/info/exclude` → `docs/qa/`; add the line if it is missing, never touch
`.gitignore`). `<KEY>` is the story, or both for two (the form in profile →
Repo and specs).

## `docs/qa/<KEY>.md` — impact + checklist + results

In the report language (`SKILL.md` → Report language): the example below is
the English default; another language takes its headings and phrases from
§ Report language at the end of this file. Short: the reference is a
3.5 KB Impact comment plus a 3.5 KB QA test plan, not a dump.

```markdown
# APP-325 — saved items

Tested: `main` @ `94db324` (PR #153), merged 2026-09-22. Report with screenshots: <artifact link>

## Release verdict                      — reference/release-verdict.md: the verdict line (🔴 Do not release / 🟡 Release with conditions / 🟢 Ready to release, N blockers, M conditions, K defects do not block); Blockers table: defect · why it blocks · new in this release — proof · reaches production · why it cannot wait for the next release; Conditions table: condition · what would change the verdict · who

## Impact
### What changes for the user           — 3–6 bullets, user-visible only
### Ticket breakdown                    — table: ticket · status · what shipped
### AC against what shipped             — only the divergences, table
### Verification                        — numbers: unit/widget, analyze, e2e — one line per PR (SKILL.md 3a): merged → CI's run (workflow, run link, the PR's merge commit, passed / failed / skipped) or one of the fixed phrases there, plus the skipped scenarios this cycle ran alone; unmerged → this cycle's run after a yes at Stop 1 (ref, passed / failed / skipped, minutes) or "e2e not run — CI runs it on merge", live run; for a bug, one row per bug case: its regression test `file:line`, red on the pre-fix ref (first error line), green on the fix, and its branch if this cycle wrote it
### Defects found                       — reproduced only, laid out by priority as SKILL.md → Phase 4 says; each says where it was reproduced (web @ ref / device, OS, build / by a person) and carries its `Capture:` line — video / screenshots / text with the reason, picked by the video test before the replay (SKILL.md 3c step 2); in the one-line groups (Medium, Low, Lowest) the link's label stands for it: video / screenshot / text — every claim about its reach carries its evidence label (SKILL.md → Evidence: a run, not the code), and it ends with → **<bug key>** once filed
### Rejected, with the reason           — every rejected lead, grouped: tool artefact · environment · by design (where it says so) · stand data; one line each, with its source (charter slug, R-NN, audit). A candidate that did not reproduce is not here: it is an open question
### Production risks (not checked)      — environment leads the stage cannot show for real but the app would handle badly in production too
### Known — do not file                 — by-design and decided-not-a-bug items

## Manual test plan
Build, account (without the password); per native run one line: platform ·
device, OS · build · account · run by (worker `<tab>` / subagent /
this session, after the web walk — and why); status legend:
`[x] ✅` pass · `[x] ❌` defect reproduces · `[ ] ◐` partly · `[ ]` not run ·
`[ ] N/A` stage data cannot reach it (say why)

### 1. <area>
- [ ] One line: the check, then **what failure to look for**.
  - `desktop ✅ · mobile ✅ · android ❌ · ios ✅` — one status per view and per platform the item names, then the result line, added after the run
```

Rules for the checklist: one checkbox = one line; every item names the failure
it hunts; unit / widget / static checks are CI's job and stay out; "decide X"
items are tasks, not checks — they go to an owners table; ~25 checks, not 100.
A result a person reports closes its item with "checked by hand — <who>,
<date>" — here only, never in a Jira comment. An AC unmet because its
requirement was never designed is not a checklist item — no ❌, no ◐ — and
not a bug: it goes to § AC against what shipped and the open questions for
product, never into Jira (`reference/charters.md` → Merge and sort).

**An analytics story** (`SKILL.md` → Phase 0): the checklist and the report
cover only its events — arrival, count per show, parameters and reasons,
entry points, delivery to the vendor — and the report is built around them.
Anything else is one line "blocker: … → owner", only where it blocked an
event check. Evidence is text (payloads, the vendor's timestamps): no UI
screenshots or video; bug drafts only for event defects.

After the checklist, the charters (`reference/charters.md`), written in
phase 2 and closed when each one replies:

```markdown
## Charters
| Slug | Setting | Start | Account | Charter | Outcome |
|---|---|---|---|---|---|
| saved-skeptic | numbers and copy | NAV-saved | qa+1@… | Starting at Saved, save and unsave three items; check every count and label against the rest of the app | budget · 3 findings: 1 kept (D-04), 2 rejected · not reached: the share sheet |
```

After the checklist, these tables:

```markdown
## Autotests
| What | Layer | Status | Link |
|---|---|---|---|
| Scenario: a saved item shows in Saved after a reload (gap CS-03) | e2e web | PR, defect check red at the count assertion | <PR link> |
| Unit and widget gaps (`<KEY>-tests.md` § 5) | unit, widget | recommendations for the developer | — |

## qa-3000 updates
| What | Status | Link |
|---|---|---|
| Navigation map: `pending.md` § <KEY> → `.claude/qa-3000/nav/` | PR | <PR link> |

## Needs a human
| Check | Why not on web | Device, setting, build | Steps (≤ 3) | Where to look | What to send |
|---|---|---|---|---|---|
| The sheet stays below the status bar | web has no safe area | iPhone with Dynamic Island, Larger Text max, stage ≥ <build> | Library → a list → an item | top of the sheet: handle and close button below the clock | screenshot |

## Decisions and access
| What | Who |
|---|---|

## Open questions
1. The question — to whom. Findings "by code, not reproduced — tried: …" go here too.
```

## `docs/qa/<KEY>-test-cases.md` — atomic cases (TestRail mirror)

In English — it mirrors TestRail and quotes UI copy verbatim: the English
string, plus the localization key when the case runs in another locale.

```markdown
# APP-325 Saved items — test cases

Smoke set: S-01, S-04, S-07 (★ below). TestRail: <section link, once pushed>

## Browsing
### S-01 ★ Saved tab lists every saved item — <C-id once pushed>
Precondition: account with three saved items, logged in.
1. Open the Saved tab.
2. Scroll to the end of the list.
Expected: three cards, each with a cover and a title, newest first.
```

Case rules: **one assertion per case**, **at most three steps**, the expected
result only after the last step. The precondition is only the state the
tester sets up before the steps (`Logged out.`, `On the code-entry screen.`,
`Account with the premium entitlement.`): no shared header, no
environment, build, library versions or dates — they go stale and tell the
tester nothing.
Ids `<PREFIX>-NN` are stable — checklist items, the tests audit and bugs refer
to them. Mark the **smoke** set (★): the cases whose failure blocks a release —
typically 10–15 % of the cases.

## `docs/qa/<KEY>-tests.md` — automated tests audit

Written by the tests-audit subagent, format in `prompts/tests-audit.md`.

## TestRail

Only the ★ smoke cases go to TestRail; the full set stays in the md file.
Profile → TestRail "none" turns this step off.

- Project and suite: profile → TestRail. The template, type and priority ids
  below are TestRail's defaults; the profile names any that differ on its
  instance, and the custom fields that are not enabled.
- Destination: a subsection named `<Feature> (<KEY>)` — e.g.
  `Saved items (APP-325)` — inside the feature's existing top-level section
  (`<skill>/scripts/testrail.py sections <project_id> <suite_id>`). Create it
  when missing (`testrail.py add-section <project_id> <suite_id> "<name>"
  <parent_id>`). A cross-cutting feature with no section of its own gets a
  top-level `<Feature> (<KEY>)`.
- One JSON array, one object per ★ case:
  `{"title": "S-01 …", "template_id": 2, "type_id": 6, "priority_id": 2, "custom_preconds": "…", "custom_steps_separated": [{"content": "…", "expected": ""}, {"content": "…", "expected": "…"}]}`
  — `template_id 2` is "Test Case (Steps)"; `type_id 6` Functional for
  behaviour the change introduces, `9` Regression for existing behaviour it
  must not break; `priority_id` as the profile says; the case's precondition
  in `custom_preconds`; `expected` only on the last step; leave out the
  fields the profile says are not enabled. Set `refs` to the story key only
  when profile → TestRail asks for Jira references on cases; never write the
  key into a precondition.
- Push: `python3 <skill>/scripts/testrail.py add-cases <section_id> <file.json>`
  with the credentials in `TESTRAIL_URL`, `TESTRAIL_USER` and
  `TESTRAIL_API_KEY` (or a JSON file `{"base_url", "email", "api_key"}` named
  by `TESTRAIL_CONFIG`). No credentials: hand the md over. Afterwards write
  each `C<id>` link next to its case in the md.

## Report language

`SKILL.md` → Report language picks it. English is the default and the
examples in this file and in `templates/report.html` use it. A report in
another language replaces every heading and fixed phrase with its
translation — Russian below, any other translated from the English column the
same way — keeps the same order and structure, and sets `<html lang>` on the
page.

| English (default) | Russian |
|---|---|
| Tested: `<ref>` … merged … Report with screenshots: | Проверено: `<ref>` … влит … Отчёт со скриншотами: |
| Release verdict: Do not release · Release with conditions · Ready to release | Вердикт по релизу: Не релизить · Релиз с условиями · Можно релизить |
| Blockers: Defect · Why it blocks · New in this release — proof · Reaches production · Why it cannot wait for the next release | Блокеры: Дефект · Почему блокирует · Новый в релизе — чем доказано · Дойдёт до прода · Почему не ждёт следующего релиза |
| Conditions: Condition · What would change the verdict · Who · possible blocker | Условия: Условие · Что изменит вердикт · Кто · возможный блокер |
| What changes for the user | Что меняется для пользователя |
| Ticket breakdown | Разбивка по тикетам |
| AC against what shipped | AC против того, что уехало |
| Verification | Верификация |
| Defects found | Найденные дефекты |
| Capture: video · screenshots · text | Носитель: видео · скриншоты · текст |
| (+ screenshot: …) · (+ console: …) · (+ text: …) · video requested — photo sent | (+ скриншот: …) · (+ консоль: …) · (+ текст: …) · видео запрошено — прислано фото |
| link label: video · screenshot · text | подпись ссылки: видео · скриншот · текст |
| screen recording | запись экрана |
| Rejected, with the reason — tool artefact · environment · by design · stand data | Отклонено по причине — артефакт инструмента · окружение · по задумке · данные стенда |
| Production risks (not checked) | Риски для прода (не проверено) |
| Known — do not file | Известное — не заводить |
| Manual test plan · Build, account | План ручного тестирования · Сборка, аккаунт |
| platform · device, OS · build · account · run by (worker / subagent / this session, after the web walk) | платформа · устройство, ОС · сборка · аккаунт · кто гонял (воркер / субагент / эта сессия, после веба) |
| legend: pass · defect reproduces · partial · not run · stage cannot reach it (why) | легенда: прошло · дефект воспроизводится · частично · не запускалось · стенд не даёт (почему) |
| Charters: Slug · Setting · Start · Account · Charter · Outcome | Чартеры: Slug · Установка · Старт · Аккаунт · Чартер · Итог |
| Needs a human: Check · Why not on web · Device, setting, build · Steps (≤ 3) · Where to look · What to send | Нужен человек: Проверка · Почему не на вебе · Устройство, настройка, сборка · Шаги (≤ 3) · Где смотреть · Что прислать |
| Autotests: What · Layer · Status · Link | Автотесты: Что · Слой · Статус · Ссылка |
| qa-3000 updates: What · Status · Link | Обновления qa-3000: Что · Статус · Ссылка |
| proposed · in progress (agent) · PR · declined · recommendations for the developer | предложено · в работе (агент) · PR · отклонено · рекомендации разработчику |
| Decisions and access: What · Who | Решения и доступы: Что · Кто |
| Open questions | Открытые вопросы |
| by code, not reproduced — tried: … | по коду, не воспроизведено — пробовал: … |
| run: <platform> · <device, OS> · <build> · by code, not confirmed by a run: … | прогон: <платформа> · <устройство, ОС> · <сборка> · по коду, прогоном не подтверждено: … |
| checked by hand — <who>, <date> | проверено вручную — <кто>, <дата> |
| e2e running — <link> · e2e not needed — no app code changed · e2e: no run yet — <when the next one is due> · e2e not run — CI runs it on merge · not covered by e2e | e2e идёт — <ссылка> · e2e не нужен — код приложения не менялся · e2e: прогона пока нет — <когда следующий> · e2e не прогонялись — CI прогонит при мерже · не покрыто e2e |
| (delta) | (дельта) |
| HTML: run report · Path I walked · Defects — … · Checked and clean | HTML: отчёт о прогоне · Путь, который я прошёл · Дефекты — … · Проверено и чисто |
| passed (tag) | пройдено (тег) |

The tests audit (`<KEY>-tests.md`) follows the same language: its brief's
language slot takes the report language.
