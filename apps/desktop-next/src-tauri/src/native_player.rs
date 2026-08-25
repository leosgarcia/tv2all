use libloading::{Library, Symbol};
use serde::{Deserialize, Serialize};
use std::ffi::{c_char, c_void, CStr, CString};
use std::path::{Path, PathBuf};
use std::ptr::null_mut;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread::{self, JoinHandle};
use std::time::{SystemTime, UNIX_EPOCH};
use tauri::{AppHandle, Emitter};
use thiserror::Error;
use windows::core::PCWSTR;
use windows::Win32::Foundation::{HMODULE, HWND};
use windows::Win32::System::LibraryLoader::GetModuleHandleW;
use windows::Win32::UI::WindowsAndMessaging::{
    CreateWindowExW, DestroyWindow, SetWindowPos, ShowWindow, HMENU, HWND_TOP,
    SWP_NOACTIVATE, SWP_SHOWWINDOW, SW_HIDE, SW_SHOW, WINDOW_EX_STYLE, WS_CHILD, WS_CLIPCHILDREN,
    WS_CLIPSIBLINGS,
};

type MpvHandle = *mut c_void;
type MpvCreate = unsafe extern "C" fn() -> MpvHandle;
type MpvInitialize = unsafe extern "C" fn(MpvHandle) -> i32;
type MpvSetOptionString = unsafe extern "C" fn(MpvHandle, *const c_char, *const c_char) -> i32;
type MpvCommand = unsafe extern "C" fn(MpvHandle, *const *const c_char) -> i32;
type MpvWaitEvent = unsafe extern "C" fn(MpvHandle, f64) -> *mut MpvEvent;
type MpvEventName = unsafe extern "C" fn(i32) -> *const c_char;
type MpvGetPropertyString = unsafe extern "C" fn(MpvHandle, *const c_char) -> *mut c_char;
type MpvFree = unsafe extern "C" fn(*mut c_void);
type MpvErrorString = unsafe extern "C" fn(i32) -> *const c_char;
type MpvTerminateDestroy = unsafe extern "C" fn(MpvHandle);

#[repr(C)]
#[derive(Debug, Clone, Copy)]
pub struct MpvEventEndFile {
    pub reason: i32,
    pub error: i32,
    pub playlist_entry_id: i64,
    pub playlist_insert_id: i64,
    pub playlist_insert_num_entries: i32,
}

#[allow(dead_code)]
pub const MPV_END_FILE_REASON_EOF: i32 = 0;
#[allow(dead_code)]
pub const MPV_END_FILE_REASON_STOP: i32 = 2;
#[allow(dead_code)]
pub const MPV_END_FILE_REASON_QUIT: i32 = 3;
pub const MPV_END_FILE_REASON_ERROR: i32 = 4;
#[allow(dead_code)]
pub const MPV_END_FILE_REASON_REDIRECT: i32 = 5;
#[repr(C)]
pub struct MpvEvent {
    pub event_id: i32,
    pub error: i32,
    pub reply_userdata: u64,
    pub data: *mut c_void,
}

#[allow(dead_code)]
pub const MPV_EVENT_NONE: i32 = 0;
pub const MPV_EVENT_SHUTDOWN: i32 = 1;
#[allow(dead_code)]
pub const MPV_EVENT_LOG_MESSAGE: i32 = 2;
pub const MPV_EVENT_START_FILE: i32 = 6;
pub const MPV_EVENT_END_FILE: i32 = 7;
pub const MPV_EVENT_FILE_LOADED: i32 = 8;
pub const MPV_EVENT_VIDEO_RECONFIG: i32 = 17;
#[allow(dead_code)]
pub const MPV_EVENT_AUDIO_RECONFIG: i32 = 18;
pub const MPV_EVENT_PLAYBACK_RESTART: i32 = 21;
#[allow(dead_code)]
pub const MPV_EVENT_PROPERTY_CHANGE: i32 = 22;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum PlayerState {
    Idle,
    Creating,
    Loading,
    Loaded,
    Playing,
    Paused,
    Stopped,
    Ended,
    Error,
    Destroyed,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerMetrics {
    pub load_time_ms: Option<u128>,
    pub first_frame_ms: Option<u128>,
    pub zapping_ms: Option<u128>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerEventPayload {
    pub player_id: String,
    pub state: PlayerState,
    pub event_type: String,
    pub timestamp: u128,
    pub channel_id: Option<String>,
    pub message: Option<String>,
    pub metrics: Option<PlayerMetrics>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct NativePlaybackStatus {
    pub player_id: String,
    pub state: PlayerState,
    pub is_paused: bool,
    pub is_muted: bool,
    pub volume: i32,
    pub current_channel_id: Option<String>,
    pub has_handle: bool,
    pub time_pos: Option<f64>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerDiagnostics {
    pub dll_found: bool,
    pub dll_path: String,
    pub has_handle: bool,
    pub init_code: i32,
    pub last_load_code: Option<i32>,
    pub hwnd: Option<isize>,
    pub parent_hwnd: isize,
    pub hwnd_rect: Option<[i32; 4]>,
    pub state: PlayerState,
    pub last_event: String,
    pub last_error: Option<String>,
    pub sanitized_path: Option<String>,
    pub media_title: Option<String>,
    pub core_idle: Option<bool>,
    pub paused_for_cache: Option<bool>,
    pub video_params: Option<String>,
    pub audio_params: Option<String>,
    pub time_pos: Option<f64>,
    pub duration: Option<f64>,
}

#[derive(Debug, Error)]
pub enum NativePlayerError {
    #[error("libmpv não encontrado em {0}")]
    LibraryNotFound(String),
    #[error("Não foi possível carregar libmpv: {0}")]
    LibraryLoad(String),
    #[error("Símbolo libmpv ausente: {0}")]
    SymbolLoad(String),
    #[error("libmpv não criou uma instância válida")]
    CreateFailed,
    #[error("Falha libmpv em {operation}: código {code}")]
    MpvCall { operation: &'static str, code: i32 },
    #[error("Comando inválido para libmpv")]
    InvalidCommand,
    #[error("Falha ao criar child window nativa para o vídeo")]
    VideoWindowCreateFailed,
}

pub struct MpvApi {
    _library: Library,
    create: MpvCreate,
    initialize: MpvInitialize,
    set_option_string: MpvSetOptionString,
    command: MpvCommand,
    wait_event: MpvWaitEvent,
    #[allow(dead_code)]
    event_name: MpvEventName,
    get_property_string: MpvGetPropertyString,
    free: MpvFree,
    error_string: MpvErrorString,
    terminate_destroy: MpvTerminateDestroy,
}

impl MpvApi {
    pub fn load(runtime_dir: &Path) -> Result<Self, NativePlayerError> {
        let library_path = ["libmpv-2.dll", "libmpv-1.dll", "libmpv.dll"]
            .iter()
            .map(|name| runtime_dir.join(name))
            .find(|path| path.is_file())
            .ok_or_else(|| NativePlayerError::LibraryNotFound(runtime_dir.display().to_string()))?;

        let library = unsafe { Library::new(&library_path) }
            .map_err(|err| NativePlayerError::LibraryLoad(err.to_string()))?;

        let create = load_symbol::<MpvCreate>(&library, b"mpv_create\0")?;
        let initialize = load_symbol::<MpvInitialize>(&library, b"mpv_initialize\0")?;
        let set_option_string = load_symbol::<MpvSetOptionString>(&library, b"mpv_set_option_string\0")?;
        let command = load_symbol::<MpvCommand>(&library, b"mpv_command\0")?;
        let wait_event = load_symbol::<MpvWaitEvent>(&library, b"mpv_wait_event\0")?;
        let event_name = load_symbol::<MpvEventName>(&library, b"mpv_event_name\0")?;
        let get_property_string = load_symbol::<MpvGetPropertyString>(&library, b"mpv_get_property_string\0")?;
        let free = load_symbol::<MpvFree>(&library, b"mpv_free\0")?;
        let error_string = load_symbol::<MpvErrorString>(&library, b"mpv_error_string\0")?;
        let terminate_destroy = load_symbol::<MpvTerminateDestroy>(&library, b"mpv_terminate_destroy\0")?;

        Ok(Self {
            _library: library,
            create,
            initialize,
            set_option_string,
            command,
            wait_event,
            event_name,
            get_property_string,
            free,
            error_string,
            terminate_destroy,
        })
    }
}

fn load_symbol<T: Copy>(library: &Library, name: &[u8]) -> Result<T, NativePlayerError> {
    let symbol: Symbol<T> =
        unsafe { library.get(name) }.map_err(|err| NativePlayerError::SymbolLoad(err.to_string()))?;
    Ok(*symbol)
}

pub struct NativePlayer {
    player_id: String,
    runtime_dir: PathBuf,
    api: Option<Arc<MpvApi>>,
    handle: Option<MpvHandle>,
    video_hwnd: Option<isize>,
    parent_hwnd: isize,
    state: PlayerState,
    current_channel_id: Option<String>,
    current_url: Option<String>,
    paused: bool,
    muted: bool,
    volume: i32,
    last_rect: Option<(i32, i32, i32, i32)>,
    event_thread_running: Arc<AtomicBool>,
    video_visible_allowed: Arc<AtomicBool>,
    event_thread_handle: Option<JoinHandle<()>>,
    play_start_time: Option<u128>,
    app_handle: Option<AppHandle>,
    last_event: String,
    last_error: Option<String>,
    last_load_code: Option<i32>,
    init_code: i32,
    first_frame_confirmed: bool,
}

unsafe impl Send for NativePlayer {}

impl NativePlayer {
    pub fn new(runtime_dir: PathBuf) -> Self {
        Self::new_with_id(runtime_dir, "main-player")
    }

    pub fn new_with_id(runtime_dir: PathBuf, player_id: impl Into<String>) -> Self {
        Self {
            player_id: player_id.into(),
            runtime_dir,
            api: None,
            handle: None,
            video_hwnd: None,
            parent_hwnd: 0,
            state: PlayerState::Idle,
            current_channel_id: None,
            current_url: None,
            paused: false,
            muted: false,
            volume: 86,
            last_rect: None,
            event_thread_running: Arc::new(AtomicBool::new(false)),
            video_visible_allowed: Arc::new(AtomicBool::new(false)),
            event_thread_handle: None,
            play_start_time: None,
            app_handle: None,
            last_event: "none".to_string(),
            last_error: None,
            last_load_code: None,
            init_code: -1,
            first_frame_confirmed: false,
        }
    }

    pub fn set_app_handle(&mut self, app: AppHandle) {
        self.app_handle = Some(app);
    }

    #[allow(dead_code)]
    pub fn player_id(&self) -> &str {
        &self.player_id
    }

    #[allow(dead_code)]
    pub fn state(&self) -> PlayerState {
        self.state
    }

    fn emit_event(&mut self, event_type: &str, state: PlayerState, message: Option<String>, metrics: Option<PlayerMetrics>) {
        self.state = state;
        self.last_event = event_type.to_string();
        if let Some(app) = &self.app_handle {
            let payload = PlayerEventPayload {
                player_id: self.player_id.clone(),
                state,
                event_type: event_type.to_string(),
                timestamp: now_ms(),
                channel_id: self.current_channel_id.clone(),
                message,
                metrics,
            };
            let _ = app.emit(&format!("player://{}", event_type), payload.clone());
            let _ = app.emit("player://state", payload);
        }
    }

    pub fn ensure_video_window(&mut self, parent_id: isize) -> Result<(), NativePlayerError> {
        self.parent_hwnd = parent_id;
        if self.video_hwnd.is_some() {
            return Ok(());
        }

        #[cfg(target_os = "windows")]
        unsafe {
            let class_name = encode_wide("STATIC");
            let hinstance = GetModuleHandleW(PCWSTR::null()).unwrap_or(HMODULE(null_mut()));
            let parent_hwnd = HWND(parent_id as *mut c_void);

            let (init_x, init_y, init_w, init_h) = self.last_rect.unwrap_or((0, 0, 1, 1));

            let hwnd_result = CreateWindowExW(
                WINDOW_EX_STYLE::default(),
                PCWSTR(class_name.as_ptr()),
                PCWSTR::null(),
                WS_CHILD | WS_CLIPCHILDREN | WS_CLIPSIBLINGS,
                init_x,
                init_y,
                init_w,
                init_h,
                parent_hwnd,
                HMENU(null_mut()),
                hinstance,
                None,
            );

            let hwnd = match hwnd_result {
                Ok(h) if !h.0.is_null() => h,
                _ => return Err(NativePlayerError::VideoWindowCreateFailed),
            };

            let _ = SetWindowPos(
                hwnd,
                HWND_TOP,
                init_x,
                init_y,
                init_w,
                init_h,
                SWP_NOACTIVATE,
            );
            let _ = ShowWindow(hwnd, SW_HIDE);
            self.video_hwnd = Some(hwnd.0 as isize);
        }

        Ok(())
    }

    pub fn ensure_instance(&mut self, parent_id: isize) -> Result<(), NativePlayerError> {
        if self.handle.is_some() {
            return Ok(());
        }

        self.state = PlayerState::Creating;
        self.emit_event("creating", PlayerState::Creating, None, None);

        let api = match &self.api {
            Some(api) => api.clone(),
            None => {
                let loaded = Arc::new(MpvApi::load(&self.runtime_dir)?);
                self.api = Some(loaded.clone());
                loaded
            }
        };

        let handle = unsafe { (api.create)() };
        if handle.is_null() {
            self.state = PlayerState::Error;
            return Err(NativePlayerError::CreateFailed);
        }

        let target_wid = self.video_hwnd.unwrap_or(parent_id);

        let options = [
            ("wid", target_wid.to_string()),
            ("vo", "gpu".to_string()),
            ("gpu-context", "d3d11".to_string()),
            ("hwdec", "auto-safe".to_string()),
            ("keep-open", "yes".to_string()),
            ("idle", "yes".to_string()),
            ("force-window", "yes".to_string()),
            ("volume", self.volume.to_string()),
            ("mute", if self.muted { "yes".to_string() } else { "no".to_string() }),
            ("user-agent", "TV2All/2.4.0 (Windows; Desktop Player Pro)".to_string()),
        ];

        for (key, value) in options {
            let k = CString::new(key).map_err(|_| NativePlayerError::InvalidCommand)?;
            let v = CString::new(value).map_err(|_| NativePlayerError::InvalidCommand)?;
            let status = unsafe { (api.set_option_string)(handle, k.as_ptr(), v.as_ptr()) };
            if status < 0 {
                unsafe { (api.terminate_destroy)(handle) };
                self.state = PlayerState::Error;
                return Err(NativePlayerError::MpvCall { operation: "mpv_set_option_string", code: status });
            }
        }

        let status = unsafe { (api.initialize)(handle) };
        self.init_code = status;
        if status < 0 {
            unsafe { (api.terminate_destroy)(handle) };
            self.state = PlayerState::Error;
            return Err(NativePlayerError::MpvCall { operation: "mpv_initialize", code: status });
        }

        self.handle = Some(handle);
        self.state = PlayerState::Idle;
        self.start_event_loop();

        Ok(())
    }

    fn start_event_loop(&mut self) {
        if self.event_thread_running.load(Ordering::SeqCst) {
            return;
        }

        let handle = match self.handle {
            Some(h) => h,
            None => return,
        };

        let api = match &self.api {
            Some(a) => a.clone(),
            None => return,
        };

        let handle_usize = handle as usize;
        let running = self.event_thread_running.clone();
        running.store(true, Ordering::SeqCst);

        let app_handle = self.app_handle.clone();
        let player_id = self.player_id.clone();
        let video_hwnd_for_thread = self.video_hwnd;
        let video_visible_allowed = self.video_visible_allowed.clone();

        self.event_thread_handle = Some(thread::spawn(move || {
            let handle = handle_usize as MpvHandle;
            let mut playing_emitted = false;
            let mut play_start = now_ms();

            while running.load(Ordering::SeqCst) {
                let event = unsafe { (api.wait_event)(handle, 0.05) };
                if event.is_null() {
                    continue;
                }

                let event_id = unsafe { (*event).event_id };
                let error_code = unsafe { (*event).error };

                if event_id == MPV_EVENT_SHUTDOWN {
                    break;
                }

                if event_id == MPV_EVENT_START_FILE {
                    play_start = now_ms();
                    playing_emitted = false;
                }

                if event_id == MPV_EVENT_FILE_LOADED || event_id == MPV_EVENT_VIDEO_RECONFIG || event_id == MPV_EVENT_PLAYBACK_RESTART {
                    #[cfg(target_os = "windows")]
                    if let Some(child_hwnd) = video_hwnd_for_thread {
                        if video_visible_allowed.load(Ordering::SeqCst) {
                            unsafe {
                                let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_SHOW);
                            }
                        }
                    }

                    if let Some(ref app) = app_handle {
                        let payload = PlayerEventPayload {
                            player_id: player_id.clone(),
                            state: PlayerState::Playing,
                            event_type: "loaded".to_string(),
                            timestamp: now_ms(),
                            channel_id: None,
                            message: Some("Stream conectado com sucesso".to_string()),
                            metrics: None,
                        };
                        let _ = app.emit("player://loaded", payload.clone());
                        let _ = app.emit("player://state", payload);
                    }
                }

                if event_id == MPV_EVENT_END_FILE {
                    playing_emitted = false;

                    #[cfg(target_os = "windows")]
                    if let Some(child_hwnd) = video_hwnd_for_thread {
                        unsafe {
                            let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_HIDE);
                        }
                    }

                    let mut is_err = error_code < 0;
                    let mut err_detail = String::new();

                    if unsafe { !(*event).data.is_null() } {
                        let end_data = unsafe { *((*event).data as *const MpvEventEndFile) };
                        if end_data.reason == MPV_END_FILE_REASON_ERROR || end_data.error < 0 {
                            is_err = true;
                            let err_cstr = unsafe { (api.error_string)(end_data.error) };
                            if !err_cstr.is_null() {
                                err_detail = unsafe { CStr::from_ptr(err_cstr).to_string_lossy().to_string() };
                            }
                        }
                    }

                    if is_err && err_detail.is_empty() {
                        let err_cstr = unsafe { (api.error_string)(error_code) };
                        if !err_cstr.is_null() {
                            err_detail = unsafe { CStr::from_ptr(err_cstr).to_string_lossy().to_string() };
                        }
                    }

                    let state = if is_err { PlayerState::Error } else { PlayerState::Ended };
                    let event_type = if is_err { "error" } else { "ended" };

                    let msg = if is_err {
                        if err_detail.contains("loading failed") || err_detail.contains("error") || err_detail.is_empty() {
                            "Não foi possível carregar este canal: Servidor não pôde ser resolvido via DNS ou a conexão expirou.".to_string()
                        } else {
                            format!("Falha na reprodução: {}", err_detail)
                        }
                    } else {
                        "Fim da reprodução".to_string()
                    };

                    if let Some(ref app) = app_handle {
                        let payload = PlayerEventPayload {
                            player_id: player_id.clone(),
                            state,
                            event_type: event_type.to_string(),
                            timestamp: now_ms(),
                            channel_id: None,
                            message: Some(msg),
                            metrics: None,
                        };
                        let _ = app.emit(&format!("player://{}", event_type), payload.clone());
                        let _ = app.emit("player://state", payload);
                    }
                }

                // Polling seguro de avanço de time-pos para confirmação de primeiro frame e áudio
                if !playing_emitted {
                    let time_pos_prop = CString::new("time-pos").unwrap();
                    let ptr = unsafe { (api.get_property_string)(handle, time_pos_prop.as_ptr()) };
                    if !ptr.is_null() {
                        let s = unsafe { CStr::from_ptr(ptr).to_string_lossy().to_string() };
                        unsafe { (api.free)(ptr as *mut c_void) };

                        if let Ok(sec) = s.parse::<f64>() {
                            if sec >= 0.0 {
                                playing_emitted = true;

                                #[cfg(target_os = "windows")]
                                if let Some(child_hwnd) = video_hwnd_for_thread {
                                    if video_visible_allowed.load(Ordering::SeqCst) {
                                        unsafe {
                                            let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_SHOW);
                                        }
                                    }
                                }

                                let elapsed = now_ms().saturating_sub(play_start);

                                if let Some(ref app) = app_handle {
                                    let metrics = PlayerMetrics {
                                        load_time_ms: Some(elapsed),
                                        first_frame_ms: Some(elapsed),
                                        zapping_ms: Some(elapsed),
                                    };
                                    let payload = PlayerEventPayload {
                                        player_id: player_id.clone(),
                                        state: PlayerState::Playing,
                                        event_type: "first-frame".to_string(),
                                        timestamp: now_ms(),
                                        channel_id: None,
                                        message: Some(format!("Reproduzindo em HW+ (time-pos: {:.2}s)", sec)),
                                        metrics: Some(metrics),
                                    };
                                    let _ = app.emit("player://first-frame", payload.clone());
                                    let _ = app.emit("player://playing", payload.clone());
                                    let _ = app.emit("player://state", payload);
                                }
                            }
                        }
                    }
                }
            }
        }));
    }

    pub fn play(
        &mut self,
        parent_id: isize,
        channel_id: &str,
        url: &str,
        http_host: Option<&str>,
        user_agent: Option<&str>,
    ) -> Result<u128, NativePlayerError> {
        let start = now_ms();
        self.play_start_time = Some(start);
        self.current_channel_id = Some(channel_id.to_string());
        self.current_url = Some(url.to_string());
        self.first_frame_confirmed = false;
        self.last_error = None;
        self.video_visible_allowed.store(true, Ordering::SeqCst);

        let sanitized_id = channel_id.to_string();
        self.emit_event(
            "loading",
            PlayerState::Loading,
            Some(format!("Sintonizando canal {}", sanitized_id)),
            None,
        );

        self.ensure_video_window(parent_id)?;
        self.ensure_instance(parent_id)?;

        // Se houver http_host especificado (stream HTTP com IP resolvido), define o header Host seguro
        if let (Some(handle), Some(api)) = (self.handle, &self.api) {
            let opt_name = CString::new("http-header-fields").unwrap();
            let opt_val = if let Some(host) = http_host {
                CString::new(format!("Host: {}", host)).unwrap()
            } else {
                CString::new("").unwrap()
            };
            unsafe {
                (api.set_option_string)(handle, opt_name.as_ptr(), opt_val.as_ptr());
            }

            if let Some(agent) = user_agent {
                let opt_name = CString::new("user-agent").unwrap();
                let opt_val = CString::new(agent).map_err(|_| NativePlayerError::InvalidCommand)?;
                unsafe {
                    (api.set_option_string)(handle, opt_name.as_ptr(), opt_val.as_ptr());
                }
            }
        }

        // Garante que a child window está visível e posicionada
        #[cfg(target_os = "windows")]
        if let Some(child_hwnd) = self.video_hwnd {
            let (x, y, w, h) = self.last_rect.unwrap_or((0, 0, 1280, 720));
            unsafe {
                let _ = SetWindowPos(
                    HWND(child_hwnd as *mut c_void),
                    HWND_TOP,
                    x,
                    y,
                    w,
                    h,
                    SWP_SHOWWINDOW | SWP_NOACTIVATE,
                );
                if self.video_visible_allowed.load(Ordering::SeqCst) {
                    let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_SHOW);
                }
            }
        }

        // Executa loadfile no libmpv
        let res = self.command(&["loadfile", url, "replace"]);
        self.last_load_code = Some(match &res {
            Ok(_) => 0,
            Err(NativePlayerError::MpvCall { code, .. }) => *code,
            Err(_) => -1,
        });

        res?;

        let elapsed = now_ms().saturating_sub(start);
        Ok(elapsed)
    }

    pub fn set_video_rect(&mut self, _parent_id: isize, scale_factor: f64, x: i32, y: i32, width: i32, height: i32) -> Result<(), NativePlayerError> {
        let phys_x = (x as f64 * scale_factor).round() as i32;
        let phys_y = (y as f64 * scale_factor).round() as i32;
        let phys_w = (width as f64 * scale_factor).round() as i32;
        let phys_h = (height as f64 * scale_factor).round() as i32;

        let new_rect = (phys_x, phys_y, phys_w, phys_h);
        self.last_rect = Some(new_rect);

        if let Some(child_hwnd) = self.video_hwnd {
            #[cfg(target_os = "windows")]
            unsafe {
                let _ = SetWindowPos(
                    HWND(child_hwnd as *mut c_void),
                    HWND_TOP,
                    phys_x,
                    phys_y,
                    phys_w,
                    phys_h,
                    SWP_SHOWWINDOW | SWP_NOACTIVATE,
                );
                if self.video_visible_allowed.load(Ordering::SeqCst) {
                    let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_SHOW);
                } else {
                    let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_HIDE);
                }
            }
        }
        Ok(())
    }

    pub fn set_pause(&mut self, paused: bool) -> Result<(), NativePlayerError> {
        if self.handle.is_some() {
            self.set_property_string("pause", if paused { "yes" } else { "no" })?;
        }
        self.paused = paused;
        self.state = if paused { PlayerState::Paused } else { PlayerState::Playing };
        self.emit_event(
            if paused { "pause" } else { "resume" },
            self.state,
            None,
            None,
        );
        Ok(())
    }

    pub fn set_mute(&mut self, muted: bool) -> Result<(), NativePlayerError> {
        if self.handle.is_some() {
            let mute_str = if muted { "yes" } else { "no" };
            let _ = self.command(&["set", "mute", mute_str]);
            let _ = self.set_property_string("mute", mute_str);
        }
        self.muted = muted;
        Ok(())
    }

    pub fn set_volume(&mut self, volume: i32) -> Result<(), NativePlayerError> {
        let clamped = volume.clamp(0, 100);
        if self.handle.is_some() {
            let vol_str = clamped.to_string();
            let _ = self.command(&["set", "volume", &vol_str]);
            let _ = self.set_property_string("volume", &vol_str);
            if clamped > 0 && self.muted {
                let _ = self.command(&["set", "mute", "no"]);
                let _ = self.set_property_string("mute", "no");
                self.muted = false;
            }
        }
        self.volume = clamped;
        Ok(())
    }

    pub fn stop(&mut self) -> Result<(), NativePlayerError> {
        self.video_visible_allowed.store(false, Ordering::SeqCst);

        if self.handle.is_some() {
            let _ = self.command(&["stop"]);
        }

        #[cfg(target_os = "windows")]
        if let Some(child_hwnd) = self.video_hwnd {
            unsafe {
                let _ = ShowWindow(HWND(child_hwnd as *mut c_void), SW_HIDE);
            }
        }

        self.state = PlayerState::Stopped;
        self.current_channel_id = None;
        self.emit_event("stopped", PlayerState::Stopped, None, None);
        Ok(())
    }

    pub fn cycle_aspect_ratio(&mut self) -> Result<String, NativePlayerError> {
        if self.handle.is_some() {
            let _ = self.command(&["cycle-values", "video-aspect-override", "16:9", "4:3", "2.35:1", "-1"]);
        }
        let current = self.get_property_str("video-aspect-override").unwrap_or_else(|| "auto".to_string());
        Ok(match current.as_str() {
            "-1" | "no" | "auto" => "Auto".to_string(),
            val => val.to_string(),
        })
    }

    pub fn set_aspect_ratio(&mut self, aspect: &str) -> Result<(), NativePlayerError> {
        let val = match aspect {
            "Auto" | "auto" | "-1" => "-1",
            other => other,
        };
        if self.handle.is_some() {
            self.set_property_string("video-aspect-override", val)?;
        }
        Ok(())
    }

    pub fn cycle_audio(&mut self) -> Result<String, NativePlayerError> {
        if self.handle.is_some() {
            let _ = self.command(&["cycle", "audio"]);
        }
        let track = self.get_property_str("audio-codec-name")
            .or_else(|| self.get_property_str("current-tracks/audio/title"))
            .or_else(|| self.get_property_str("current-tracks/audio/lang"))
            .unwrap_or_else(|| "Áudio Principal".to_string());
        Ok(track)
    }

    pub fn cycle_subtitles(&mut self) -> Result<String, NativePlayerError> {
        if self.handle.is_some() {
            let _ = self.command(&["cycle", "sub"]);
        }
        let sub = self.get_property_str("current-tracks/sub/title")
            .or_else(|| self.get_property_str("current-tracks/sub/lang"))
            .unwrap_or_else(|| "Desativada".to_string());
        Ok(sub)
    }

    pub fn destroy(&mut self) {
        self.event_thread_running.store(false, Ordering::SeqCst);
        if let Some(handle) = self.event_thread_handle.take() {
            let _ = handle.join();
        }

        if let (Some(api), Some(handle)) = (&self.api, self.handle.take()) {
            unsafe { (api.terminate_destroy)(handle) };
        }

        #[cfg(target_os = "windows")]
        if let Some(child_hwnd) = self.video_hwnd.take() {
            unsafe {
                let _ = DestroyWindow(HWND(child_hwnd as *mut c_void));
            }
        }

        self.state = PlayerState::Destroyed;
        self.last_rect = None;
    }

    pub fn status(&self) -> NativePlaybackStatus {
        let time_pos = self.get_property_f64("time-pos");
        NativePlaybackStatus {
            player_id: self.player_id.clone(),
            state: self.state,
            is_paused: self.paused,
            is_muted: self.muted,
            volume: self.volume,
            current_channel_id: self.current_channel_id.clone(),
            has_handle: self.handle.is_some(),
            time_pos,
        }
    }

    pub fn get_diagnostics(&self) -> PlayerDiagnostics {
        let dll_path = ["libmpv-2.dll", "libmpv-1.dll", "libmpv.dll"]
            .iter()
            .map(|name| self.runtime_dir.join(name))
            .find(|path| path.is_file());

        let core_idle = self.get_property_str("core-idle").map(|s| s == "yes");
        let paused_for_cache = self.get_property_str("paused-for-cache").map(|s| s == "yes");
        let video_params = self.get_property_str("video-params");
        let audio_params = self.get_property_str("audio-params");
        let time_pos = self.get_property_f64("time-pos");
        let duration = self.get_property_f64("duration");
        let media_title = self.get_property_str("media-title");

        let sanitized_path = self.current_url.as_ref().map(|u| sanitize_url(u));

        let hwnd_rect = self.last_rect.map(|(x, y, w, h)| [x, y, w, h]);

        PlayerDiagnostics {
            dll_found: dll_path.is_some(),
            dll_path: dll_path
                .map(|p| p.file_name().unwrap_or_default().to_string_lossy().to_string())
                .unwrap_or_else(|| "não encontrada".to_string()),
            has_handle: self.handle.is_some(),
            init_code: self.init_code,
            last_load_code: self.last_load_code,
            hwnd: self.video_hwnd,
            parent_hwnd: self.parent_hwnd,
            hwnd_rect,
            state: self.state,
            last_event: self.last_event.clone(),
            last_error: self.last_error.clone(),
            sanitized_path,
            media_title,
            core_idle,
            paused_for_cache,
            video_params,
            audio_params,
            time_pos,
            duration,
        }
    }

    fn get_property_str(&self, name: &str) -> Option<String> {
        let api = self.api.as_ref()?;
        let handle = self.handle?;
        let cname = CString::new(name).ok()?;
        let ptr = unsafe { (api.get_property_string)(handle, cname.as_ptr()) };
        if ptr.is_null() {
            return None;
        }
        let s = unsafe { CStr::from_ptr(ptr).to_string_lossy().to_string() };
        unsafe { (api.free)(ptr as *mut c_void) };
        Some(s)
    }

    fn get_property_f64(&self, name: &str) -> Option<f64> {
        self.get_property_str(name)?.parse::<f64>().ok()
    }

    fn command(&self, args: &[&str]) -> Result<(), NativePlayerError> {
        let api = self.api.as_ref().ok_or(NativePlayerError::CreateFailed)?;
        let handle = self.handle.ok_or(NativePlayerError::CreateFailed)?;

        let mut cstrings = Vec::with_capacity(args.len());
        for arg in args {
            cstrings.push(CString::new(*arg).map_err(|_| NativePlayerError::InvalidCommand)?);
        }
        let mut pointers: Vec<*const c_char> = cstrings.iter().map(|cs| cs.as_ptr()).collect();
        pointers.push(null_mut());

        let status = unsafe { (api.command)(handle, pointers.as_ptr()) };
        if status < 0 {
            return Err(NativePlayerError::MpvCall { operation: "mpv_command", code: status });
        }
        Ok(())
    }

    fn set_property_string(&self, name: &str, value: &str) -> Result<(), NativePlayerError> {
        self.command(&["set", name, value])
    }
}

impl Drop for NativePlayer {
    fn drop(&mut self) {
        self.destroy();
    }
}

pub fn sanitize_url(raw: &str) -> String {
    if let Ok(mut parsed) = url::Url::parse(raw) {
        let _ = parsed.set_username("");
        let _ = parsed.set_password(None);
        parsed.to_string()
    } else {
        "url_sanitizada".to_string()
    }
}

pub fn now_ms() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_millis())
        .unwrap_or_default()
}

#[cfg(target_os = "windows")]
fn encode_wide(value: &str) -> Vec<u16> {
    use std::os::windows::ffi::OsStrExt;
    std::ffi::OsStr::new(value).encode_wide().chain(std::iter::once(0)).collect()
}
