"""Dedicated offline UI preview entry. Never starts the management client."""
import sys
sys.argv=['GatewayDemo','--demo']
from dashboard import Dashboard,tk,messagebox,DEMO
import ctypes

if __name__=='__main__':
    assert DEMO
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    root=tk.Tk()
    root.report_callback_exception=lambda t,e,tb:messagebox.showerror('操作失败',str(e))
    app=Dashboard(root)
    root.mainloop()
