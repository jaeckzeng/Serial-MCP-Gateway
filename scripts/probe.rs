use serialloom_core::{
    driver::{ControlChannel, usb::{system, vhci::Vhci}},
    usbip::UsbipServer,
};
use sha2::{Digest, Sha256};
use std::{io::{Read, Write}, thread::sleep, time::Duration};
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const WAIT: Duration = Duration::from_secs(4);

fn cycle(seed: &str) -> Result<()> {
    let serial = format!("SL{seed}");
    assert!(system::is_our_serial(&serial));
    assert!(!system::known_serials()?.contains(&serial));
    let server = UsbipServer::start()?;
    let dev = server.add_device(&serial);
    let vhci = Vhci::open()?;
    let hub = vhci.attach("127.0.0.1", server.port(), dev.busid())?;
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<()> {
        let name = (0..120).find_map(|_| {
            sleep(Duration::from_millis(250));
            system::com_port_for_serial(&serial)
        }).ok_or("CDC enumeration timeout")?;
        let channel = dev.open_control()?;
        println!("D03 {name} hub={hub}");
        for baud in [9600, 115200, 57600, 115200] {
            assert_eq!(system::com_port_for_serial(&serial).as_ref(), Some(&name));
            assert!(dev.is_attached());
            let mut port = serialport::new(&name, baud).timeout(WAIT).open()?;
            port.write_data_terminal_ready(true)?;
            port.write_request_to_send(true)?;
            sleep(Duration::from_millis(200));
            let s = channel.state().ok_or("no line state")?;
            println!("D05 requested={baud} 8N1 actual={} bits={} parity={} stop={} dtr_rts={} break={:?}",
                s.baud_rate, s.data_bits, s.parity, s.stop_bits, s.dtr_rts,
                port.set_break().and_then(|_| port.clear_break()));
            for len in [1usize, 2, 63, 64, 65, 511, 4096] {
                let mut data = Vec::from([0u8, 255]);
                for i in 0..len.div_ceil(32) {
                    data.extend(Sha256::digest(format!("{seed}/{baud}/{len}/{i}")));
                }
                data.truncate(len);
                let mut buf = vec![0;len];
                port.write_all(&data)?;
                let mut pos = 0;
                while pos < len {
                    let n = channel.read(&mut buf[pos..], WAIT)?;
                    if n == 0 { return Err("CDC OUT timeout".into()); }
                    pos += n;
                }
                if data != buf { return Err("OUT mismatch".into()); }
                let out = Sha256::digest(&buf);
                data.iter_mut().for_each(|b| *b ^= 255);
                if channel.write(&data)? != len { return Err("short IN".into()); }
                if len == 4096 { sleep(Duration::from_millis(300)); }
                port.read_exact(&mut buf)?;
                if data != buf { return Err("IN mismatch".into()); }
                println!("D04 bytes={len} out={out:x} in={:x}", Sha256::digest(&buf));
            }
        }
        Ok(())
    }));
    let detached = vhci.detach(hub);
    server.remove_device(dev.busid());
    detached?;
    for _ in 0..40 {
        if system::com_port_for_serial(&serial).is_none() { break; }
        sleep(Duration::from_millis(250));
    }
    assert!(system::com_port_for_serial(&serial).is_none());
    system::remove_usb_devices(Some(std::slice::from_ref(&serial)))?;
    result.map_err(|_| "probe assertion failed")??;
    println!("D06 detached hub={hub}");
    Ok(())
}

fn main() -> Result<()> {
    for seed in std::env::args().skip(1) { cycle(&seed)?; }
    Ok(())
}
