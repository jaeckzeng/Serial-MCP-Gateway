import sys
import secrets
import tkinter as tk
from tkinter import ttk, messagebox
from concurrent.futures import ThreadPoolExecutor
from gateway.control import request,read,KEYS
from gateway.core import Fault, require
from gateway.binding import normalize
FONT='Microsoft YaHei UI' if sys.platform=='win32' else 'Noto Sans CJK SC'
DEMO='--demo' in sys.argv
if DEMO:
    from gateway.demo import Demo
    request=Demo()
ERRORS={'COM_RANGE':'请输入 COM1 至 COM256 之间的新编号。','COM_BUSY':'编号已占用或由 Windows 保留，请换一个编号。',
        'COM_DUPLICATE':'编号已分配给另一个映射。','STOP_MAPPING':'请先在主界面停用该设备的映射。',
        'NO_INSTANCE':'无法确认设备实例，已拒绝改号。','DEVICE_CHANGED':'设备已变更，请关闭窗口后重新选择。',
        'PORT_IN_USE':'串口正在使用，请关闭其他串口工具。','DUPLICATE':'别名或 USB 设备重复。','ROLLBACK':'恢复失败，请在设备管理器中核查设备及编号。',
        'STOP_FAILED':'设备无法停止，请检查占用情况。','START_FAILED':'设备无法启动，已尝试恢复原编号。',
        'VERIFY_FAILED':'新编号未生效，已尝试恢复原编号。','COM_DATABASE':'无法访问 Windows 串口数据库。'}

MODES={'AI 只读':'read','共享写入':'shared','仅人工':'human','AI 须租约':'lease'}
MODE={v:k for k,v in MODES.items()}


class Dashboard:
    def __init__(self,root):
        self.root=root
        root.title('Serial MCP Gateway')
        root.geometry('1140x540')
        root.minsize(1030,460)
        root.configure(bg='#f2f5f8')
        style=ttk.Style()
        style.theme_use('clam')
        font=FONT
        style.configure('.',font=(font,10),background='#f2f5f8',foreground='#17354c')
        style.configure('Treeview',rowheight=38,background='white',fieldbackground='white',borderwidth=0)
        style.configure('Treeview.Heading',font=(font,10,'bold'),padding=9,background='#e4edf3')
        style.map('Treeview',background=[('selected','#145c72')],foreground=[('selected','white')])
        style.configure('TButton',padding=(10,6))
        style.configure('Primary.TButton',background='#086556',foreground='white')
        style.map('Primary.TButton',background=[('active','#114b47')])
        head=tk.Frame(root,bg='#123144',padx=22,pady=16)
        head.pack(fill='x')
        tk.Label(head,text='Serial MCP Gateway',font=('Segoe UI',17,'bold'),fg='white',bg='#123144').pack(side='left')
        self.health=tk.Label(head,text='连接服务中',font=(font,10),fg='#80e0c3',bg='#123144')
        self.health.pack(side='right')
        main=ttk.Frame(root,padding=18)
        main.pack(fill='both',expand=True)
        bar=ttk.Frame(main)
        bar.pack(fill='x',pady=(0,14))
        for name,fn in [('＋ 新增映射',lambda:self.edit(True)),('编辑',self.edit),('物理口改号',lambda:self.edit(physical=True)),('启停',self.toggle),
                        ('撤销租约',self.revoke),('删除',self.delete),('复制 MCP 配置',self.copy)]:
            ttk.Button(bar,text=name,command=fn,style='Primary.TButton' if '新增' in name else 'TButton').pack(side='left',padx=(0,6))
        cols=['别名','物理口','虚拟口','波特率','状态','AI 权限','RX','TX','阻断','丢失']
        self.grid=ttk.Treeview(main,columns=cols,height=5,show='headings',selectmode='browse')
        for c,w in zip(cols,[136,80,80,90,130,110,88,88,70,70]):
            self.grid.heading(c,text=c)
            self.grid.column(c,width=w,minwidth=45,anchor='center')
        self.grid.pack(fill='both',expand=True)
        self.grid.tag_configure('paused',foreground='#7b6750',background='#fbf6eb')
        self.grid.tag_configure('active',foreground='#174d50')
        self.grid.bind('<<TreeviewSelect>>',self.detail)
        self.grid.bind('<Double-1>',lambda e:self.edit())
        self.info=ttk.Label(main,wraplength=900)
        self.info.pack(anchor='w',pady=12)
        ttk.Label(main,text='演示数据仅保存在内存中，重启演示即可还原。' if DEMO else '关闭窗口后服务继续运行。阻断和丢失以字节计。').pack(anchor='w')
        self.cfg=None
        self.rows={}
        self.pool=ThreadPoolExecutor(max_workers=1)
        self.poll()

    def poll(self):
        future=self.pool.submit(request,'status')
        def show():
            if not future.done():
                self.root.after(100,show)
                return
            try:
                reply=future.result()
                self.cfg=reply['config']
                self.rows={r['serial']:r for r in reply['status']}
                self.health.config(text='演示模式   ·   不连接真实设备' if DEMO else f"服务在线    127.0.0.1:{self.cfg['port']}    ·    {len(self.rows)} 个映射")
                for i in self.grid.get_children():
                    if i not in self.rows:self.grid.delete(i)
                for i,r in self.rows.items():
                    state='已停用' if not r['enabled'] else r['error'] or ('已连接' if r['connected'] else '连接中')
                    state={'NOT_FOUND':'等待原设备','AMBIGUOUS':'设备不唯一','COM_BUSY':'编号被占用','COM_RENAME_FAILED':'改号失败','COM_MISMATCH':'编号不符'}.get(state,state)
                    vals=[r['alias'],r['actual'].get('device','—'),r['virtual'] or r.get('target') or '自动',r['actual'].get('baudrate',r['baud']),
                          state,'AI 独占' if r['leased'] else MODE[r['mode']],r['rx'],r['tx'],r['blocked'],r['dropped']]
                    if self.grid.exists(i):self.grid.item(i,values=vals)
                    else:self.grid.insert('','end',iid=i,values=vals)
                    self.grid.item(i,tags=('active' if r['connected'] else 'paused',))
                self.detail()
            except Exception as e:
                self.cfg=None
                self.health.config(text='服务不可用 · '+type(e).__name__)
                self.info.config(text='请检查 Windows 服务 SerialMCPGateway 或运行安装程序修复。')
            self.root.after(1500,self.poll)
        show()

    def chosen(self):
        if self.cfg and self.grid.selection():
            return next((c for c in self.cfg['rows'] if c['serial']==self.grid.selection()[0]),None)

    def detail(self,*_):
        c=self.chosen()
        if c:
            r=self.rows[c['serial']]
            identity='无序列号 · 按 USB 位置或设备实例绑定' if ':@' in c['uid'] else c['uid']
            self.info.config(text=f"{identity}   ·   {c['bits']}{c['parity']}{c['stop']}   ·   {c['flow']}   ·   连接代次 {r['generation']}   ·   RX 缓冲 16 MiB")
        else:
            self.info.config(text='选择一项查看详情，或新增 USB 串口映射。')

    def save(self,rows):
        if not self.cfg:raise Fault('OFFLINE')
        result=request('save',rows=rows,revision=self.cfg.get('revision',0))
        self.cfg=result['config']

    def toggle(self):
        c=self.chosen()
        if c:self.save([dict(x,enabled=not x['enabled']) if x==c else x for x in self.cfg['rows']])

    def revoke(self):
        c=self.chosen()
        if c:request('revoke',alias=c['alias'])

    def delete(self):
        c=self.chosen()
        if c and messagebox.askyesno('删除映射','停止并删除 '+c['alias']+'？'):
            self.save([x for x in self.cfg['rows'] if x!=c])

    def copy(self):
        if DEMO:
            messagebox.showinfo('演示模式','演示模式不读取令牌。')
            return
        if not self.cfg:return
        mode=messagebox.askyesnocancel('复制 Codex TOML','是否复制写入凭据？选择“否”使用只读。凭据会进入剪贴板，请勿分享。',default='no')
        if mode is None:return
        token=read(KEYS)['write' if mode else 'read']
        self.root.clipboard_clear()
        self.root.clipboard_append(f'[mcp_servers.serial_gateway]\nurl = "http://127.0.0.1:{self.cfg["port"]}/mcp"\nhttp_headers = {{ Authorization = "Bearer {token}" }}')

    def edit(self,new=False,physical=False):
        if not self.cfg:return
        old={} if new else self.chosen()
        if old is None and not physical:
            messagebox.showinfo('编辑映射','请先选择一个映射。')
            return
        old=old or {}
        result=request('devices')
        options={f"{d['device']}    {d['label']}    ·    "+('序列号 '+d['uid'].split(':')[-1] if d['kind']=='serial' else '无序列号'):d for d in result['devices']}
        if not options:
            messagebox.showinfo('设备','没有检测到可安全绑定的 USB 串口。')
            return
        if not physical and old and old['uid'] not in [d['uid'] for d in options.values()]:
            options['离线设备 · '+old['alias']]=dict(uid=old['uid'],device='离线',kind='offline',location='',instance='')
        win=tk.Toplevel(self.root)
        self.dialog=win
        title='修改物理 COM 号' if physical else ('新增映射' if new else '编辑映射')
        win.title(title)
        win.transient(self.root)
        win.resizable(False,False)
        win.grab_set()
        box=ttk.Frame(win,padding=(24,20))
        box.pack()
        ttk.Label(box,text=title, font=(FONT,15,'bold')).grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,14))
        fields={}
        self.form=fields
        def add(i,k,label,value,choices=None,editable=False):
            ttk.Label(box,text=label).grid(row=i,column=0,sticky='w',padx=(0,20))
            if choices:
                w=ttk.Combobox(box,values=choices,width=41,state='normal' if editable else 'readonly',font=(FONT,10))
                w.set(value)
            else:
                w=ttk.Entry(box,width=43,font=(FONT,10))
                w.insert(0,value)
            w.grid(row=i,column=1,sticky='ew',pady=6,ipady=3)
            fields[k]=w
        add(1,'uid','USB 串口',next((n for n,d in options.items() if d['uid']==old.get('uid')),next(iter(options))),list(options))
        hint=ttk.Label(box,wraplength=460,justify='left',foreground='#126257')
        hint.grid(row=2,column=0,columnspan=2,sticky='w',pady=(2,12))
        auto='自动分配'
        ports=['COM'+str(i) for i in range(1,257)]
        if physical:
            add(3,'target','新物理口','COM15' if DEMO else '',ports,True)
            ttk.Label(box,text='改号会重启这个设备，其他软件也需改用新编号。\n请先停用对应映射、关闭串口工具并停止数据传输。',foreground='#935015',wraplength=480).grid(row=4,column=0,columnspan=2,sticky='w',pady=10)
        else:
            add(3,'target','虚拟串口',old.get('target') or auto,[auto]+ports,True)
            add(4,'alias','映射别名',old.get('alias',''))
            add(5,'baud','波特率',old.get('baud',115200),[9600,19200,38400,57600,115200,460800,921600],True)
            add(6,'mode','AI 权限',MODE.get(old.get('mode'),'AI 只读'),list(MODES))
            details=ttk.Frame(box)
            details.grid(row=8,column=0,columnspan=2,sticky='ew')
            for i,(k,label,values) in enumerate([('bits','数据位',[8,7,6,5]),('parity','校验',['N','O','E']),('stop','停止位',[1,2]),('flow','流控',['None','RTS/CTS','XON/XOFF'])]):
                ttk.Label(details,text=label).grid(row=0,column=i,sticky='w')
                w=ttk.Combobox(details,values=values,width=9,state='readonly')
                w.set(old.get(k,values[0]))
                w.grid(row=1,column=i,padx=(0,10),pady=4)
                fields[k]=w
            details.grid_remove()
            def toggle():
                if details.winfo_ismapped():details.grid_remove();more.config(text='＋ 高级串口参数')
                else:details.grid();more.config(text='－ 高级串口参数')
            more=ttk.Button(box,text='＋ 高级串口参数',command=toggle)
            more.grid(row=7,column=0,columnspan=2,sticky='w',pady=6)
        note=ttk.Label(box,wraplength=470)
        note.grid(row=9,column=0,columnspan=2,sticky='w',pady=8)
        def refresh(*_):
            d=options[fields['uid'].get()]
            if d['kind']=='serial':
                hint.config(text='按序列号绑定    '+d['uid'])
            elif d['kind']=='offline':
                hint.config(text='原设备离线，保留绑定或重新选择。')
            else:
                hint.config(text='无序列号 · 绑定 '+(d['location'] or d['instance'])+'\n换 USB 插口需重新选择，同一插口无法区分同型号替换件。')
            try:
                raw=fields['target'].get().strip()
                name='' if not physical and raw==auto else normalize(raw)
                if physical:
                    require(name and name!=d['device'],'COM_RANGE')
                    require(d['instance'],'NO_INSTANCE')
                    require(not any(c['enabled'] and c['uid']==d['uid'] for c in self.cfg['rows']),'STOP_MAPPING')
                if name:
                    require(not any((physical or c['serial']!=old.get('serial')) and c.get('target')==name for c in self.cfg['rows']),'COM_DUPLICATE')
                    current=self.rows.get(old.get('serial'),{}).get('virtual')
                    require(name not in result['used'] or (not physical and name in (current,old.get('target'))),'COM_BUSY')
                msg=(d['device']+'   →   '+(name or auto)) if not physical else ('系统串口    '+d['device']+'   →   '+name)
                note.config(text=('演示 · ' if DEMO else '')+msg,foreground='#086556')
                button.state(['!disabled'])
                return True
            except Fault as e:
                note.config(text=ERRORS.get(str(e),str(e)),foreground='#b63726')
                button.state(['disabled'])
                return False
        def commit():
            if not refresh():return
            d=options[fields['uid'].get()]
            raw=fields['target'].get().strip()
            try:
                if physical:
                    target=normalize(raw)
                    prompt=('仅模拟，不修改系统。' if DEMO else '短暂打开并重启此设备可能改变控制线状态。')+'\n'+d['label']+'\n'+d['instance']+'\n'+d['device']+' → '+target+'\n确认修改物理串口编号？'
                    if not messagebox.askyesno(title,prompt,parent=win,default='no'):return
                    reply=request('renumber',uid=d['uid'],old=d['device'],target=target,instance=d['instance'])
                    messagebox.showinfo(title,'已更改为 '+reply['device']+('，请核对设备管理器名称和旧编号。' if reply['warning'] else ''),parent=win)
                else:
                    row={k:v.get().strip() for k,v in fields.items()}
                    row.update(serial=old.get('serial','SL'+secrets.token_hex(5).upper()),enabled=old.get('enabled',True))
                    for k in ['baud','bits','stop']:row[k]=int(row[k])
                    row.update(uid=d['uid'],mode=MODES[row['mode']],target='' if raw==auto else normalize(raw))
                    self.save([x for x in self.cfg['rows'] if x['serial']!=old.get('serial')]+[row])
                win.destroy()
            except (Fault,ValueError) as exc:
                note.config(text=ERRORS.get(str(exc),str(exc) if isinstance(exc,Fault) else '请检查串口参数及波特率。'),foreground='#b63726')
        bar=ttk.Frame(box)
        bar.grid(row=10,column=0,columnspan=2,sticky='e',pady=(8,0))
        ttk.Button(bar,text='取消',command=win.destroy).pack(side='left',padx=10)
        button=ttk.Button(bar,text='确认改号' if physical else '保存映射',command=commit,style='Primary.TButton')
        button.pack(side='left')
        self.submit=button
        self.refresh=refresh
        for k in ('uid','target'):
            fields[k].bind('<<ComboboxSelected>>',refresh)
            fields[k].bind('<KeyRelease>',refresh)
        refresh()
        win.update_idletasks()
        win.geometry(f'+{self.root.winfo_rootx()+(self.root.winfo_width()-win.winfo_reqwidth())//2}+{max(10,self.root.winfo_rooty()+(self.root.winfo_height()-win.winfo_reqheight())//2)}')

if __name__=='__main__':
    if '--check' in sys.argv:
        try:
            sys.exit(0 if 'status' in request('status') else 1)
        except Exception:
            sys.exit(2)
    import ctypes
    if sys.platform=='win32': ctypes.windll.shcore.SetProcessDpiAwareness(1)
    root=tk.Tk()
    root.report_callback_exception=lambda t,e,tb:messagebox.showerror('操作失败',str(e))
    app=Dashboard(root)
    root.mainloop()
