use crate::{invalid_params, valid_method, RpcError};
use serde::{Deserialize, Serialize};
use std::collections::VecDeque;
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tokio::sync::{Notify, Semaphore};
use tokio::time::{timeout_at, Instant};

const CAPACITY: usize = 256;
pub(crate) const MAX_PAGE: u16 = 64;
pub(crate) const MAX_WAIT_MS: u16 = 5000;
const MAX_WAITERS: usize = 4;
pub(crate) const DEFAULT_PAGE: u16 = 32;

#[derive(Clone, Debug, Serialize)]
pub struct Event {
    pub sequence: u64,
    pub topic: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub outcome: Option<EventOutcome>,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum EventOutcome {
    Succeeded,
    Rejected,
    Interrupted,
}

#[derive(Debug, Serialize)]
pub struct EventPage {
    pub events: Vec<Event>,
    pub next_after: u64,
    pub latest: u64,
    pub missed: bool,
    pub cursor_ahead: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct EventQuery {
    #[serde(default)]
    pub(crate) after: u64,
    #[serde(default = "default_page")]
    pub(crate) limit: u16,
    #[serde(default)]
    pub(crate) wait_ms: u16,
}

fn default_page() -> u16 {
    DEFAULT_PAGE
}

#[derive(Default)]
struct History {
    latest: u64,
    events: VecDeque<Event>,
}

struct Log {
    history: Mutex<History>,
    changed: Notify,
    waiters: Semaphore,
}

/// Bounded in-memory events shared by clones of the same registry. No external
/// publishers, payloads, filesystem paths, argument values or model text.
#[derive(Clone)]
pub struct EventLog(Arc<Log>);

impl Default for EventLog {
    fn default() -> Self {
        Self(Arc::new(Log {
            history: Mutex::new(History::default()),
            changed: Notify::new(),
            waiters: Semaphore::new(MAX_WAITERS),
        }))
    }
}

impl EventLog {
    /// Record a fixed, server-owned topic such as `agent.completed`.
    pub fn publish(&self, topic: &'static str) -> Result<(), &'static str> {
        if !valid_method(topic) {
            return Err("invalid event topic");
        }
        self.record(topic, None);
        Ok(())
    }

    pub(crate) fn record(&self, topic: &str, outcome: Option<EventOutcome>) {
        let mut history = self.0.history.lock().expect("event history lock");
        if history.events.len() == CAPACITY {
            history.events.pop_front();
        }
        history.latest += 1;
        let sequence = history.latest;
        history.events.push_back(Event {
            sequence,
            topic: topic.to_owned(),
            outcome,
        });
        drop(history);
        self.0.changed.notify_waiters();
    }

    pub(crate) fn counts(&self) -> (u64, usize) {
        let history = self.0.history.lock().expect("event history lock");
        (history.latest, history.events.len())
    }

    fn page(&self, after: u64, limit: u16) -> EventPage {
        let history = self.0.history.lock().expect("event history lock");
        let missed = history
            .events
            .front()
            .is_some_and(|first| after < first.sequence.saturating_sub(1));
        let cursor_ahead = after > history.latest;
        let events: Vec<_> = history
            .events
            .iter()
            .filter(|event| event.sequence > after)
            .take(usize::from(limit))
            .cloned()
            .collect();
        let next_after = events.last().map_or_else(
            || if cursor_ahead { history.latest } else { after },
            |event| event.sequence,
        );
        EventPage {
            events,
            next_after,
            latest: history.latest,
            missed,
            cursor_ahead,
        }
    }

    /// Page a process-local stream. Long waits consume a limited subscriber slot
    /// and return an empty page on timeout.
    pub async fn query(&self, after: u64, limit: u16, wait_ms: u16) -> Result<EventPage, RpcError> {
        if !(1..=MAX_PAGE).contains(&limit) || wait_ms > MAX_WAIT_MS {
            return Err(invalid_params());
        }
        let page = self.page(after, limit);
        if wait_ms == 0 || !page.events.is_empty() || page.cursor_ahead {
            return Ok(page);
        }
        let _permit = self
            .0
            .waiters
            .try_acquire()
            .map_err(|_| RpcError::new("event_wait_busy", "Event subscriber limit reached"))?;
        let deadline = Instant::now() + Duration::from_millis(u64::from(wait_ms));
        loop {
            let notification = self.0.changed.notified();
            tokio::pin!(notification);
            notification.as_mut().enable();
            let page = self.page(after, limit);
            if !page.events.is_empty() || page.cursor_ahead {
                return Ok(page);
            }
            if timeout_at(deadline, notification).await.is_err() {
                return Ok(self.page(after, limit));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::future::ready;

    #[tokio::test]
    async fn waiting_queries_have_a_cap_and_release_slots_when_cancelled() {
        let log = EventLog::default();
        let mut subscriptions: Vec<_> = (0..MAX_WAITERS)
            .map(|_| Box::pin(log.query(0, 1, MAX_WAIT_MS)))
            .collect();
        for subscription in &mut subscriptions {
            tokio::select! {
                biased;
                _ = subscription => panic!("subscription completed before any event"),
                _ = ready(()) => {}
            }
        }
        let busy = log.query(0, 1, MAX_WAIT_MS).await.unwrap_err();
        assert_eq!(busy.code, "event_wait_busy");
        assert!(log.query(0, 1, 0).await.unwrap().events.is_empty());

        subscriptions.pop();
        assert!(log.query(0, 1, 1).await.unwrap().events.is_empty());
        log.publish("agent.completed").unwrap();
        for subscription in subscriptions {
            assert_eq!(
                subscription.await.unwrap().events[0].topic,
                "agent.completed"
            );
        }
    }
}
