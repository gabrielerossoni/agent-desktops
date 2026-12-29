//! Capture only one owned HWND through the documented WinRT interoperability API.
use anyhow::{Result,ensure};
use std::{mem::size_of,thread,time::{Duration,Instant}};
use windows::{core::{factory,Interface},Graphics::{Capture::{GraphicsCaptureItem,GraphicsCaptureSession,Direct3D11CaptureFramePool},
    DirectX::{DirectXPixelFormat,Direct3D11::IDirect3DDevice}},Win32::{
    Foundation::{HWND,RECT,POINT,HMODULE},
    Graphics::{Direct3D::D3D_DRIVER_TYPE_HARDWARE,Direct3D11::*,Dxgi::IDXGIDevice,Dwm::{DwmGetWindowAttribute,DWMWA_EXTENDED_FRAME_BOUNDS},Gdi::ClientToScreen},
    System::WinRT::{RoInitialize,RoUninitialize,RO_INIT_MULTITHREADED,
        Direct3D11::{CreateDirect3D11DeviceFromDXGIDevice,IDirect3DDxgiInterfaceAccess},Graphics::Capture::IGraphicsCaptureItemInterop},
    UI::WindowsAndMessaging::{GetClientRect,GetWindowRect}}};
use super::{Request,scope};

unsafe fn client(hwnd:HWND)->Result<RECT> {
    let mut rect=RECT::default();let mut point=POINT::default();
    unsafe {GetClientRect(hwnd,&mut rect)?;ClientToScreen(hwnd,&mut point).ok()?;}
    Ok(RECT{left:point.x,top:point.y,right:point.x+rect.right,bottom:point.y+rect.bottom})
}
pub unsafe fn capture(request:&Request)->Result<Vec<u8>> {
    unsafe {scope(request)?;RoInitialize(RO_INIT_MULTITHREADED)?;}
    let result=unsafe {run(request)};
    unsafe {RoUninitialize();}result
}
unsafe fn run(request:&Request)->Result<Vec<u8>> {
    ensure!(GraphicsCaptureSession::IsSupported()?,"Windows Graphics Capture is unavailable");
    let hwnd=HWND(request.hwnd as _);
    let initial=unsafe {client(hwnd)}?;
    let width=initial.right-initial.left;let height=initial.bottom-initial.top;
    ensure!(width>0 && height>0 && width as u64*height as u64<=16_000_000,"Capture exceeds its pixel budget");
    let interop= factory::<GraphicsCaptureItem,IGraphicsCaptureItemInterop>()?;
    let item:GraphicsCaptureItem=unsafe {interop.CreateForWindow(hwnd)}?;
    let mut device=None;let mut context=None;
    unsafe {D3D11CreateDevice(None,D3D_DRIVER_TYPE_HARDWARE,HMODULE::default(),D3D11_CREATE_DEVICE_BGRA_SUPPORT,None,D3D11_SDK_VERSION,Some(&mut device),None,Some(&mut context))}?;
    let device=device.ok_or_else(||anyhow::anyhow!("D3D11 device unavailable"))?;
    let context=context.ok_or_else(||anyhow::anyhow!("D3D11 context unavailable"))?;
    let dxgi:IDXGIDevice=device.cast()?;
    let capture_device:IDirect3DDevice=unsafe {CreateDirect3D11DeviceFromDXGIDevice(&dxgi)}?.cast()?;
    let pool=Direct3D11CaptureFramePool::CreateFreeThreaded(&capture_device,DirectXPixelFormat::B8G8R8A8UIntNormalized,2,item.Size()?)?;
    let session=pool.CreateCaptureSession(&item)?;
    let result=(||->Result<Vec<u8>> {
        session.SetIsCursorCaptureEnabled(false)?;
        // Do not request borderless-access permission or suppress the OS capture indicator.
        session.StartCapture()?;
        let deadline=Instant::now()+Duration::from_secs(3);
        let frame=loop {
            if let Ok(frame)=pool.TryGetNextFrame(){break frame;}
            ensure!(Instant::now()<deadline,"No WGC frame arrived for this inactive window");
            thread::sleep(Duration::from_millis(15));
        };
        let size=frame.ContentSize()?;
        ensure!(size.Width>0 && size.Height>0 && size.Width as u64*size.Height as u64<=20_000_000,"Invalid WGC frame dimensions");
        let mut outer=RECT::default();
        unsafe {DwmGetWindowAttribute(hwnd,DWMWA_EXTENDED_FRAME_BOUNDS,&mut outer as *mut _ as _,size_of::<RECT>() as u32)}?;
        if (outer.right-outer.left,outer.bottom-outer.top)!=(size.Width,size.Height) {unsafe {GetWindowRect(hwnd,&mut outer)}?;}
        ensure!((outer.right-outer.left,outer.bottom-outer.top)==(size.Width,size.Height),"WGC origin does not match physical window geometry");
        let offset_x=initial.left-outer.left;let offset_y=initial.top-outer.top;
        ensure!(offset_x>=0 && offset_y>=0 && offset_x+width<=size.Width && offset_y+height<=size.Height,"Client region is outside the WGC frame");
        let access:IDirect3DDxgiInterfaceAccess=frame.Surface()?.cast()?;
        let source:ID3D11Texture2D=unsafe {access.GetInterface()}?;
        let mut desc=D3D11_TEXTURE2D_DESC::default();unsafe {source.GetDesc(&mut desc);}
        ensure!(desc.Width>=size.Width as u32 && desc.Height>=size.Height as u32 && desc.Width as u64*desc.Height as u64<=24_000_000,"Invalid WGC texture allocation");
        desc.Usage=D3D11_USAGE_STAGING;desc.BindFlags=0;desc.CPUAccessFlags=D3D11_CPU_ACCESS_READ.0 as u32;desc.MiscFlags=0;
        let mut staging=None;unsafe {device.CreateTexture2D(&desc,None,Some(&mut staging))}?;
        let staging=staging.ok_or_else(||anyhow::anyhow!("WGC staging texture unavailable"))?;
        unsafe {context.CopyResource(&staging,&source);}
        let mut mapped=D3D11_MAPPED_SUBRESOURCE::default();unsafe {context.Map(&staging,0,D3D11_MAP_READ,0,Some(&mut mapped))}?;
        let mut rgba=Vec::with_capacity(width as usize*height as usize*4);
        let copy=(||->Result<()> {
            ensure!(mapped.RowPitch>=desc.Width*4 && !mapped.pData.is_null(),"Invalid WGC texture pitch");
            for y in 0..height as usize {
                let offset=(y+offset_y as usize)*mapped.RowPitch as usize+offset_x as usize*4;
                let row=unsafe {std::slice::from_raw_parts((mapped.pData as *const u8).add(offset),width as usize*4)};
                for pixel in row.chunks_exact(4){rgba.extend([pixel[2],pixel[1],pixel[0],255]);}
            }
            Ok(())
        })();
        unsafe {context.Unmap(&staging,0);}copy?;
        frame.Close()?;
        unsafe {scope(request)}?;
        let current=unsafe {client(hwnd)}?;
        ensure!((initial.left,initial.top,initial.right,initial.bottom)==(current.left,current.top,current.right,current.bottom),"Window changed during WGC capture");
        encode(&rgba,width as u32,height as u32,"wgc")
    })();
    let _=session.Close();let _=pool.Close();result
}

// Rounded corners and window borders may already be painted on an empty surface.
fn flat_interior(rgba: &[u8], width: usize, height: usize) -> bool {
    let inset = 12.min(width / 8).min(height / 8);
    let first = (inset * width + inset) * 4;
    let color = &rgba[first..first + 3];
    rgba.chunks_exact(width * 4)
        .skip(inset)
        .take(height - 2 * inset)
        .all(|row| row[inset * 4..(width - inset) * 4]
            .chunks_exact(4).all(|pixel| &pixel[..3] == color))
}

#[test]
fn detects_empty_surface_with_painted_border() {
    let mut image = vec![32; 100 * 100 * 4];
    image[0] = 0;
    assert!(flat_interior(&image, 100, 100));
    image[5050 * 4] = 255;
    assert!(!flat_interior(&image, 100, 100));
    assert!(flat_interior(&[0; 4], 1, 1));
}

fn encode(rgba:&[u8],width:u32,height:u32,backend:&str)->Result<Vec<u8>> {
    ensure!(rgba.len()==width as usize*height as usize*4 && !rgba.is_empty(),"Invalid capture buffer");
    let first=&rgba[..4];let uniform=rgba.chunks_exact(4).all(|p|p==first);
    let mut output=Vec::new();
    {let mut encoder=png::Encoder::new(&mut output,width,height);encoder.set_color(png::ColorType::Rgba);encoder.set_depth(png::BitDepth::Eight);let mut writer=encoder.write_header()?;writer.write_image_data(rgba)?;}
    eprintln!("{}",serde_json::json!({"backend":backend,"uniform":uniform,
        "flat_interior":uniform || flat_interior(rgba,width as usize,height as usize),"width":width,"height":height}));
    Ok(output)
}

// Adapted from mux-windows/target_capture.rs (this repository's retained MIT source).
// Runs in a disposable process; no input backend and no desktop DC are involved.
pub unsafe fn printwindow(request:&Request)->Result<Vec<u8>> {
    use windows_sys::Win32::{Graphics::Gdi::*,Storage::Xps::{PrintWindow,PW_CLIENTONLY},UI::WindowsAndMessaging::PW_RENDERFULLCONTENT};
    unsafe {scope(request)}?;
    let hwnd=request.hwnd as windows_sys::Win32::Foundation::HWND;
    let initial=unsafe {client(HWND(hwnd))}?;
    let width=initial.right-initial.left;let height=initial.bottom-initial.top;
    ensure!(width>0 && height>0 && width as u64*height as u64<=16_000_000,"Capture exceeds its pixel budget");
    unsafe {
        let dc=CreateCompatibleDC(std::ptr::null_mut());ensure!(!dc.is_null(),"Capture DC unavailable");
        let info=BITMAPINFO{bmiHeader:BITMAPINFOHEADER{biSize:size_of::<BITMAPINFOHEADER>() as u32,biWidth:width,biHeight:-height,biPlanes:1,biBitCount:32,biCompression:BI_RGB,..std::mem::zeroed()},..std::mem::zeroed()};
        let mut bits=std::ptr::null_mut();
        let bitmap=CreateDIBSection(dc,&info,DIB_RGB_COLORS,&mut bits,std::ptr::null_mut(),0);
        if bitmap.is_null() || bits.is_null(){if !bitmap.is_null(){DeleteObject(bitmap);}DeleteDC(dc);anyhow::bail!("Capture bitmap unavailable");}
        let old=SelectObject(dc,bitmap);let length=width as usize*height as usize*4;
        std::ptr::write_bytes(bits,0,length);
        let ok=PrintWindow(hwnd,dc,PW_CLIENTONLY|PW_RENDERFULLCONTENT);GdiFlush();
        let mut rgba=if ok!=0{std::slice::from_raw_parts(bits as *const u8,length).to_vec()}else{vec![]};
        SelectObject(dc,old);DeleteObject(bitmap);DeleteDC(dc);
        ensure!(ok!=0,"PrintWindow did not provide a frame");
        for pixel in rgba.chunks_exact_mut(4){pixel.swap(0,2);pixel[3]=255;}
        scope(request)?;
        let current=client(HWND(hwnd))?;
        ensure!((initial.left,initial.top,initial.right,initial.bottom)==(current.left,current.top,current.right,current.bottom),"Window changed during capture");
        encode(&rgba,width as u32,height as u32,"printwindow")
    }
}
