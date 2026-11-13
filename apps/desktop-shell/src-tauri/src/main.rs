// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{
    tray::{TrayIconBuilder, TrayIconEvent},
    Manager,
};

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

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let handle = app.handle().clone();

            // Set up System Tray
            let _tray = TrayIconBuilder::new()
                .tooltip("Project J.A.R.V.I.S. — Online")
                .on_tray_icon_event(move |_tray, event| {
                    if let TrayIconEvent::Click { .. } = event {
                        if let Some(window) = handle.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                    }
                })
                .build(app)?;

            println!("J.A.R.V.I.S. Desktop Shell initialized on Windows 11.");
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            trigger_quick_command,
            trigger_push_to_talk
        ])
        .run(tauri::generate_context!())
        .expect("error while running J.A.R.V.I.S. desktop application");
}
