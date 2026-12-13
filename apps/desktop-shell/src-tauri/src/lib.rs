use tauri::{
    menu::{Menu, MenuItem, Submenu},
    tray::{TrayIconBuilder, TrayIconEvent},
    Emitter, Manager, WindowEvent,
};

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
fn trigger_push_to_talk(app: tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        let _ = window.emit("shortcut:voice:listen", ());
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

pub fn run() {
    tauri::Builder::default()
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
            set_taskbar_badge
        ])
        .run(tauri::generate_context!())
        .expect("error while running N.O.L.A.N. desktop application");
}
