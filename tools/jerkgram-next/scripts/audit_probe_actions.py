"""Guard the synthetic compile graph and compare Bazel aquery keys."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

SENSITIVE = re.compile(
    r"(?i)(?:^|[/=])(?:[^/\s]+\.(?:p12|pfx|pem|key|keychain(?:-db)?|mobileprovision|cer|crt)"
    r"|\.env(?:[./]|$)|credentials(?:[./]|$)|id_(?:rsa|ed25519)(?:$|/)|codesign(?:$|\s))"
)
SIGNING_ACTION = re.compile(r"(?i)codesign|provisioningprofile|signbundle")
SECRET_ENV = re.compile(r"(?i)(?:^|_)(?:token|secret|password|credentials?|private_key)(?:_|$)")


def snapshot(graph):
    fragments = {str(row["id"]): row for row in graph["pathFragments"]}

    def path(fragment_id):
        parts = []
        while fragment_id:
            fragment = fragments[str(fragment_id)]
            parts.append(fragment["label"])
            fragment_id = fragment.get("parentId")
        return "/".join(reversed(parts))

    artifacts = {str(row["id"]): path(row["pathFragmentId"]) for row in graph["artifacts"]}
    for value in artifacts.values():
        if SENSITIVE.search(value):
            raise SystemExit(f"Signing or credential path in compile graph: {value}")
    result = {}
    for action in graph["actions"]:
        mnemonic = action["mnemonic"]
        if SIGNING_ACTION.search(mnemonic) or any(SENSITIVE.search(arg) for arg in action.get("arguments", ())):
            raise SystemExit(f"Signing or credential action in compile graph: {mnemonic}")
        if any(SECRET_ENV.search(item["key"]) for item in action.get("environmentVariables", ())):
            raise SystemExit(f"Secret environment input in compile graph: {mnemonic}")
        key = action.get("actionKey")
        output = artifacts.get(str(action.get("primaryOutputId")))
        if key and output:
            result[f"{mnemonic}:{output}"] = key
    if not result:
        raise SystemExit("No keyed output actions in compile graph")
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
    args = parser.parse_args()
    result = snapshot(json.loads(args.graph.read_text()))
    if args.previous and args.previous.is_file():
        print("aquery keys against cached snapshot:", json.dumps(compare(json.loads(args.previous.read_text()), result), sort_keys=True))
    print("Keyed compile actions:", len(result))
    args.out.write_text(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
