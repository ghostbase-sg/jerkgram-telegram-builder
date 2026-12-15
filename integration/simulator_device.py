"""Select a compatible disposable simulator before building any test graph."""
from contextlib import contextmanager
import json
import sys
import threading
import time
import subprocess
import uuid


def create_device(runtime):
    ctl = ['xcrun', 'simctl']
    inventory = json.loads(subprocess.check_output(ctl + ['list', '-j'], timeout=60))
    record, = [v for v in inventory['runtimes'] if v['identifier'] == runtime and v['isAvailable']]
    supported = {d['identifier'] for d in record.get('supportedDeviceTypes', [])}
    existing = {d.get('deviceTypeIdentifier') for d in inventory['devices'].get(runtime, []) if d.get('isAvailable')}
    models = [d for d in inventory['devicetypes'] if d['name'].startswith('iPhone ')
              and (not supported or d['identifier'] in supported)]
    models.sort(key=lambda d: (d['identifier'] in existing, d.get('minRuntimeVersion', 0)), reverse=True)
    print('Candidates:', [m['name'] for m in models], flush=True)
    for model in models:
        result = subprocess.run(ctl + ['create', 'JGChecks-' + uuid.uuid4().hex, model['identifier'], runtime],
                                capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            print('Selected', model['identifier'], runtime, flush=True)
            return model['name'], str(uuid.UUID(result.stdout.strip())).upper()
        print(result.stderr, flush=True)
        if 'Incompatible device' not in result.stderr:
            result.check_returncode()
    raise RuntimeError('No compatible iPhone for ' + runtime)

def trace(report):
    """Keep only exception type and image-relative stacks from the test process."""
    from pathlib import Path
    if report.get('procName') not in ('xctest','ComposerHarness','UIHost'):
        return
    images = report['usedImages']
    if not any(img.get('name') in ('UIChecks','HarnessChecks','SwitchChecks') for img in images):
        return
    def stack(frames):
        result = []
        for f in frames[:64]:
            img = images[f['imageIndex']]
            result.append(dict(image=Path(img.get('name','')).name,uuid=img.get('uuid'),
                symbol=f.get('symbol'),offset=f.get('imageOffset'),location=f.get('symbolLocation')))
        return result
    fault = report['threads'][report['faultingThread']]
    return dict(process=report['procName'],exception=report.get('exception',{}).get('type'),
                signal=report.get('exception',{}).get('signal'),frames=stack(fault['frames']),
                thrown=stack(report.get('lastExceptionBacktrace',[])))


def crash_evidence(device, began, source):
    """Best effort. A missing report never turns a failed process into a pass."""
    from pathlib import Path
    import time
    home = Path.home()/'Library'
    roots = [home/'Logs/DiagnosticReports',home/'Developer/CoreSimulator/Devices'/device/'data/Library/Logs/DiagnosticReports']
    reports = []
    for _ in range(5):
        for root in roots:
            for path in root.glob('*.ips'):
                if not path.name.startswith(('xctest-', 'ComposerHarness-', 'UIHost-')):
                    continue
                try:
                    if path.is_symlink() or path.stat().st_mtime < began or path.stat().st_size>16*1024**2:
                        continue
                    data = trace(json.loads(path.read_text().split('\n',1)[1]))
                    if data:
                        reports.append(data)
                except (KeyError,ValueError,TypeError,IndexError,OSError):
                    continue
        if reports:
            break
        time.sleep(2)
    for report in reports:
        for image in ('UIChecks','HarnessChecks','SwitchChecks'):
            frames = [f for f in report['frames']+report['thrown'] if f['image']==image and f['uuid']]
            if not frames:
                continue
            package = 'AccumulatedTests' if image=='UIChecks' else 'Tests/ComposerHarness'
            for exe in (source/'bazel-bin'/package).glob('**/'+image):
                if not exe.is_file() or exe.parent.suffix!='.xctest':
                    continue
                try:
                    ident = subprocess.check_output(['xcrun','dwarfdump','--uuid',str(exe)],text=True,timeout=10)
                    if not all(f['uuid'].lower() in ident.lower() for f in frames):
                        continue
                    addresses = [hex(f['offset']) for f in frames]
                    info = subprocess.check_output(['xcrun','atos','-arch','arm64','-o',str(exe),'-l','0x0',
                                                    *addresses],text=True,timeout=20).splitlines()
                    if len(info)==len(frames):
                        for frame, detail in zip(frames,info):
                            frame['locationHint'] = detail
                        break
                except (OSError,ValueError,TypeError,subprocess.SubprocessError):
                    continue
    return dict(reports=reports)


@contextmanager
def observe(path):
    """Best-effort machine counters, never a test result. Avoid process arguments."""
    if sys.platform != 'darwin':
        yield
        return
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            row = {'time':time.time()}
            for name,args in [('memory',['sysctl','hw.memsize','vm.swapusage']), ('vm',['vm_stat']),
                              ('pressure',['memory_pressure','-Q'])]:
                try:
                    data = subprocess.run(args,capture_output=True,text=True,timeout=5)
                    row[name] = data.stdout.strip() if not data.returncode else data.returncode
                except (OSError,subprocess.SubprocessError) as exc:
                    row[name] = type(exc).__name__
            try:
                with path.open('a') as f:
                    print(json.dumps(row),file=f)
            except OSError:
                return
            stop.wait(30)
    thread = threading.Thread(target=sample,daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=16)
