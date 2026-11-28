"""Run a single Python program in a disposable, resource-limited container."""
import subprocess
import tempfile
import uuid
from pathlib import Path

IMAGE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"


def execute(source: Path, data: str, timeout: float):
    cpp = source.suffix == ".cpp"
    target = "/solution.cpp" if cpp else "/solution.py"
    name = f"countercase-{uuid.uuid4().hex}"
    with tempfile.TemporaryDirectory() as directory:
        program = Path(directory) / "solution.py"
        program.write_bytes(source.read_bytes())
        program.chmod(0o444)
        command = [
            "docker", "run", "--rm", "--pull=never", "-i", "--name", name,
            "--network=none", "--read-only", "--cap-drop=ALL",
            "--security-opt=no-new-privileges", "--user=65534:65534",
            "--memory=256m", "--memory-swap=256m", "--pids-limit=16",
            "--cpus=1", "--ulimit", "cpu=2:3", "--ulimit", "fsize=65536:65536",
            "--log-driver=none", "--mount",
            f"type=bind,source={program},target={target},readonly",
            IMAGE, "python", "-I", "-c",
            "import subprocess,sys; "
            "f=open('/dev/shm/output','wb'); "
            "r=subprocess.run([sys.executable,'-I','/solution.py'],stdout=f,stderr=subprocess.DEVNULL); "
            "f.close(); sys.stdout.buffer.write(open('/dev/shm/output','rb').read(65536)); "
            "sys.exit(124 if r.returncode == -24 else 1 if r.returncode else 0)",
        ]
        if cpp:
            command[command.index("--ulimit") + 1] = "cpu=5:6"
            command[command.index("fsize=65536:65536")] = "fsize=4194304:4194304"
            command[command.index(IMAGE):] = [
                "gcc@sha256:6afe6f6b109bb84ff37dd4dc3ceee69cb617a2a99083cafff96d1efd62fb0b6d", "sh", "-c",
                "ulimit -f 8192; "
                "g++ -std=c++17 -O2 /solution.cpp -o /dev/shm/solution </dev/null || exit 123; "
                "cp /dev/shm/solution /tmp/solution || exit 123; "
                "ulimit -f 128; /tmp/solution >/dev/shm/output 2>/dev/null; rc=$?; "
                "head -c 65536 /dev/shm/output; "
                "case $rc in 0) exit 0;; 152) exit 124;; *) exit 1;; esac",
            ]
            command.insert(command.index("--read-only"), "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=16m")
        try:
            result = subprocess.run(command, input=data.encode(), capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timeout", b""
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=10)
        if result.returncode in (123, 125, 126, 127) or result.returncode < 0:
            raise RuntimeError(result.stderr.decode(errors="replace").strip() or "Docker execution failed")
        if result.returncode == 124:
            return "timeout", b""
        return ("ok" if result.returncode == 0 else "error"), result.stdout
