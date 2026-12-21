"""Stage only verified public model files, native runtimes and license texts."""
from pathlib import Path
from importlib import metadata
import hashlib
import shutil
import sys
import subprocess
import zipfile
import sysconfig

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist/LocalWhisper/_internal"
CACHE = ROOT / "build/downloads"
CACHE.mkdir(parents=True, exist_ok=True)
LICENSES = OUT / "licenses"
LICENSES.mkdir(parents=True, exist_ok=True)


def fetch(url, filename, digest):
    path = CACHE / filename
    if not path.exists() or checksum(path) != digest.lower():
        subprocess.run(["curl.exe", "--fail", "-sSL", "--retry", "4", url, "-o", str(path)], check=True)
    if checksum(path) != digest.lower():
        raise RuntimeError(f"{filename}: checksum mismatch")
    return path


def checksum(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def weight(name, url, digest, local):
    if not local.is_file() or checksum(local) != digest.lower():
        local = fetch(url, Path(name).name, digest)
    target = OUT / "models" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(local, target)


weight("parakeet.gguf", "https://github.com/Stroiko/utter/releases/download/speech-model-v1/parakeet-tdt-0.6b-v2-Q5_K_M.gguf",
       "dfa904520b95451599683613fea47766c378c5fdf5d8cddf48151226b6eaec85", ROOT/"models/parakeet.gguf")
weight("cleanup.gguf", "https://github.com/Stroiko/utter/releases/download/cleanup-model-v2/utter-cleanup-v2-q4_k_m.gguf",
       "0d6c9e0b22b1d1f619b915d80d13bcd249549257526e39f93374c865d1fd3f90", ROOT/"models/cleanup.gguf")
rev = "536b0662742c02347bc0e980a01041f333bce120"
small = Path.home() / ".cache/huggingface/hub/models--Systran--faster-whisper-small/snapshots" / rev
for file, sha in {
    "config.json":"B55496AC7940A7AE47D2C01EAB40EDFD8701FEEC1229D9CCE3B40014383FB828",
    "model.bin":"3E305921506D8872816023E4C273E75D2419FB89B24DA97B4FE7BCE14170D671",
    "tokenizer.json":"FB7B63191E9BB045082C79FD742A3106A12C99513AB30DF4A0D47FA6CB6FD0AB",
    "vocabulary.txt":"34CE3FE1C5041027B3F8D42912270993F986DBC4BB34CF27F951E34A1E453913",
}.items():
    weight("small/"+file, f"https://huggingface.co/Systran/faster-whisper-small/resolve/{rev}/{file}", sha, small/file)
archive = fetch("https://github.com/ggml-org/llama.cpp/releases/download/b13581/llama-b13581-bin-win-cpu-x64.zip",
                "llama.zip", "9760b160c061e02bb024f2d64de00a08dd5cd449654b4a831f13d350be3703a4")
(OUT/"llama").mkdir(exist_ok=True)
with zipfile.ZipFile(archive) as z:
    for member in z.namelist():
        name = Path(member).name
        if name.startswith(("ggml-cpu-", "LICENSE")) or name in {
            "ggml.dll", "ggml-base.dll", "libomp.dll", "llama-completion.exe", "llama.dll",
            "llama-common.dll", "llama-completion-impl.dll", "mtmd.dll"}:
            (OUT/"llama"/name).write_bytes(z.read(member))
site = Path(sysconfig.get_path("purelib"))
shutil.copytree(site/"transcribe_cpp_native/_native", OUT/"parakeet", dirs_exist_ok=True)
for path in (ROOT/"packaging").glob("*.txt"):
    shutil.copy(path, LICENSES)
for dist in metadata.distributions():
    if dist.name.lower().startswith("nvidia"):
        continue
    for file in dist.files or []:
        if file.name.lower().startswith(("license", "copying", "notice")) and ".dist-info" in str(file):
            target = LICENSES / dist.name / Path(*file.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(file), target)
shutil.copyfile(Path(sys.base_prefix)/"LICENSE.txt", LICENSES/"Python.txt")
