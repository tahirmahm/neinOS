use neinos_memory::{Error, Memory};
use std::fs;
use std::os::unix::fs::symlink;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        static NEXT: AtomicUsize = AtomicUsize::new(0);
        let path = std::env::temp_dir().join(format!(
            "neinos-memory-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path).unwrap();
        Self(path)
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.0).unwrap();
    }
}

#[test]
fn refresh_is_incremental_and_clears_deleted_or_changed_content() {
    let temp = Fixture::new();
    let scope = temp.0.join("scope");
    let nested = scope.join("notes");
    fs::create_dir_all(&nested).unwrap();
    let document = nested.join("plans.md");
    fs::write(&document, "Genesis release plan").unwrap();

    let database = temp.0.join("index.db");
    let mut memory = Memory::open(&database, std::slice::from_ref(&scope)).unwrap();
    assert_eq!(memory.refresh().unwrap().indexed, 1);
    let hits = memory.search("Genesis release", 10).unwrap();
    assert_eq!(hits.len(), 1);
    assert_eq!(hits[0].path, document.to_str().unwrap());
    assert_eq!(hits[0].snippet, "Genesis release plan");
    assert_eq!(memory.refresh().unwrap().unchanged, 1);

    drop(memory);
    let mut memory = Memory::open(&database, &[scope]).unwrap();
    assert_eq!(memory.search("Genesis", 10).unwrap().len(), 1);
    fs::write(&document, "New content").unwrap();
    assert!(memory.search("Genesis", 10).unwrap().is_empty());
    let report = memory.refresh().unwrap();
    assert_eq!(report.indexed, 1);
    assert_eq!(report.removed, 1);
    assert_eq!(memory.search("content", 10).unwrap().len(), 1);

    fs::remove_file(document).unwrap();
    assert!(memory.search("content", 10).unwrap().is_empty());
    assert_eq!(memory.refresh().unwrap().removed, 1);
}

#[test]
fn excludes_escapes_hidden_files_and_unsupported_content() {
    let temp = Fixture::new();
    let scope = temp.0.join("scope");
    let outside = temp.0.join("outside");
    fs::create_dir(&scope).unwrap();
    fs::create_dir(&outside).unwrap();
    let outside_document = outside.join("secret.txt");
    fs::write(&outside_document, "extraneous").unwrap();
    symlink(&outside, scope.join("linked-directory")).unwrap();
    symlink(&outside_document, scope.join("linked-file.txt")).unwrap();
    fs::hard_link(&outside_document, scope.join("hard-link.txt")).unwrap();
    fs::write(scope.join(".hidden.txt"), "extraneous").unwrap();
    fs::write(scope.join("large.txt"), vec![b'a'; 256 * 1024 + 1]).unwrap();
    fs::write(scope.join("binary.txt"), [0xff]).unwrap();
    fs::write(scope.join("unsupported.pdf"), "extraneous").unwrap();
    let regular = scope.join("regular.txt");
    fs::write(&regular, "public").unwrap();

    let db = temp.0.join("index.db");
    let mut memory = Memory::open(&db, std::slice::from_ref(&scope)).unwrap();
    assert_eq!(memory.refresh().unwrap().indexed, 1);
    assert!(memory.search("extraneous", 10).unwrap().is_empty());

    fs::remove_file(&regular).unwrap();
    symlink(&outside_document, &regular).unwrap();
    assert!(memory.search("public", 10).unwrap().is_empty());
    assert_eq!(memory.refresh().unwrap().removed, 1);

    assert!(matches!(
        Memory::open(&db, &[scope.join("../outside")]),
        Err(Error::Invalid(_))
    ));
}

#[test]
fn revoking_scope_purges_persisted_hits() {
    let temp = Fixture::new();
    let db = temp.0.join("index.db");
    let scope = temp.0.join("scope");
    fs::create_dir(&scope).unwrap();
    fs::write(scope.join("document.txt"), "revoked").unwrap();
    let mut memory = Memory::open(&db, std::slice::from_ref(&scope)).unwrap();
    assert_eq!(memory.refresh().unwrap().indexed, 1);
    drop(memory);

    let memory = Memory::open(&db, &[]).unwrap();
    assert!(memory.search("revoked", 10).unwrap().is_empty());
    drop(memory);

    let memory = Memory::open(&db, &[scope]).unwrap();
    assert!(memory.search("revoked", 10).unwrap().is_empty());
    assert!(matches!(memory.search("\"*", 10), Err(Error::Invalid(_))));
    assert!(matches!(memory.search("r", 101), Err(Error::Invalid(_))));
}

#[test]
fn events_trigger_one_refresh_and_track_added_nested_directories() {
    let temp = Fixture::new();
    let scope = temp.0.join("scope");
    let nested = scope.join("notes");
    fs::create_dir(&scope).unwrap();
    let mut memory = Memory::open(temp.0.join("index.db"), std::slice::from_ref(&scope)).unwrap();
    assert!(memory.refresh_if_dirty().unwrap().is_some());
    assert!(memory.watch_healthy());
    assert!(memory.refresh_if_dirty().unwrap().is_none());

    fs::create_dir(&nested).unwrap();
    let document = nested.join("plans.md");
    fs::write(&document, "Genesis release plan").unwrap();
    assert_eq!(memory.refresh_if_dirty().unwrap().unwrap().indexed, 1);
    assert_eq!(memory.search("Genesis", 10).unwrap().len(), 1);
    assert!(memory.refresh_if_dirty().unwrap().is_none());

    fs::write(&document, "Delta release plan").unwrap();
    assert!(memory.search("Genesis", 10).unwrap().is_empty());
    assert_eq!(memory.refresh_if_dirty().unwrap().unwrap().indexed, 1);
    assert_eq!(memory.search("Delta", 10).unwrap().len(), 1);

    fs::remove_dir_all(&nested).unwrap();
    assert_eq!(memory.refresh_if_dirty().unwrap().unwrap().removed, 1);
    assert!(memory.search("Delta", 10).unwrap().is_empty());
    assert!(memory.refresh_if_dirty().unwrap().is_none());
}

#[test]
fn live_scope_replacement_cannot_reindex_revoked_roots() {
    let temp = Fixture::new();
    let scope = temp.0.join("scope");
    fs::create_dir(&scope).unwrap();
    let document = scope.join("document.txt");
    fs::write(&document, "secret content").unwrap();
    let database = temp.0.join("index.db");
    let mut memory = Memory::open(&database, std::slice::from_ref(&scope)).unwrap();
    assert_eq!(memory.refresh_if_dirty().unwrap().unwrap().indexed, 1);
    fs::write(&document, "secret content with a newer version").unwrap();

    memory.replace_roots(&[]).unwrap();
    assert!(memory.search("secret", 10).unwrap().is_empty());
    assert_eq!(memory.refresh_if_dirty().unwrap().unwrap().indexed, 0);
    assert!(memory.watch_healthy());
    assert!(memory.refresh_if_dirty().unwrap().is_none());
    drop(memory);

    let memory = Memory::open(&database, &[scope]).unwrap();
    assert!(memory.search("secret", 10).unwrap().is_empty());
}

#[test]
#[ignore = "requires an explicitly configured real local embedding provider"]
fn real_local_embedding_rank_and_revocation() {
    use neinos_memory::SemanticProvider;

    let address = std::env::var("NEINOS_EMBEDDING_TEST_ADDRESS")
        .unwrap()
        .parse()
        .unwrap();
    let model = std::env::var("NEINOS_EMBEDDING_TEST_MODEL").unwrap();
    let provider = SemanticProvider::new(address, &model).unwrap();
    let temp = Fixture::new();
    let scope = temp.0.join("scope");
    fs::create_dir(&scope).unwrap();
    let relevant = scope.join("z-aviation.txt");
    fs::write(
        &relevant,
        "A pilot controls an aircraft to take passengers to their destinations.",
    )
    .unwrap();
    fs::write(
        scope.join("a-baking.txt"),
        "Mix wheat flour and yeast to bake a loaf of bread.",
    )
    .unwrap();
    let mut memory = Memory::open(temp.0.join("index.db"), &[scope]).unwrap();
    memory.refresh_if_dirty().unwrap();
    let query = "Who flies commercial planes?";
    assert!(memory.search(query, 2).unwrap().is_empty());
    let hits = memory.semantic_search(&provider, query, 2).unwrap();
    for hit in &hits {
        println!("{} {:.4} {}", hit.path, hit.score, hit.version);
    }
    assert_eq!(hits.len(), 2);
    assert!(hits[0].path.ends_with("z-aviation.txt"));
    assert!(hits[0].score > hits[1].score);
    assert_eq!(hits[0].version.len(), 64);
    fs::remove_file(relevant).unwrap();
    let hits = memory.semantic_search(&provider, query, 2).unwrap();
    assert_eq!(hits.len(), 1);
    assert!(hits[0].path.ends_with("a-baking.txt"));
    memory.replace_roots(&[]).unwrap();
    assert!(memory
        .semantic_search(&provider, query, 2)
        .unwrap()
        .is_empty());
}
