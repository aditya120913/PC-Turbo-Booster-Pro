import csv, os, platform, subprocess, sys, time, tkinter as tk
from tkinter import ttk, messagebox, filedialog
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import psutil
import engine as E

BG='#101722'; PANEL='#182333'; PANEL2='#223247'; FG='#edf4ff'; MUTED='#9aafc8'; BLUE='#56b6ff'; GREEN='#54d6a3'; AMBER='#f5bf64'

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('PC Turbo Booster Pro'); self.geometry('1120x740'); self.minsize(850,600); self.configure(bg=BG)
        self.pool=ThreadPoolExecutor(max_workers=3); self.pending=[]; self.busy=set(); self.jobs=0; self.pages={}; self.nav={}; self.current='Dashboard'; self.history=deque(maxlen=120); self.samples=deque(maxlen=3600); self.processes={}; self.candidates={}; self.recovery={}; self.plan_ids={}; self.previous_plan=None; self.game_start=None; self.game_samples=[]; self.auto=tk.BooleanVar(value=False); self.interval=tk.StringVar(value='15'); self.last_check=time.monotonic(); self.last_tick=time.monotonic(); self.net=psutil.net_io_counters(); self.disk=psutil.disk_io_counters(); self.gpu_text=tk.StringVar(value='Checking hardware…'); self.status=tk.StringVar(value='Ready • local-only • no administrator access required'); self.proc_sort='ram'; self.proc_reverse=True; self.last_proc=0; self.last_gpu=0; self.search=tk.StringVar(); self.search.trace_add('write',lambda *_: self.refresh_process_table())
        psutil.cpu_percent(None); self.style_ui(); self.layout(); self.protocol('WM_DELETE_WINDOW', self.close); self.after(100,self.tick); self.after(150,self.poll); self.after(250,self.refresh_power); self.after(300,self.refresh_startup)

    def style_ui(self):
        s=ttk.Style(self); s.theme_use('clam'); s.configure('.',background=BG,foreground=FG,font=('Segoe UI',10)); s.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=27,borderwidth=0); s.map('Treeview',background=[('selected','#285d86')],foreground=[('selected','white')]); s.configure('Treeview.Heading',background=PANEL2,foreground=FG,relief='flat',font=('Segoe UI',10,'bold')); s.map('Treeview.Heading',background=[('active','#305475')]); s.configure('TCheckbutton',background=BG,foreground=FG); s.map('TCheckbutton',background=[('active',BG)]); s.configure('TCombobox',fieldbackground=PANEL,foreground=FG,background=PANEL2,arrowcolor=FG); s.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)]); s.configure('Vertical.TScrollbar',background=PANEL2,troughcolor=PANEL)

    def label(self,p,text='',size=11,color=FG,bold=False,var=None,bg=None,**kw):
        return tk.Label(p,text=text,textvariable=var,fg=color,bg=bg or p.cget('bg'),font=('Segoe UI',size,'bold' if bold else 'normal'),anchor='w',justify='left',**kw)
    def button(self,p,text,fn,primary=False):
        return tk.Button(p,text=text,command=fn,bg='#2078bd' if primary else PANEL2,fg=FG,activebackground='#32628b',activeforeground='white',relief='flat',bd=0,padx=13,pady=9,font=('Segoe UI',10,'bold'),cursor='hand2')
    def line(self,p): tk.Frame(p,bg=PANEL2,height=1).pack(fill='x',pady=12)
    def bar(self,p,items):
        f=tk.Frame(p,bg=BG); f.pack(fill='x',pady=(0,10));
        for i,(txt,fn) in enumerate(items): self.button(f,txt,fn,i==0).pack(side='left',padx=(0,8))
        return f
    def page(self,name,sub):
        f=tk.Frame(self.content,bg=BG); self.pages[name]=f
        self.label(f,name,25,bold=True).pack(fill='x'); self.label(f,sub,11,MUTED,wraplength=800).pack(fill='x',pady=(2,18)); return f
    def show(self,name):
        for f in self.pages.values(): f.pack_forget()
        self.pages[name].pack(fill='both',expand=True); self.current=name
        for k,b in self.nav.items(): b.configure(bg='#285175' if k==name else PANEL)
        if name=='Processes': self.refresh_process_table()
    def layout(self):
        side=tk.Frame(self,bg=PANEL,width=210); side.pack(side='left',fill='y'); side.pack_propagate(False)
        self.label(side,'  PC TURBO',20,BLUE,True).pack(fill='x',pady=(25,0)); self.label(side,'   BOOSTER PRO / 1.0',10,MUTED,True).pack(fill='x',pady=(0,24))
        for name in ('Dashboard','Smart Boost','Processes','Gaming','Cleanup','Startup','Power','Hardware','Settings'):
            b=tk.Button(side,text='   '+name,anchor='w',bg=PANEL,fg=FG,activebackground='#285175',activeforeground=FG,relief='flat',bd=0,font=('Segoe UI',11),pady=11,command=lambda n=name:self.show(n)); b.pack(fill='x',padx=10,pady=2); self.nav[name]=b
        self.label(side,'  PRIVATE / OFFLINE',10,GREEN,True).pack(side='bottom',fill='x',pady=18)
        outer=tk.Frame(self,bg=BG); outer.pack(side='left',fill='both',expand=True,padx=22,pady=18); self.label(outer,var=self.status,color=MUTED,size=9,wraplength=850).pack(side='bottom',fill='x',pady=(10,0)); self.content=tk.Frame(outer,bg=BG); self.content.pack(fill='both',expand=True)
        self.dashboard(); self.boost_page(); self.process_page(); self.gaming_page(); self.cleanup_page(); self.startup_page(); self.power_page(); self.hardware_page(); self.settings_page(); self.show('Dashboard')

    def dashboard(self):
        p=self.page('Dashboard','Live system telemetry • readings refresh every two seconds.'); self.metrics={}; grid=tk.Frame(p,bg=BG); grid.pack(fill='x');
        for i,(key,title) in enumerate([('cpu','CPU load'),('ram','Memory'),('disk','System drive'),('freq','CPU clock'),('net','Network down / up'),('io','Disk read / write')]):
            grid.columnconfigure(i%3,weight=1,uniform='metric'); f=tk.Frame(grid,bg=PANEL,padx=14,pady=12); f.grid(row=i//3,column=i%3,sticky='nsew',padx=4,pady=4); self.label(f,title,10,MUTED).pack(fill='x'); v=tk.StringVar(value='—'); self.metrics[key]=v; self.label(f,var=v,size=19,color=BLUE,bold=True).pack(fill='x',pady=(6,2))
        self.label(p,'CPU and memory history (last 4 minutes)',12,bold=True).pack(fill='x',pady=(20,6)); self.graph=tk.Canvas(p,bg=PANEL,highlightthickness=0,height=170); self.graph.pack(fill='both',expand=True); self.graph.bind('<Configure>',lambda _:self.draw_graph())
        self.label(p,'CPU  •  blue       Memory  •  green',10,MUTED).pack(fill='x',pady=(4,8)); self.bar(p,[('Review boost opportunities',lambda:self.show('Smart Boost')),('Export telemetry CSV',self.export_history)])
    def draw_graph(self):
        c=self.graph; c.delete('all'); w,h=c.winfo_width(),c.winfo_height(); left,top,right,bottom=35,12,max(36,w-12),max(13,h-24)
        for k in (0,25,50,75,100):
            y=bottom-(bottom-top)*k/100; c.create_line(left,y,right,y,fill=PANEL2); c.create_text(left-5,y,text=str(k),fill=MUTED,anchor='e',font=('Segoe UI',8))
        for idx,col in [(0,BLUE),(1,GREEN)]:
            pts=[]
            for i,vals in enumerate(self.history): pts.extend([left+(right-left)*i/119,bottom-(bottom-top)*vals[idx]/100])
            if len(pts)>=4: c.create_line(*pts,fill=col,width=2)

    def boost_page(self):
        p=self.page('Smart Boost','Review resource usage before making changes. No automatic process termination or fake RAM cleaning.'); self.boost_text=tk.StringVar(value='Collecting baseline…'); self.label(p,var=self.boost_text,size=12,wraplength=800).pack(fill='x',pady=(0,15)); self.bar(p,[('Analyze now',self.analyze),('Review processes',lambda:self.show('Processes')),('Scan temporary files',self.scan)]); self.line(p); self.label(p,'What this can improve',15,bold=True).pack(fill='x'); self.label(p,'Close unused apps normally, review startup items, and reclaim storage from reviewed temporary files. For persistent low CPU clocks or overheating, check cooling and power settings instead of forcing the CPU to run faster.',12,MUTED,wraplength=760).pack(fill='x',pady=12); self.bar(p,[('Startup review',lambda:self.show('Startup')),('Hardware diagnostics',lambda:self.show('Hardware'))])
    def analyze(self):
        m=psutil.virtual_memory(); top=sorted(self.processes.values(),key=lambda x:x['ram'],reverse=True)[:5]; lines=[f'Memory in use: {m.percent:.0f}% • available: {E.human(m.available)}.', 'Highest reported process working sets (shared memory may be counted more than once):']; lines += [f"  {r['name']} — {E.human(r['ram'])}" for r in top]; lines += ['Review these apps if you recognize them. Closing apps is optional; Windows manages memory caching automatically.']; self.boost_text.set('\n'.join(lines)); self.status.set('Analysis complete — nothing was closed or changed.'); self.last_check=time.monotonic()
    def tree(self,p,cols,heads,widths,select='extended'):
        f=tk.Frame(p,bg=BG); f.pack(fill='both',expand=True,pady=(0,8)); tree=ttk.Treeview(f,columns=cols,show='headings',selectmode=select); sb=ttk.Scrollbar(f,orient='vertical',command=tree.yview); tree.configure(yscrollcommand=sb.set); sb.pack(side='right',fill='y'); tree.pack(fill='both',expand=True,side='left');
        for c,h,w in zip(cols,heads,widths): tree.heading(c,text=h); tree.column(c,width=w,minwidth=50,stretch=True)
        return tree
    def process_page(self):
        p=self.page('Processes','Sort by CPU or memory, search by name, and request a normal close of selected desktop apps.'); f=self.bar(p,[('Close selected apps…',self.close_selected),('Task Manager',lambda:self.launch('taskmgr.exe'))]); tk.Entry(f,textvariable=self.search,bg=PANEL2,fg=FG,insertbackground=FG,relief='flat',font=('Segoe UI',11),width=20).pack(side='right',ipady=7); self.label(f,'Search',10,MUTED).pack(side='right',padx=6); self.pt=self.tree(p,['name','pid','cpu','ram','user'],['Application / process','PID','CPU %*','RAM','User'],[220,65,85,100,200]);
        for col in ('name','pid','cpu','ram','user'): self.pt.heading(col,command=lambda c=col:self.sort_process(c))
        self.label(p,'* Process CPU may exceed 100% when several cores are used. RAM is working-set memory. Close requests can be refused by apps.',9,MUTED,wraplength=760).pack(fill='x')
    def sort_process(self,col):
        self.proc_reverse=not self.proc_reverse if self.proc_sort==col else col in ('ram','cpu','pid'); self.proc_sort=col; self.refresh_process_table()
    def refresh_process_table(self):
        if not hasattr(self,'pt'): return
        selected=set(self.pt.selection()); rows=[r for r in self.processes.values() if self.search.get().casefold() in r['name'].casefold()]; key=self.proc_sort; rows.sort(key=lambda r:r[key].casefold() if isinstance(r[key],str) else r[key],reverse=self.proc_reverse); self.pt.delete(*self.pt.get_children());
        for r in rows:
            i=str(r['pid']); self.pt.insert('', 'end',iid=i,values=(r['name'],r['pid'],f"{r['cpu']:.1f}",E.human(r['ram']),r['user']));
            if i in selected: self.pt.selection_add(i)
    def close_selected(self):
        rows=[self.processes[int(i)] for i in self.pt.selection() if int(i) in self.processes];
        if not rows: return messagebox.showinfo('Select apps','Select one or more recognized applications.')
        names=', '.join(r['name'] for r in rows[:10]);
        if messagebox.askyesno('Request normal close',f'Request normal close for: {names}?\nSave your work first. Protected processes and non-window apps are skipped. Nothing will be force-killed.'):
            self.submit('close',lambda:E.close_apps(rows),lambda r:messagebox.showinfo('Close requests',f'Sent to {r[0]} selected processes; {r[1]} skipped. This does not confirm the apps have exited.'))
    def gaming_page(self):
        p=self.page('Gaming','Track resource usage during a gaming session and open Windows gaming settings.'); self.game_text=tk.StringVar(value='No active session.'); self.label(p,var=self.game_text,size=16,bold=True,wraplength=760).pack(fill='x',pady=12); self.bar(p,[('Start session',self.start_game),('End session',self.end_game),('Windows Game Mode',lambda:self.launch('ms-settings:gaming-gamemode',uri=True))]); self.line(p); self.label(p,'Recommended preparation',15,bold=True).pack(fill='x'); self.label(p,'Save work and close unused apps using Processes. Keep Windows Game Mode enabled if it helps your games. Use Balanced power while troubleshooting heat or throttling. Session monitoring does not change system settings, measure FPS, or disable services.',12,MUTED,wraplength=760).pack(fill='x',pady=10); self.bar(p,[('Review background apps',lambda:self.show('Processes')),('Graphics settings',lambda:self.launch('ms-settings:display-advancedgraphics',uri=True))])
    def start_game(self):
        if self.game_start is not None: return
        self.game_start=time.monotonic(); self.game_samples=[]; self.game_text.set('Session active • collecting CPU and memory readings.'); self.status.set('Gaming session started; no system settings changed.')
    def end_game(self):
        if self.game_start is None: return
        duration=time.monotonic()-self.game_start; self.game_start=None; n=len(self.game_samples)
        if n: self.game_text.set(f'Session ended • {duration/60:.1f} min\nCPU average {sum(a for a,b in self.game_samples)/n:.1f}% • peak {max(a for a,b in self.game_samples):.1f}%\nRAM average {sum(b for a,b in self.game_samples)/n:.1f}% • peak {max(b for a,b in self.game_samples):.1f}%')
        else: self.game_text.set('Session ended before readings were collected.')
    def cleanup_page(self):
        p=self.page('Cleanup','Review only .tmp / .temp files in your user temporary folder, unchanged for at least seven days.'); self.clean_text=tk.StringVar(value='No scan yet. Quarantine is reversible and does not free disk space until purged.'); self.label(p,var=self.clean_text,color=MUTED,wraplength=800).pack(fill='x',pady=(0,8)); self.bar(p,[('Scan for candidates',self.scan),('Quarantine selected…',self.move_files),('Select all',lambda:self.ct.selection_set(self.ct.get_children()))]); self.ct=self.tree(p,['path','size'],['Candidate path','Size'],[600,100]); self.label(p,'Quarantine / recovery',12,bold=True).pack(fill='x',pady=(4,4)); self.bar(p,[('Refresh',self.refresh_recovery),('Restore selected',lambda:self.recover(False)),('Permanently delete selected…',lambda:self.recover(True))]); self.qt=self.tree(p,['path','size'],['Original path','Size'],[600,100]); self.refresh_recovery()
    def scan(self):
        self.show('Cleanup'); self.clean_text.set('Scanning user temporary files…'); self.submit('scan',E.scan_temp,self.scan_done)
    def scan_done(self,res):
        rows,limited=res; self.candidates={str(i):r for i,r in enumerate(rows)}; self.ct.delete(*self.ct.get_children());
        for i,r in self.candidates.items(): self.ct.insert('','end',iid=i,values=(r['path'],E.human(r['size'])))
        self.clean_text.set(f'{len(rows)} candidates • {E.human(sum(r["size"] for r in rows))} total. Select files to quarantine.'+(' Scan capped; results are partial.' if limited else ''))
    def move_files(self):
        rows=[self.candidates[i] for i in self.ct.selection() if i in self.candidates];
        if not rows: return messagebox.showinfo('Select files','Select candidate files first.')
        if messagebox.askyesno('Quarantine',f'Move {len(rows)} selected temporary files to local recovery storage? Space is not freed yet.'):
            self.submit('move',lambda:E.quarantine(rows),self.move_done)
    def move_done(self,r):
        messagebox.showinfo('Quarantine',f'Moved {r[0]}; skipped {r[1]} changed, locked, or unavailable files.'); self.refresh_recovery(); self.scan()
    def refresh_recovery(self): self.submit('recovery',E.quarantine_list,self.recovery_done)
    def recovery_done(self,rows):
        self.recovery={r['id']:r for r in rows}; self.qt.delete(*self.qt.get_children());
        for i,r in self.recovery.items(): self.qt.insert('','end',iid=i,values=(r['path'],E.human(r['size'])))
    def recover(self,purge):
        ids=list(self.qt.selection());
        if not ids: return messagebox.showinfo('Select files','Select quarantined files first.')
        question=f'Permanently delete {len(ids)} selected quarantined files? This cannot be undone.' if purge else f'Restore {len(ids)} selected files to their original locations? Existing files are never overwritten.'
        if messagebox.askyesno('Confirm',question): self.submit('recover-action',lambda:E.recover(ids,purge),lambda r:self.recover_done(r))
    def recover_done(self,r): messagebox.showinfo('Result',f'Completed {r[0]}, skipped {r[1]}.'); self.refresh_recovery()
    def startup_page(self):
        p=self.page('Startup','Read common startup registry entries and folders. Manage enable/disable status using Windows Settings.'); self.bar(p,[('Refresh inventory',self.refresh_startup),('Startup Apps settings',lambda:self.launch('ms-settings:startupapps',uri=True)),('Task Manager',lambda:self.launch('taskmgr.exe'))]); self.st=self.tree(p,['name','scope','cmd'],['Name','Source','Command / location'],[180,150,400]); self.label(p,'Inventory is not exhaustive and does not determine whether an entry is enabled.',9,MUTED).pack(fill='x')
    def refresh_startup(self): self.submit('startup',E.startup_items,lambda rows:self.fill_startup(rows))
    def fill_startup(self,rows):
        self.st.delete(*self.st.get_children());
        for r in rows:self.st.insert('','end',values=r)
    def power_page(self):
        p=self.page('Power','Review installed Windows power plans. Changes are explicit and the previous plan can be restored.'); self.power_text=tk.StringVar(value='Reading Windows power plans…'); self.label(p,var=self.power_text,size=12,wraplength=800).pack(fill='x',pady=(0,14)); self.plan=tk.StringVar(); self.combo=ttk.Combobox(p,textvariable=self.plan,state='readonly',width=55); self.combo.pack(anchor='w',pady=(0,12)); self.bar(p,[('Apply selected plan…',self.apply_power),('Restore previous plan',self.restore_power),('Refresh',self.refresh_power)]); self.line(p); self.label(p,'Balanced is recommended for a laptop with thermal throttling. Higher-power plans may increase temperatures and drain the battery. No voltage, clock, fan, BIOS, or registry changes are performed.',12,MUTED,wraplength=760).pack(fill='x')
    def refresh_power(self): self.submit('power-read',lambda:(E.power_active(),E.power_plans()),self.power_done)
    def power_done(self,res):
        (guid,desc),plans=res; self.power_text.set(desc); self.plan_ids={f'{name}  [{g[:8]}]':g for g,name in plans}; self.combo['values']=list(self.plan_ids); self.plan.set(next((k for k,v in self.plan_ids.items() if guid and v.lower()==guid.lower()),''))
    def apply_power(self):
        guid=self.plan_ids.get(self.plan.get());
        if not guid: return messagebox.showinfo('Power','Choose an available plan.')
        if messagebox.askyesno('Power plan','Apply this existing Windows power plan? Higher-power plans can increase heat. The original plan will be saved for restoration.'):
            def work():
                old,_=E.power_active(); E.switch_power(guid); return old
            self.submit('power-write',work,self.power_changed)
    def power_changed(self,old):
        if self.previous_plan is None:self.previous_plan=old
        self.refresh_power(); self.status.set('Power plan changed and verified. Restore is available during this app session.')
    def restore_power(self):
        if not self.previous_plan:return messagebox.showinfo('Restore','No previous plan recorded in this session.')
        self.submit('power-write',lambda:E.switch_power(self.previous_plan),lambda _:self.restored())
    def restored(self): self.previous_plan=None; self.refresh_power(); self.status.set('Original power plan restored.')
    def hardware_page(self):
        p=self.page('Hardware','System information, supported GPU sensors and optional HWiNFO CSV import.'); self.hardware_text=tk.StringVar(value='Reading hardware…'); self.label(p,var=self.hardware_text,size=11,wraplength=800).pack(fill='x',pady=(0,10)); self.label(p,'GPU readings',14,bold=True).pack(fill='x'); self.label(p,var=self.gpu_text,color=BLUE,wraplength=800).pack(fill='x',pady=(4,12)); self.bar(p,[('Refresh GPU',self.refresh_gpu),('Import HWiNFO CSV',self.import_sensor),('Windows system info',lambda:self.launch('msinfo32.exe'))]); self.label(p,'Imported temperature sensors (last complete CSV record; not live)',11,MUTED).pack(fill='x',pady=4); self.ht=self.tree(p,['name','val'],['Sensor','Recorded value'],[570,130]); self.label(p,'CPU temperature is not guessed. Use HWiNFO sensor logging or a supported hardware tool.',9,MUTED,wraplength=760).pack(fill='x')
    def refresh_gpu(self): self.last_gpu=time.monotonic(); self.submit('gpu',E.gpu_info,self.gpu_text.set)
    def import_sensor(self):
        path=filedialog.askopenfilename(filetypes=[('CSV files','*.csv'),('All files','*.*')]);
        if path:self.submit('sensor',lambda:E.sensor_csv(path),self.sensor_done)
    def sensor_done(self,rows):
        self.ht.delete(*self.ht.get_children());
        for r in rows:self.ht.insert('','end',values=r)
        if not rows:messagebox.showinfo('Sensors','No recognizable CPU/GPU temperature columns found.')
    def settings_page(self):
        p=self.page('Settings','Privacy, periodic analysis and Windows maintenance shortcuts.'); ttk.Checkbutton(p,text='Automatically review resource usage while this app is open (no changes)',variable=self.auto).pack(anchor='w',pady=8); f=tk.Frame(p,bg=BG); f.pack(fill='x',pady=8); self.label(f,'Review interval (minutes):').pack(side='left',padx=(0,10)); ttk.Combobox(f,textvariable=self.interval,values=['5','15','30','60'],state='readonly',width=7).pack(side='left'); self.line(p); self.bar(p,[('Windows Storage Sense',lambda:self.launch('ms-settings:storagesense',uri=True)),('Windows Update',lambda:self.launch('ms-settings:windowsupdate',uri=True))]); self.label(p,'All processing is local. No telemetry uploads, administrator elevation, background service, automatic deletions, or Windows security changes. Settings apply only while this program is running. CSV exports are saved only when you choose a location.',12,MUTED,wraplength=760).pack(fill='x',pady=10)
    def launch(self,target,uri=False):
        if not E.WINDOWS:return messagebox.showinfo('Windows only','This action requires Windows.')
        try:
            if uri:os.startfile(target)
            else:subprocess.Popen([target])
        except OSError as e:messagebox.showerror('Could not open',str(e))
    def export_history(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')],initialfile='pc-telemetry.csv');
        if not path:return
        try:
            with open(path,'w',newline='',encoding='utf-8') as f:
                w=csv.writer(f); w.writerow(['local_time','cpu_pct','ram_pct','disk_used_pct','cpu_mhz','download_bytes_sec','upload_bytes_sec','disk_read_bytes_sec','disk_write_bytes_sec']); w.writerows(self.samples)
            self.status.set('Telemetry exported to the selected CSV file.')
        except OSError as e:messagebox.showerror('Export failed',str(e))
    def submit(self,key,fn,done):
        if key in self.busy:return
        self.busy.add(key); self.pending.append((key,self.pool.submit(fn),done))
    def poll(self):
        for job in self.pending[:]:
            key,f,done=job
            if f.done():
                self.pending.remove(job); self.busy.discard(key)
                try:done(f.result())
                except Exception as e:self.status.set(f'{key}: {e}');
        self.after(150,self.poll)
    def set_processes(self,rows):
        previous=self.processes; self.processes={r['pid']:r for r in rows}
        if self.current=='Processes':
            for i in self.pt.selection():
                old=previous.get(int(i)); new=self.processes.get(int(i))
                if not old or not new or old['created']!=new['created']: self.pt.selection_remove(i)
            self.refresh_process_table()
        if self.boost_text.get()=='Collecting baseline…':self.analyze()
    def tick(self):
        try:
            now=time.monotonic(); elapsed=max(.1,now-self.last_tick); self.last_tick=now; cpu=psutil.cpu_percent(None); ram=psutil.virtual_memory(); drive=psutil.disk_usage(os.environ.get('SystemDrive','C:')+'\\' if E.WINDOWS else '/'); freq=psutil.cpu_freq(); mhz=freq.current if freq else None; net=psutil.net_io_counters(); disk=psutil.disk_io_counters();
            def rate(a,b,field):return max(0,(getattr(a,field)-getattr(b,field))/elapsed) if a and b else 0
            down=rate(net,self.net,'bytes_recv'); up=rate(net,self.net,'bytes_sent'); rd=rate(disk,self.disk,'read_bytes'); wr=rate(disk,self.disk,'write_bytes'); self.net=net; self.disk=disk
            for k,v in {'cpu':f'{cpu:.0f}%','ram':f'{ram.percent:.0f}%','disk':f'{drive.percent:.0f}%','freq':f'{mhz/1000:.2f} GHz' if mhz else 'Unavailable','net':f'{E.human(down)}/s  |  {E.human(up)}/s','io':f'{E.human(rd)}/s  |  {E.human(wr)}/s'}.items():self.metrics[k].set(v)
            self.history.append((cpu,ram.percent)); self.samples.append((time.strftime('%Y-%m-%d %H:%M:%S'),cpu,ram.percent,drive.percent,mhz,round(down),round(up),round(rd),round(wr))); self.draw_graph()
            if self.game_start is not None:
                self.game_samples.append((cpu,ram.percent)); self.game_text.set(f'Session active • {(now-self.game_start)/60:.1f} min\nCurrent CPU {cpu:.0f}% • RAM {ram.percent:.0f}%')
            try: battery=psutil.sensors_battery() if hasattr(psutil,'sensors_battery') else None
            except (OSError,psutil.Error): battery=None
            bat=f'{battery.percent:.0f}% / '+('plugged in' if battery.power_plugged else 'on battery') if battery else 'Not reported'; self.hardware_text.set(f'{platform.system()} {platform.release()} • {platform.machine()}\nCPU: {os.environ.get("PROCESSOR_IDENTIFIER",platform.processor() or "Not reported")}\n{psutil.cpu_count(logical=False) or "?"} physical cores / {psutil.cpu_count() or "?"} logical CPUs • RAM {E.human(ram.total)}\nSystem drive free {E.human(drive.free)} / {E.human(drive.total)} • Battery {bat}')
            if now-self.last_proc>4:self.last_proc=now; self.submit('process',E.process_snapshot,self.set_processes)
            if now-self.last_gpu>15 and (self.current=='Hardware' or self.last_gpu==0):self.refresh_gpu()
            if self.auto.get() and now-self.last_check>=int(self.interval.get())*60:self.analyze()
        except Exception as e:self.status.set(f'Monitoring warning: {e}')
        self.after(2000,self.tick)
    def close(self):
        if self.busy.intersection({'move','recover-action','power-write','close'}):return messagebox.showinfo('Operation in progress','Finish the current action before closing.')
        if self.previous_plan and messagebox.askyesno('Restore power plan','Restore the original Windows power plan before exiting?'):
            try:E.switch_power(self.previous_plan)
            except Exception as e:
                messagebox.showerror('Restore failed',str(e)); return
        self.pool.shutdown(wait=False,cancel_futures=True); self.destroy()

if __name__=='__main__': App().mainloop()
