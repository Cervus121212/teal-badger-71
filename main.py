"""Sandbox entrypoint: validate and publish the bind receipt only."""
import json, os, shutil

def publish(target="/output/PREDICTED.json"):
    source = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PREDICTED.json")
    with open(source, "rb") as fh:
        parsed = json.loads(fh.read().decode("utf-8"))
    if not parsed.get("handle") or not parsed.get("receipt", {}).get("signature"):
        raise SystemExit("PREDICTED.json missing handle or signed receipt")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(source, target)
    return target

if __name__ == "__main__":
    publish()

# Byte-identical reruns: plain copy, no timestamps injected.
