"""Small macOS checkpoint; no source checkout or IPA compilation required."""
import hashlib,json,platform,subprocess,tempfile,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; here=Path(__file__).resolve().parent
provenance=json.loads((here/'provenance.json').read_text())
for name, row in provenance.items():
 assert hashlib.sha256((here/'source'/name).read_bytes()).hexdigest()==row['sha256']
# Production policy remains protected by the materialization stage, not a model.
stage=json.loads((root/'patches/settings2-build188-ghost-recovery.sha256.json').read_text())
row=provenance['JerkgramGhostModePolicy.swift']
assert stage['parent_owners'][row['source_owner']]==row['sha256']
patch=(root/'patches/settings2-build188-ghost-recovery.patch').read_text()
assert '-    for name in [UserDefaults.didChangeNotification, UIApplication.willEnterForegroundNotification]' in patch
assert not any('addObserver' in line for line in patch.splitlines() if line.startswith('+'))
if platform.system()!='Darwin':
 print('PASS source/provenance boundary; native execution NOT RUN (requires macOS)');sys.exit(0)
with tempfile.TemporaryDirectory(prefix='settings2-188-ghost-') as folder:
 folder=Path(folder); binary=folder/'reentry'
 subprocess.run(['xcrun','swiftc',str(here/'source/Queue.swift'),str(here/'source/JerkgramGhostModePolicy.swift'),str(here/'main.swift'),'-o',str(binary)],check=True)
 try:
  subprocess.run([str(binary),'--old-route'],check=True,timeout=3,capture_output=True)
 except subprocess.TimeoutExpired:
  print('PASS reproduced187 synchronous-notification deadlock with actual Queue and policy; child terminated')
 else:
  raise AssertionError('Old route did not reproduce; investigate before proceeding')
 subprocess.run([str(binary),'--recovered-route'],check=True,timeout=10)
 binary=folder/'policy-matrix'
 subprocess.run(['xcrun','swiftc','-O',str(here/'source/JerkgramGhostModePolicy.swift'),str(root/'tests/settings2_ghost_native/main.swift'),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True,timeout=30)
print('PASS actual production policy tri-state/account/rapid-concurrent writes; UIKit/device still unverified')
