import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))

for root, dirs, files in os.walk(ROOT):
    for file in files:
        if file.endswith(".py"):
            path = os.path.join(root, file)

            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

            original = content

            # Replace QDoubleSpinBox usage
            content = content.replace(
                "QtWidgets.QDoubleSpinBox",
                "QtWidgets.QDoubleSpinBox"
            )

            # Add QtWidgets import if needed
            if "QtWidgets.QDoubleSpinBox" in content and \
               "from PyQt5 import QtWidgets" not in content:

                # Insert after first PyQt5 import if exists
                match = re.search(r"from PyQt5 import .*", content)
                if match:
                    line = match.group(0)
                    if "QtWidgets" not in line:
                        new_line = line.rstrip() + ", QtWidgets"
                        content = content.replace(line, new_line)
                else:
                    content = "from PyQt5 import QtWidgets\n" + content

            if content != original:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                print(f"Fixed: {path}")

print("Done.")
