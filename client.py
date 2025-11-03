import base64
import json
import os
import requests

CODE = r"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

x = np.linspace(0, 2*np.pi, 200)
y = np.sin(x)
plt.plot(x, y)
plt.title("Hello from snekbox")
plt.savefig("plot.png", dpi=150, bbox_inches="tight")

with open("toy.py", "w") as f:
    f.write('print("I am a toy module")\n')

print("done")
"""

payload = {
    "input": CODE,
    "executable_path": "/snekbin/python/default/bin/python"
}

resp = requests.post(
    "http://localhost:8060/eval",
    headers={"Content-Type": "application/json"},
    data=json.dumps(payload),
    timeout=120,
)
resp.raise_for_status()
data = resp.json()

print("returncode:", data["returncode"])
print("stdout:\n", data["stdout"])

os.makedirs("out", exist_ok=True)
for f in data.get("files", []):
    # snekbox sends base64-encoded file bytes
    path = f["path"]
    content_b64 = f["content"]
    out_path = os.path.join("out", os.path.basename(path))
    with open(out_path, "wb") as fp:
        fp.write(base64.b64decode(content_b64))
    print("wrote:", out_path)
