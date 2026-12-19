"""Desktop file manager. tkinter is standard-library; pyserial is required.
No network access. File operations run on a background thread; event polling every 3s.
"""
import pathlib
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .client import DeviceClient


class GUI:
    def __init__(self, root):
        self.root = root
        self.root.title('DualShare XN — USB 文件管理器 (串口离线版)')
        self.root.geometry('780x520')
        self.client = None
        self.serial = None
        self.busy = threading.Lock()
        self.cwd = '.'
        self.event_n = 0
        self.port = tk.StringVar(value='COM5')
        self.key = tk.StringVar(value='')
        self.status = tk.StringVar(value='未连接')
        bar = ttk.Frame(root)
        bar.pack(fill='x', padx=10, pady=8)
        ttk.Label(bar, text='USB 串口').grid(row=0, column=0)
        ttk.Entry(bar, textvariable=self.port, width=18).grid(row=0, column=1, padx=6)
        ttk.Label(bar, text='密钥文件').grid(row=0, column=2)
        ttk.Entry(bar, textvariable=self.key, width=28).grid(row=0, column=3, padx=6)
        ttk.Button(bar, text='浏览', command=self.pick_key).grid(row=0, column=4)
        ttk.Button(bar, text='连接', command=self.connect).grid(row=0, column=5, padx=8)
        btn = ttk.Frame(root)
        btn.pack(fill='x', padx=10, pady=4)
        for label, cb in [('刷新', self.refresh), ('上一级', self.up), ('上传文件', self.upload), ('下载', self.download), ('创建文件夹', self.mkdir), ('移至回收站', self.trash)]:
            ttk.Button(btn, text=label, command=cb).pack(side='left', padx=3)
        self.path_label = ttk.Label(root, text='路径: /')
        self.path_label.pack(anchor='w', padx=12, pady=5)
        self.tree = ttk.Treeview(root, columns=('type', 'bytes', 'mtime'), show='headings')
        for c, width in [('type', 90), ('bytes', 110), ('mtime', 100)]:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=width)
        self.tree.heading('#0', text='文件名')
        self.tree['show'] = 'tree headings'
        self.tree.column('#0', width=380)
        self.tree.pack(fill='both', expand=True, padx=10, pady=5)
        self.tree.bind('<Double-1>', self.enter)
        ttk.Label(root, textvariable=self.status).pack(anchor='w', padx=12, pady=6)
        root.after(3000, self.poll)

    def pick_key(self):
        name = filedialog.askopenfilename(title='选择分配给当前 USB 口的密钥文件')
        if name:
            self.key.set(name)

    def run(self, job, done=None):
        def work():
            if not self.busy.acquire(blocking=False):
                self.root.after(0, lambda: self.status.set('正在传输其他任务…'))
                return
            try:
                answer = job()
                if done:
                    self.root.after(0, lambda: done(answer))
            except Exception as exc:
                msg = str(exc)
                self.root.after(0, lambda: self.status.set('操作失败：' + msg))
            finally:
                self.busy.release()
        threading.Thread(target=work, daemon=True).start()

    def connect(self):
        def job():
            import serial
            secret = pathlib.Path(self.key.get()).read_text().strip()
            if len(secret) != 64:
                raise ValueError('密钥文件须含64位十六进制字符')
            self.serial = serial.Serial(self.port.get(), 460800, timeout=8, write_timeout=8)
            self.client = DeviceClient(self.serial, secret)
            return self.client.call('status')
        self.run(job, lambda data: (self.status.set('已连接：' + data['slot'] + '，权限：' + data['role']), self.refresh()))

    def path(self, name):
        return name if self.cwd == '.' else self.cwd + '/' + name

    def chosen(self):
        s = self.tree.selection()
        if not s:
            raise ValueError('请先选中一个文件或目录')
        return self.tree.item(s[0], 'text'), self.tree.item(s[0], 'values')[0] == '目录'

    def refresh(self):
        if not self.client:
            return
        path = self.cwd
        self.run(lambda: self.client.list_all(path), self.render)

    def render(self, result):
        self.tree.delete(*self.tree.get_children())
        for item in result['entries']:
            self.tree.insert('', 'end', text=item['name'], values=('目录' if item['directory'] else '文件', item['bytes'], item['mtime']))
        self.path_label.config(text='路径：/' + ('' if self.cwd == '.' else self.cwd))

    def enter(self, event):
        try:
            name, is_dir = self.chosen()
        except ValueError:
            return
        if is_dir:
            self.cwd = self.path(name)
            self.refresh()

    def up(self):
        if self.cwd == '.':
            return
        parts = self.cwd.split('/')
        self.cwd = '/'.join(parts[:-1]) or '.'
        self.refresh()

    def upload(self):
        if not self.client:
            return
        name = filedialog.askopenfilename()
        if not name:
            return
        target = self.path(pathlib.Path(name).name)
        overwrite = messagebox.askyesno('覆盖策略', '若目标已存在，是否允许在版本核验通过后覆盖？')
        self.run(lambda: self.client.upload(name, target, overwrite=overwrite),
                 lambda result: (self.status.set('上传成功：' + str(result['written']) + '字节'), self.refresh()))

    def download(self):
        if not self.client:
            return
        try:
            name, is_dir = self.chosen()
        except ValueError as exc:
            messagebox.showerror('提示', str(exc))
            return
        if is_dir:
            messagebox.showerror('提示', '请选择文件，不支持整个目录一次下载')
            return
        dest = filedialog.asksaveasfilename(initialfile=name)
        if dest:
            self.run(lambda: self.client.download(self.path(name), dest),
                     lambda result: self.status.set('下载完成 SHA-256：' + result['sha256'][:16]))

    def mkdir(self):
        from tkinter import simpledialog
        name = simpledialog.askstring('新建文件夹', '文件夹名称')
        if name:
            self.run(lambda: self.client.call('mkdir', path=self.path(name)), lambda _: self.refresh())

    def trash(self):
        try:
            name, _ = self.chosen()
        except ValueError as exc:
            messagebox.showerror('提示', str(exc))
            return
        if messagebox.askyesno('确认', '确定将 ' + name + ' 移至U盘内部回收站？'):
            self.run(lambda: self.client.call('remove', path=self.path(name)), lambda _: self.refresh())

    def poll(self):
        if self.client and not self.busy.locked():
            self.run(lambda: self.client.call('changes', since=self.event_n), self.handle_events)
        self.root.after(3000, self.poll)

    def handle_events(self, res):
        if res['current'] > self.event_n:
            self.event_n = res['events'][-1]['n'] if res['events'] else res['current']
            self.refresh()


def main():
    root = tk.Tk()
    GUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
