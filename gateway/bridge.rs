use serialloom_core::{driver::{ControlChannel,usb::{system,vhci::Vhci}},usbip::UsbipServer};
use std::{io::{Read,Write},thread,time::Duration,sync::mpsc};
fn main() -> Result<(),Box<dyn std::error::Error>> {
    let serial = std::env::args().nth(1).ok_or("missing serial")?;
    assert!(system::is_our_serial(&serial));
    if system::com_port_for_serial(&serial).is_some() { return Err("serial busy".into()); }
    let server = UsbipServer::start()?;
    let dev = server.add_device(&serial);
    let vhci = Vhci::open()?;
    let hub = vhci.attach("127.0.0.1",server.port(),dev.busid())?;
    let result = (|| -> Result<(),Box<dyn std::error::Error>> {
        let mut name = (0..120).find_map(|_| {
            thread::sleep(Duration::from_millis(250));
            system::com_port_for_serial(&serial)
        }).ok_or("enumeration timeout")?;
        let target = std::env::args().nth(2).unwrap_or_default();
        if !target.is_empty() && name != target {
            let n = target.strip_prefix("COM").ok_or("bad port")?.parse::<u16>()?;
            if !(1..=256).contains(&n) { return Err("bad port".into()); }
            if system::com_name_holder(&target,Some(&serial)).is_some() {
                println!("BUSY");
                return Err("reserved port".into());
            }
            if system::rename_port(&serial,&target).is_err() {
                println!("RENAME_FAILED");
                return Err("number unavailable".into());
            }
            let ready=(0..80).any(|_| {
                thread::sleep(Duration::from_millis(150));
                system::com_port_for_serial(&serial).as_ref()==Some(&target) &&
                    dev.is_attached() && serialport::available_ports().is_ok_and(|ps| ps.iter().any(|p|p.port_name==target))
            });
            if !ready { println!("RENAME_FAILED"); return Err("restart timeout".into()); }
            name=target;
        }
        let channel = dev.open_control()?;
        println!("{name}");
        std::io::stdout().flush()?;
        let (sender,receiver) = mpsc::sync_channel(32);
        thread::spawn(move || {
            let mut buf=[0;4096];
            while let Ok(n)=std::io::stdin().read(&mut buf) {
                if n==0 || sender.send(buf[..n].to_vec()).is_err() {break;}
            }
        });
        let mut buf=[0;4096];
        loop {
            if !dev.is_attached(){return Err("detached".into());}
            match receiver.try_recv() {
                Ok(data)=>if channel.write_now(&data)?!=data.len(){return Err("virtual overflow".into());},
                Err(mpsc::TryRecvError::Disconnected)=>return Ok(()),
                _=>()
            }
            let n=channel.read(&mut buf,Duration::from_millis(2))?;
            if n>0 {std::io::stdout().write_all(&buf[..n])?;std::io::stdout().flush()?;}
        }
    })();
    let detached=vhci.detach(hub);
    server.remove_device(dev.busid());
    detached?;
    result
}
