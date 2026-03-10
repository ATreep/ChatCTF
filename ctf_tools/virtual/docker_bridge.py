import subprocess
from pathlib import Path

MAX_OUTPUT = 50_000

def run_cmd(dir_name: str, script_file_name: str, code: str) -> str:

    with open(f"./ctf_tools/virtual/{dir_name}/{script_file_name}", "w", encoding="utf-8") as f:
        f.write(code)

    script_path = "./launch_image.sh"
    result = subprocess.run(
        ["bash", script_path, "--cmd"],
        cwd=Path(Path(__file__).resolve().parent, dir_name),
        capture_output=True
    )

    try:
        decode_stdout = result.stdout.decode()
        decode_stderr = result.stderr.decode()
        assert not decode_stdout.startswith("[HALT]"), "Docker is not running!"
        return f"The first {MAX_OUTPUT} characters: " + (decode_stdout + "\n\n" + decode_stderr)[:MAX_OUTPUT]
    except UnicodeDecodeError:
        return "Command result cannot be decoded to UTF-8, and the bytes are following: \n\n" + (str(result.stdout) + "\n\n" + str(result.stderr))[:MAX_OUTPUT]

def copy_file(dir_name: str, src_path: str) -> str:
    assert Path(src_path).exists(), "No such file or directory: " + src_path

    script_path = "./launch_image.sh"
    subprocess.run(
        ["bash", script_path, "--copy-file", Path(src_path).resolve()],
        cwd=Path(Path(__file__).resolve().parent, dir_name),
        capture_output=True
    )

    return "/work/files/" + Path(src_path).resolve().name



def delete_container():
    subprocess.run(
        ["bash", "delete_container.sh"],
        cwd=Path(Path(__file__).resolve().parent, "kali_docker"),
        capture_output=True
    )