Snekbox Docker Sandbox
This guide outlines how to run a secure Python code execution sandbox using the snekbox Docker image. It covers running the container, installing necessary packages, and interacting with the sandbox via a Python client to execute code and retrieve generated files.

1. Run the Snekbox Container
First, pull and run the official Snekbox Docker image. We'll map port 8060 to our host machine and mount a local directory (~/snek_user_base) into the container at /snekbox/user_base. This mounted volume will persistently store any Python packages we install.

Bash

# Create a local directory to store python packages
mkdir ~/snek_user_base

# Run the snekbox container
docker run -d --rm \
  -p 8060:8060 \
  -v ~/snek_user_base:/snekbox/user_base \
  --name snekbox \
  ghcr.io/python-discord/snekbox
2. Install Python Packages
To use libraries like numpy, pandas, or matplotlib, you must install them inside the running container. The key is to use the specific Python interpreter that Snekbox uses (/snekbin/python/default/bin/python) and set the PYTHONUSERBASE environment variable to our mounted volume.

This ensures packages are installed in /snekbox/user_base, making them available for code execution and persisting even if the container is recreated.

Bash

# Execute the pip install command inside the 'snekbox' container
docker exec snekbox /bin/sh -c \
  'PYTHONUSERBASE=/snekbox/user_base /snekbin/python/default/bin/python -m pip install --user numpy pandas matplotlib'
3. Create and Run the Python Client
With the sandbox running and packages installed, you can now send code to it. The client.py script below sends Python code that generates a Matplotlib plot (plot.png) and a toy script (toy.py).

Snekbox executes the code and returns a JSON response containing the standard output and any created files, which the client then decodes and saves locally.

client.py
Python

import base64
import json
import os
import requests

# The code to execute inside the sandbox
CODE_TO_RUN = r"""
import matplotlib
matplotlib.use("Agg")  # Use a non-interactive backend
import matplotlib.pyplot as plt
import numpy as np

# 1. Generate a Matplotlib figure
x = np.linspace(0, 2 * np.pi, 200)
y = np.sin(x)
plt.plot(x, y)
plt.title("Hello from Snekbox!")
plt.savefig("plot.png") # Save the file in the current directory

# 2. Create a simple Python file
with open("toy.py", "w") as f:
    f.write('print("I am a toy module created by snekbox.")\n')

print("Successfully generated plot.png and toy.py")
"""

# The JSON payload for the Snekbox API
payload = {
    "input": CODE_TO_RUN,
}

# Send the request to the Snekbox /eval endpoint
print("🚀 Sending code to Snekbox...")
response = requests.post("http://localhost:8060/eval", json=payload)
response.raise_for_status()
data = response.json()

# Print the standard output from the sandbox
print("\n--- Snekbox stdout ---\n")
print(data['stdout'])
print("----------------------\n")

# Create an 'out' directory to save the received files
os.makedirs("out", exist_ok=True)

# Decode and save any files returned in the response
for file_data in data.get("files", []):
    file_path = os.path.join("out", file_data["path"])
    file_content = base64.b64decode(file_data["content"])
    
    with open(file_path, "wb") as f:
        f.write(file_content)
    print(f"✅ Saved received file to: {file_path}")
How to Run
Save the code above as client.py and run it from your terminal:

Bash

python client.py
You'll see the output from the sandbox, and an out directory will be created containing plot.png and toy.py. 