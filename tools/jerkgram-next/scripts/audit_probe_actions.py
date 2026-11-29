"""Guard the synthetic compile graph and compare Bazel aquery keys."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

SENSITIVE = re.compile(
    r"(?i)(?:^|[/=])(?:[^/\s]+\.(?:p12|pfx|pem|key|keychain(?:-db)?|mobileprovision|cer|crt)"
    r"|\.env(?:[./]|$)|credentials(?:[./]|$)|id_(?:rsa|ed25519)(?:$|/)|codesign(?:$|\s))"
)
SIGNING_ACTION = re.compile(r"(?i)codesign|provisioningprofile|signbundle")
SECRET_ENV = re.compile(r"(?i)(?:^|_)(?:token|secret|password|credentials?|private_key)(?:_|$)")


# rules_python 1.7.0: verified against the hashed CPython 3.11.14 darwin-arm64
# distribution and the independently lockfile-pinned pip 24.0 wheel.
PUBLIC_CA_PINS = {
    ("external/rules_python++python+python_3_11_aarch64-apple-darwin/"
     "lib/python3.11/site-packages/pip/_vendor/certifi/cacert.pem"):
        "966ddc609c44bfd4a8031e00b5cdcd893d43f7677deb9bdc203e87dfd7fff77a",
    "external/rules_python++config+pypi__pip/pip/_vendor/certifi/cacert.pem":
        "794d039ffdf277c047e26f2c7d58f81a5865d8a0eb7024a0fac1164fea4d27cf",
}
PATH_FLAG = re.compile(r"-{1,2}[a-zA-Z0-9_-]+=(.*)")


def verify_public_ca(path, external_root):
    if external_root is None:
        return False
    relative = Path(path.removeprefix("external/"))
    repo = external_root / relative.parts[0]
    try:
        candidate = (external_root / relative).resolve(strict=True)
        if not candidate.is_relative_to(repo.resolve(strict=True)) or not candidate.is_file():
            return False
        if candidate.stat().st_size > 1024 * 1024:
            return False
        return hashlib.sha256(candidate.read_bytes()).hexdigest() == PUBLIC_CA_PINS[path]
    except (OSError, RuntimeError):
        return False


def snapshot(graph, *, external_root=None):
    fragments = {str(row["id"]): row for row in graph["pathFragments"]}

    def path(fragment_id):
        parts = []
        while fragment_id:
            fragment = fragments[str(fragment_id)]
            parts.append(fragment["label"])
            fragment_id = fragment.get("parentId")
        return "/".join(reversed(parts))

    artifacts = {str(row["id"]): path(row["pathFragmentId"]) for row in graph["artifacts"]}
    actions = graph["actions"]
    outputs = {str(output) for action in actions for output in action.get("outputIds", ())}
    outputs.update(str(action["primaryOutputId"]) for action in actions if "primaryOutputId" in action)
    generated_paths = {artifacts[output] for output in outputs if output in artifacts}
    approved = set()
    rejected = set()
    for value in set(artifacts.values()):
        if not SENSITIVE.search(value):
            continue
        if value in PUBLIC_CA_PINS and value not in generated_paths and verify_public_ca(value, external_root):
            approved.add(value)
        else:
            rejected.add(value)
    if rejected:
        paths = sorted(rejected)
        for value in paths[:30]:
            print(f"Signing, credential or unverified certificate path in compile graph: {value}")
        raise SystemExit(f"Rejected {len(paths)} sensitive paths in compile graph")

    def sensitive_argument(arg):
        assignment = PATH_FLAG.fullmatch(arg)
        return SENSITIVE.search(arg) and (assignment[1] if assignment else arg) not in approved

    result = {}
    for action in actions:
        mnemonic = action["mnemonic"]
        if SIGNING_ACTION.search(mnemonic) or any(sensitive_argument(arg) for arg in action.get("arguments", ())):
            raise SystemExit(f"Signing or credential action in compile graph: {mnemonic}")
        if any(SECRET_ENV.search(item["key"]) or sensitive_argument(item.get("value", ""))
               for item in action.get("environmentVariables", ())):
            raise SystemExit(f"Secret environment input in compile graph: {mnemonic}")
        key = action.get("actionKey")
        output = artifacts.get(str(action.get("primaryOutputId")))
        if key and output:
            result[f"{mnemonic}:{output}"] = key
    if not result:
        raise SystemExit("No keyed output actions in compile graph")
    for value in sorted(approved):
        print(f"Verified public CA dependency: {value}")
    return result


def compare(before, after):
    return dict(Counter(
        ("added" if name not in before else "removed" if name not in after
         else "unchanged" if before[name] == after[name] else "changed")
        for name in before.keys() | after.keys()
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--external-root", required=True, type=Path)
    args = parser.parse_args()
    result = snapshot(json.loads(args.graph.read_text()), external_root=args.external_root)
    if args.previous and args.previous.is_file():
        print("aquery keys against cached snapshot:", json.dumps(compare(json.loads(args.previous.read_text()), result), sort_keys=True))
    print("Keyed compile actions:", len(result))
    args.out.write_text(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
