#![allow(linker_messages)]

mod native_player;

use native_player::{NativePlaybackStatus, NativePlayer, NativePlayerError};
use serde::Serialize;
use std::collections::HashMap;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::Manager;
use windows::Win32::Foundation::POINT;
use windows::Win32::UI::WindowsAndMessaging::GetCursorPos;

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct ZappingMeasurement {
    started_at_ms: u128,
    completed_at_ms: u128,
    elapsed_ms: u128,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct BackendStatus {
    running: bool,
    pid: Option<u32>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct CursorPosition {
    x: i32,
    y: i32,
}

struct AppState {
    player: Mutex<NativePlayer>,
    multiview_players: Mutex<HashMap<i32, NativePlayer>>,
    runtime_dir: PathBuf,
    backend: Mutex<ManagedBackend>,
}

struct ManagedBackend {
    child: Option<Child>,
}

impl ManagedBackend {
    fn repo_root() -> std::path::PathBuf {
        std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .parent()
            .and_then(|path| path.parent())
            .and_then(|path| path.parent())
            .map(std::path::Path::to_path_buf)
            .unwrap_or_else(|| std::path::PathBuf::from("."))
    }

    fn spawn(app_handle: &tauri::AppHandle) -> Self {
        #[cfg(target_os = "windows")]
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;

        // 1. Prioriza o executável compilado standalone empacotado em resources/backend/tv2all_backend.exe
        if let Ok(resource_backend) = app_handle.path().resolve("resources/backend/tv2all_backend.exe", tauri::path::BaseDirectory::Resource) {
            if resource_backend.exists() {
                let mut cmd = Command::new(&resource_backend);
                cmd.args(["--host", "127.0.0.1", "--port", "8765"])
                    .stdin(Stdio::null())
                    .stdout(Stdio::null())
                    .stderr(Stdio::null());
                #[cfg(target_os = "windows")]
                cmd.creation_flags(CREATE_NO_WINDOW);

                let child = cmd.spawn().ok();
                if child.is_some() {
                    return Self { child };
                }
            }
        }

        // 2. Fallback de desenvolvimento: tenta o executável Python do .venv local para rodar uvicorn
        let repo_root = Self::repo_root();
        let venv_python = repo_root.join(".venv").join("Scripts").join("python.exe");
        let python_exe = if venv_python.exists() {
            venv_python
        } else {
            std::path::PathBuf::from("python")
        };

        let mut cmd = Command::new(python_exe);
        cmd.args([
            "-m",
            "uvicorn",
            "tv2all_api:app",
            "--app-dir",
            "apps/desktop-next/backend",
            "--host",
            "127.0.0.1",
            "--port",
            "8765",
        ])
        .current_dir(repo_root)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
        #[cfg(target_os = "windows")]
        cmd.creation_flags(CREATE_NO_WINDOW);

        let child = cmd.spawn().ok();

        Self { child }
    }
}

impl Drop for ManagedBackend {
    fn drop(&mut self) {
        if let Some(child) = &mut self.child {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn now_ms() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or_default()
}

fn player_error(err: NativePlayerError) -> String {
    err.to_string()
}

#[tauri::command]
fn player_create(window: tauri::Window, state: tauri::State<'_, AppState>) -> Result<(), String> {
    let hwnd = window.hwnd().map_err(|err| err.to_string())?;
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.ensure_video_window(hwnd.0 as isize).map_err(player_error)?;
    player.ensure_instance(hwnd.0 as isize).map_err(player_error)?;
    Ok(())
}

#[tauri::command]
fn player_play(
    window: tauri::Window,
    state: tauri::State<'_, AppState>,
    channel_id: String,
    url: String,
    http_host: Option<String>,
    user_agent: Option<String>,
) -> Result<ZappingMeasurement, String> {
    let started_at_ms = now_ms();
    let hwnd = window.hwnd().map_err(|err| err.to_string())?;
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    let elapsed = player
        .play(hwnd.0 as isize, &channel_id, &url, http_host.as_deref(), user_agent.as_deref())
        .map_err(player_error)?;
    let completed_at_ms = now_ms();
    Ok(ZappingMeasurement {
        started_at_ms,
        completed_at_ms,
        elapsed_ms: elapsed,
    })
}

#[tauri::command]
fn player_set_video_rect(
    window: tauri::Window,
    state: tauri::State<'_, AppState>,
    x: i32,
    y: i32,
    width: i32,
    height: i32,
) -> Result<(), String> {
    let hwnd = window.hwnd().map_err(|err| err.to_string())?;
    let scale_factor = window.scale_factor().unwrap_or(1.0);
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.set_video_rect(hwnd.0 as isize, scale_factor, x, y, width, height).map_err(player_error)
}

#[tauri::command]
fn multiview_player_play(
    window: tauri::Window,
    state: tauri::State<'_, AppState>,
    slot_id: i32,
    channel_id: String,
    url: String,
    http_host: Option<String>,
    user_agent: Option<String>,
    muted: bool,
    x: i32,
    y: i32,
    width: i32,
    height: i32,
) -> Result<ZappingMeasurement, String> {
    let started_at_ms = now_ms();
    let hwnd = window.hwnd().map_err(|err| err.to_string())?;
    let scale_factor = window.scale_factor().unwrap_or(1.0);
    let mut players = state.multiview_players.lock().map_err(|_| "Multiview lock poisoned".to_string())?;
    let player = players.entry(slot_id).or_insert_with(|| {
        NativePlayer::new_with_id(state.runtime_dir.clone(), format!("multiview-{}", slot_id))
    });
    player
        .set_video_rect(hwnd.0 as isize, scale_factor, x, y, width, height)
        .map_err(player_error)?;
    player.set_mute(muted).map_err(player_error)?;
    let elapsed = player
        .play(hwnd.0 as isize, &channel_id, &url, http_host.as_deref(), user_agent.as_deref())
        .map_err(player_error)?;
    let completed_at_ms = now_ms();
    Ok(ZappingMeasurement {
        started_at_ms,
        completed_at_ms,
        elapsed_ms: elapsed,
    })
}

#[tauri::command]
fn multiview_player_set_rect(
    window: tauri::Window,
    state: tauri::State<'_, AppState>,
    slot_id: i32,
    x: i32,
    y: i32,
    width: i32,
    height: i32,
) -> Result<(), String> {
    let hwnd = window.hwnd().map_err(|err| err.to_string())?;
    let scale_factor = window.scale_factor().unwrap_or(1.0);
    let mut players = state.multiview_players.lock().map_err(|_| "Multiview lock poisoned".to_string())?;
    if let Some(player) = players.get_mut(&slot_id) {
        player.set_video_rect(hwnd.0 as isize, scale_factor, x, y, width, height).map_err(player_error)?;
    }
    Ok(())
}

#[tauri::command]
fn multiview_player_set_audio_focus(state: tauri::State<'_, AppState>, slot_id: i32) -> Result<(), String> {
    let mut players = state.multiview_players.lock().map_err(|_| "Multiview lock poisoned".to_string())?;
    for (id, player) in players.iter_mut() {
        player.set_mute(*id != slot_id).map_err(player_error)?;
    }
    Ok(())
}

#[tauri::command]
fn multiview_player_stop_slot(state: tauri::State<'_, AppState>, slot_id: i32) -> Result<(), String> {
    let mut players = state.multiview_players.lock().map_err(|_| "Multiview lock poisoned".to_string())?;
    if let Some(mut player) = players.remove(&slot_id) {
        player.stop().map_err(player_error)?;
        player.destroy();
    }
    Ok(())
}

#[tauri::command]
fn multiview_player_stop_all(state: tauri::State<'_, AppState>) -> Result<(), String> {
    let mut players = state.multiview_players.lock().map_err(|_| "Multiview lock poisoned".to_string())?;
    for (_, mut player) in players.drain() {
        let _ = player.stop();
        player.destroy();
    }
    Ok(())
}

#[tauri::command]
fn player_stop(state: tauri::State<'_, AppState>) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.stop().map_err(player_error)
}

#[tauri::command]
fn player_destroy(state: tauri::State<'_, AppState>) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.destroy();
    Ok(())
}

#[tauri::command]
fn player_set_pause(state: tauri::State<'_, AppState>, paused: bool) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.set_pause(paused).map_err(player_error)
}

#[tauri::command]
fn player_set_mute(state: tauri::State<'_, AppState>, muted: bool) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.set_mute(muted).map_err(player_error)
}

#[tauri::command]
fn player_set_volume(state: tauri::State<'_, AppState>, volume: i32) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.set_volume(volume).map_err(player_error)
}

#[tauri::command]
fn player_status(state: tauri::State<'_, AppState>) -> Result<NativePlaybackStatus, String> {
    let player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    Ok(player.status())
}

#[tauri::command]
fn backend_status(state: tauri::State<'_, AppState>) -> Result<BackendStatus, String> {
    let backend = state.backend.lock().map_err(|_| "Backend lock poisoned".to_string())?;
    Ok(BackendStatus {
        running: backend.child.is_some(),
        pid: backend.child.as_ref().map(Child::id),
    })
}

#[tauri::command]
async fn get_channel_logo(url: String) -> Result<String, String> {
    let trimmed = url.trim();
    if !trimmed.starts_with("http://") && !trimmed.starts_with("https://") {
        return Err("Esquema inválido para logo".to_string());
    }

    let encoded_url = percent_encode(trimmed);
    let api_url = format!("http://127.0.0.1:8765/logo/data?url={}", encoded_url);

    let resp_str = fetch_local_http(&api_url).map_err(|e| e.to_string())?;
    let json: serde_json::Value = serde_json::from_str(&resp_str).map_err(|e| e.to_string())?;

    if let Some(data_url) = json.get("data_url").and_then(|v| v.as_str()) {
        Ok(data_url.to_string())
    } else {
        Err("Logo indisponível".to_string())
    }
}

fn percent_encode(input: &str) -> String {
    let mut encoded = String::new();
    for byte in input.bytes() {
        if byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'_' || byte == b'.' || byte == b'~' {
            encoded.push(byte as char);
        } else {
            encoded.push_str(&format!("%{:02X}", byte));
        }
    }
    encoded
}

fn fetch_local_http(url: &str) -> Result<String, Box<dyn std::error::Error>> {
    use std::io::{Read, Write};
    use std::net::TcpStream;
    use std::time::Duration;

    let path_and_query = url.strip_prefix("http://127.0.0.1:8765").unwrap_or(url);
    let mut stream = TcpStream::connect("127.0.0.1:8765")?;
    stream.set_read_timeout(Some(Duration::from_millis(3000)))?;
    stream.set_write_timeout(Some(Duration::from_millis(3000)))?;

    let req = format!(
        "GET {} HTTP/1.1\r\nHost: 127.0.0.1:8765\r\nConnection: close\r\n\r\n",
        path_and_query
    );
    stream.write_all(req.as_bytes())?;

    let mut resp = Vec::new();
    stream.read_to_end(&mut resp)?;

    let s = String::from_utf8_lossy(&resp);
    if let Some(idx) = s.find("\r\n\r\n") {
        Ok(s[idx + 4..].to_string())
    } else {
        Ok(s.to_string())
    }
}

#[tauri::command]
fn player_cycle_aspect_ratio(state: tauri::State<'_, AppState>) -> Result<String, String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.cycle_aspect_ratio().map_err(player_error)
}

#[tauri::command]
fn player_set_aspect_ratio(state: tauri::State<'_, AppState>, aspect: String) -> Result<(), String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.set_aspect_ratio(&aspect).map_err(player_error)
}

#[tauri::command]
fn player_cycle_audio(state: tauri::State<'_, AppState>) -> Result<String, String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.cycle_audio().map_err(player_error)
}

#[tauri::command]
fn player_cycle_subtitle(state: tauri::State<'_, AppState>) -> Result<String, String> {
    let mut player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    player.cycle_subtitles().map_err(player_error)
}

#[tauri::command]
fn player_get_diagnostics(state: tauri::State<'_, AppState>) -> Result<native_player::PlayerDiagnostics, String> {
    let player = state.player.lock().map_err(|_| "Player lock poisoned".to_string())?;
    Ok(player.get_diagnostics())
}

#[tauri::command]
fn cursor_position() -> Result<CursorPosition, String> {
    let mut point = POINT { x: 0, y: 0 };
    unsafe {
        GetCursorPos(&mut point).map_err(|err| err.to_string())?;
    }
    Ok(CursorPosition { x: point.x, y: point.y })
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .setup(|app| {
            let resource_runtime_dir = app
                .path()
                .resolve("resources/runtime", tauri::path::BaseDirectory::Resource)
                .unwrap_or_else(|_| std::path::PathBuf::from("resources/runtime"));
            let repo_runtime_dir = ManagedBackend::repo_root()
                .join("apps")
                .join("legacy-qt")
                .join("runtime");
            let runtime_dir = if resource_runtime_dir.join("libmpv-2.dll").exists() {
                resource_runtime_dir
            } else if repo_runtime_dir.join("libmpv-2.dll").exists() {
                repo_runtime_dir
            } else {
                resource_runtime_dir
            };

            let mut player = NativePlayer::new(runtime_dir.clone());
            player.set_app_handle(app.handle().clone());

            let backend_handle = ManagedBackend::spawn(app.handle());

            app.manage(AppState {
                player: Mutex::new(player),
                multiview_players: Mutex::new(HashMap::new()),
                runtime_dir,
                backend: Mutex::new(backend_handle),
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            player_create,
            player_play,
            player_set_video_rect,
            multiview_player_play,
            multiview_player_set_rect,
            multiview_player_set_audio_focus,
            multiview_player_stop_slot,
            multiview_player_stop_all,
            player_stop,
            player_destroy,
            player_set_pause,
            player_set_mute,
            player_set_volume,
            player_cycle_aspect_ratio,
            player_set_aspect_ratio,
            player_cycle_audio,
            player_cycle_subtitle,
            player_status,
            player_get_diagnostics,
            backend_status,
            get_channel_logo,
            cursor_position
        ])
        .run(tauri::generate_context!())
        .expect("error while running TV2All Desktop Next");
}
