"""RUN ON ISLAM'S PC (not in the plugin). Pulls public subtitles/transcripts for a list of YouTube
videos and saves one JSON file to send back. Needs: Python 3 and `pip install yt-dlp`. UNTESTED against
YouTube from my side (my sandbox is blocked by YouTube's bot check). Only downloads text, no audio.
Usage: python pull_transcripts.py transcripts.json VIDEO_ID [VIDEO_ID ...]"""
import json, re, subprocess, sys, tempfile, glob, os

def pull(vid, outdir):
    subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--write-subs", "--write-auto-subs",
                    "--sub-langs", "ar.*,en.*", "--sub-format", "vtt", "-o", os.path.join(outdir, "%(id)s.%(ext)s"),
                    "https://www.youtube.com/watch?v=" + vid], capture_output=True, text=True)
    best = sorted(glob.glob(os.path.join(outdir, vid + "*.vtt")))
    if not best:
        return None
    lines, seen = [], set()
    for ln in open(best[0], encoding="utf8"):
        ln = re.sub(r"<[^>]+>", "", ln).strip()
        if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:")) or ln in seen:
            continue
        seen.add(ln); lines.append(ln)
    return {"file": os.path.basename(best[0]), "text": " ".join(lines)}

if __name__ == "__main__":
    out, ids = sys.argv[1], sys.argv[2:]
    tmp = tempfile.mkdtemp(); res = {v: pull(v, tmp) for v in ids}
    json.dump(res, open(out, "w", encoding="utf8"), ensure_ascii=False, indent=1)
    print("saved", out, "with", sum(1 for v in res.values() if v), "of", len(ids), "transcripts")
