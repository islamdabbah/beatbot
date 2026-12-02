"""In-plugin YouTube search backend: returns id/title/duration/thumbnail for the UI grid.
Metadata only (no audio). Needs internet at search time; plugin works offline otherwise.
Uses yt-dlp flat search (no API key). Bundled in the installer, user installs nothing."""
import json, subprocess, sys

def search(query, n=8):
    out = subprocess.run([sys.executable, "-m", "yt_dlp", f"ytsearch{n}:{query}", "--flat-playlist",
        "--print", "%(id)s\t%(title)s\t%(duration)s\t%(channel)s"], capture_output=True, text=True, timeout=40).stdout
    res = []
    for line in out.splitlines():
        p = line.split("\t")
        if len(p) >= 4 and len(p[0]) == 11:
            res.append({"id": p[0], "title": p[1], "duration": p[2], "channel": p[3],
                        "thumb": f"https://i.ytimg.com/vi/{p[0]}/mqdefault.jpg",
                        "url": f"https://www.youtube.com/watch?v={p[0]}"})
    return res

if __name__ == "__main__":
    print(json.dumps(search(" ".join(sys.argv[1:]) or "amr diab"), ensure_ascii=False, indent=1))
