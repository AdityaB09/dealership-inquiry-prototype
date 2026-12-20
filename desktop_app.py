import json
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
from datetime import datetime
from playwright.sync_api import sync_playwright
from main import run, allowed_inventory_search, CONFIRM
from forms import submit
from submission_store import SubmissionStore, default_store, inquiry_key

ACURA = 'https://www.findlayacura.com/'

def review_session(page, prepared, result, args, decide, permit, output):
    fields, button, _ = prepared
    for field, value, _ in fields:
        field.fill(value, timeout=3000)
    def valid():
        return (all(field.input_value() == value for field, value, _ in fields)
                and button.is_enabled() and button.evaluate('e => !e.form || e.form.checkValidity()'))
    if not valid():
        result['status'] = 'FAILED_VALIDATION'
        return
    original_url = page.url
    page.evaluate("""() => { document.addEventListener('submit', e => { if (!window.__inquiryApproved) { e.preventDefault(); e.stopImmediatePropagation(); } }, true); }""")
    result['status'] = 'REVIEW_READY'
    if not decide(page, result, [(label, value) for _, value, label in fields]):
        result['status'] = 'CANCELLED'
        return
    if page.url != original_url or not valid():
        result['status'] = 'FAILED_VALIDATION'
        return
    store = SubmissionStore(args.submission_db)
    key = inquiry_key(args.url, result['vehicle'], result['vehicle_evidence'], args.email, args.phone)
    if not store.reserve(key):
        result['status'] = 'DUPLICATE_BLOCKED'
        result['previous_status'] = store.status(key)
        return
    result['status'] = 'UNVERIFIED'
    try:
        page.evaluate("window.__inquiryApproved = true")
        permit()
        result.update(submit(page, prepared, CONFIRM))
    finally:
        store.finish(key, result['status'])
    if result['status'] in ('CONFIRMED', 'ACCEPTED'):
        result['failure_stage'] = None
        try:
            page.screenshot(path=str(output / 'confirmation.png'))
        except Exception as exc:
            result['screenshot_error'] = str(exc)[:200]


def execute(args, decide, output, headed=True, chromium_path=None):
    result = {'homepage': args.url, 'status': 'FAILED', 'llm_calls': 0}
    approved = False
    def permit():
        nonlocal approved
        approved = True
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not headed, executable_path=chromium_path)
            try:
                page = browser.new_page(service_workers='block')
                page.set_default_timeout(4000)
                page.context.route('**/*', lambda route: route.continue_() if (
                    approved or route.request.method in ('GET', 'HEAD') or allowed_inventory_search(route.request)
                ) else route.abort())
                page.context.route_web_socket('**/*', lambda ws: ws.close())
                args.review = lambda page, prepared, result: review_session(page, prepared, result, args, decide, permit, output)
                run(page, args, result)
            finally:
                browser.close()
    except Exception as exc:
        result['error'] = str(exc)[:500]
        if result['status'] == 'REVIEW_READY':
            result['status'] = 'FAILED'
    (output / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


class App:
    def __init__(self, root):
        self.root = root
        root.title('Dealership Inquiry | Acura milestone')
        root.geometry('850x690')
        self.events = queue.Queue()
        self.decision = queue.Queue()
        self.active = False
        self.inputs = {}
        frame = ttk.Frame(root, padding=20)
        frame.pack(fill='both', expand=True)
        ttk.Label(frame, text='Dealership Inquiry', font=('Segoe UI', 20)).pack(anchor='w')
        ttk.Label(frame, text='Acura live review • No submission until approval').pack(anchor='w', pady=(0,12))
        for key, label, default in [('url','Dealership URL',ACURA),('first_name','First name',''),('last_name','Last name',''),('email','Email',''),('phone','Phone',''),('zip','ZIP code',''),('message','Inquiry message (if supported)','')]:
            row = ttk.Frame(frame); row.pack(fill='x', pady=3)
            ttk.Label(row, text=label, width=28).pack(side='left')
            entry = ttk.Entry(row); entry.insert(0,default); entry.pack(side='left',fill='x',expand=True)
            self.inputs[key] = entry
        self.start = ttk.Button(frame,text='Discover and prepare',command=self.begin); self.start.pack(anchor='w',pady=10)
        self.status = tk.StringVar(value='Ready')
        ttk.Label(frame,textvariable=self.status).pack(anchor='w')
        self.review = tk.Text(frame,height=13,wrap='word'); self.review.pack(fill='both',expand=True,pady=8)
        self.review.configure(state='disabled')
        buttons = ttk.Frame(frame); buttons.pack(fill='x')
        self.approve = ttk.Button(buttons,text='Approve one inquiry',command=self.confirm,state='disabled'); self.approve.pack(side='left')
        self.cancel = ttk.Button(buttons,text='Cancel review',command=lambda:self.choose(False),state='disabled'); self.cancel.pack(side='left',padx=8)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.after(150,self.poll)
    def show(self,text):
        self.review.configure(state='normal'); self.review.delete('1.0','end'); self.review.insert('1.0',text); self.review.configure(state='disabled')
    def begin(self):
        data = {k:v.get().strip() for k,v in self.inputs.items()}
        if data['url'].rstrip('/') != ACURA.rstrip('/'):
            messagebox.showerror('Scope','This milestone supports Findlay Acura only.'); return
        if not all(data.values()) or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',data['email']) or not 10 <= len(re.sub(r'\D','',data['phone'])) <= 15:
            messagebox.showerror('Details','Enter complete, valid customer details.'); return
        if data['email'].lower().endswith(('@example.com','@example.org','@example.net')):
            messagebox.showerror('Details','Use genuine contact details, not fixture data.'); return
        if not messagebox.askyesno('Prepare live form','Use genuine details for a genuine inquiry only. The site may observe field entry even before submission. Continue to review?'):
            return
        self.decision = queue.Queue()
        self.active=True; self.start.configure(state='disabled'); self.status.set('Discovering vehicle in Chromium...')
        for e in self.inputs.values(): e.configure(state='disabled')
        args=SimpleNamespace(**data, passive=True, probe_modal=True, submit=False, deadline=90, submission_db=default_store())
        output=default_store().parent / 'runs' / datetime.now().strftime('%Y%m%d-%H%M%S-%f'); output.mkdir(parents=True)
        def decide(page,result,fields):
            self.events.put(('review',(dict(result),fields)))
            until=time.monotonic()+300
            while time.monotonic()<until and not page.is_closed():
                try: return self.decision.get_nowait()
                except queue.Empty: page.wait_for_timeout(150)
            return False
        def worker():
            try: self.events.put(('done',execute(args,decide,output)))
            except Exception as exc: self.events.put(('done',{'status':'FAILED','error':str(exc)}))
        threading.Thread(target=worker,daemon=True).start()
    def choose(self,value):
        self.approve.configure(state='disabled'); self.cancel.configure(state='disabled'); self.decision.put(value); self.status.set('Submitting...' if value else 'Cancelling...')
    def confirm(self):
        if messagebox.askyesno('Authorize submission','Send exactly one genuine inquiry for the displayed vehicle to Findlay Acura?'):
            self.choose(True)
    def close(self):
        if self.active: messagebox.showinfo('Session active','Cancel the review or wait for the current operation to finish.'); return
        self.root.destroy()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='review':
                    result,fields=data
                    self.show(json.dumps(result['vehicle_evidence'],indent=2)+'\n'+result['form_url']+'\n\n'+'\n'.join(f'{k}: {v}' for k,v in fields))
                    self.status.set('Review actual browser and mapped values. Approval expires in 5 minutes.')
                    self.approve.configure(state='normal'); self.cancel.configure(state='normal')
                else:
                    self.active=False; self.start.configure(state='normal'); self.approve.configure(state='disabled'); self.cancel.configure(state='disabled')
                    for e in self.inputs.values(): e.configure(state='normal')
                    while not self.decision.empty(): self.decision.get_nowait()
                    self.status.set(data['status']); self.show(json.dumps(data,indent=2))
        except queue.Empty: pass
        self.root.after(150,self.poll)

if __name__=='__main__':
    root=tk.Tk(); App(root); root.mainloop()
