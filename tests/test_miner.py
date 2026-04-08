import os
import tempfile
import shutil
import yaml
import chromadb
from pathlib import Path
from mempalace.miner import mine, scan_project


def test_project_mining():
    tmpdir = tempfile.mkdtemp()
    # Create a mini project
    os.makedirs(os.path.join(tmpdir, "backend"))
    with open(os.path.join(tmpdir, "backend", "app.py"), "w") as f:
        f.write("def main():\n    print('hello world')\n" * 20)
    # Create config
    with open(os.path.join(tmpdir, "mempalace.yaml"), "w") as f:
        yaml.dump(
            {
                "wing": "test_project",
                "rooms": [
                    {"name": "backend", "description": "Backend code"},
                    {"name": "general", "description": "General"},
                ],
            },
            f,
        )

    palace_path = os.path.join(tmpdir, "palace")
    mine(tmpdir, palace_path)

    # Verify
    client = chromadb.PersistentClient(path=palace_path)
    col = client.get_collection("mempalace_drawers")
    assert col.count() > 0

    shutil.rmtree(tmpdir)


def test_swift_project_mining_and_skip_derived_data():
    tmpdir = tempfile.mkdtemp()

    os.makedirs(os.path.join(tmpdir, "Views"))
    os.makedirs(os.path.join(tmpdir, ".derivedDataPreview"))

    with open(os.path.join(tmpdir, "Views", "MainView.swift"), "w") as f:
        f.write(
            "import SwiftUI\n\nstruct MainView: View {\n"
            "    var body: some View {\n"
            "        Text(\"Cloud sync status\")\n"
            "    }\n"
            "}\n"
            * 20
        )

    with open(os.path.join(tmpdir, ".derivedDataPreview", "Noise.swift"), "w") as f:
        f.write("struct Noise { let value = 1 }\n" * 20)

    with open(os.path.join(tmpdir, "mempalace.yaml"), "w") as f:
        yaml.dump(
            {
                "wing": "swift_project",
                "rooms": [
                    {"name": "views", "description": "SwiftUI views"},
                    {"name": "general", "description": "General"},
                ],
            },
            f,
        )

    scanned_files = scan_project(tmpdir)
    scanned_names = {path.name for path in scanned_files}
    assert "MainView.swift" in scanned_names
    assert "Noise.swift" not in scanned_names

    palace_path = os.path.join(tmpdir, "palace")
    mine(tmpdir, palace_path)

    client = chromadb.PersistentClient(path=palace_path)
    col = client.get_collection("mempalace_drawers")
    assert col.count() > 0

    stored = col.get(include=["metadatas"])
    source_files = {meta["source_file"] for meta in stored["metadatas"]}
    main_view_path = str((Path(tmpdir) / "Views" / "MainView.swift").resolve())
    noise_path = str((Path(tmpdir) / ".derivedDataPreview" / "Noise.swift").resolve())
    assert main_view_path in source_files
    assert noise_path not in source_files

    shutil.rmtree(tmpdir)
