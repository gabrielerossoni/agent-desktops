//! Optional job desktop boundary supplied by the AgentDesktops broker.
use anyhow::{Context, Result, ensure};
use libloading::Library;
use std::sync::OnceLock;

#[repr(C)]
#[derive(Clone, Copy)]
struct DesktopId {
    data1: u32,
    data2: u16,
    data3: u16,
    data4: [u8; 8],
}

impl DesktopId {
    fn text(self) -> String {
        format!(
            "{:08x}-{:04x}-{:04x}-{:02x}{:02x}-{:02x}{:02x}{:02x}{:02x}{:02x}{:02x}",
            self.data1, self.data2, self.data3,
            self.data4[0], self.data4[1], self.data4[2], self.data4[3],
            self.data4[4], self.data4[5], self.data4[6], self.data4[7]
        )
    }
}

static ACCESSOR: OnceLock<std::result::Result<Library, String>> = OnceLock::new();

/// A scoped worker may only inspect or route inside its original desktop GUID.
pub fn validate_window(hwnd: usize) -> Result<bool> {
    let Some(expected) = std::env::var_os("AGENTDESKTOPS_DESKTOP_ID") else {
        return Ok(false);
    };
    let expected = expected.to_str().context("invalid assigned desktop ID")?;
    ensure!(!expected.is_empty(), "empty assigned desktop ID");
    let accessor = ACCESSOR.get_or_init(|| {
        let path = std::env::var_os("AGENTDESKTOPS_ACCESSOR")
            .ok_or_else(|| "missing virtual desktop accessor path".to_owned())?;
        unsafe { Library::new(path) }.map_err(|error| error.to_string())
    });
    let accessor = accessor.as_ref().map_err(|error| anyhow::anyhow!("{error}"))?;
    let actual = unsafe {
        let get = accessor.get::<unsafe extern "C" fn(usize) -> DesktopId>(b"GetWindowDesktopId\0")?;
        let root = windows_sys::Win32::UI::WindowsAndMessaging::GetAncestor(
            hwnd as _, windows_sys::Win32::UI::WindowsAndMessaging::GA_ROOT,
        );
        ensure!(!root.is_null(), "assigned window no longer has an application root");
        get(root as usize).text()
    };
    ensure!(actual.eq_ignore_ascii_case(expected), "window left its assigned agent desktop");
    Ok(true)
}

pub fn cloaking_permitted(flags: u32, assigned: bool) -> bool {
    flags == 0 || (assigned && flags == 2)
}

pub fn cursor_owner() -> Result<windows_sys::Win32::Foundation::HWND> {
    if std::env::var_os("AGENTDESKTOPS_DESKTOP_ID").is_none() {
        return Ok(std::ptr::null_mut());
    }
    let owner = std::env::var("AGENTDESKTOPS_OWNER_HWND")
        .context("agent cursor is missing its desktop owner")?
        .parse::<usize>().context("invalid agent cursor owner")?;
    ensure!(owner != 0, "empty agent cursor owner");
    validate_window(owner)?;
    Ok(owner as _)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shell_cloaking_requires_verified_desktop_ownership() {
        assert!(cloaking_permitted(0, false));
        assert!(!cloaking_permitted(2, false));
        assert!(cloaking_permitted(2, true));
        assert!(!cloaking_permitted(1, true));
        assert!(!cloaking_permitted(4, true));
        assert!(!cloaking_permitted(3, true));
    }

    #[test]
    fn guid_text_preserves_all_fields() {
        let id = DesktopId { data1: 0x12345678, data2: 0x9abc, data3: 0xdef0,
            data4: [1, 2, 3, 4, 5, 6, 7, 8] };
        assert_eq!(id.text(), "12345678-9abc-def0-0102-030405060708");
    }
}
