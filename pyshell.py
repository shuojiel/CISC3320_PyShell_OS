"""Linux user-space shell integration prototype for HW2–HW6."""
import os, signal, subprocess, threading, queue, time, shlex, json
from pathlib import Path
from allocator import MemoryAllocator
from toyfs import ToyFS, FSError

class Shell:
    def __init__(self, image='disk.img'):
        self.image = image
        self.fs = ToyFS(image)
        self.lock = threading.RLock()
        self.pool = MemoryAllocator(65536)
        self.buffer = bytearray(65536)
        self.jobs = {}
        self.pending = queue.Queue()
        for path in ('/logs','/etc'):
            try: self.fs.mkdir(path)
            except FSError as e:
                if str(e) != 'exists': raise
        self.next_id = 1 + max([int(n[3:]) for n,_ in self.fs.ls('/logs') if n.startswith('job') and n[3:].isdigit()] or [0])
        self.aliases = json.loads(self.read_optional('/etc/aliases') or '{}')
        self.fs.save(image)

    def read_optional(self,path):
        try: return self.fs.read(path).decode()
        except FSError as e:
            if str(e) == 'not found': return ''
            raise

    def persist(self,path,data):
        with self.lock:
            try:
                self.fs.write(path,data)
                self.fs.save(self.image)
            except (FSError,OSError) as e: print('storage warning:',e)

    def launch(self,args,background=False,arrival=None):
        with self.lock:
            n=self.next_id; self.next_id+=1
            p=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
            j={'p':p,'args':args,'start':time.monotonic(),'arrival':arrival if arrival is not None else time.monotonic(),'state':'Running','done':threading.Event()}
            self.jobs[n]=j
        def collect():
            output=bytearray()
            try:
                while True:
                    chunk=p.stdout.read(4096)
                    if not chunk: break
                    with self.lock:
                        name=f'job{n}'
                        addr=self.pool.allocate(name,len(chunk))
                        try:
                            self.buffer[addr:addr+len(chunk)]=chunk
                            output.extend(self.buffer[addr:addr+min(len(chunk),18944-len(output))])
                        finally: self.pool.free(name)
                p.wait()
                j['end']=time.monotonic()
                self.persist(f'/logs/job{n}',bytes(output))
                j['output']=bytes(output)
            finally:
                p.stdout.close()
                with self.lock: j['state']='Done'; j['done'].set()
        threading.Thread(target=collect).start()
        if not background: self.foreground(n)
        else: print(f'[{n}] {p.pid}')
        return n

    def foreground(self,n):
        j=self.jobs[n]
        if j['state']=='Stopped': self.control(n,signal.SIGCONT)
        j['done'].wait()
        print(j.get('output',b'').decode(errors='replace'),end='')

    def control(self,n,sig):
        with self.lock:
            j=self.jobs[n]
            if j['p'].poll() is None:
                os.killpg(j['p'].pid,sig)
                j['state']='Stopped' if sig==signal.SIGSTOP else 'Running'

    def schedule(self,policy):
        if policy not in ('fcfs','priority','rr'): raise ValueError('policy: fcfs, priority, rr')
        items=[]
        while not self.pending.empty(): items.append(self.pending.get_nowait())
        if policy=='priority': items.sort(key=lambda x:x[0])
        ids=[]
        if policy=='rr':
            # Cooperative dispatch prototype: stop/continue real process groups.
            for _,arrival,args in items:
                n=self.launch(args,True,arrival); ids.append(n); self.control(n,signal.SIGSTOP)
            active=ids[:]
            while active:
                n=active.pop(0); j=self.jobs[n]
                if j['p'].poll() is None:
                    self.control(n,signal.SIGCONT); j['done'].wait(.1)
                    if j['p'].poll() is None: self.control(n,signal.SIGSTOP); active.append(n)
        else:
            for _,arrival,args in items:
                n=self.launch(args,True,arrival); ids.append(n); self.jobs[n]['done'].wait()
        for n in ids:
            j=self.jobs[n]; j['done'].wait()
            print(f'job {n}: initial wait={max(0,j["start"]-j["arrival"]):.3f}s turnaround={j["end"]-j["arrival"]:.3f}s')

    def pipeline(self,count):
        if not 0<=count<=10000: raise ValueError('count must be 0–10000')
        q=queue.Queue(3); result=[]
        def producer():
            for i in range(count): q.put(i)
            q.put(None)
        def consumer():
            while True:
                item=q.get(); q.task_done()
                if item is None: break
                result.append(item*item)
        a=threading.Thread(target=producer); b=threading.Thread(target=consumer)
        a.start(); b.start(); a.join(); b.join()
        print(f'produced={count} consumed={len(result)} checksum={sum(result)}')

    def execute(self,line):
        if not line.strip(): return True
        with self.lock:
            history=(self.read_optional('/history')+line+'\n').encode()[-18944:]
            self.persist('/history',history)
        a=shlex.split(line); cmd=a[0]; args=a[1:]
        if cmd in self.aliases: a=shlex.split(self.aliases[cmd])+args; cmd,*args=a
        if cmd=='exit': return False
        if cmd=='alias':
            if not args: print(self.aliases)
            else:
                name,value=' '.join(args).split('=',1); self.aliases[name]=value; self.persist('/etc/aliases',json.dumps(self.aliases).encode())
        elif cmd=='history': print(self.read_optional('/history'),end='')
        elif cmd=='jobs':
            with self.lock:
                for n,j in self.jobs.items(): print(n,j['state'],shlex.join(j['args']))
        elif cmd=='fg': self.foreground(int(args[0]))
        elif cmd in ('bg','stop','kill'): self.control(int(args[0]),{'bg':signal.SIGCONT,'stop':signal.SIGSTOP,'kill':signal.SIGKILL}[cmd])
        elif cmd=='queue': self.pending.put((int(args[0]),time.monotonic(),args[1:]))
        elif cmd=='schedule': self.schedule(args[0])
        elif cmd=='pipeline': self.pipeline(int(args[0]))
        elif cmd=='memstat':
            with self.lock:
                print(self.pool.stats())
                for n,j in self.jobs.items():
                    try:
                        rss=next(x for x in Path(f'/proc/{j["p"].pid}/status').read_text().splitlines() if x.startswith('VmRSS:')); print(n,rss)
                    except (OSError,StopIteration): pass
        elif cmd=='fsstat': print(self.fs.fsstat())
        elif cmd=='fsck': print(self.fs.check_consistency())
        elif cmd=='ls' and args and args[0].startswith('/'): print(self.fs.ls(args[0]))
        elif cmd=='cat' and args and args[0].startswith('/'): print(self.fs.read(args[0]).decode(errors='replace'))
        elif cmd=='cd': os.chdir(args[0] if args else os.path.expanduser('~'))
        else: self.launch([cmd]+(args[:-1] if args and args[-1]=='&' else args),bool(args and args[-1]=='&'))
        return True

    def close(self):
        for n,j in self.jobs.items():
            if not j['done'].is_set(): self.control(n,signal.SIGCONT); j['done'].wait()
        self.fs.save(self.image)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(); parser.add_argument('--image',default='disk.img'); opts=parser.parse_args()
    shell=Shell(os.path.abspath(opts.image))
    try:
        while True:
            try:
                if not shell.execute(input('pyshell> ')): break
            except (ValueError,IndexError,KeyError,OSError,FSError) as e: print('error:',e)
    except (EOFError,KeyboardInterrupt): pass
    finally: shell.close()
