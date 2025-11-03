import base64
import json
import os
import requests

CODE = r"""
import sys
import subprocess
import importlib.util
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

def check_lifelines():
    # Check if lifelines library is available and importable.
    print("=" * 50)
    print("CHECKING LIFELINES LIBRARY")
    print("=" * 50)
    
    try:
        import lifelines
        print("✅ SUCCESS: lifelines library is installed and importable!")
        print("   Version: " + lifelines.__version__)
        print("   Location: " + lifelines.__file__)
        
        # Try to import some common lifelines components
        try:
            from lifelines import KaplanMeierFitter
            print("✅ KaplanMeierFitter imported successfully")
        except ImportError as e:
            print("❌ Could not import KaplanMeierFitter: " + str(e))
            
        try:
            from lifelines import CoxPHFitter
            print("✅ CoxPHFitter imported successfully")
        except ImportError as e:
            print("❌ Could not import CoxPHFitter: " + str(e))
            
    except ImportError as e:
        print("❌ FAILED: lifelines library is not available")
        print("   Error: " + str(e))
        
        # Check if the module exists but has issues
        spec = importlib.util.find_spec("lifelines")
        if spec is None:
            print("   lifelines package is not installed")
        else:
            print("   lifelines package found at: " + str(spec.origin))
            print("   But there was an import error")

def list_installed_packages():
    # List installed packages using pip list.
    print("\n" + "=" * 50)
    print("INSTALLED PACKAGES (via pip list)")
    print("=" * 50)
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "list"], 
            capture_output=True, 
            text=True, 
            timeout=15
        )
        
        if result.returncode == 0:
            lines = result.stdout.strip().split('\n')
            print("Found " + str(len(lines)-2) + " packages:")  # -2 for header lines
            print("-" * 50)
            for line in lines:
                print(line)
        else:
            print("❌ Error running pip list:")
            print(result.stderr)
            
    except subprocess.TimeoutExpired:
        print("❌ Timeout: pip list command took too long")
    except Exception as e:
        print("❌ Error executing pip list: " + str(e))

def show_key_modules():
    # Show some key modules that are currently loaded.
    print("\n" + "=" * 50)
    print("KEY LOADED MODULES (sample from sys.modules)")
    print("=" * 50)
    
    # Look for data science and survival analysis related modules
    interesting_modules = [
        'numpy', 'pandas', 'scipy', 'matplotlib', 'sklearn', 'statsmodels',
        'lifelines', 'seaborn', 'plotly', 'jupyter', 'ipython'
    ]
    
    loaded_interesting = []
    for module_name in sys.modules:
        for interesting in interesting_modules:
            if module_name.startswith(interesting):
                loaded_interesting.append(module_name)
                break
    
    if loaded_interesting:
        print("Data science related modules currently loaded:")
        for module in sorted(set(loaded_interesting)):
            print("  ✅ " + module)
    else:
        print("No common data science modules found in loaded modules")
    
    print("\nTotal modules currently loaded: " + str(len(sys.modules)))

def check_python_environment():
    # Display Python environment information.
    print("\n" + "=" * 50)
    print("PYTHON ENVIRONMENT INFO")
    print("=" * 50)
    
    print("Python version: " + sys.version)
    print("Python executable: " + sys.executable)
    print("Platform: " + sys.platform)
    print("Python path locations:")
    for i, path in enumerate(sys.path, 1):
        print("  " + str(i) + ". " + path)

def create_matplotlib_plot():
    # Create the original matplotlib plot.
    print("\n" + "=" * 50)
    print("CREATING MATPLOTLIB PLOT")
    print("=" * 50)
    
    try:
        x = np.linspace(0, 2*np.pi, 200)
        y = np.sin(x)
        plt.figure(figsize=(10, 6))
        plt.plot(x, y, 'b-', linewidth=2, label='sin(x)')
        plt.title("Hello from snekbox - Enhanced Environment Test")
        plt.xlabel("x")
        plt.ylabel("sin(x)")
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.savefig("plot.png", dpi=150, bbox_inches="tight")
        print("✅ Successfully created plot.png")
        
        # Also create a summary plot showing some environment info
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        
        # Original sine plot
        ax1.plot(x, y, 'b-', linewidth=2)
        ax1.set_title("sin(x)")
        ax1.grid(True, alpha=0.3)
        
        # Environment info visualization
        modules_count = len(sys.modules)
        python_version = str(sys.version_info.major) + "." + str(sys.version_info.minor) + "." + str(sys.version_info.micro)
        
        ax2.bar(['Loaded Modules', 'Python Major Ver'], [modules_count, sys.version_info.major * 10], 
                color=['skyblue', 'lightcoral'])
        ax2.set_title("Environment Info\nPython " + python_version)
        ax2.set_ylabel("Count")
        
        plt.tight_layout()
        plt.savefig("environment_summary.png", dpi=150, bbox_inches="tight")
        print("✅ Successfully created environment_summary.png")
        plt.close('all')
        
    except Exception as e:
        print("❌ Error creating matplotlib plot: " + str(e))

def main():
    # Main function to run all checks and create plots.
    print("SNEKBOX COMPREHENSIVE ENVIRONMENT TEST")
    print("=" * 60)
    
    # Check lifelines specifically
    check_lifelines()
    
    # Show Python environment info
    check_python_environment()
    
    # Show loaded modules
    show_key_modules()
    
    # List installed packages
    list_installed_packages()
    
    # Create matplotlib plots
    create_matplotlib_plot()
    
    # Create the toy.py file as in original
    print("\n" + "=" * 50)
    print("CREATING TOY.PY FILE")
    print("=" * 50)
    
    with open("toy.py", "w") as f:
        f.write('print("I am a toy X module")\n')
        f.write('print("Environment test completed successfully!")\n')
        f.write('print("Python version: ' + sys.version.replace('"', "'") + '")\n')
    print("✅ Successfully created toy.py")
    
    print("\n" + "=" * 60)
    print("COMPREHENSIVE ENVIRONMENT TEST COMPLETE")
    print("=" * 60)
    print("Files created:")
    print("  - plot.png (original sine wave)")
    print("  - environment_summary.png (environment visualization)")
    print("  - toy.py (test Python file)")

if __name__ == "__main__":
    main()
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