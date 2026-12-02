import sys; sys.path.insert(0,'.')
from mixeldabbah.yt_search import search
r=search("عمرو دياب",6); ok=len(r)>=3 and all(x["thumb"] and x["id"] for x in r)
print("PASS" if ok else "FAIL", len(r)); print("ALL 1" if ok else "FAIL")
