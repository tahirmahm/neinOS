use std::{
    os::unix::fs::{symlink, PermissionsExt},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    time::Duration,
};

use neinos_swarm::{EmptyParams, Error, Outcome, Scheduler, SearchParams, State, Step, Task};
use serde_json::{json, Value};
use tempfile::tempdir;
use tokio::{
    sync::{mpsc, Semaphore},
    time::{sleep, timeout},
};

fn ping() -> Step {
    Step::Ping(EmptyParams {})
}

async fn ready(_: Step) -> Result<Value, String> {
    Ok(json!({"ok":true}))
}

async fn until(scheduler: &Scheduler, id: u64, states: &[State]) -> Task {
    timeout(Duration::from_secs(2), async {
        loop {
            let task = scheduler.status(id).unwrap();
            if states.contains(&task.state) {
                return task;
            }
            sleep(Duration::from_millis(5)).await;
        }
    })
    .await
    .expect("task never reached the expected state")
}

#[test]
fn rejects_unregistered_methods_and_unknown_arguments() {
    for step in [
        json!({"method":"app.launch","params":{"app":"shell"}}),
        json!({"method":"system.ping","params":{"approval":true}}),
        json!({"method":"system.ping","params":{},"approval":true}),
        json!({"method":"memory.search","params":{"query":"x","limit":-1}}),
    ] {
        assert!(serde_json::from_value::<Step>(step).is_err());
    }
}

#[tokio::test]
async fn validation_and_replay_use_current_policy() {
    let dir = tempdir().unwrap();
    let allowed = Arc::new(AtomicBool::new(true));
    let scheduler = Scheduler::open(dir.path().join("swarm.db"), 2, {
        let allowed = Arc::clone(&allowed);
        move |step| {
            let authorized = allowed.load(Ordering::Acquire);
            async move {
                match step {
                    Step::Search(_) if !authorized => Err("internal permission detail".into()),
                    step => Ok(json!({"method":step.method()})),
                }
            }
        }
    })
    .unwrap();
    assert!(matches!(
        scheduler.submit(vec![]),
        Err(Error::InvalidWorkflow)
    ));
    assert!(matches!(
        scheduler.submit(vec![Step::Search(SearchParams {
            query: "x".into(),
            limit: 0,
        })]),
        Err(Error::InvalidWorkflow)
    ));
    let id = scheduler
        .submit(vec![
            ping(),
            Step::Search(SearchParams {
                query: "guide".into(),
                limit: 3,
            }),
        ])
        .unwrap();
    let initial = until(&scheduler, id, &[State::Succeeded]).await;
    assert_eq!(initial.logs.len(), 2);
    assert_eq!(
        initial.logs[1].result,
        Some(json!({"method":"memory.search"}))
    );

    allowed.store(false, Ordering::Release);
    let replay = scheduler.replay(id).unwrap();
    assert_ne!(id, replay);
    let failed = until(&scheduler, replay, &[State::Failed]).await;
    assert_eq!(failed.logs[0].outcome, Outcome::Succeeded);
    assert_eq!(failed.logs[1].outcome, Outcome::Failed);
    assert!(!serde_json::to_string(&failed)
        .unwrap()
        .contains("permission detail"));
}

#[tokio::test]
async fn queues_and_cancels_with_bounded_concurrency() {
    let dir = tempdir().unwrap();
    let permits = Arc::new(Semaphore::new(0));
    let (started, mut starts) = mpsc::unbounded_channel();
    let scheduler = Scheduler::open(dir.path().join("swarm.db"), 2, {
        let permits = Arc::clone(&permits);
        move |_| {
            let started = started.clone();
            let permits = Arc::clone(&permits);
            async move {
                started.send(()).unwrap();
                permits.acquire().await.unwrap().forget();
                Ok(Value::Null)
            }
        }
    })
    .unwrap();
    let first = scheduler.submit(vec![ping(), ping()]).unwrap();
    let second = scheduler.submit(vec![ping()]).unwrap();
    let third = scheduler.submit(vec![ping()]).unwrap();
    for _ in 0..2 {
        timeout(Duration::from_secs(2), starts.recv())
            .await
            .unwrap()
            .unwrap();
    }
    assert!(starts.try_recv().is_err());
    assert_eq!(scheduler.status(third).unwrap().state, State::Queued);
    assert_eq!(scheduler.cancel(third).unwrap().state, State::Cancelled);
    assert_eq!(scheduler.cancel(first).unwrap().state, State::Cancelling);
    permits.add_permits(2);
    let cancelled = until(&scheduler, first, &[State::Cancelled]).await;
    assert_eq!(cancelled.logs.len(), 1);
    until(&scheduler, second, &[State::Succeeded]).await;
    assert!(starts.try_recv().is_err());
}

#[tokio::test]
async fn private_database_resumes_queued_work_but_never_restarts_interrupted_work() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("swarm.db");
    let (started, mut starts) = mpsc::unbounded_channel();
    let scheduler = Scheduler::open(&path, 1, move |_| {
        let started = started.clone();
        async move {
            started.send(()).unwrap();
            std::future::pending::<Result<Value, String>>().await
        }
    })
    .unwrap();
    let interrupted = scheduler.submit(vec![ping()]).unwrap();
    timeout(Duration::from_secs(2), starts.recv())
        .await
        .unwrap()
        .unwrap();
    let queued = scheduler.submit(vec![ping()]).unwrap();
    assert!(matches!(
        Scheduler::open(&path, 1, ready),
        Err(Error::StorageLocked)
    ));
    drop(scheduler);

    let reopened = timeout(Duration::from_secs(2), async {
        loop {
            match Scheduler::open(&path, 1, ready) {
                Err(Error::StorageLocked) => sleep(Duration::from_millis(5)).await,
                opened => break opened.unwrap(),
            }
        }
    })
    .await
    .unwrap();
    let previous = reopened.status(interrupted).unwrap();
    assert_eq!(previous.state, State::Failed);
    assert_eq!(previous.logs[0].outcome, Outcome::Interrupted);
    until(&reopened, queued, &[State::Succeeded]).await;
}

#[tokio::test]
async fn rejects_public_and_symlink_database_paths() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("public.db");
    std::fs::write(&path, []).unwrap();
    std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o644)).unwrap();
    assert!(matches!(
        Scheduler::open(&path, 1, ready),
        Err(Error::InsecureStorage)
    ));
    let link = dir.path().join("link.db");
    symlink(path, &link).unwrap();
    assert!(Scheduler::open(link, 1, ready).is_err());
}

#[tokio::test]
async fn queue_limit_and_log_size_are_enforced() {
    let dir = tempdir().unwrap();
    let permits = Arc::new(Semaphore::new(0));
    let scheduler = Scheduler::open(dir.path().join("swarm.db"), 1, {
        let permits = Arc::clone(&permits);
        move |_| {
            let permits = Arc::clone(&permits);
            async move {
                permits.acquire().await.unwrap().forget();
                Ok(json!("x".repeat(8192)))
            }
        }
    })
    .unwrap();
    let first = scheduler.submit(vec![ping()]).unwrap();
    for _ in 1..128 {
        scheduler.submit(vec![ping()]).unwrap();
    }
    assert!(matches!(
        scheduler.submit(vec![ping()]),
        Err(Error::QueueFull)
    ));
    permits.add_permits(1);
    let task = until(&scheduler, first, &[State::Succeeded]).await;
    assert_eq!(task.logs[0].outcome, Outcome::ResultOmitted);
    assert!(task.logs[0].result.is_none());
}
