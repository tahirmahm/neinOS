//! Explicit text inference for neinOS. The router never interprets output as a capability.

use std::{env, error, fmt, time::Duration};

use reqwest::{redirect::Policy, Client, Url};
use serde::{Deserialize, Serialize};
use serde_json::Value;

const LOCAL_ENDPOINT: &str = "http://127.0.0.1:11434/v1/chat/completions";
const MAX_PROMPT_BYTES: usize = 16 * 1024;
const MAX_OUTPUT_BYTES: usize = 8 * 1024;
const MAX_RESPONSE_BYTES: usize = 128 * 1024;
// Give the document runner's cancellable 120-second turn deadline priority.
const STRUCTURED_REQUEST_TIMEOUT: Duration = Duration::from_secs(125);

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Disabled,
    Configuration,
    InvalidPrompt,
    Unavailable,
    InvalidResponse,
}

impl Error {
    pub fn code(self) -> &'static str {
        match self {
            Self::Disabled => "method_unavailable",
            Self::Configuration => "inference_configuration",
            Self::InvalidPrompt => "invalid_params",
            Self::Unavailable => "inference_unavailable",
            Self::InvalidResponse => "inference_invalid_response",
        }
    }
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::Disabled => "inference is disabled",
            Self::Configuration => "invalid inference configuration",
            Self::InvalidPrompt => "prompt must contain text and use at most 16384 UTF-8 bytes",
            Self::Unavailable => "configured model is unavailable",
            Self::InvalidResponse => "model returned an invalid or oversized response",
        })
    }
}

impl error::Error for Error {}

struct Provider {
    endpoint: Url,
    model: String,
    token: Option<String>,
    client: Client,
}

#[derive(Default)]
pub struct Router {
    provider: Option<Provider>,
}

#[derive(Serialize)]
struct Message<'a> {
    role: &'static str,
    content: &'a str,
}

#[derive(Serialize)]
struct Request<'a> {
    model: &'a str,
    messages: [Message<'a>; 1],
    stream: bool,
    max_tokens: u16,
    #[serde(skip_serializing_if = "Option::is_none")]
    response_format: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    temperature: Option<f32>,
}

#[derive(Deserialize)]
struct Completion {
    choices: Vec<Choice>,
}

#[derive(Deserialize)]
struct Choice {
    message: Answer,
}

#[derive(Deserialize)]
struct Answer {
    content: String,
}

impl Router {
    /// Reads trusted daemon configuration. Empty configuration disables inference.
    pub fn from_env() -> Result<Self, Error> {
        match setting("NEINOS_INFERENCE_MODE")?.as_deref() {
            None | Some("disabled") => Ok(Self::default()),
            Some("local") => Self::local(required("NEINOS_MODEL")?),
            Some("cloud") => Self::cloud(
                &required("NEINOS_MODEL_ENDPOINT")?,
                required("NEINOS_MODEL")?,
                required("NEINOS_MODEL_TOKEN")?,
            ),
            _ => Err(Error::Configuration),
        }
    }

    /// Uses an OpenAI-compatible server bound to the fixed IPv4 loopback endpoint.
    pub fn local(model: String) -> Result<Self, Error> {
        Self::configured(
            Url::parse(LOCAL_ENDPOINT).expect("fixed loopback endpoint is a valid URL"),
            model,
            None,
        )
    }

    /// Uses an explicitly configured HTTPS chat-completions endpoint.
    pub fn cloud(endpoint: &str, model: String, token: String) -> Result<Self, Error> {
        let endpoint = Url::parse(endpoint).map_err(|_| Error::Configuration)?;
        let valid_token = !token.is_empty()
            && token.len() <= 4096
            && token.bytes().all(|byte| byte.is_ascii_graphic());
        if endpoint.scheme() != "https"
            || endpoint.host_str().is_none()
            || !endpoint.username().is_empty()
            || endpoint.password().is_some()
            || endpoint.query().is_some()
            || endpoint.fragment().is_some()
            || !valid_token
        {
            return Err(Error::Configuration);
        }
        Self::configured(endpoint, model, Some(token))
    }

    fn configured(endpoint: Url, model: String, token: Option<String>) -> Result<Self, Error> {
        if model.is_empty()
            || model.len() > 200
            || !model.bytes().all(|byte| byte.is_ascii_graphic())
        {
            return Err(Error::Configuration);
        }
        let client = Client::builder()
            .no_proxy()
            .redirect(Policy::none())
            .connect_timeout(Duration::from_secs(5))
            .timeout(Duration::from_secs(90))
            .build()
            .map_err(|_| Error::Configuration)?;
        Ok(Self {
            provider: Some(Provider {
                endpoint,
                model,
                token,
                client,
            }),
        })
    }

    pub fn is_enabled(&self) -> bool {
        self.provider.is_some()
    }

    /// Structured document requests are supported only by an explicitly local router.
    pub fn is_local(&self) -> bool {
        self.provider
            .as_ref()
            .is_some_and(|provider| provider.endpoint.scheme() == "http")
    }

    /// Returns model text. Dispatch deterministic capabilities directly through Core.
    pub async fn ask(&self, prompt: &str) -> Result<String, Error> {
        self.complete(prompt, None).await
    }

    /// Requests a JSON object from the configured loopback provider.
    ///
    /// The caller validates its own schema before using the returned object.
    /// Dropping this future closes the in-flight response; provider-side cancellation
    /// and resource release depend on the provider.
    pub async fn ask_local_json(&self, prompt: &str) -> Result<Value, Error> {
        self.ask_local_json_with_format(prompt, serde_json::json!({"type": "json_object"}))
            .await
    }

    /// Requests a grammar-constrained JSON object using caller-owned schema metadata.
    pub async fn ask_local_schema(&self, prompt: &str, schema: Value) -> Result<Value, Error> {
        self.ask_local_json_with_format(
            prompt,
            serde_json::json!({
                "type": "json_schema",
                "json_schema": {"name": "neinos_document_action", "schema": schema}
            }),
        )
        .await
    }

    async fn ask_local_json_with_format(
        &self,
        prompt: &str,
        response_format: Value,
    ) -> Result<Value, Error> {
        if !self.is_local() {
            return Err(Error::Disabled);
        }
        let text = self.complete(prompt, Some(response_format)).await?;
        let document: Value = serde_json::from_str(&text).map_err(|_| Error::InvalidResponse)?;
        if !document.is_object() {
            return Err(Error::InvalidResponse);
        }
        Ok(document)
    }

    async fn complete(
        &self,
        prompt: &str,
        response_format: Option<Value>,
    ) -> Result<String, Error> {
        let provider = self.provider.as_ref().ok_or(Error::Disabled)?;
        if prompt.len() > MAX_PROMPT_BYTES || prompt.trim().is_empty() {
            return Err(Error::InvalidPrompt);
        }

        let request = Request {
            model: &provider.model,
            messages: [Message {
                role: "user",
                content: prompt,
            }],
            stream: false,
            max_tokens: 512,
            temperature: response_format.as_ref().map(|_| 0.0),
            response_format,
        };
        let mut outbound = provider
            .client
            .post(provider.endpoint.clone())
            .json(&request);
        if request.response_format.is_some() {
            outbound = outbound.timeout(STRUCTURED_REQUEST_TIMEOUT);
        }
        if let Some(token) = &provider.token {
            outbound = outbound.bearer_auth(token);
        }
        let mut response = outbound.send().await.map_err(|_| Error::Unavailable)?;
        if !response.status().is_success() {
            return Err(Error::Unavailable);
        }
        let mut body = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(|_| Error::Unavailable)? {
            if chunk.len() > MAX_RESPONSE_BYTES - body.len() {
                return Err(Error::InvalidResponse);
            }
            body.extend_from_slice(&chunk);
        }

        let completion: Completion =
            serde_json::from_slice(&body).map_err(|_| Error::InvalidResponse)?;
        let text = completion
            .choices
            .into_iter()
            .next()
            .ok_or(Error::InvalidResponse)?
            .message
            .content;
        if text.trim().is_empty() || text.len() > MAX_OUTPUT_BYTES {
            return Err(Error::InvalidResponse);
        }
        Ok(text)
    }
}

fn setting(name: &str) -> Result<Option<String>, Error> {
    match env::var(name) {
        Ok(value) => Ok(Some(value)),
        Err(env::VarError::NotPresent) => Ok(None),
        Err(env::VarError::NotUnicode(_)) => Err(Error::Configuration),
    }
}

fn required(name: &str) -> Result<String, Error> {
    setting(name)?.ok_or(Error::Configuration)
}

#[cfg(test)]
mod tests {
    use serde_json::Value;
    use tokio::{
        io::{AsyncBufReadExt, AsyncReadExt, AsyncWriteExt, BufReader},
        net::TcpListener,
        task::JoinHandle,
    };

    use super::*;

    async fn fixture(status: &str, body: Vec<u8>) -> (Router, JoinHandle<Value>) {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let endpoint =
            Url::parse(&format!("http://{}/chat", listener.local_addr().unwrap())).unwrap();
        let status = status.to_owned();
        let server = tokio::spawn(async move {
            let (socket, _) = listener.accept().await.unwrap();
            let mut socket = BufReader::new(socket);
            let mut line = String::new();
            socket.read_line(&mut line).await.unwrap();
            assert_eq!(line, "POST /chat HTTP/1.1\r\n");
            let mut content_length = 0;
            loop {
                line.clear();
                assert_ne!(socket.read_line(&mut line).await.unwrap(), 0);
                if line == "\r\n" {
                    break;
                }
                let (name, value) = line.split_once(':').unwrap();
                assert!(!name.eq_ignore_ascii_case("authorization"));
                if name.eq_ignore_ascii_case("content-length") {
                    content_length = value.trim().parse().unwrap();
                }
            }

            let mut request = vec![0; content_length];
            socket.read_exact(&mut request).await.unwrap();
            let headers = format!(
                "HTTP/1.1 {status}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
                body.len()
            );
            socket.write_all(headers.as_bytes()).await.unwrap();
            socket.write_all(&body).await.unwrap();
            serde_json::from_slice(&request).unwrap()
        });
        (
            Router::configured(endpoint, "example-model".into(), None).unwrap(),
            server,
        )
    }

    #[tokio::test]
    async fn default_disabled_and_local_rejects_bad_prompt() {
        let disabled = Router::default();
        assert!(!disabled.is_enabled());
        assert_eq!(disabled.ask("hello").await, Err(Error::Disabled));

        let local = Router::local("example-model".into()).unwrap();
        assert!(local.is_enabled());
        assert_eq!(
            local.provider.as_ref().unwrap().endpoint.as_str(),
            LOCAL_ENDPOINT
        );
        assert_eq!(local.ask(" \n\t").await, Err(Error::InvalidPrompt));
        assert_eq!(
            local.ask(&"é".repeat(MAX_PROMPT_BYTES / 2 + 1)).await,
            Err(Error::InvalidPrompt)
        );
    }

    #[test]
    fn cloud_endpoint_requires_https_and_rejects_url_credentials() {
        for endpoint in [
            "http://example.test/v1/chat/completions",
            "https://user:pass@example.test/v1/chat/completions",
            "https://example.test/v1/chat/completions?token=abc",
            "https://example.test/#other",
        ] {
            assert!(matches!(
                Router::cloud(endpoint, "model".into(), "test-token".into()),
                Err(Error::Configuration)
            ));
        }
        let endpoint = "https://example.test/v1/chat/completions";
        assert!(Router::cloud(endpoint, "model".into(), "test-token".into()).is_ok());
        assert!(matches!(
            Router::cloud(endpoint, "model".into(), "bad\r\ntoken".into()),
            Err(Error::Configuration)
        ));
    }

    #[tokio::test]
    async fn sends_prompt_without_tools_and_keeps_answer_opaque() {
        let answer = r#"{"method":"app.launch"}"#;
        let body =
            serde_json::to_vec(&serde_json::json!({"choices":[{"message":{"content":answer}}]}))
                .unwrap();
        let (router, server) = fixture("200 OK", body).await;
        assert_eq!(router.ask("input").await.unwrap(), answer);
        assert_eq!(
            server.await.unwrap(),
            serde_json::json!({
                "model":"example-model",
                "messages":[{"role":"user","content":"input"}],
                "stream":false,
                "max_tokens":512
            })
        );
    }

    #[tokio::test]
    async fn structured_requests_require_local_provider_and_preserve_json() {
        let cloud = Router::cloud(
            "https://example.test/v1/chat/completions",
            "model".into(),
            "token".into(),
        )
        .unwrap();
        assert_eq!(
            cloud.ask_local_json("private data").await,
            Err(Error::Disabled)
        );

        let answer = serde_json::json!({"action":"read","id":0});
        let body = serde_json::to_vec(
            &serde_json::json!({"choices":[{"message":{"content":answer.to_string()}}]}),
        )
        .unwrap();
        let (router, server) = fixture("200 OK", body).await;
        assert_eq!(router.ask_local_json("input").await.unwrap(), answer);
        let request = server.await.unwrap();
        assert_eq!(
            request["response_format"],
            serde_json::json!({"type":"json_object"})
        );
        assert_eq!(request["temperature"], 0.0);
        assert!(request.get("tools").is_none());

        let body =
            serde_json::to_vec(&serde_json::json!({"choices":[{"message":{"content":"[]"}}]}))
                .unwrap();
        let (router, server) = fixture("200 OK", body).await;
        let schema = serde_json::json!({"type":"object","properties":{}});
        assert_eq!(
            router.ask_local_schema("input", schema.clone()).await,
            Err(Error::InvalidResponse)
        );
        let request = server.await.unwrap();
        assert_eq!(request["response_format"]["json_schema"]["schema"], schema);
    }

    #[tokio::test]
    async fn rejects_invalid_and_oversized_responses() {
        for body in [
            br#"{"choices":[]}"#.to_vec(),
            br#"{"choices":[{"message":{"content":" "}}]}"#.to_vec(),
            vec![b' '; MAX_RESPONSE_BYTES + 1],
            serde_json::to_vec(
                &serde_json::json!({"choices":[{"message":{"content":"x".repeat(MAX_OUTPUT_BYTES + 1)}}]}),
            ).unwrap(),
        ] {
            let (router, server) = fixture("200 OK", body).await;
            assert_eq!(router.ask("input").await, Err(Error::InvalidResponse));
            server.await.unwrap();
        }

        let (router, server) = fixture("503 Service Unavailable", b"unavailable".to_vec()).await;
        assert_eq!(router.ask("input").await, Err(Error::Unavailable));
        server.await.unwrap();
    }
}
