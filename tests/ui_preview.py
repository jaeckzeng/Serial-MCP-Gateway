"""Render actual Tk controls for acceptance. No hardware or credentials."""
import sys, time, subprocess, base64
sys.argv.append('--demo')
from dashboard import Dashboard, tk, DEMO
assert DEMO
root=tk.Tk()
root.tk.call('tk','scaling',1.33)
app=Dashboard(root)
root.geometry('1140x540+0+0')
for _ in range(20):
    root.update()
    time.sleep(.02)

def snap(w,name):
    w.update()
    time.sleep(.15)
    w.update()
    file=name+'.png'
    subprocess.run(['import','-window',str(w.winfo_id()),file],check=True)
    raw=base64.b64encode(open(file,'rb').read()).decode()
    for offset in range(0,len(raw),4000):print('UI_'+name+'='+raw[offset:offset+4000])

assert len(app.rows)==3
app.grid.selection_set('SL0000000001')
snap(root,'gateway')
app.edit()
snap(app.dialog,'mapping')
app.form['target'].set('COM11')
assert not app.refresh()
app.form['target'].set('COM25')
assert app.refresh()
app.submit.invoke()
assert any(c.get('target')=='COM25' for c in app.cfg['rows'])
app.edit(physical=True)
snap(app.dialog,'physical')
app.form['target'].set('COM21')
assert not app.refresh()
app.dialog.destroy()
root.destroy()
