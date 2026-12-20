"""Extract an Electron app.asar. usage: python3 -I unasar.py app.asar outdir"""
import json, os, struct, sys

src, out = sys.argv[1], os.path.realpath(sys.argv[2])
with open(src, "rb") as f:
    _, hdr_size, _, json_len = struct.unpack("<4I", f.read(16))
    tree = json.loads(f.read(json_len))
    base = 8 + hdr_size

    def walk(node, path):
        for name, child in node["files"].items():
            p = os.path.realpath(os.path.join(path, name))
            assert p.startswith(out + os.sep), f"path escape: {name}"  # untrusted archive
            if "files" in child:
                os.makedirs(p, exist_ok=True)
                walk(child, p)
            elif "offset" in child:  # skip unpacked files and symlinks
                f.seek(base + int(child["offset"]))
                with open(p, "wb") as o:
                    o.write(f.read(child["size"]))

    walk(tree, out)
