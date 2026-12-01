// The fragment runs inside an async fn with a client, as in the complete example.
#![allow(unused)]
use cent::{Client, PublishRequest};
use std::time::Duration;

async fn example(client: Client) -> Result<(), Box<dyn std::error::Error + Send + Sync>> {
{{code}}
    Ok(())
}
