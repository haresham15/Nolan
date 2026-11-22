use tauri::{
    menu::{Menu, MenuItem},
    tray::{TrayIconBuilder, TrayIconEvent},
    Emitter, Manager, WindowEvent,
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

pub fn run() {
    tauri::Builder::default()
        .on_window_event(|window, event| {
            // Keep N.O.L.A.N. resident in the background tray when the HUD window is closed
            if let WindowEvent::CloseRequested { api, .. } = event {
                let _ = window.hide();
                api.prevent_close();
            }
        })
        .setup(|app| {
            let show_i = MenuItem::with_id(app, "show", "Show N.O.L.A.N. HUD", true, None::<&str>)?;
            let away_i = MenuItem::with_id(app, "away", "Toggle Away Mode", true, None::<&str>)?;
            let pause_i = MenuItem::with_id(app, "pause", "Pause Autonomous Hooks", true, None::<&str>)?;
            let call_i = MenuItem::with_id(app, "call", "Trigger Diagnostic Call", true, None::<&str>)?;
            let quit_i = MenuItem::with_id(app, "quit", "Quit N.O.L.A.N.", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show_i, &away_i, &pause_i, &call_i, &quit_i])?;

            let _tray = TrayIconBuilder::new()
                .menu(&menu)
                .tooltip("Project N.O.L.A.N. — Autonomous Online")
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "show" => {
                        if let Some(window) = app.get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                    }
                    "away" => {
                        let _ = app.emit("tray:autonomy:toggle_away", ());
                    }
                    "pause" => {
                        let _ = app.emit("tray:autonomy:toggle_pause", ());
                    }
                    "call" => {
                        let _ = app.emit("tray:autonomy:test_call", ());
                    }
                    "quit" => {
                        app.exit(0);
                    }
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click { .. } = event {
                        if let Some(window) = tray.app_handle().get_webview_window("main") {
                            let _ = window.show();
                            let _ = window.set_focus();
                        }
                    }
                })
                .build(app)?;

            println!("J.A.R.V.I.S. Autonomous Desktop Shell initialized on Windows 11.");
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            trigger_quick_command,
            trigger_push_to_talk
        ])
        .run(tauri::generate_context!())
        .expect("error while running J.A.R.V.I.S. desktop application");
}
