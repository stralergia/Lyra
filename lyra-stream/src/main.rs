use std::env;
use std::fs::{self, OpenOptions};
use std::io::Write;
use std::path::PathBuf;
use anyhow::{Context, Result};
use reqwest::header::{COOKIE, ORIGIN, RANGE, REFERER, USER_AGENT};
use tokio::io::AsyncWriteExt;

const CHUNK: u64 = 1024 * 1024;
const UA: &str = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0";

#[tokio::main]
async fn main() -> Result<()> {
    let mut args = env::args().skip(1);
    let url = args.next().context("usage: lyra-stream <url> <out_path> [cookies_file]")?;
    let out_path = PathBuf::from(args.next().context("missing out_path")?);
    let cookies_path = args.next().map(PathBuf::from);

    if let Some(parent) = out_path.parent() {
        fs::create_dir_all(parent)?;
    }

    let client = reqwest::Client::builder()
        .user_agent(UA)
        .build()?;

    let cookie_header = cookies_path
        .and_then(|p| fs::read_to_string(p).ok())
        .map(|raw| {
            raw.lines()
                .filter(|l| !l.starts_with('#') && !l.trim().is_empty())
                .filter_map(|l| {
                    let parts: Vec<&str> = l.split('\t').collect();
                    if parts.len() >= 7 {
                        Some(format!("{}={}", parts[5], parts[6]))
                    } else {
                        None
                    }
                })
                .collect::<Vec<_>>()
                .join("; ")
        });

    let mut offset: u64 = out_path.metadata().map(|m| m.len()).unwrap_or(0);
    let mut stdout = tokio::io::stdout();
    let mut disk = OpenOptions::new().create(true).append(true).open(&out_path)?;

    loop {
        let end = offset + CHUNK - 1;
        let mut req = client
            .get(&url)
            .header(USER_AGENT, UA)
            .header(REFERER, "https://www.youtube.com/")
            .header(ORIGIN, "https://www.youtube.com")
            .header(RANGE, format!("bytes={offset}-{end}"));

        if let Some(ref c) = cookie_header {
            if !c.is_empty() {
                req = req.header(COOKIE, c);
            }
        }

        let resp = req.send().await?;
        let status = resp.status();
        if status == reqwest::StatusCode::RANGE_NOT_SATISFIABLE {
            break;
        }
        if status == reqwest::StatusCode::FORBIDDEN {
            anyhow::bail!("403 Forbidden from googlevideo (stale URL or client/cookie mismatch)");
        }

        let bytes = resp.error_for_status()?.bytes().await?;
        if bytes.is_empty() {
            break;
        }
        disk.write_all(&bytes)?;
        if stdout.write_all(&bytes).await.is_err() {
            break;
        }
        offset += bytes.len() as u64;
        if (bytes.len() as u64) < CHUNK {
            break;
        }
    }
    let _ = stdout.flush().await;
    Ok(())
}
