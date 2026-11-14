# Workflow

## One tracking system

GitHub is the execution source of truth. No Kanban board is maintained in Linear.

Repository: https://github.com/abdi130w/a2c-tsc-thesis (private)

## Board

Project: Thesis, number 1
URL: https://github.com/users/abdi130w/projects/1

Fields as created:

| Field | Type | Values |
| --- | --- | --- |
| Title | built in | text |
| Assignees | built in | users |
| Status | single select | Todo, In Progress, Done |
| Labels | built in | repository labels |
| Milestone | built in | repository milestones |
| Repository | built in | repository |
| Linked pull requests | built in | links |
| Reviewers | built in | users |
| Parent issue | built in | issue |
| Sub-issues progress | built in | counts |
| Created | built in | timestamp |
| Updated | built in | timestamp |
| Closed | built in | timestamp |

No custom fields are defined. Weekly deadlines are carried by milestones, not by a board field.

## Labels

| Label | Meaning |
| --- | --- |
| research | cited notes and frozen specifications |
| implementation | code and tests |
| experiment | runs, manifests and results |
| writing | thesis and article text |

## Milestones

| Milestone | Due |
| --- | --- |
| Week 1: 20 November 2026 | 2026-11-20 |

## Issue format

Title: `[YYYY-MM-DD] <specific verb and named artifact>`

Body sections, in this order: objective, scope, deliverable, acceptance, dependency, planned day, weekly deadline.

A research issue closes only with a cited note and a finite specification. An implementation issue closes only with its declared checks. An experiment issue closes only with saved results, not with a launched job.

## Mapping from the planning document

One dated group is one parent issue. Checklist entries inside the body follow the planning document. Research and implementation days stay separate issues and are linked through the dependency section.

## Local rules

- Small tables and figures are committed under results/. Raw outputs stay outside Git under results/raw/.
- Every run records seed, SUMO version and file hashes in summary.json.
- SUMO comes from the pinned eclipse-sumo wheel, so no system installation is required.
- Metric semantics are defined once in notes/algorithms/metrics.md and implemented once in src/evaluation/metrics.py.
