# Triage Labels

The skills speak in terms of five canonical triage roles. This file maps those roles to the actual label strings used in this repo's issue tracker.

| Label in mattpocock/skills | Label in our tracker | Meaning                                  |
| -------------------------- | -------------------- | ---------------------------------------- |
| `needs-triage`             | `needs-triage`       | Maintainer needs to evaluate this issue  |
| `needs-info`               | `needs-info`         | Waiting on reporter for more information |
| `ready-for-agent`          | `ready-for-agent`    | Fully specified, ready for an AFK agent  |
| `ready-for-human`          | `ready-for-human`    | Requires human implementation            |
| `wontfix`                  | `wontfix`            | Will not be actioned                     |

When a skill mentions a role (e.g. "apply the AFK-ready triage label"), use the corresponding label string from this table.

## Wayfinder labels

`/wayfinder` adds these on top of the five triage roles; they mark what a map ticket *is*, not where it sits in triage:

| Label                  | Meaning                                             |
| ---------------------- | --------------------------------------------------- |
| `wayfinder:map`       | The map issue itself: one per exploration effort     |
| `wayfinder:research`  | Child ticket: go read/verify something              |
| `wayfinder:prototype` | Child ticket: build a throwaway to answer a question |
| `wayfinder:grilling`  | Child ticket: interview the user about decisions    |
| `wayfinder:task`      | Child ticket: ordinary implementation work          |
