"""Select a compatible disposable simulator before building any test graph."""
import json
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
