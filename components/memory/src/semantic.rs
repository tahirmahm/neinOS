use crate::{
    fingerprint, indexable, open_beneath, open_root, read_document, Error, Memory, MAX_QUERY_BYTES,
};
use reqwest::blocking::Client;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::io::Read;
use std::net::SocketAddr;
use std::path::Path;
use std::time::Duration;

const MAX_CANDIDATES: usize = 16;
const MAX_INPUT_BYTES: usize = 1024;
const MAX_RESPONSE_BYTES: usize = 2 * 1024 * 1024;
const MAX_DIMENSIONS: usize = 4096;

/// Local OpenAI-compatible embedding endpoint. No proxy or redirects are used.
pub struct SemanticProvider {
    client: Client,
    endpoint: String,
    model: String,
}

#[derive(Debug, Serialize)]
pub struct SemanticHit {
    pub path: String,
    pub snippet: String,
    /// Lowercase hex SHA-256 of the full UTF-8 document.
    pub version: String,
    pub score: f64,
}

#[derive(Deserialize)]
struct Batch {
    data: Vec<Embedding>,
}

#[derive(Deserialize)]
struct Embedding {
    index: usize,
    embedding: Vec<f32>,
}

struct Candidate {
    root: String,
    relative: String,
    stamp: String,
    input: String,
    version: String,
}

impl SemanticProvider {
    /// Build on a blocking worker, with the address and model chosen explicitly
    /// by the user. The endpoint must be a numeric loopback address.
    pub fn new(address: SocketAddr, model: &str) -> Result<Self, Error> {
        if !address.ip().is_loopback()
            || address.port() == 0
            || model.is_empty()
            || model.len() > 128
            || !model
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"-_.:/".contains(&byte))
        {
            return Err(Error::Invalid(
                "expected a local embedding endpoint and model",
            ));
        }
        let client = Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .connect_timeout(Duration::from_secs(2))
            .timeout(Duration::from_secs(20))
            .build()
            .map_err(|_| Error::Embedding("provider setup failed"))?;
        Ok(Self {
            client,
            endpoint: format!("http://{address}/v1/embeddings"),
            model: model.to_owned(),
        })
    }

    fn embed(&self, inputs: &[&str]) -> Result<Vec<Vec<f32>>, Error> {
        let response = self
            .client
            .post(&self.endpoint)
            .json(&serde_json::json!({"model": self.model, "input": inputs}))
            .send()
            .map_err(|_| Error::Embedding("provider unavailable"))?;
        if !response.status().is_success() {
            return Err(Error::Embedding("provider rejected the request"));
        }
        let mut bytes = Vec::new();
        response
            .take((MAX_RESPONSE_BYTES + 1) as u64)
            .read_to_end(&mut bytes)
            .map_err(|_| Error::Embedding("invalid provider response"))?;
        if bytes.len() > MAX_RESPONSE_BYTES {
            return Err(Error::Embedding("provider response exceeds limits"));
        }
        ordered_vectors(&bytes, inputs.len())
    }
}

impl Memory {
    /// Embed the query and up to sixteen live scoped documents and rank by
    /// cosine similarity. Candidate selection and provider traffic are bounded.
    /// Call on a blocking worker after [Self::refresh_if_dirty].
    pub fn semantic_search(
        &self,
        provider: &SemanticProvider,
        query: &str,
        limit: usize,
    ) -> Result<Vec<SemanticHit>, Error> {
        if query.trim().is_empty()
            || query.len() > MAX_QUERY_BYTES
            || !(1..=MAX_CANDIDATES).contains(&limit)
        {
            return Err(Error::Invalid("query or semantic limit is out of bounds"));
        }

        let roots: BTreeMap<_, _> = self
            .roots
            .iter()
            .filter_map(|path| Some((path.to_str()?, open_root(path).ok()?)))
            .collect();
        let mut statement = self.database.prepare(
            "SELECT root, path, stamp FROM docs WHERE root IN (SELECT root FROM scope)
             ORDER BY root, path",
        )?;
        let mut rows = statement.query([])?;
        let mut candidates = Vec::new();
        while let Some(row) = rows.next()? {
            let root: String = row.get(0)?;
            let relative: String = row.get(1)?;
            let stamp: String = row.get(2)?;
            let Some(root_fd) = roots.get(root.as_str()) else {
                continue;
            };
            let relative_path = Path::new(&relative);
            let Ok(fd) = open_beneath(root_fd, relative_path) else {
                continue;
            };
            let Ok(metadata) = fd.metadata() else {
                continue;
            };
            if !indexable(relative_path, &metadata) || fingerprint(&metadata) != stamp {
                continue;
            }
            let Ok(body) = read_document(&fd, &stamp) else {
                continue;
            };
            let mut input = prefix(&body, MAX_INPUT_BYTES).to_owned();
            // The input is textual model data. Drop controls except line and
            // tab separators; avoid handing a non-text fixture to the provider.
            input.retain(|c| !c.is_control() || matches!(c, '\t' | '\r' | '\n'));
            if input.trim().is_empty() {
                continue;
            }
            candidates.push(Candidate {
                root,
                relative,
                stamp,
                input,
                version: format!("{:x}", Sha256::digest(body.as_bytes())),
            });
            if candidates.len() == MAX_CANDIDATES {
                break;
            }
        }

        candidates.retain(candidate_current);
        if candidates.is_empty() {
            return Ok(Vec::new());
        }
        let mut inputs = vec![query];
        inputs.extend(candidates.iter().map(|candidate| candidate.input.as_str()));
        let vectors = provider.embed(&inputs)?;
        let mut hits = Vec::new();
        for (candidate, vector) in candidates.into_iter().zip(&vectors[1..]) {
            if !candidate_current(&candidate) {
                continue;
            }
            hits.push(SemanticHit {
                path: Path::new(&candidate.root)
                    .join(&candidate.relative)
                    .display()
                    .to_string(),
                snippet: candidate.input.chars().take(240).collect(),
                version: candidate.version,
                score: cosine(&vectors[0], vector),
            });
        }
        hits.sort_by(|left, right| {
            right
                .score
                .total_cmp(&left.score)
                .then(left.path.cmp(&right.path))
        });
        hits.truncate(limit);
        Ok(hits)
    }
}

fn candidate_current(candidate: &Candidate) -> bool {
    let path = Path::new(&candidate.relative);
    let Ok(root) = open_root(Path::new(&candidate.root)) else {
        return false;
    };
    let Ok(file) = open_beneath(&root, path) else {
        return false;
    };
    file.metadata().is_ok_and(|metadata| {
        indexable(path, &metadata)
            && fingerprint(&metadata) == candidate.stamp
            && std::fs::File::open(crate::proc_path(&file)).is_ok()
    })
}

fn prefix(text: &str, max_bytes: usize) -> &str {
    let mut end = text.len().min(max_bytes);
    while !text.is_char_boundary(end) {
        end -= 1;
    }
    &text[..end]
}

fn ordered_vectors(bytes: &[u8], expected: usize) -> Result<Vec<Vec<f32>>, Error> {
    let mut batch: Batch =
        serde_json::from_slice(bytes).map_err(|_| Error::Embedding("invalid vector encoding"))?;
    if batch.data.len() != expected || expected == 0 {
        return Err(Error::Embedding("unexpected embedding count"));
    }
    let dimensions = batch.data[0].embedding.len();
    if !(1..=MAX_DIMENSIONS).contains(&dimensions) {
        return Err(Error::Embedding("unsupported embedding dimensions"));
    }
    batch.data.sort_unstable_by_key(|row| row.index);
    let mut vectors = Vec::with_capacity(expected);
    for (index, row) in batch.data.into_iter().enumerate() {
        if row.index != index
            || row.embedding.len() != dimensions
            || row.embedding.iter().any(|value| !value.is_finite())
            || row.embedding.iter().all(|value| *value == 0.0)
        {
            return Err(Error::Embedding("invalid embedding values or index"));
        }
        vectors.push(row.embedding);
    }
    Ok(vectors)
}

fn cosine(left: &[f32], right: &[f32]) -> f64 {
    let (dot, left_norm, right_norm) =
        left.iter()
            .zip(right)
            .fold((0.0, 0.0, 0.0), |(dot, left_norm, right_norm), (&a, &b)| {
                let (a, b) = (f64::from(a), f64::from(b));
                (dot + a * b, left_norm + a * a, right_norm + b * b)
            });
    (dot / (left_norm.sqrt() * right_norm.sqrt())).clamp(-1.0, 1.0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn loopback_is_required_before_client_setup() {
        for address in ["192.0.2.1:11435", "[::]:11435", "127.0.0.1:0"] {
            assert!(SemanticProvider::new(address.parse().unwrap(), "small").is_err());
        }
    }

    #[test]
    fn fixture_vectors_validate_indices_dimensions_and_cosine() {
        let vectors = ordered_vectors(
            br#"{"data":[{"index":1,"embedding":[2.0,0.0]},{"index":0,"embedding":[1.0,0.0]}]}"#,
            2,
        )
        .unwrap();
        assert_eq!(cosine(&vectors[0], &vectors[1]), 1.0);
        for malformed in [
            br#"{"data":[{"index":0,"embedding":[1.0]},{"index":0,"embedding":[1.0]}]}"#.as_slice(),
            br#"{"data":[{"index":0,"embedding":[1.0]},{"index":1,"embedding":[1.0,1.0]}]}"#,
            br#"{"data":[{"index":0,"embedding":[1.0]},{"index":1,"embedding":[0.0]}]}"#,
            br#"{"data":[{"index":0,"embedding":[1e1000]},{"index":1,"embedding":[1.0]}]}"#,
        ] {
            assert!(ordered_vectors(malformed, 2).is_err());
        }
    }
}
