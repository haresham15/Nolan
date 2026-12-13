use std::io::Write;
use std::net::{SocketAddr, TcpStream};
use std::time::Duration;
use tauri::{
    menu::{Menu, MenuItem, Submenu},
    tray::{TrayIconBuilder, TrayIconEvent},
    Emitter, Manager, PhysicalPosition, WindowEvent,
};

const DAEMON_ADDR: &str = "127.0.0.1:8420";

/// Builds a minimal HTTP/1.1 POST request targeting the local N.O.L.A.N. abort endpoint.
pub fn build_abort_http_request(host: &str) -> String {
    format!(
        "POST /api/v1/abort HTTP/1.1\r\nHost: {host}\r\nContent-Type: application/json\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{{}}"
    )
}

/// Computes the bottom-right physical coordinates for an always-on-top floating window.
pub fn compute_bottom_right_position(
    monitor_x: i32,
    monitor_y: i32,
    monitor_w: u32,
    monitor_h: u32,
    win_w: u32,
    win_h: u32,
    margin_x: i32,
    margin_y: i32,
) -> (i32, i32) {
    let x = monitor_x + (monitor_w as i32) - (win_w as i32) - margin_x;
    let y = monitor_y + (monitor_h as i32) - (win_h as i32) - margin_y;
    (x.max(monitor_x), y.max(monitor_y))
}

/// Fires a non-blocking TCP HTTP POST to `/api/v1/abort` so the F12 kill switch never blocks the OS shortcut hook.
fn fire_emergency_abort_http() {
    std::thread::spawn(|| {
        let Ok(addr) = DAEMON_ADDR.parse::<SocketAddr>() else {
            return;
        };
        let timeout = Duration::from_millis(750);
        if let Ok(mut stream) = TcpStream::connect_timeout(&addr, timeout) {
            let _ = stream.set_write_timeout(Some(timeout));
            let _ = stream.set_read_timeout(Some(timeout));
            let req = build_abort_http_request(DAEMON_ADDR);
            let _ = stream.write_all(req.as_bytes());
            let _ = stream.flush();
        }
    });
}

#[tauri::command]
fn close_splash(app: tauri::AppHandle) {
    if let Some(splash) = app.get_webview_window("splash") {
        let _ = splash.close();
    }
    if let Some(main) = app.get_webview_window("main") {
        let _ = main.show();
        let _ = main.set_focus();
    }
}

#[tauri::command]
fn minimize_window(app: tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.minimize();
    }
}

#[tauri::command]
fn toggle_maximize_window(app: tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        if window.is_maximized().unwrap_or(false) {
            let _ = window.unmaximize();
        } else {
            let _ = window.maximize();
        }
    }
}

#[tauri::command]
fn close_window(app: tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.hide();
    }
}

#[tauri::command]
fn trigger_quick_command(app: tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.show();
        let _ = window.set_focus();
        let _ = window.emit("shortcut:spotlight:toggle", ());
    }
}

#[tauri::command]
fn trigger_push_to_talk(app: tauri::AppHandle, caller: tauri::WebviewWindow) {
    let caller_label = caller.label();
    if caller_label != "main" {
        if let Some(window) = app.get_webview_window("main") {
            let _ = window.emit("shortcut:voice:listen", ());
        }
    }
    if caller_label != "mini-orb" {
        if let Some(mini_orb) = app.get_webview_window("mini-orb") {
            let _ = mini_orb.emit("shortcut:voice:listen", ());
        }
    }
}

#[tauri::command]
fn set_taskbar_badge(app: tauri::AppHandle, count: u32) {
    if let Some(window) = app.get_webview_window("main") {
        if count > 0 {
            let _ = window.set_title(&format!("({} PENDING GATES) N.O.L.A.N. — Command Center", count));
        } else {
            let _ = window.set_title("N.O.L.A.N. — Autonomous Orchestrator");
        }
    }
}

#[tauri::command]
fn set_perimeter_active(app: tauri::AppHandle, active: bool) {
    if let Some(perimeter) = app.get_webview_window("perimeter") {
        // Always enforce click-through so the OS Control frame never intercepts user or agent input
        let _ = perimeter.set_ignore_cursor_events(true);
        if active {
            let _ = perimeter.set_always_on_top(true);
            let _ = perimeter.show();
        } else {
            let _ = perimeter.hide();
        }
    }
}

#[tauri::command]
fn toggle_mini_orb(app: tauri::AppHandle, visible: bool) {
    if let Some(mini_orb) = app.get_webview_window("mini-orb") {
        if visible {
            let _ = mini_orb.set_always_on_top(true);
            let _ = mini_orb.show();
        } else {
            let _ = mini_orb.hide();
        }
    }
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .on_window_event(|window, event| {
            // Keep N.O.L.A.N. resident in the background tray when the main window is closed
            if window.label() == "main" {
                if let WindowEvent::CloseRequested { api, .. } = event {
                    let _ = window.hide();
                    api.prevent_close();
                }
            }
        })
        .setup(|app| {
            // Position floating Mini-Orb in the bottom-right corner of the primary monitor
            if let Some(mini_orb) = app.get_webview_window("mini-orb") {
                #[cfg(debug_assertions)]
                if let Ok(dev_url) = tauri::Url::parse("http://localhost:3000/mini-orb") {
                    let _ = mini_orb.navigate(dev_url);
                }

                if let Some(monitor) = mini_orb
                    .current_monitor()
                    .ok()
                    .flatten()
                    .or_else(|| app.primary_monitor().ok().flatten())
                {
                    let scale = monitor.scale_factor();
                    let pos = monitor.position();
                    let size = monitor.size();
                    let win_w = (112.0 * scale).round() as u32;
                    let win_h = (112.0 * scale).round() as u32;
                    let margin_x = (24.0 * scale).round() as i32;
                    let margin_y = (64.0 * scale).round() as i32;
                    let (x, y) = compute_bottom_right_position(
                        pos.x, pos.y, size.width, size.height, win_w, win_h, margin_x, margin_y,
                    );
                    let _ = mini_orb.set_position(PhysicalPosition::new(x, y));
                }
                let _ = mini_orb.set_always_on_top(true);
            }

            // Ensure click-through perimeter overlay starts hidden and ignores all cursor events
            if let Some(perimeter) = app.get_webview_window("perimeter") {
                #[cfg(debug_assertions)]
                if let Ok(dev_url) = tauri::Url::parse("http://localhost:3000/perimeter") {
                    let _ = perimeter.navigate(dev_url);
                }

                let _ = perimeter.set_ignore_cursor_events(true);
                let _ = perimeter.hide();
            }

            // Register global OS hotkeys in Rust setup (no JS capability ACL required)
            #[cfg(desktop)]
            {
                use tauri_plugin_global_shortcut::{GlobalShortcutExt, ShortcutState};

                let gs = app.global_shortcut();

                if let Err(err) = gs.on_shortcut("Ctrl+Shift+Space", |app, _shortcut, event| {
                    if event.state == ShortcutState::Pressed {
                        if let Some(main_win) = app.get_webview_window("main") {
                            let _ = main_win.show();
                            let _ = main_win.set_focus();
                            let _ = main_win.emit("shortcut:spotlight:toggle", ());
                        }
                    }
                }) {
                    eprintln!("Warning: could not register global Ctrl+Shift+Space shortcut: {err}");
                }

                if let Err(err) = gs.on_shortcut("F12", |app, _shortcut, event| {
                    if event.state == ShortcutState::Pressed {
                        fire_emergency_abort_http();
                        if let Some(main_win) = app.get_webview_window("main") {
                            let _ = main_win.emit("shortcut:kill_switch", ());
                        }
                        if let Some(mini_orb) = app.get_webview_window("mini-orb") {
                            let _ = mini_orb.emit("shortcut:kill_switch", ());
                        }
                        if let Some(perimeter) = app.get_webview_window("perimeter") {
                            let _ = perimeter.hide();
                        }
                    }
                }) {
                    eprintln!("Warning: could not register global F12 kill-switch shortcut: {err}");
                }
            }

            // Build rich tray context menu
            let show_i = MenuItem::with_id(app, "show", "Open N.O.L.A.N. Mission Desk", true, None::<&str>)?;
            let voice_i = MenuItem::with_id(app, "voice", "Summon Voice / Quick Command", true, None::<&str>)?;
            
            // Environment presets submenu
            let sprint_i = MenuItem::with_id(app, "scene_sprint", "Deep Sprint (5000K • 80%)", true, None::<&str>)?;
            let cinema_i = MenuItem::with_id(app, "scene_cinema", "Cinema (6500K • 18%)", true, None::<&str>)?;
            let night_i = MenuItem::with_id(app, "scene_night", "Night Protocol (2200K • 15%)", true, None::<&str>)?;
            let env_menu = Submenu::with_items(app, "Environment Scenes", true, &[&sprint_i, &cinema_i, &night_i])?;

            let restart_i = MenuItem::with_id(app, "restart_daemon", "Restart Daemon (:8420)", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit N.O.L.A.N.", true, None::<&str>)?;

            let menu = Menu::with_items(app, &[
                &show_i,
                &voice_i,
                &env_menu,
                &restart_i,
                &quit_i,
            ])?;

            let _tray = TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("N.O.L.A.N. — Autonomous Orchestrator Online")
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                    }
                    "voice" => {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                            let _ = window.emit("shortcut:voice:listen", ());
                        }
                        if let Some(mini_orb) = app.get_webview_window("mini-orb") {
                            let _ = mini_orb.emit("shortcut:voice:listen", ());
                        }
                    }
                    "scene_sprint" => {
                        let _ = app.emit("tray:scene:apply", "DEEP_SPRINT");
                    }
                    "scene_cinema" => {
                        let _ = app.emit("tray:scene:apply", "CINEMA_6500K");
                    }
                    "scene_night" => {
                        let _ = app.emit("tray:scene:apply", "NIGHT_PROTOCOL");
                    }
                    "restart_daemon" => {
                        let _ = app.emit("tray:daemon:restart", ());
                    }
                    "quit" => {
                        app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { .. } = event {
                        if let Some(window) = tray.app_handle().get_webview_window("main") {
                            let is_visible = window.is_visible().unwrap_or(false);
                            if is_visible {
                                let _ = window.hide();
                            } else {
                                let _ = window.show();
                                let _ = window.set_focus();
                            }
                        }
                    }
                })
                .build(app)?;

            println!("N.O.L.A.N. Native Windows 11 Shell initialized.");
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            close_splash,
            minimize_window,
            toggle_maximize_window,
            close_window,
            trigger_quick_command,
            trigger_push_to_talk,
            set_taskbar_badge,
            set_perimeter_active,
            toggle_mini_orb
        ])
        .run(tauri::generate_context!())
        .expect("error while running N.O.L.A.N. desktop application");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn abort_http_request_targets_abort_endpoint_with_post() {
        let req = build_abort_http_request("127.0.0.1:8420");
        assert!(req.starts_with("POST /api/v1/abort HTTP/1.1\r\n"));
        assert!(req.contains("Host: 127.0.0.1:8420\r\n"));
        assert!(req.contains("Content-Length: 2\r\n"));
        assert!(req.ends_with("\r\n\r\n{}"));
    }

    #[test]
    fn bottom_right_position_places_mini_orb_with_margins() {
        let (x, y) = compute_bottom_right_position(0, 0, 1920, 1080, 112, 112, 24, 64);
        assert_eq!(x, 1784);
        assert_eq!(y, 904);
    }

    #[test]
    fn bottom_right_position_clamps_to_monitor_origin_on_tiny_display() {
        let (x, y) = compute_bottom_right_position(100, 50, 80, 80, 112, 112, 24, 64);
        assert_eq!(x, 100);
        assert_eq!(y, 50);
    }
}
