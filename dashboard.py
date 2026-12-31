import sys
import secrets
import tkinter as tk
from tkinter import ttk, messagebox
from concurrent.futures import ThreadPoolExecutor
from gateway.control import request,read,KEYS
from gateway.core import Fault

MODES={'AI 只读':'read','共享写入':'shared','仅人工':'human','AI 须租约':'lease'}
MODE={v:k for k,v in MODES.items()}


class Dashboard:
    def __init__(self,root):
        self.root=root
        root.title('Serial MCP Gateway')
        root.geometry('1090x580')
        root.minsize(860,460)
        root.configure(bg='#f2f5f8')
        style=ttk.Style()
        style.theme_use('clam')
        font='Microsoft YaHei UI'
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
        for name,fn in [('＋ 新增映射',lambda:self.edit(True)),('编辑',self.edit),('启停',self.toggle),
                        ('撤销租约',self.revoke),('删除',self.delete),('复制 MCP 配置',self.copy)]:
            ttk.Button(bar,text=name,command=fn,style='Primary.TButton' if '新增' in name else 'TButton').pack(side='left',padx=(0,6))
        cols=['别名','物理口','虚拟口','波特率','状态','AI 权限','RX','TX','阻断','丢失']
        self.grid=ttk.Treeview(main,columns=cols,show='headings',selectmode='browse')
        for c,w in zip(cols,[136,80,80,90,130,110,88,88,70,70]):
            self.grid.heading(c,text=c)
            self.grid.column(c,width=w,minwidth=45,anchor='center')
        self.grid.pack(fill='both',expand=True)
        self.grid.bind('<<TreeviewSelect>>',self.detail)
        self.grid.bind('<Double-1>',lambda e:self.edit())
        self.info=ttk.Label(main,wraplength=900)
        self.info.pack(anchor='w',pady=12)
        ttk.Label(main,text='关闭窗口后服务继续运行。阻断和丢失列以字节计，请在传输异常时检查设备。').pack(anchor='w')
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
                self.health.config(text=f"服务在线    127.0.0.1:{self.cfg['port']}    ·    {len(self.rows)} 个映射")
                for i in self.grid.get_children():
                    if i not in self.rows:self.grid.delete(i)
                for i,r in self.rows.items():
                    state='已停用' if not r['enabled'] else r['error'] or ('已连接' if r['connected'] else '连接中')
                    vals=[r['alias'],r['actual'].get('device','—'),r['virtual'] or '—',r['actual'].get('baudrate',r['baud']),
                          state,'AI 独占' if r['leased'] else MODE[r['mode']],r['rx'],r['tx'],r['blocked'],r['dropped']]
                    if self.grid.exists(i):self.grid.item(i,values=vals)
                    else:self.grid.insert('','end',iid=i,values=vals)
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
            self.info.config(text=f"{c['uid']}   ·   {c['bits']}{c['parity']}{c['stop']}   ·   {c['flow']}   ·   连接代次 {r['generation']}   ·   RX 缓冲 16 MiB")
        else:
            self.info.config(text='选择一项查看详情，或新增 USB 串口映射。')

    def save(self,rows):
        if not self.cfg:return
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
        if not self.cfg:return
        mode=messagebox.askyesnocancel('复制 Codex TOML','是否复制写入凭据？选择“否”使用只读。凭据会进入剪贴板，请勿分享。',default='no')
        if mode is None:return
        token=read(KEYS)['write' if mode else 'read']
        self.root.clipboard_clear()
        self.root.clipboard_append(f'[mcp_servers.serial_gateway]\nurl = "http://127.0.0.1:{self.cfg["port"]}/mcp"\nhttp_headers = {{ Authorization = "Bearer {token}" }}')

    def edit(self,new=False):
        old={} if new else self.chosen()
        if old is None or not self.cfg:return
        opts={d['uid']+'  '+d['device']+'  '+d['label']:d['uid'] for d in request('devices')['devices']}
        if old and old['uid'] not in opts.values():opts[old['uid']]=old['uid']
        if not opts:
            messagebox.showinfo('没有可绑定设备','请插入带唯一序列号的 USB 串口。')
            return
        win=tk.Toplevel(self.root)
        win.title('串口映射')
        win.transient(self.root)
        win.grab_set()
        box=ttk.Frame(win,padding=20)
        box.pack()
        fields={}
        for i,(k,title,choices,default) in enumerate([
            ('uid','USB 串口',list(opts),None),('alias','别名',None,''),('baud','波特率',None,115200),
            ('mode','权限',list(MODES),'AI 只读'),('bits','数据位',[5,6,7,8],8),('parity','校验',['N','O','E'],'N'),
            ('stop','停止位',[1,2],1),('flow','流控',['None','RTS/CTS','XON/XOFF'],'None')]):
            ttk.Label(box,text=title).grid(row=i,column=0,sticky='w',padx=8)
            control=ttk.Combobox(box,values=choices,width=45,state='readonly') if choices else ttk.Entry(box,width=47)
            control.grid(row=i,column=1,pady=6)
            value=old.get(k,default)
            if k=='uid':value=next((n for n,v in opts.items() if v==value),next(iter(opts)))
            if k=='mode':value=MODE.get(value,default)
            if choices:control.set(value)
            else:control.insert(0,str(value))
            fields[k]=control
        def commit():
            row={k:v.get().strip() for k,v in fields.items()}
            row.update(serial=old.get('serial','SL'+secrets.token_hex(5).upper()),enabled=old.get('enabled',True))
            for k in ['baud','bits','stop']:row[k]=int(row[k])
            row['uid']=opts[row['uid']]
            row['mode']=MODES[row['mode']]
            self.save([x for x in self.cfg['rows'] if x!=old]+[row])
            win.destroy()
        ttk.Button(box,text='保存映射',command=commit,style='Primary.TButton').grid(row=9,column=1,pady=12,sticky='e')


if __name__=='__main__':
    if '--check' in sys.argv:
        try:
            sys.exit(0 if 'status' in request('status') else 1)
        except Exception:
            sys.exit(2)
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    root=tk.Tk()
    root.report_callback_exception=lambda t,e,tb:messagebox.showerror('操作失败',str(e))
    Dashboard(root)
    root.mainloop()
