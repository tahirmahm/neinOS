# Time limits for maintained Objectives

A maintenance grant authorizes a particular managed source port to update one input on another Objective. Searchlight exposes optional time limits under **Inspect → Maintain → Set update timing**. Mission Control shows the active settings and journal outcomes. Existing grants migrate in place with normal priority and no deadline or maximum age. Both program versions, source generations, target revision, grant identity and expiry remain prerequisites for publication.

| Setting | Meaning |
| --- | --- |
| Update deadline | Finish within this many seconds from the source revision’s recorded update time. An explicit new grant starts the deadline from the later of authorization and that update. |
| Maximum source age | At the decision to publish, the direct source and every protected upstream revision used in the calculation must each be younger than this age. Renewing a grant cannot change the age of an input. |
| High priority | When eligible grants have the same earliest time limit, choose high priority first. This also applies when neither grant has a time limit. |
| Minimum interval, remaining attempts and grant expiry | The existing admission limits still apply. Admission charges one attempt, including an already missed time window. |

The CLI accepts `--deadline-seconds N`, `--max-age-seconds N` and `--priority 0|1`. Each optional duration may be 1 through 2,678,400 seconds. Native controls offer a smaller set of common values. Renewing requires the reviewed current source and target revisions, issues a new grant ID, and fences outstanding work against the previous ID.

## Admission and publication

The service considers at most 64 active grants and claims at most four concurrent leases across service processes. When every eligible grant has the default timing and priority, the earlier ordering by next eligible time and Objective ID remains in force. Otherwise, the scheduler orders eligible grants by their earliest direct-source freshness or deadline limit. After three bypasses a grant enters the aged group, which is served first in descending bypass count. A grant can still wait behind other aged grants. Aging persists across restarts and resets when a grant is admitted.

At admission the service follows pinned managed input references in one SQLite transaction. It checks every distinct upstream Objective generation, including protected inputs retained on the target, with a bound of 64 observed Objectives. It excludes the input being replaced. The oldest included timestamp can tighten the age limit. The bounded evaluator receives typed values only. At commit the writer transaction revalidates the full generation set, target revision, current grant, predecessor authority, lease and time window. It stages both the Objective and registry update in a savepoint. It checks time again after staging and rolls back those writes if a deadline, freshness cutoff, lease or predecessor grant has expired. Equality with a cutoff counts as expired.

The journal records the absolute UTC cutoffs and the final decision. A late or too-old attempt keeps the previous target revision and waits for a new source revision. A stale ancestor waits for the immediate source or target to change. These terminal decisions on a particular observation survive restart. Claiming is bounded by the attempt budget and minimum interval. Replacing, suspending or revoking a grant prevents a superseded worker from publishing.

In-flight checks also use Linux boot time, which includes suspend, to prevent a backward wall-clock adjustment from extending a leased attempt. A later boot invalidates an earlier boot’s unfinished lease. A local wall clock behind a reviewed grant or direct source timestamp defers time-constrained admission without spending an attempt. Timing across power-off requires an accurate system UTC clock. The deadline covers the managed decision under the writer lock. The filesystem flush and GUI notification can complete later.

## Measured host probe

The production service and isolated worker exercised four real-clock cases on x86-64 Linux. The probe verifies each committed revision using a fresh read of the database. It deliberately delays one transaction across its deadline and revokes another grant after evaluation. It records those interventions alongside the actual worker counts, decision times, outputs and runtime hashes. These four bounded cases establish rejection and rollback behavior. Throughput and guest responsiveness require separate measurements. [Raw host measurements](../../benchmarks/vektorbench/maintenance-policy-host.json) · [Probe](../../benchmarks/vektorbench/maintenance_policy.py)

```sh
nice -n 15 python3 benchmarks/vektorbench/maintenance_policy.py --output /tmp/maintenance-policy.json
PYTHONPATH=components/kern python3 -m unittest discover -s components/kern/tests -p 'test_maintenance*.py'
```
